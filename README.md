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