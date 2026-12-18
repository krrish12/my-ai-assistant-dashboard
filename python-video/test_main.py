from pathlib import Path

import main


def test_telugu_font_detection_prefers_noto(monkeypatch):
    calls = []
    monkeypatch.setattr(Path, "exists", lambda self: True)

    def fake_truetype(path, size):
        calls.append(path)
        return object()

    monkeypatch.setattr(main.ImageFont, "truetype", fake_truetype)
    main.find_font(32, "హైదరాబాద్")
    assert "NotoSansTelugu" in calls[0]


def test_english_font_uses_dejavu_first(monkeypatch):
    calls = []
    monkeypatch.setattr(Path, "exists", lambda self: True)

    def fake_truetype(path, size):
        calls.append(path)
        return object()

    monkeypatch.setattr(main.ImageFont, "truetype", fake_truetype)
    main.find_font(32, "Hyderabad")
    assert "DejaVuSans-Bold.ttf" in calls[0]


def test_title_card_renders_expected_dimensions(tmp_path):
    output = tmp_path / "title.jpg"
    main.make_title_card("Hyderabad at sunrise", output, (360, 640), 0)
    with main.Image.open(output) as image:
        assert image.size == (360, 640)
        assert image.format == "JPEG"


def test_supported_aspect_ratios_have_dimensions():
    assert main.WIDTH_HEIGHT["9:16"] == (720, 1280)
    assert main.WIDTH_HEIGHT["16:9"] == (1280, 720)
    assert main.WIDTH_HEIGHT["1:1"] == (720, 720)


from fastapi.testclient import TestClient

client = TestClient(main.app)


def test_health_endpoint_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["paid_apis_used"] is False


def test_jobs_require_server_token_when_not_configured(monkeypatch):
    monkeypatch.delenv("LOCAL_VIDEO_ACCESS_TOKEN", raising=False)
    response = client.post("/api/local-video/jobs", data={"prompt": "Test video"})
    assert response.status_code == 503


def test_jobs_reject_invalid_token(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "Test video"},
        headers={"X-Video-Access-Token": "wrong-secret"},
    )
    assert response.status_code == 401


def test_jobs_reject_unsupported_image_type(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "Test video"},
        files={"images": ("notes.txt", b"not an image", "text/plain")},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 415


def test_jobs_reject_when_renderer_queue_is_full(monkeypatch):
    import threading

    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    monkeypatch.setattr(main, "JOB_ADMISSION", threading.BoundedSemaphore(0))
    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "Busy queue test"},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 429
    assert "busy" in response.json()["detail"].lower()


def test_prompt_only_keeps_full_prompt_in_one_scene():
    prompt = "Hyderabad at sunrise. Charminar glows in golden light. A cinematic city view."
    assert main.build_scene_captions(prompt, 0) == [prompt]


def test_image_scenes_split_prompt_into_captions():
    assert main.build_scene_captions("First scene. Second scene!", 2) == ["First scene", "Second scene"]


def test_init_db_marks_interrupted_jobs_failed(monkeypatch, tmp_path):
    database_path = tmp_path / "jobs.sqlite3"
    monkeypatch.setattr(main, "DB_PATH", database_path)
    main.init_db()

    with main.db() as conn:
        for job_id, status in (("queued-job", "queued"), ("running-job", "processing"), ("done-job", "succeeded")):
            conn.execute(
                "INSERT INTO video_jobs(id,status,prompt,aspect_ratio,duration_seconds,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (job_id, status, "test", "9:16", 4, main.now(), main.now()),
            )

    main.init_db()

    with main.db() as conn:
        statuses = {row["id"]: row["status"] for row in conn.execute("SELECT id,status FROM video_jobs")}

    assert statuses == {
        "queued-job": "failed",
        "running-job": "failed",
        "done-job": "succeeded",
    }


def test_render_job_cleans_intermediate_files_after_success(monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    output_dir = data_dir / "outputs"
    output_dir.mkdir(parents=True)
    monkeypatch.setattr(main, "DATA_DIR", data_dir)
    monkeypatch.setattr(main, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(main, "RENDER_LIMIT", __import__("threading").BoundedSemaphore(1))
    admission = __import__("threading").BoundedSemaphore(1)
    admission.acquire()
    monkeypatch.setattr(main, "JOB_ADMISSION", admission)
    monkeypatch.setattr(main, "make_title_card", lambda prompt, target, size, index: target.write_bytes(b"scene"))
    updates = []
    monkeypatch.setattr(main, "update_job", lambda job_id, **fields: updates.append(fields))

    def fake_ffmpeg(command, **kwargs):
        Path(command[-1]).write_bytes(b"video")

    monkeypatch.setattr(main.subprocess, "run", fake_ffmpeg)
    main.render_job("success-job", "A city at sunrise", "9:16", 4, [], "off")

    assert (output_dir / "success-job.mp4").read_bytes() == b"video"
    assert not (data_dir / "success-job").exists()
    assert any(update.get("status") == "succeeded" for update in updates)


def test_render_job_removes_partial_output_after_failure(monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    output_dir = data_dir / "outputs"
    output_dir.mkdir(parents=True)
    monkeypatch.setattr(main, "DATA_DIR", data_dir)
    monkeypatch.setattr(main, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(main, "RENDER_LIMIT", __import__("threading").BoundedSemaphore(1))
    admission = __import__("threading").BoundedSemaphore(1)
    admission.acquire()
    monkeypatch.setattr(main, "JOB_ADMISSION", admission)
    monkeypatch.setattr(main, "make_title_card", lambda prompt, target, size, index: target.write_bytes(b"scene"))
    updates = []
    monkeypatch.setattr(main, "update_job", lambda job_id, **fields: updates.append(fields))

    def fail_ffmpeg(command, **kwargs):
        Path(command[-1]).write_bytes(b"partial")
        raise RuntimeError("internal ffmpeg details")

    monkeypatch.setattr(main.subprocess, "run", fail_ffmpeg)
    main.render_job("failed-job", "A city at sunrise", "9:16", 4, [])

    assert not (output_dir / "failed-job.mp4").exists()
    assert not (data_dir / "failed-job").exists()
    failure = next(update for update in updates if update.get("status") == "failed")
    assert failure["error"] == "Video rendering failed. Please try again."



def test_authenticated_job_submission_returns_queued_job(monkeypatch, tmp_path):
    import threading

    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "jobs.sqlite3")
    monkeypatch.setattr(main, "JOB_ADMISSION", threading.BoundedSemaphore(2))
    monkeypatch.setattr(main, "render_job", lambda *args: None)
    main.init_db()

    response = client.post(
        "/api/local-video/jobs",
        data={
            "prompt": "Hyderabad skyline at sunrise",
            "aspect_ratio": "16:9",
            "duration_seconds": "8",
        },
        headers={"X-Video-Access-Token": "test-secret"},
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["status"] == "queued"
    assert payload["paid_apis_used"] is False
    assert payload["job_id"]

    status = client.get(
        f"/api/local-video/jobs/{payload['job_id']}",
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert status.status_code == 200
    assert status.json()["status"] == "queued"
    assert status.json()["aspect_ratio"] == "16:9"
    assert status.json()["duration_seconds"] == 8



def test_jobs_reject_image_with_invalid_file_contents(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "Image validation test"},
        files={"images": ("fake.jpg", b"this is not an image", "image/jpeg")},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 415
    assert "not a valid" in response.json()["detail"]


def test_jobs_reject_duration_outside_supported_range(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "Duration validation test", "duration_seconds": "301"},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 422


def test_jobs_reject_blank_prompt(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "   "},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 422



def test_real_ffmpeg_render_produces_mp4(monkeypatch, tmp_path):
    import threading
    monkeypatch.setenv("LOCAL_VIDEO_NEURAL_TTS_ENABLED", "false")

    data_dir = tmp_path / "data"
    output_dir = data_dir / "outputs"
    output_dir.mkdir(parents=True)
    monkeypatch.setattr(main, "DATA_DIR", data_dir)
    monkeypatch.setattr(main, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(main, "DB_PATH", data_dir / "jobs.sqlite3")
    monkeypatch.setattr(main, "WIDTH_HEIGHT", {"9:16": (360, 640)})
    monkeypatch.setattr(main, "RENDER_LIMIT", threading.BoundedSemaphore(1))
    admission = threading.BoundedSemaphore(1)
    admission.acquire()
    monkeypatch.setattr(main, "JOB_ADMISSION", admission)
    main.init_db()

    job_id = "ffmpeg-integration-test"
    with main.db() as conn:
        conn.execute(
            "INSERT INTO video_jobs(id,status,prompt,aspect_ratio,duration_seconds,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (job_id, "queued", "A calm city skyline at sunrise", "9:16", 4, main.now(), main.now()),
        )

    main.render_job(job_id, "A calm city skyline at sunrise", "9:16", 4, [], "en")

    job = main.get_job(job_id)
    output = output_dir / f"{job_id}.mp4"
    assert job["status"] == "succeeded"
    assert job["progress"] == 100
    assert output.is_file()
    assert output.stat().st_size > 1024

    streams = main.subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name",
         "-of", "json", str(output)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    import json
    stream_data = json.loads(streams.stdout)["streams"]
    assert any(item["codec_type"] == "video" for item in stream_data)
    assert any(item["codec_type"] == "audio" and item["codec_name"] == "aac" for item in stream_data)

    duration_result = main.subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    assert 3.8 <= float(duration_result.stdout.strip()) <= 4.3


def test_tts_voice_auto_selects_telugu_and_english():
    assert main.select_tts_voice("మన హైదరాబాద్") == "te"
    assert main.select_tts_voice("Hyderabad at sunrise") == "en"


def test_tts_voice_can_be_configured(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_TTS_VOICE", "en-us")
    assert main.select_tts_voice("మన హైదరాబాద్") == "en-us"


def test_voiceover_is_optional_when_espeak_is_unavailable(monkeypatch, tmp_path):
    # Keep this fallback test deterministic even when CI has internet access.
    monkeypatch.setenv("LOCAL_VIDEO_NEURAL_TTS_ENABLED", "false")
    monkeypatch.setattr(main.shutil, "which", lambda _: None)
    assert main.make_voiceover("Hyderabad at sunrise", tmp_path / "voice.wav") is None


def test_tts_voice_can_be_selected_or_disabled():
    assert main.select_tts_voice("English text", "te") == "te"
    assert main.select_tts_voice("తెలుగు", "en") == "en"
    assert main.select_tts_voice("English text", "off") is None


def test_make_voiceover_skips_when_voiceover_disabled(monkeypatch, tmp_path):
    monkeypatch.setattr(main.shutil, "which", lambda _: "espeak-ng")
    assert main.make_voiceover("Hyderabad at sunrise", tmp_path / "voice.wav", "off") is None


def test_telugu_voiceover_is_available_in_renderer_image(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCAL_VIDEO_NEURAL_TTS_ENABLED", "false")
    if main.shutil.which("espeak-ng") is None:
        return
    output = main.make_voiceover("హైదరాబాద్ నగరం అందంగా ఉంది", tmp_path / "telugu.wav", "te")
    assert output is not None
    assert output.stat().st_size > 44


def test_requested_voiceover_failure_marks_job_failed(monkeypatch, tmp_path):
    import threading

    data_dir = tmp_path / "data"
    output_dir = data_dir / "outputs"
    output_dir.mkdir(parents=True)
    monkeypatch.setattr(main, "DATA_DIR", data_dir)
    monkeypatch.setattr(main, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(main, "RENDER_LIMIT", threading.BoundedSemaphore(1))
    admission = threading.BoundedSemaphore(1)
    admission.acquire()
    monkeypatch.setattr(main, "JOB_ADMISSION", admission)
    monkeypatch.setattr(main, "make_title_card", lambda prompt, target, size, index: target.write_bytes(b"scene"))
    monkeypatch.setattr(main, "make_voiceover", lambda *args: None)
    updates = []
    monkeypatch.setattr(main, "update_job", lambda job_id, **fields: updates.append(fields))

    def fake_ffmpeg(command, **kwargs):
        Path(command[-1]).write_bytes(b"video")

    monkeypatch.setattr(main.subprocess, "run", fake_ffmpeg)
    main.render_job("missing-voice-job", "A city at sunrise", "9:16", 4, [], "te")

    failure = next(update for update in updates if update.get("status") == "failed")
    assert failure["error"] == "Video rendering failed. Please try again."
    assert not (output_dir / "missing-voice-job.mp4").exists()


def test_neural_tts_voice_selects_telugu_and_english():
    assert main.neural_tts_voice("te") == "te-IN-ShrutiNeural"
    assert main.neural_tts_voice("en") == "en-US-AriaNeural"


def test_neural_tts_voice_can_be_configured(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_NEURAL_TTS_VOICE", "te-IN-MohanNeural")
    assert main.neural_tts_voice("en") == "te-IN-MohanNeural"



def test_jobs_accept_five_minute_duration(monkeypatch, tmp_path):
    import threading

    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "five-minute.sqlite3")
    monkeypatch.setattr(main, "JOB_ADMISSION", threading.BoundedSemaphore(2))
    monkeypatch.setattr(main, "render_job", lambda *args: None)
    main.init_db()

    response = client.post(
        "/api/local-video/jobs",
        data={"prompt": "A five minute video", "duration_seconds": "300", "voice_language": "off"},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    status = client.get(
        f"/api/local-video/jobs/{job_id}",
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert status.status_code == 200
    assert status.json()["duration_seconds"] == 300



def test_ai_video_route_requires_google_cloud_project_before_generation(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GCLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    response = client.post(
        "/api/ai-video/generate",
        json={"prompt": "A cinematic sunrise over Hyderabad", "aspect_ratio": "9:16", "duration_seconds": 5},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 503
    assert "GOOGLE_CLOUD_PROJECT" in response.json()["detail"]


def test_ai_video_route_rejects_clip_longer_than_model_limit(monkeypatch):
    monkeypatch.setenv("LOCAL_VIDEO_ACCESS_TOKEN", "test-secret")
    response = client.post(
        "/api/ai-video/generate",
        json={"prompt": "A cinematic sunrise over Hyderabad", "aspect_ratio": "9:16", "duration_seconds": 16},
        headers={"X-Video-Access-Token": "test-secret"},
    )
    assert response.status_code == 422
