from fastapi import FastAPI

from app.config import get_settings
from app.routers import jobs, meta, schemes

app = FastAPI(
    title="Manipur Public Awareness Portal API",
    version="0.2.0",
    description=get_settings().disclaimer_text,
)
for module in (meta, schemes, jobs):
    app.include_router(module.router, prefix="/api/v1")
