from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ensure_project_access, get_current_user, get_project_or_404
from app.models import ActivityAction, ProjectMember, Task, TaskStatus, User
from app.redis_client import cache_delete_pattern, cache_get, cache_set
from app.schemas import MessageResponse, PaginatedTasksResponse, TaskCreate, TaskResponse, TaskUpdate
from app.services.activity import log_activity
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/projects/{project_id}/tasks", tags=["tasks"])


def _task_list_cache_key(project_id: int, status_filter: str | None, q: str | None, page: int) -> str:
    return f"tasks:project:{project_id}:status:{status_filter or 'all'}:q:{q or ''}:p:{page}"


def _invalidate_task_cache(project_id: int) -> None:
    cache_delete_pattern(f"tasks:project:{project_id}*")
    cache_delete_pattern(f"project:{project_id}*")
    cache_delete_pattern(f"stats:project:{project_id}*")


async def _broadcast_task_event(project_id: int, event_type: str, task_id: int) -> None:
    await ws_manager.broadcast(
        project_id,
        {"type": event_type, "project_id": project_id, "task_id": task_id},
    )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    project_id: int,
    payload: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    if payload.assignee_id is not None:
        assignee_member = (
            db.query(ProjectMember)
            .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == payload.assignee_id)
            .first()
        )
        if assignee_member is None and payload.assignee_id != project.owner_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Assignee must be a project member")

    task = Task(
        project_id=project_id,
        title=payload.title,
        description=payload.description,
        status=payload.status,
        assignee_id=payload.assignee_id,
    )
    db.add(task)
    log_activity(
        db,
        project_id,
        current_user.id,
        ActivityAction.TASK_CREATED,
        f"创建了任务「{payload.title}」",
    )
    db.commit()
    db.refresh(task)
    _invalidate_task_cache(project_id)
    await _broadcast_task_event(project_id, "task_created", task.id)
    return task


@router.get("", response_model=PaginatedTasksResponse)
def list_tasks(
    project_id: int,
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, min_length=1, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    cache_key = _task_list_cache_key(
        project_id,
        status_filter.value if status_filter else None,
        q,
        page,
    )
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    query = db.query(Task).filter(Task.project_id == project_id)
    if status_filter is not None:
        query = query.filter(Task.status == status_filter)
    if q:
        pattern = f"%{q}%"
        query = query.filter(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))

    total = query.count()
    tasks = query.order_by(Task.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    pages = ceil(total / page_size) if total else 0

    result = PaginatedTasksResponse(
        items=[TaskResponse.model_validate(t) for t in tasks],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    ).model_dump()
    cache_set(cache_key, result)
    return result


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    project_id: int,
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    task = db.query(Task).filter(Task.id == task_id, Task.project_id == project_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    project_id: int,
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    task = db.query(Task).filter(Task.id == task_id, Task.project_id == project_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    old_status = task.status

    if payload.assignee_id is not None:
        assignee_member = (
            db.query(ProjectMember)
            .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == payload.assignee_id)
            .first()
        )
        if assignee_member is None and payload.assignee_id != project.owner_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Assignee must be a project member")

    if payload.title is not None:
        task.title = payload.title
    if payload.description is not None:
        task.description = payload.description
    if payload.status is not None:
        task.status = payload.status
    if payload.assignee_id is not None:
        task.assignee_id = payload.assignee_id

    if payload.status is not None and payload.status != old_status:
        log_activity(
            db,
            project_id,
            current_user.id,
            ActivityAction.TASK_STATUS_CHANGED,
            f"将「{task.title}」从 {old_status.value} 移至 {payload.status.value}",
        )
    else:
        log_activity(
            db,
            project_id,
            current_user.id,
            ActivityAction.TASK_UPDATED,
            f"更新了任务「{task.title}」",
        )

    db.commit()
    db.refresh(task)
    _invalidate_task_cache(project_id)
    await _broadcast_task_event(project_id, "task_updated", task.id)
    return task


@router.delete("/{task_id}", response_model=MessageResponse)
async def delete_task(
    project_id: int,
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    task = db.query(Task).filter(Task.id == task_id, Task.project_id == project_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    title = task.title
    db.delete(task)
    log_activity(db, project_id, current_user.id, ActivityAction.TASK_DELETED, f"删除了任务「{title}」")
    db.commit()
    _invalidate_task_cache(project_id)
    await _broadcast_task_event(project_id, "task_deleted", task_id)
    return MessageResponse(message="Task deleted")
