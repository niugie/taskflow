from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ensure_project_access, get_current_user, get_project_or_404
from app.models import ActivityAction, Task, TaskComment, User
from app.schemas import CommentCreate, CommentResponse
from app.services.activity import log_activity
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/projects/{project_id}/tasks/{task_id}/comments", tags=["comments"])


def _get_task_or_404(project_id: int, task_id: int, db: Session) -> Task:
    task = db.query(Task).filter(Task.id == task_id, Task.project_id == project_id).first()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.get("", response_model=list[CommentResponse])
def list_comments(
    project_id: int,
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)
    _get_task_or_404(project_id, task_id, db)

    rows = db.query(TaskComment).filter(TaskComment.task_id == task_id).order_by(TaskComment.created_at.asc()).all()
    return [
        CommentResponse(
            id=c.id,
            task_id=c.task_id,
            author_id=c.author_id,
            author_username=c.author.username if c.author else None,
            content=c.content,
            created_at=c.created_at,
        )
        for c in rows
    ]


@router.post("", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    project_id: int,
    task_id: int,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)
    task = _get_task_or_404(project_id, task_id, db)

    comment = TaskComment(task_id=task_id, author_id=current_user.id, content=payload.content)
    db.add(comment)
    log_activity(
        db,
        project_id,
        current_user.id,
        ActivityAction.COMMENT_ADDED,
        f"在任务「{task.title}」添加了评论",
    )
    db.commit()
    db.refresh(comment)

    await ws_manager.broadcast(project_id, {"type": "comment_added", "project_id": project_id, "task_id": task_id})

    return CommentResponse(
        id=comment.id,
        task_id=comment.task_id,
        author_id=comment.author_id,
        author_username=current_user.username,
        content=comment.content,
        created_at=comment.created_at,
    )
