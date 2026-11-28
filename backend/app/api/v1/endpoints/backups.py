"""Database Backup & Recovery API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import User, UserRole
from app.models.database_instance import DatabaseInstance
from app.models.backup_record import BackupRecord
from app.schemas.backup import (
    BackupCreateRequest,
    BackupOut,
    RestoreVerifyResponse,
)
from app.services.backup_service import (
    execute_lab_backup,
    verify_backup_and_test_restore,
)

router = APIRouter()


@router.get("/", response_model=List[BackupOut])
def list_backups(
    instance_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List historical database backups and their restore verification status."""
    query = db.query(BackupRecord)
    if instance_id:
        query = query.filter(BackupRecord.instance_id == instance_id)
    return query.order_by(BackupRecord.started_at.desc()).all()


@router.post("/create", response_model=BackupOut, status_code=status.HTTP_201_CREATED)
def trigger_backup(
    request: BackupCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """
    Trigger a pg_dump backup of the lab database.
    Restricted to lab databases only; rejects application database.
    """
    instance = db.query(DatabaseInstance).filter(DatabaseInstance.id == request.instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="Database instance not found")

    try:
        record = execute_lab_backup(
            db=db,
            instance=instance,
            custom_name=request.backup_name,
            user_id=current_user.id,
        )
        return record
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Backup failed: {str(exc)}")


@router.post("/{backup_id}/verify-restore", response_model=RestoreVerifyResponse)
def verify_restore(
    backup_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.operator)),
):
    """
    Verify backup artifact integrity and run test restore into disposable sandbox database.
    """
    try:
        return verify_backup_and_test_restore(
            db=db,
            backup_id=backup_id,
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Verification failed: {str(exc)}")
