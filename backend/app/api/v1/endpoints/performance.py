"""SQL Performance Analyzer API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.database_instance import DatabaseInstance
from app.schemas.performance import (
    ExplainRequest,
    ExplainResponse,
    IndexExperimentRequest,
    IndexExperimentResponse,
    SeedDataRequest,
    SeedDataResponse,
)
from app.services.performance_service import (
    explain_query,
    run_index_experiment,
    seed_sample_lab_data,
)
from app.services.workbench_service import SQLValidationError

router = APIRouter()


@router.post("/explain", response_model=ExplainResponse)
def analyze_query_plan(
    request: ExplainRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Generate an execution plan (EXPLAIN or safe EXPLAIN ANALYZE) for a read-only SELECT query."""
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == request.instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Database instance not found")

    try:
        return explain_query(instance=instance, request=request)
    except SQLValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Explain failed: {str(exc)}")


@router.post("/index-experiment", response_model=IndexExperimentResponse)
def run_query_index_experiment(
    request: IndexExperimentRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """
    Automated Before/After Index Experiment:
    Measures query execution and scan type without index, builds an index on the lab database,
    measures execution with index, computes measured speedup, and cleans up the index.
    """
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == request.instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Database instance not found")

    try:
        return run_index_experiment(instance=instance, request=request)
    except SQLValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Experiment failed: {str(exc)}")


@router.post("/seed-sample-data", response_model=SeedDataResponse)
def seed_benchmark_dataset(
    request: SeedDataRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """Seed benchmark dataset into lab database for query performance demonstrations."""
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == request.instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Database instance not found")

    try:
        return seed_sample_lab_data(instance=instance, row_count=request.row_count)
    except SQLValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Seeding failed: {str(exc)}")
