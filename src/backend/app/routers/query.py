from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import Ontology, Project, QueryLog, User
from ..schemas import CompileResult, DSLQuery, ExecuteResult, GuardResult, NLQueryRequest
from ..services.compiler import compile_dsl
from ..services.gateway import find_sensitive_word
from ..services.guard import validate_dsl
from ..services.llm import get_llm_config, nl_to_dsl
from ..services.ontop import execute_sparql

router = APIRouter(prefix="/api/query", tags=["query"])


def _get_query_ontology(db: Session, project_id: int) -> list[dict]:
    ontology = (
        db.query(Ontology)
        .filter(Ontology.project_id == project_id)
        .order_by(Ontology.created_at.desc())
        .first()
    )
    if not ontology:
        raise HTTPException(status_code=404, detail="Ontology not found")
    return ontology.query_ontology or []


@router.post("/nl-to-dsl", response_model=DSLQuery)
def nl_to_dsl_endpoint(
    payload: NLQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DSLQuery:
    project = db.query(Project).filter(Project.id == payload.project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    hit = find_sensitive_word(payload.nl, db)
    if hit:
        raise HTTPException(status_code=400, detail=f"命中敏感词：{hit}")
    query_ontology = _get_query_ontology(db, payload.project_id)
    config = get_llm_config(db)
    dsl_json = nl_to_dsl(payload.nl, query_ontology, config)
    return DSLQuery.model_validate(dsl_json)


@router.post("/guard", response_model=GuardResult)
def guard_endpoint(
    project_id: int,
    dsl: DSLQuery,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GuardResult:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    query_ontology = _get_query_ontology(db, project_id)
    error = validate_dsl(dsl, query_ontology)
    if error:
        return GuardResult(**{"pass": False, "error": error})
    return GuardResult(**{"pass": True})


@router.post("/compile", response_model=CompileResult)
def compile_endpoint(dsl: DSLQuery) -> CompileResult:
    sparql = compile_dsl(dsl)
    return CompileResult(sparql=sparql)


@router.post("/execute", response_model=ExecuteResult)
def execute_endpoint(
    project_id: int,
    sparql: CompileResult,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExecuteResult:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        columns, rows = execute_sparql(sparql.sparql)
        summary = f"{len(rows)} 条结果"
    except Exception:
        columns, rows = [], []
        summary = "Ontop 未连接"

    log = QueryLog(
        project_id=project_id,
        user_id=current_user.id,
        nl="",
        dsl_json={},
        sparql=sparql.sparql,
        sql="",
        summary=summary,
    )
    db.add(log)
    db.commit()

    return ExecuteResult(columns=columns, rows=rows, summary=summary)
