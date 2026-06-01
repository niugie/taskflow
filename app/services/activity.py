from app.models import ActivityAction, ActivityLog


def log_activity(db, project_id: int, user_id: int, action: ActivityAction, detail: str) -> ActivityLog:
    entry = ActivityLog(project_id=project_id, user_id=user_id, action=action, detail=detail)
    db.add(entry)
    return entry
