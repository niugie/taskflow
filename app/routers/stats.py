from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ensure_project_access, get_current_user, get_project_or_404
from app.models import ActivityLog, ProjectMember, Task, TaskComment, TaskStatus, User
from app.schemas import ProjectStatsResponse

router = APIRouter(prefix="/projects/{project_id}", tags=["stats"])


@router.get("/stats", response_model=ProjectStatsResponse)
def get_project_stats(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    status_counts = (
        db.query(Task.status, func.count(Task.id))
        .filter(Task.project_id == project_id)
        .group_by(Task.status)
        .all()
    )
    counts = {s.value: 0 for s in TaskStatus}
    for status_val, count in status_counts:
        counts[status_val.value if hasattr(status_val, "value") else status_val] = count

    total = sum(counts.values())
    member_count = db.query(ProjectMember).filter(ProjectMember.project_id == project_id).count()
    comment_count = (
        db.query(TaskComment)
        .join(Task, TaskComment.task_id == Task.id)
        .filter(Task.project_id == project_id)
        .count()
    )

    return ProjectStatsResponse(
        total_tasks=total,
        todo=counts["todo"],
        in_progress=counts["in_progress"],
        done=counts["done"],
        completion_rate=round(counts["done"] / total, 2) if total else 0.0,
        member_count=member_count,
        comment_count=comment_count,
    )


@router.get("/activities")
def list_activities(
    project_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.project_id == project_id)
        .order_by(ActivityLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": log.id,
            "project_id": log.project_id,
            "user_id": log.user_id,
            "username": log.user.username if log.user else None,
            "action": log.action.value,
            "detail": log.detail,
            "created_at": log.created_at,
        }
        for log in logs
    ]
