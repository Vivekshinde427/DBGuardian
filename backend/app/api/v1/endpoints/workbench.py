"""SQL Workbench API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.database_instance import DatabaseInstance
from app.models.query_history import QueryHistory
from app.schemas.workbench import (
    QueryExecuteRequest,
    QueryExecuteResponse,
    QueryHistoryOut,
    TableInfo,
)
from app.services.workbench_service import (
    execute_workbench_query,
    get_lab_schema,
    SQLValidationError,
)

router = APIRouter()


@router.post("/execute", response_model=QueryExecuteResponse)
def execute_query(
    request: QueryExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Execute a validated, read-only SELECT query against the lab database.
    Multi-statements and DDL/DML are strictly rejected.
    """
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == request.instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Database instance not found")

    try:
        return execute_workbench_query(
            db=db,
            instance=instance,
            request=request,
            user_id=current_user.id,
        )
    except SQLValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Database execution error: {str(exc)}")


@router.get("/history", response_model=List[QueryHistoryOut])
def get_query_history(
    instance_id: Optional[int] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return historical queries executed in the Workbench."""
    query = db.query(QueryHistory)
    if instance_id is not None:
        query = query.filter(QueryHistory.instance_id == instance_id)
    return query.order_by(QueryHistory.executed_at.desc()).limit(min(limit, 200)).all()


@router.get("/schema/{instance_id}", response_model=List[TableInfo])
def get_instance_schema(
    instance_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return public tables and columns available in the instance for schema exploration."""
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Database instance not found")

    return get_lab_schema(instance)
