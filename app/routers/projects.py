from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ensure_project_access, ensure_project_owner, get_current_user, get_project_or_404
from app.models import ActivityAction, Project, ProjectMember, ProjectRole, User
from app.redis_client import cache_delete_pattern, cache_get, cache_set
from app.schemas import (
    MessageResponse,
    ProjectCreate,
    ProjectMemberCreate,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.activity import log_activity

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_list_cache_key(user_id: int) -> str:
    return f"projects:user:{user_id}"


def _project_detail_cache_key(project_id: int) -> str:
    return f"project:{project_id}"


def _invalidate_project_cache(project_id: int, owner_id: int) -> None:
    cache_delete_pattern(f"project:{project_id}*")
    cache_delete_pattern(f"projects:user:{owner_id}*")
    cache_delete_pattern("projects:user:*")


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = Project(name=payload.name, description=payload.description, owner_id=current_user.id)
    db.add(project)
    db.flush()

    membership = ProjectMember(project_id=project.id, user_id=current_user.id, role=ProjectRole.OWNER)
    db.add(membership)
    log_activity(db, project.id, current_user.id, ActivityAction.PROJECT_CREATED, f"创建了项目「{payload.name}」")
    db.commit()
    db.refresh(project)

    cache_delete_pattern(f"projects:user:{current_user.id}*")
    return project


@router.get("", response_model=list[ProjectResponse])
def list_projects(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    cache_key = _project_list_cache_key(current_user.id)
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    owned = db.query(Project).filter(Project.owner_id == current_user.id).all()
    member_project_ids = (
        db.query(ProjectMember.project_id).filter(ProjectMember.user_id == current_user.id).all()
    )
    member_ids = {row[0] for row in member_project_ids}
    member_projects = db.query(Project).filter(Project.id.in_(member_ids)).all() if member_ids else []

    projects_map = {project.id: project for project in owned + member_projects}
    result = [ProjectResponse.model_validate(p).model_dump() for p in projects_map.values()]
    cache_set(cache_key, result)
    return result


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cache_key = _project_detail_cache_key(project_id)
    cached = cache_get(cache_key)
    if cached is not None:
        project_data = cached
        if project_data["owner_id"] != current_user.id:
            ensure_project_access(get_project_or_404(project_id, db), current_user, db)
        return project_data

    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)
    result = ProjectResponse.model_validate(project).model_dump()
    cache_set(cache_key, result)
    return result


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_owner(project, current_user)

    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description

    db.commit()
    db.refresh(project)
    _invalidate_project_cache(project.id, project.owner_id)
    return project


@router.delete("/{project_id}", response_model=MessageResponse)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_owner(project, current_user)

    owner_id = project.owner_id
    db.delete(project)
    db.commit()
    _invalidate_project_cache(project_id, owner_id)
    return MessageResponse(message="Project deleted")


@router.post("/{project_id}/members", response_model=ProjectMemberResponse, status_code=status.HTTP_201_CREATED)
def add_member(
    project_id: int,
    payload: ProjectMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_owner(project, current_user)

    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if payload.user_id == project.owner_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Owner is already a member")

    existing = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == payload.user_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is already a member")

    membership = ProjectMember(project_id=project_id, user_id=payload.user_id, role=payload.role)
    db.add(membership)
    db.commit()
    db.refresh(membership)

    _invalidate_project_cache(project_id, project.owner_id)
    return ProjectMemberResponse(
        id=membership.id,
        project_id=membership.project_id,
        user_id=membership.user_id,
        role=membership.role,
        username=user.username,
    )


@router.get("/{project_id}/members", response_model=list[ProjectMemberResponse])
def list_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_or_404(project_id, db)
    ensure_project_access(project, current_user, db)

    members = db.query(ProjectMember).filter(ProjectMember.project_id == project_id).all()
    return [
        ProjectMemberResponse(
            id=member.id,
            project_id=member.project_id,
            user_id=member.user_id,
            role=member.role,
            username=member.user.username if member.user else None,
        )
        for member in members
    ]
