from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import SensitiveWord


def find_sensitive_word(nl: str, db: Session) -> str | None:
    words = db.query(SensitiveWord).all()
    lower_text = nl.lower()
    for item in words:
        if item.word and item.word.lower() in lower_text:
            return item.word
    return None
