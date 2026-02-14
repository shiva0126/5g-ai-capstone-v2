# React UI (Professional Web Dashboard)

This repo includes a React/Vite dashboard that talks to **API-2 only**. The UI is served via Nginx and proxies `/api/*` to API-2.

## Ports
- React UI: `http://127.0.0.1:8501`
- API-2: `http://127.0.0.1:8002`
- API-1: `http://127.0.0.1:8001`
- (Optional) legacy Streamlit UI: `http://127.0.0.1:8502`

## Start (Docker)
```bash
docker compose up -d --build
```

## Health
```bash
curl -sS http://127.0.0.1:8002/health
curl -sS http://127.0.0.1:8501/api/health
curl -sS http://127.0.0.1:8501/api/api1/health
```

## Dev Mode (optional)
If you want to run the React UI without Docker:
```bash
cd ui-react
npm install
npm run dev
```
Then open `http://127.0.0.1:5173` (it proxies `/api` to `http://127.0.0.1:8002`).

