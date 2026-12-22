from fastapi import FastAPI

from app.config import get_settings
from app.routers import meta

app = FastAPI(
    title="Manipur Public Awareness Portal API",
    version="0.1.0",
    description=get_settings().disclaimer_text,
)
app.include_router(meta.router, prefix="/api/v1")
