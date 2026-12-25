"""Shared writer for privileged actions that are not ORM row changes."""

import json

from flask_login import current_user

from app.extensions import db
from app.models import AuditLog


def record_audit_event(action, entity_type='System', entity_id=None, changes=None):
    """Persist a compact audit event without breaking the user operation."""
    try:
        authenticated = current_user.is_authenticated
        db.session.add(AuditLog(
            user_id=current_user.id if authenticated else None,
            username=current_user.username if authenticated else 'system',
            action=str(action)[:10],
            entity_type=str(entity_type)[:50],
            entity_id=entity_id,
            changes=json.dumps(changes or {}, default=str),
        ))
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        return False
