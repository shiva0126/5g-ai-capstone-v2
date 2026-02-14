# Deployment (Docker, Windows + WSL2)

## Prereqs
- Windows: Docker Desktop installed and running
- Docker Desktop: WSL2 integration enabled for your Ubuntu distro

## Start
From Windows PowerShell:
```powershell
wsl -d Ubuntu bash -lc 'cd /home/shetty/5g-ai-capstone-v2 && docker compose up -d --build'
```

## Backup (Optional)
Create a lightweight source backup (excludes `data/` and `models/`):
```powershell
wsl -d Ubuntu bash -lc 'cd /home/shetty/5g-ai-capstone-v2 && mkdir -p /home/shetty/backups && tar -czf /home/shetty/backups/5g-ai-capstone-v2_$(date -u +%Y%m%d_%H%M%S).tar.gz --exclude=.venv --exclude=ui-react/node_modules --exclude=data --exclude=models .'
```

## URLs
- API-1: `http://127.0.0.1:8001`
- API-2: `http://127.0.0.1:8002`
- React UI: `http://127.0.0.1:8501`
- (Optional) Streamlit UI: `http://127.0.0.1:8502`

## Health Checks
```powershell
wsl -d Ubuntu bash -lc 'curl -sS http://127.0.0.1:8002/health'
wsl -d Ubuntu bash -lc 'curl -sS http://127.0.0.1:8002/api1/health'
```

## Stop
```powershell
wsl -d Ubuntu bash -lc 'cd /home/shetty/5g-ai-capstone-v2 && docker compose down'
```

## Debug
```powershell
wsl -d Ubuntu bash -lc 'cd /home/shetty/5g-ai-capstone-v2 && docker compose ps'
wsl -d Ubuntu bash -lc 'cd /home/shetty/5g-ai-capstone-v2 && docker compose logs --tail=200 api2'
wsl -d Ubuntu bash -lc 'cd /home/shetty/5g-ai-capstone-v2 && docker compose logs --tail=200 ui'
```
