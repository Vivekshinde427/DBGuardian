"""DBGuardian FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.router import api_router
from app.db.session import engine
from app.db.base import Base

# Create tables (Alembic handles migrations in production; this is for dev convenience)
# In a full deployment, comment this out and rely on `alembic upgrade head`.


def create_application() -> FastAPI:
    application = FastAPI(
        title="DBGuardian API",
        description="Enterprise Database Monitoring & Application Maintenance System",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router, prefix="/api/v1")

    return application


app = create_application()


@app.get("/health", tags=["system"])
def health_check():
    """Basic liveness check — does not test DB connectivity."""
    return {"status": "ok", "service": "DBGuardian API"}

