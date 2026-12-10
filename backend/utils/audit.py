"""
audit.py
--------
Centralized audit logging and user notification helpers for TalentNode.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from utils.db import audit_logs_collection, notifications_collection


def log_audit_event(
    org_id: str,
    actor_id: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    details: Optional[dict[str, Any]] = None,
) -> None:
    """Writes an immutable audit log entry for security and compliance tracking."""
    try:
        audit_logs_collection.insert_one({
            "org_id": str(org_id or ""),
            "actor_id": str(actor_id or ""),
            "actor_role": str(actor_role or "system"),
            "action": action,
            "resource_type": resource_type,
            "resource_id": str(resource_id or ""),
            "details": details or {},
            "timestamp": datetime.now(timezone.utc),
        })
    except Exception as e:
        print(f"[AUDIT WARN] Failed to write audit log: {e}")


def create_notification(
    org_id: str,
    user_id: str,
    title: str,
    message: str,
    link: str = "",
) -> None:
    """Creates an in-app notification for a user or organization."""
    try:
        notifications_collection.insert_one({
            "org_id": str(org_id or ""),
            "user_id": str(user_id or ""),
            "title": title,
            "message": message,
            "link": link,
            "is_read": False,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception as e:
        print(f"[NOTIFY WARN] Failed to create notification: {e}")

