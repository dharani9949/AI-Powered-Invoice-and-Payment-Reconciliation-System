"""Service for recording audit trail and processing history events."""

import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.models import ProcessingHistory


def log_history(
    db: Session,
    *,
    event_type: str,
    summary: str,
    status: str = "success",
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    filename: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> ProcessingHistory:
    entry = ProcessingHistory(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        filename=filename,
        status=status,
        summary=summary[:500],
        details=json.dumps(details, default=str) if details is not None else None,
    )
    db.add(entry)
    db.flush()
    return entry
