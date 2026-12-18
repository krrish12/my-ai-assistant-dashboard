# My AI Assistant Dashboard

Starter monorepo for a Telugu YouTube growth dashboard.

## Stack
- `frontend/`: React + Vite dashboard
- `backend/`: Spring Boot REST API (Java 17, Maven)

## Run locally
### Backend
```bash
cd backend
mvn spring-boot:run
```
The API starts on port 8080. Set `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REDIRECT_URI` only in the server environment when OAuth is implemented.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
The Vite dev server proxies `/api` to `http://localhost:8080`.

## Important
The numbers shown initially are the latest analytics snapshot previously retrieved for `@krrish8312`, not a live refresh. This starter does not yet authenticate with Google or fetch fresh YouTube Analytics data. OAuth consent, token encryption/storage, channel authorization, YouTube Analytics API integration, and deployment environment variables must be implemented before calling the dashboard live.

Never put Google client secrets, refresh tokens, or vidIQ credentials in frontend code or commit them to Git.

## AI Video Generator

The dashboard includes an asynchronous video studio with two providers:

- **Runway**: native text-to-video and image-to-video task endpoints.
- **BigModel.io**: image-to-video through its video task API. For text-only prompts, the backend first creates a starter frame with the configured BigModel image model, then starts the video task.

### Render environment variables

Configure these on the **my-ai-assistant-api** service in Render. Never commit provider keys or paste them into the frontend.

| Variable | Required | Purpose |
| --- | --- | --- |
| `RUNWAY_API_KEY` | For Runway | Runway developer API key |
| `BIGMODEL_API_KEY` | For BigModel | BigModel.io API key |
| `BIGMODEL_IMAGE_MODEL` | For BigModel text-to-video | An image model ID available to your BigModel account (see `GET https://bigmodel.io/v1/models?type=image`) |
| `VIDEO_API_ACCESS_TOKEN` | Yes | Private shared token used by the dashboard to authorize video-job requests |
| `RUNWAY_VIDEO_MODEL` | Optional | Defaults to `seedance2_5` |
| `BIGMODEL_VIDEO_MODEL` | Optional | Defaults to `seedance-2.5` |

After setting the variables, open **Video Generator** in the dashboard and enter only the `VIDEO_API_ACCESS_TOKEN`. Provider API keys remain on the backend. The access token is held in the current browser session.

### Job API

- `POST /api/videos` starts a job and returns an application job ID immediately.
- `GET /api/videos/{jobId}` retrieves provider status and the video URL after success.
- Both endpoints require the `X-Video-Access-Token` header.
- Accepted request fields: `provider` (`runway` or `bigmodel`), `mode` (`text` or `image`), `prompt`, optional `imageUrl`, `durationSeconds`, and `aspectRatio`.

Provider generation consumes provider credits or prepaid balance. The app does not start a generation until the user clicks **Generate video**. BigModel's text mode creates a first-frame image before the video, so it may use image-generation credits as well.

### Operational notes

The provider generation itself is asynchronous and the dashboard polls the provider task. BigModel's prompt-only first-frame preparation is handled by a short-lived in-process task; if the API service restarts before the provider video task is created, that preparation job is lost. Once a provider task ID is returned, the app polls the provider directly. Provider result URLs can expire, so download successful videos promptly. This initial version does not permanently store generated videos or provide a durable job history.


### Local Python renderer (no paid generation API)

The separate **Local Python Video** tab connects to the optional `python-video/` FastAPI service through Spring Boot. It does not replace the existing Runway/BigModel generator.

Configure these variables on the Spring Boot backend only:

| Variable | Purpose |
| --- | --- |
| `PYTHON_VIDEO_SERVICE_URL` | Base URL of the Python service (for local development, `http://127.0.0.1:8001`) |
| `LOCAL_VIDEO_ACCESS_TOKEN` | Private server-to-server token; must match the Python service's value |
| `VIDEO_API_ACCESS_TOKEN` | Existing dashboard access token entered in the browser |

Also set `LOCAL_VIDEO_ACCESS_TOKEN` on the Python service. Never expose it in React or commit it to Git. The browser sends only the existing dashboard token to Spring Boot; Spring Boot adds the private Python token when proxying requests.

The dashboard routes are `POST /api/local-videos`, `GET /api/local-videos/{jobId}`, and `GET /api/local-videos/{jobId}/download`. The Python service must be running and reachable before the Local Python Video tab can create jobs. The feature is not deployed or activated by this code change.


#### Run the local Python renderer on your computer

Requirements: Python 3.12+, FFmpeg available on your system PATH, and the packages in `python-video/requirements.txt`.

```bash
cd python-video
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
# Set a private token in your shell; do not commit it.
export LOCAL_VIDEO_ACCESS_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn main:app --host 127.0.0.1 --port 8001
```

For local Spring Boot development, set `PYTHON_VIDEO_SERVICE_URL=http://127.0.0.1:8001`, set `LOCAL_VIDEO_ACCESS_TOKEN` to the same private token on the backend, and set `VIDEO_API_ACCESS_TOKEN` to the existing dashboard access token. Keep all three values in your local environment or secret manager, never in source control.

#### Automated checks

- Python renderer: `cd python-video && pip install -r requirements.txt pytest httpx && pytest -q`
- Backend: `mvn -B -f backend/pom.xml verify`
- Frontend: `cd frontend && npm install --no-audit --no-fund && npm run build`

The renderer stores job metadata and MP4 files on its local filesystem. On free ephemeral hosting, these files can be lost when the service restarts or is replaced. Background jobs are process-local and do not survive a restart. This implementation is intended for local testing and low-volume experimentation, not durable production processing.
