# Local Python Video Renderer

This is an optional, self-contained Python service for the My AI Assistant Dashboard. It creates MP4 motion videos locally from uploaded still images and/or cinematic title cards. It uses Pillow for frame artwork, FFmpeg for encoding, and Edge neural TTS for online narration, with eSpeak NG as an offline fallback. It does **not** call Runway, BigModel, or any paid AI API.

## Important limitation

A prompt by itself cannot produce photorealistic AI-generated footage with these libraries. Prompt-only mode creates animated, designed title-card scenes. Upload up to 8 images to create a motion slideshow with captions. The renderer first attempts natural-sounding online neural narration through the `edge-tts` package (Telugu: Shruti Neural; English: Aria Neural). This requires outbound internet access and uses Microsoft's Edge Read Aloud service without an API key. If that service is unavailable, the renderer falls back to local eSpeak NG, which sounds more synthetic. Set `LOCAL_VIDEO_NEURAL_TTS_VOICE` to override the neural voice, `LOCAL_VIDEO_NEURAL_TTS_RATE` to adjust pace (default `-5%`), and `LOCAL_VIDEO_NEURAL_TTS_PITCH` to adjust pitch (default `+0Hz`). No paid API is configured. This is a local renderer/editor, not a text-to-video diffusion model.

## Run locally

Requirements: Python 3.11+, FFmpeg, internet access for neural voiceover, and (optional fallback) eSpeak NG installed and available on PATH. For Telugu title cards, install Noto Sans Telugu fonts.

```bash
cd python-video
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
export LOCAL_VIDEO_ACCESS_TOKEN="set-a-long-random-local-secret"
uvicorn main:app --host 127.0.0.1 --port 8001
```

The service stores job metadata, uploads and MP4 files under `python-video/data/`. Keep that directory on a persistent disk in production. Do not commit it.

## API

All endpoints except `GET /health` require `X-Video-Access-Token`. Configure `LOCAL_VIDEO_ACCESS_TOKEN` only in the server environment; never put it in frontend source.

- `POST /api/local-video/jobs` — multipart form: `prompt`, optional `aspect_ratio` (9:16, 16:9, 1:1), `duration_seconds` (4–30), and optional repeated `images` file fields (JPEG/PNG/WebP, max 8 images, max 12 MB each). Returns HTTP 202 and a job ID.
- `GET /api/local-video/jobs/{job_id}` — queued/processing/succeeded/failed status and progress.
- `GET /api/local-video/jobs/{job_id}/download` — authenticated MP4 download.
- `GET /health` — service health.

Example:

```bash
curl -X POST http://127.0.0.1:8001/api/local-video/jobs \
  -H "X-Video-Access-Token: $LOCAL_VIDEO_ACCESS_TOKEN" \
  -F "prompt=Hyderabad skyline at sunrise. Charminar heritage. HITEC City at dusk." \
  -F "aspect_ratio=9:16" -F "duration_seconds=12"
```

## Dashboard integration

The dashboard adapter is implemented in `backend/src/main/java/com/myaassistant/dashboard/LocalVideoController.java`. It exposes `POST /api/local-videos`, `GET /api/local-videos/{jobId}`, and `GET /api/local-videos/{jobId}/download`, forwarding requests to this Python service. The React dashboard sends only the existing `VIDEO_API_ACCESS_TOKEN` to Spring Boot; Spring Boot adds the private `LOCAL_VIDEO_ACCESS_TOKEN` when calling Python. Configure `PYTHON_VIDEO_SERVICE_URL` and `LOCAL_VIDEO_ACCESS_TOKEN` on the Spring Boot backend, and set the matching `LOCAL_VIDEO_ACCESS_TOKEN` on Python. Set the service URL to the Python service's private/internal URL when both services share a hosting network.

The renderer uses FastAPI BackgroundTasks and SQLite for this starter implementation. For multi-instance or restart-safe production processing, move jobs to a durable queue and use persistent shared storage before scaling horizontally.

## Deployment and cost

No deployment or paid service is started by this change. Local execution is free apart from the user's device electricity/storage/network. Hosting this service may incur charges depending on the host and plan; obtain approval before deploying or upgrading. A free instance may not provide persistent storage or enough CPU for video rendering.
