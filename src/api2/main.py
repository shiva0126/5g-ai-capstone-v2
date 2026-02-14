from fastapi import FastAPI

from src.api2.config import get_settings
from src.api2.routes.api1_proxy import router as api1_proxy_router
from src.api2.routes.admin import router as admin_router
from src.api2.routes.training import router as training_router
from src.api2.routes.datasets import router as datasets_router
from src.api2.routes.health import router as health_router
from src.api2.routes.jobs import router as jobs_router
from src.api2.routes.lab import router as lab_router
from src.api2.routes.lab5g import router as lab5g_router
from src.api2.routes.runs import router as runs_router
from src.api2.routes.evidence import router as evidence_router
settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")

app.include_router(health_router)
app.include_router(api1_proxy_router)
app.include_router(datasets_router)
app.include_router(runs_router)
app.include_router(training_router)
app.include_router(admin_router)
app.include_router(jobs_router)
app.include_router(lab_router)
app.include_router(lab5g_router)
app.include_router(evidence_router)
