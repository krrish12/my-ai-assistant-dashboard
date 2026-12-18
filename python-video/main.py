from __future__ import annotations

import os
import asyncio
import re
import sqlite3
import subprocess
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from base64 import b64decode
from io import BytesIO

from pydantic import BaseModel, Field
from fastapi.responses import StreamingResponse

from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("LOCAL_VIDEO_DATA_DIR", str(APP_DIR / "data"))).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
DB_PATH = DATA_DIR / "jobs.sqlite3"
MAX_UPLOAD_BYTES = int(os.getenv("LOCAL_VIDEO_MAX_UPLOAD_BYTES", "12582912"))
MAX_IMAGES = 8
MAX_PROMPT_CHARS = 1200
MAX_RENDER_CONCURRENCY = max(1, min(int(os.getenv("LOCAL_VIDEO_MAX_CONCURRENCY", "1")), 4))
MAX_PENDING_RENDER_JOBS = max(0, min(int(os.getenv("LOCAL_VIDEO_MAX_PENDING_JOBS", "2")), 10))
JOB_ADMISSION = threading.BoundedSemaphore(MAX_RENDER_CONCURRENCY + MAX_PENDING_RENDER_JOBS)
RENDER_LIMIT = threading.BoundedSemaphore(MAX_RENDER_CONCURRENCY)
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
WIDTH_HEIGHT = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (720, 720)}
LOCK = threading.Lock()

for folder in (DATA_DIR, UPLOAD_DIR, OUTPUT_DIR):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="My AI Assistant - Local Video Renderer", version="1.0.0")


def db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS video_jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                prompt TEXT NOT NULL,
                aspect_ratio TEXT NOT NULL,
                duration_seconds INTEGER NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                output_file TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        # BackgroundTasks are process-local. Any queued or processing job left
        # in the database after a restart cannot resume, so mark it interrupted
        # instead of leaving the dashboard polling forever.
        conn.execute(
            "UPDATE video_jobs SET status=?, progress=100, error=?, updated_at=? WHERE status IN (?, ?)",
            ("failed", "Renderer restarted before this job completed. Please submit it again.", datetime.now(timezone.utc).isoformat(), "queued", "processing"),
        )


init_db()


def now():
    return datetime.now(timezone.utc).isoformat()


def require_token(token: str | None):
    expected = os.getenv("LOCAL_VIDEO_ACCESS_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="Local video service is not configured: set LOCAL_VIDEO_ACCESS_TOKEN on the server.")
    if not token or not __secure_compare(token, expected):
        raise HTTPException(status_code=401, detail="Invalid video access token.")


def __secure_compare(a: str, b: str) -> bool:
    import hmac
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def update_job(job_id: str, **fields):
    fields["updated_at"] = now()
    columns = ", ".join(f"{key}=?" for key in fields)
    with db() as conn:
        conn.execute(f"UPDATE video_jobs SET {columns} WHERE id=?", (*fields.values(), job_id))


def get_job(job_id: str):
    with db() as conn:
        row = conn.execute("SELECT * FROM video_jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Video job not found.")
    return dict(row)


def find_font(size: int, text: str = ""):
    is_telugu = any("\u0c00" <= char <= "\u0c7f" for char in text)
    candidates = []
    if is_telugu:
        candidates.extend([
            "/usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
        ])
    candidates.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ])
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def wrap_text(draw, text: str, font, max_width: int):
    words = text.split()
    lines, current = [], ""
    for word in words:
        test = f"{current} {word}".strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:5]


def make_title_card(text: str, output: Path, size: tuple[int, int], index: int):
    width, height = size
    # Build the background with Pillow's native gradient rather than a
    # per-pixel Python loop; this keeps CPU use practical on small machines.
    gradient = Image.linear_gradient("L").resize(size)
    image = ImageOps.colorize(gradient, black=(8, 18, 42), white=(20, 46, 117))
    draw = ImageDraw.Draw(image, "RGBA")
    draw.ellipse((int(width*.65), int(height*.12), int(width*1.15), int(height*.62)), fill=(36, 105, 190, 55))
    draw.rounded_rectangle((int(width*.07), int(height*.30), int(width*.93), int(height*.72)), radius=28, fill=(4, 10, 24, 155), outline=(125, 180, 255, 100), width=2)
    title_font = find_font(max(28, int(width * .065)), text)
    sub_font = find_font(max(18, int(width * .027)))
    lines = wrap_text(draw, text, title_font, int(width*.76))
    line_height = int(width*.085)
    total_height = len(lines) * line_height
    y = (height-total_height)//2
    for line in lines:
        box = draw.textbbox((0, 0), line, font=title_font)
        draw.text(((width-(box[2]-box[0]))//2, y), line, font=title_font, fill=(250, 252, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 150))
        y += line_height
    footer = f"MY AI ASSISTANT  •  SCENE {index + 1}"
    draw.text((int(width*.08), int(height*.82)), footer, font=sub_font, fill=(175, 205, 245, 230))
    image.save(output, "JPEG", quality=90)


def prepare_scene(source: Path, target: Path, size: tuple[int, int], caption: str, index: int):
    width, height = size
    with Image.open(source) as opened:
        image = ImageOps.fit(opened.convert("RGB"), size, method=Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, int(height*.72), width, height), fill=(0, 0, 0, 145))
    font = find_font(max(22, int(width*.04)), caption)
    lines = wrap_text(draw, caption, font, int(width*.84))
    y = int(height*.77)
    for line in lines:
        draw.text((int(width*.08), y), line, font=font, fill=(255,255,255,255))
        y += int(width*.055)
    Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB").save(target, "JPEG", quality=90)


def build_scene_captions(prompt: str, image_count: int) -> list[str]:
    if image_count == 0:
        return [prompt.strip()]
    return [part.strip() for part in re.split(r"[\n.!?]+", prompt) if part.strip()]


def select_tts_voice(text: str, requested: str = "auto") -> str | None:
    if requested == "off":
        return None
    if requested in {"te", "en"}:
        return requested
    configured = os.getenv("LOCAL_VIDEO_TTS_VOICE", "").strip()
    if configured:
        return configured
    return "te" if any("\u0c00" <= char <= "\u0c7f" for char in text) else "en"


def neural_tts_voice(language: str) -> str:
    """Return a Microsoft Edge neural voice for the selected language."""
    configured = os.getenv("LOCAL_VIDEO_NEURAL_TTS_VOICE", "").strip()
    if configured:
        return configured
    return "te-IN-ShrutiNeural" if language == "te" else "en-US-AriaNeural"


def make_voiceover(text: str, output: Path, voice_choice: str = "auto") -> Path | None:
    """Prefer free online neural narration; fall back to offline eSpeak NG."""
    speech = (text or "").strip()
    if not speech:
        return None
    language = select_tts_voice(speech, voice_choice)
    if not language:
        return None

    # edge-tts uses the online Edge Read Aloud service and needs no API key.
    # It needs outbound internet access; failures fall back to local eSpeak.
    if os.getenv("LOCAL_VIDEO_NEURAL_TTS_ENABLED", "true").lower() not in {"0", "false", "no"}:
        try:
            import edge_tts

            neural_output = output.with_suffix(".mp3")

            async def synthesize():
                communicator = edge_tts.Communicate(
                    speech[:1200],
                    neural_tts_voice(language),
                    rate=os.getenv("LOCAL_VIDEO_NEURAL_TTS_RATE", "-5%"),
                    pitch=os.getenv("LOCAL_VIDEO_NEURAL_TTS_PITCH", "+0Hz"),
                    volume="+0%",
                )
                await asyncio.wait_for(communicator.save(str(neural_output)), timeout=75)

            asyncio.run(synthesize())
            if neural_output.is_file() and neural_output.stat().st_size > 256:
                return neural_output
            neural_output.unlink(missing_ok=True)
        except Exception:
            try:
                output.with_suffix(".mp3").unlink(missing_ok=True)
            except OSError:
                pass

    executable = shutil.which("espeak-ng")
    if not executable:
        return None
    fallback_voice = language
    try:
        subprocess.run(
            [executable, "-v", fallback_voice, "-s", os.getenv("LOCAL_VIDEO_TTS_SPEED", "150"), "-w", str(output), speech[:1200]],
            check=True, capture_output=True, text=True, timeout=90,
        )
    except (subprocess.SubprocessError, OSError):
        output.unlink(missing_ok=True)
        return None
    return output if output.is_file() and output.stat().st_size > 44 else None


def render_job(job_id: str, prompt: str, ratio: str, duration: int, source_files: list[str], voice_choice: str = "auto"):
    work_dir = DATA_DIR / job_id
    RENDER_LIMIT.acquire()
    output = OUTPUT_DIR / f"{job_id}.mp4"
    succeeded = False
    try:
        work_dir.mkdir(parents=True, exist_ok=True)
        update_job(job_id, status="processing", progress=5, error=None)
        size = WIDTH_HEIGHT[ratio]
        scenes = max(1, len(source_files))
        captions = build_scene_captions(prompt, len(source_files))
        scene_files = []
        for i in range(scenes):
            scene_path = work_dir / f"scene_{i:02d}.jpg"
            caption = captions[i] if i < len(captions) else prompt
            if source_files:
                prepare_scene(Path(source_files[i]), scene_path, size, caption, i)
            else:
                make_title_card(caption, scene_path, size, i)
            scene_files.append(scene_path)
            update_job(job_id, progress=10 + int(25 * (i + 1) / scenes))

        segment_seconds = duration / scenes
        segment_paths = []
        for i, scene in enumerate(scene_files):
            seconds = segment_seconds
            segment = work_dir / f"segment_{i:02d}.mp4"
            command = [
                "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(scene),
                "-t", str(seconds), "-vf",
                f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]},zoompan=z='min(zoom+0.0008,1.04)':d=1:s={size[0]}x{size[1]}:fps=24,format=yuv420p",
                "-r", "24", "-an", "-c:v", "libx264", "-preset", "ultrafast", str(segment)
            ]
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=180)
            segment_paths.append(segment)
            update_job(job_id, progress=40 + int(45 * (i + 1) / scenes))

        concat_file = work_dir / "concat.txt"
        concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in segment_paths), encoding="utf-8")
        silent_video = work_dir / "silent_video.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
            "-i", str(concat_file), "-c", "copy", "-movflags", "+faststart", str(silent_video)
        ], check=True, capture_output=True, text=True, timeout=180)
        narration = make_voiceover(prompt, work_dir / "voiceover.wav", voice_choice)
        if voice_choice != "off" and narration is None:
            raise RuntimeError("Requested offline narration is unavailable. Check eSpeak NG and its language data.")
        if narration:
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(silent_video), "-i", str(narration),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                "-af", "apad", "-t", str(duration), "-movflags", "+faststart", str(output)
            ], check=True, capture_output=True, text=True, timeout=180)
        else:
            shutil.copy2(silent_video, output)
        update_job(job_id, status="succeeded", progress=100, output_file=str(output), error=None)
        succeeded = True
    except Exception:
        update_job(job_id, status="failed", error="Video rendering failed. Please try again.", progress=100)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if not succeeded:
            output.unlink(missing_ok=True)
        for filename in source_files:
            try:
                Path(filename).unlink(missing_ok=True)
            except OSError:
                pass
        RENDER_LIMIT.release()
        JOB_ADMISSION.release()


class AIVideoRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=1200)
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    duration_seconds: int = Field(default=5, ge=3, le=15)


def generate_google_ai_video(prompt: str, aspect_ratio: str, duration_seconds: int) -> bytes:
    """Generate one short real video clip using Gemini Omni on Vertex AI.

    This route deliberately requires Google Cloud OAuth credentials and a
    project ID; a Gemini AI Studio API key is not accepted for this endpoint.
    """
    import json
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    project_id = (os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCLOUD_PROJECT") or "").strip()
    if not project_id:
        raise HTTPException(
            status_code=503,
            detail="AI video is not configured. Set GOOGLE_CLOUD_PROJECT and Google Cloud service-account credentials on the Python service.",
        )

    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    service_account_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    try:
        if service_account_json:
            credentials = service_account.Credentials.from_service_account_info(
                json.loads(service_account_json), scopes=scopes
            )
        else:
            credentials, discovered_project = google.auth.default(scopes=scopes)
            if not project_id and discovered_project:
                project_id = discovered_project
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Google Cloud authentication is not configured. Add a service-account JSON credential to the Python service.",
        ) from exc

    model = os.getenv("GOOGLE_VIDEO_MODEL", "gemini-omni-1.2-flash").strip()
    endpoint = (
        "https://aiplatform.googleapis.com/v1beta1/projects/"
        + project_id
        + "/locations/global/interactions"
    )
    payload = {
        "model": model,
        "store": False,
        "input": [{"type": "text", "text": prompt}],
        "response_format": [{
            "type": "video",
            "delivery": "inline",
            "aspect_ratio": aspect_ratio,
            "resolution": "720p",
            "duration": f"{duration_seconds}s",
        }],
        "generation_config": {"video_config": {"task": "text_to_video"}},
    }
    session = AuthorizedSession(credentials)
    try:
        response = session.post(endpoint, json=payload, timeout=(15, 240))
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Google AI video service could not be reached. Please try again.") from exc
    if response.status_code >= 400:
        # Do not return raw upstream bodies; they can contain project metadata.
        if response.status_code in (401, 403):
            detail = "Google Cloud rejected video-generation access. Check the service account role and Gemini platform API access."
        elif response.status_code == 429:
            detail = "Google AI video quota or rate limit reached. No automatic retry was attempted."
        elif response.status_code == 400:
            detail = "Google AI rejected the video request. Check the selected model and prompt."
        else:
            detail = f"Google AI video generation failed (HTTP {response.status_code})."
        raise HTTPException(status_code=502, detail=detail)

    try:
        result = response.json()
        for step in result.get("steps", []):
            if step.get("type") != "model_output":
                continue
            for item in step.get("content", []):
                if item.get("type") == "video" and item.get("data"):
                    video_bytes = b64decode(item["data"], validate=True)
                    if len(video_bytes) > 1024 and video_bytes[4:8] == b"ftyp":
                        return video_bytes
        raise ValueError("No inline MP4 video was returned.")
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Google AI returned no usable MP4 video. Please try a shorter or clearer prompt.") from exc


@app.post("/api/ai-video/generate")
def generate_ai_video(
    request: AIVideoRequest,
    x_video_access_token: str | None = Header(default=None),
):
    require_token(x_video_access_token)
    video_bytes = generate_google_ai_video(
        request.prompt.strip(), request.aspect_ratio, request.duration_seconds
    )
    return StreamingResponse(
        BytesIO(video_bytes),
        media_type="video/mp4",
        headers={
            "Content-Disposition": 'inline; filename="ai-generated-scene.mp4"',
            "X-Video-Model": os.getenv("GOOGLE_VIDEO_MODEL", "gemini-omni-1.2-flash"),
            "Cache-Control": "no-store",
        },
    )


@app.get("/health")
def health():
    return {"status": "ok", "renderer": "local-python-ffmpeg", "paid_apis_used": False}


@app.post("/api/local-video/jobs", status_code=202)
async def create_job(
    background_tasks: BackgroundTasks,
    prompt: str = Form(..., max_length=MAX_PROMPT_CHARS),
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = Form("9:16"),
    duration_seconds: int = Form(12, ge=4, le=300),
    voice_language: Literal["auto", "en", "te", "off"] = Form("auto"),
    images: list[UploadFile] = File(default=[]),
    x_video_access_token: str | None = Header(default=None),
):
    require_token(x_video_access_token)
    prompt = prompt.strip()
    if not prompt:
        raise HTTPException(status_code=422, detail="Prompt cannot be empty.")
    if len(images) > MAX_IMAGES:
        raise HTTPException(status_code=422, detail=f"Upload at most {MAX_IMAGES} images.")
    if not JOB_ADMISSION.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="The video renderer is busy. Please try again shortly.")
    job_id = str(uuid.uuid4())
    stored_files = []
    try:
        for image in images:
            if image.content_type not in ALLOWED_TYPES:
                raise HTTPException(status_code=415, detail="Only JPEG, PNG and WebP images are accepted.")
            path = UPLOAD_DIR / f"{job_id}_{len(stored_files)}.img"
            stored_files.append(str(path))
            total_bytes = 0
            with path.open("wb") as destination:
                while chunk := await image.read(1024 * 1024):
                    total_bytes += len(chunk)
                    if total_bytes > MAX_UPLOAD_BYTES:
                        raise HTTPException(status_code=413, detail="Each image must be non-empty and at most 12 MB.")
                    destination.write(chunk)
            if total_bytes == 0:
                raise HTTPException(status_code=413, detail="Each image must be non-empty and at most 12 MB.")
            try:
                with Image.open(path) as check:
                    check.verify()
            except (UnidentifiedImageError, OSError):
                raise HTTPException(status_code=415, detail="Uploaded file is not a valid JPEG, PNG or WebP image.")
        with db() as conn:
            conn.execute(
                "INSERT INTO video_jobs(id,status,prompt,aspect_ratio,duration_seconds,progress,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                (job_id, "queued", prompt, aspect_ratio, duration_seconds, 0, now(), now())
            )
        background_tasks.add_task(render_job, job_id, prompt, aspect_ratio, duration_seconds, stored_files, voice_language)
    except Exception:
        for path in stored_files:
            Path(path).unlink(missing_ok=True)
        JOB_ADMISSION.release()
        raise
    return {"job_id": job_id, "status": "queued", "status_url": f"/api/local-video/jobs/{job_id}", "paid_apis_used": False}


@app.get("/api/local-video/jobs/{job_id}")
def job_status(job_id: str, x_video_access_token: str | None = Header(default=None)):
    require_token(x_video_access_token)
    job = get_job(job_id)
    result = {key: job[key] for key in ("id", "status", "progress", "aspect_ratio", "duration_seconds", "error", "created_at", "updated_at")}
    if job["status"] == "succeeded":
        result["download_url"] = f"/api/local-video/jobs/{job_id}/download"
    return result


@app.get("/api/local-video/jobs/{job_id}/download")
def download_video(job_id: str, x_video_access_token: str | None = Header(default=None)):
    require_token(x_video_access_token)
    job = get_job(job_id)
    if job["status"] != "succeeded" or not job["output_file"]:
        raise HTTPException(status_code=409, detail="Video is not ready.")
    output = Path(job["output_file"]).resolve()
    if OUTPUT_DIR not in output.parents or not output.is_file():
        raise HTTPException(status_code=404, detail="Video file not found.")
    return FileResponse(output, media_type="video/mp4", filename=f"{job_id}.mp4")
