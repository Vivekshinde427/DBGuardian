"""Top-level API v1 router — aggregates all sub-routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    instances,
    health_checks,
    system,
    workbench,
    performance,
    incidents,
    logs,
    jobs,
    backups,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(instances.router, prefix="/instances", tags=["instances"])
api_router.include_router(health_checks.router, prefix="/health-checks", tags=["health-checks"])
api_router.include_router(workbench.router, prefix="/workbench", tags=["workbench"])
api_router.include_router(performance.router, prefix="/performance", tags=["performance"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["incidents"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
api_router.include_router(backups.router, prefix="/backups", tags=["backups"])
api_router.include_router(system.router, prefix="/system", tags=["system"])

