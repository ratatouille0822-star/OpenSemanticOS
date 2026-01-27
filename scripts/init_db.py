#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from src.backend.app.auth import get_password_hash
from src.backend.app.config import settings
from src.backend.app.db import SessionLocal, engine
from src.backend.app.models import Base, LLMConfig, User


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == settings.admin_username).first():
            db.add(
                User(
                    username=settings.admin_username,
                    password_hash=get_password_hash(settings.admin_password),
                    role="admin",
                )
            )
        if not db.query(LLMConfig).first():
            db.add(
                LLMConfig(
                    provider=settings.llm_provider,
                    api_key=None,
                    base_url=settings.llm_base_url,
                    model_name=settings.llm_model,
                )
            )
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
