from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .auth import get_password_hash
from .config import settings
from .db import SessionLocal, engine
from .models import Base, LLMConfig, User
from .routers import admin, auth, datasource, mapping, materialize, ontology, projects, query

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

app = FastAPI(title="OpenSemanticOS API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(projects.router)
app.include_router(ontology.router)
app.include_router(datasource.router)
app.include_router(mapping.router)
app.include_router(query.router)
app.include_router(materialize.router)


def _seed_admin(db: Session) -> None:
    if db.query(User).filter(User.username == settings.admin_username).first():
        return
    user = User(
        username=settings.admin_username,
        password_hash=get_password_hash(settings.admin_password),
        role="admin",
    )
    db.add(user)
    db.commit()


def _seed_llm_config(db: Session) -> None:
    if db.query(LLMConfig).first():
        return
    config = LLMConfig(
        provider=settings.llm_provider,
        api_key=None,
        base_url=settings.llm_base_url,
        model_name=settings.llm_model,
    )
    db.add(config)
    db.commit()


@app.on_event("startup")
def startup_event() -> None:
    if settings.auto_init_db:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            _seed_admin(db)
            _seed_llm_config(db)
        finally:
            db.close()
