
from db_models import ActivityLog


def record_activity(
    db,
    action,
    description=None,
    user=None,
    ip_address=None
):
    try:
        activity = ActivityLog(
            user_id=user.id if user else None,
            username=user.username if user else "System",
            action=action,
            description=description,
            ip_address=ip_address
        )

        db.add(activity)
        db.commit()
        db.refresh(activity)

        return activity

    except Exception:
        db.rollback()
        raise
