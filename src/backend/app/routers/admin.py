from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_admin
from ..db import get_db
from ..models import LLMConfig, SensitiveWord, Skill, User
from ..schemas import (
    LLMConfigIn,
    LLMConfigOut,
    LLMTestIn,
    SensitiveWordIn,
    SensitiveWordOut,
    SkillIn,
    SkillOut,
    UserOut,
)
from ..services.llm import _chat_completion, get_llm_config

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    config = get_llm_config(db)
    llm_status = "configured" if config and config.api_key else "missing"
    return {
        "status": "ok",
        "services": {
            "gateway": "ok",
            "llm": llm_status,
            "ontop": "unknown",
            "cache": "disabled",
        },
    }


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    users = db.query(User).order_by(User.id.asc()).all()
    return [UserOut.model_validate(user) for user in users]


@router.post("/llm-config", response_model=LLMConfigOut)
def upsert_llm_config(
    payload: LLMConfigIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> LLMConfigOut:
    config = get_llm_config(db)
    if not config:
        config = LLMConfig(
            provider=payload.provider,
            api_key=payload.api_key,
            base_url=payload.base_url,
            model_name=payload.model_name,
        )
        db.add(config)
    else:
        config.provider = payload.provider
        if payload.api_key:
            config.api_key = payload.api_key
        config.base_url = payload.base_url
        config.model_name = payload.model_name
        config.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(config)
    return LLMConfigOut(
        provider=config.provider,
        base_url=config.base_url,
        model_name=config.model_name,
        updated_at=config.updated_at,
    )


@router.get("/llm-config", response_model=LLMConfigOut)
def read_llm_config(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    config = get_llm_config(db)
    if not config:
        raise HTTPException(status_code=404, detail="LLM config not set")
    return LLMConfigOut(
        provider=config.provider,
        base_url=config.base_url,
        model_name=config.model_name,
        updated_at=config.updated_at,
    )


@router.post("/llm-test")
def test_llm(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
    payload: LLMTestIn | None = None,
) -> dict:
    config = get_llm_config(db)
    if not config or not config.api_key:
        raise HTTPException(status_code=400, detail="LLM config missing")
    user_message = payload.message.strip() if payload and payload.message else "你好"
    if not user_message:
        raise HTTPException(status_code=400, detail="Message is required")
    data = _chat_completion(
        [
            {"role": "system", "content": "你是一个测试助手。"},
            {"role": "user", "content": user_message},
        ],
        config,
    )
    content = data["choices"][0]["message"]["content"]
    return {"reply": content}


@router.get("/sensitive-words", response_model=list[SensitiveWordOut])
def list_sensitive_words(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    words = db.query(SensitiveWord).order_by(SensitiveWord.id.asc()).all()
    return [SensitiveWordOut.model_validate(item) for item in words]


@router.post("/sensitive-words", response_model=SensitiveWordOut)
def create_sensitive_word(
    payload: SensitiveWordIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    if db.query(SensitiveWord).filter(SensitiveWord.word == payload.word).first():
        raise HTTPException(status_code=400, detail="Sensitive word exists")
    word = SensitiveWord(word=payload.word)
    db.add(word)
    db.commit()
    db.refresh(word)
    return SensitiveWordOut.model_validate(word)


@router.delete("/sensitive-words/{word_id}")
def delete_sensitive_word(
    word_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    word = db.query(SensitiveWord).filter(SensitiveWord.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Sensitive word not found")
    db.delete(word)
    db.commit()
    return {"status": "deleted"}


@router.get("/skills", response_model=list[SkillOut])
def list_skills(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    items = db.query(Skill).order_by(Skill.id.asc()).all()
    return [SkillOut.model_validate(item) for item in items]


@router.post("/skills", response_model=SkillOut)
def create_skill(
    payload: SkillIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    if db.query(Skill).filter(Skill.name == payload.name).first():
        raise HTTPException(status_code=400, detail="Skill exists")
    item = Skill(name=payload.name, description=payload.description, content=payload.content)
    db.add(item)
    db.commit()
    db.refresh(item)
    return SkillOut.model_validate(item)


@router.put("/skills/{skill_id}", response_model=SkillOut)
def update_skill(
    skill_id: int,
    payload: SkillIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    item = db.query(Skill).filter(Skill.id == skill_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Skill not found")
    item.name = payload.name
    item.description = payload.description
    item.content = payload.content
    db.commit()
    db.refresh(item)
    return SkillOut.model_validate(item)
