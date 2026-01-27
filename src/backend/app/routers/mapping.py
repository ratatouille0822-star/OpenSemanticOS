from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import DataSource, Mapping, Ontology, Project, Skill, User
from ..schemas import MappingOut
from ..services.llm import get_llm_config
from ..services.mapping import (
    auto_match_properties_llm_by_class,
    build_table_from_datasource,
    load_r2rml_skill_doc,
)

router = APIRouter(prefix="/api/mapping", tags=["mapping"])
logger = logging.getLogger(__name__)


@router.post("/auto-match", response_model=list[MappingOut])
def auto_match(
    project_id: int,
    ontology_id: int,
    datasource_id: int | None = None,
    datasource_ids: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MappingOut]:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    ontology = db.query(Ontology).filter(Ontology.id == ontology_id).first()
    if not ontology:
        raise HTTPException(status_code=404, detail="Ontology not found")
    logger.info(
        "Auto-match request: project_id=%s ontology_id=%s datasource_id=%s datasource_ids=%s",
        project_id,
        ontology_id,
        datasource_id,
        datasource_ids,
    )
    datasource_id_list: list[int] = []
    if datasource_ids:
        datasource_id_list = [int(item) for item in datasource_ids.split(",") if item.strip()]
    elif datasource_id is not None:
        datasource_id_list = [datasource_id]
    else:
        raise HTTPException(status_code=400, detail="Datasource id required")
    logger.info("Resolved datasource ids: %s", datasource_id_list)

    datasources = (
        db.query(DataSource)
        .filter(DataSource.id.in_(datasource_id_list), DataSource.project_id == project_id)
        .all()
    )
    if len(datasources) != len(set(datasource_id_list)):
        raise HTTPException(status_code=404, detail="DataSource not found")
    logger.info("Loaded datasources: %s", [item.id for item in datasources])
    logger.info("Ontology classes available: %d", len(ontology.query_ontology or []))

    datasource_payloads = []
    for datasource in datasources:
        try:
            payload = build_table_from_datasource(datasource)
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to load datasource {datasource.id}: {exc}",
            ) from exc
        if not payload.get("columns"):
            raise HTTPException(
                status_code=400,
                detail=f"No columns found for datasource {datasource.id}",
            )
        datasource_payloads.append(payload)
        logger.info(
            "Datasource payload: id=%s name=%s columns=%d samples=%d table_name=%s",
            payload.get("id"),
            payload.get("name"),
            len(payload.get("columns", [])),
            len(payload.get("sample_rows", [])),
            payload.get("table_name"),
        )

    config = get_llm_config(db)
    if not config or not config.api_key:
        raise HTTPException(status_code=400, detail="LLM config missing")
    skill = db.query(Skill).filter(Skill.name == "r2rml").order_by(Skill.id.desc()).first()
    skill_doc = skill.content if skill and skill.content else load_r2rml_skill_doc()
    logger.info(
        "LLM config: provider=%s base_url=%s model=%s skill_doc=%s",
        config.provider,
        config.base_url,
        config.model_name,
        "db" if skill and skill.content else "file" if skill_doc else "none",
    )
    try:
        mapping_by_ds = auto_match_properties_llm_by_class(
            ontology.query_ontology,
            datasource_payloads,
            config,
            skill_doc=skill_doc,
        )
    except Exception as exc:
        logger.exception("Auto-match failed")
        raise HTTPException(status_code=502, detail=f"LLM matching failed: {exc}") from exc

    created = []
    for datasource in datasources:
        mapping_json = mapping_by_ds.get(datasource.id) or {
            "version": "r2rml-match-v2",
            "class": "Entity",
            "datasource_id": datasource.id,
            "datasource_name": datasource.name,
            "classes": [],
            "mappings": [],
            "unmatched_properties": [],
            "unmatched_columns": [],
        }
        mapping = Mapping(
            project_id=project_id,
            ontology_id=ontology_id,
            datasource_id=datasource.id,
            mapping_json=mapping_json,
            status="ready" if mapping_json.get("mappings") else "pending",
        )
        db.add(mapping)
        created.append(mapping)

    db.commit()
    for mapping in created:
        db.refresh(mapping)
    logger.info(
        "Mappings created: %s",
        [
            {
                "id": item.id,
                "datasource_id": item.datasource_id,
                "mapping_count": len((item.mapping_json or {}).get("mappings", [])),
            }
            for item in created
        ],
    )

    old_ids = (
        db.query(Mapping.id)
        .filter(Mapping.project_id == project_id)
        .order_by(Mapping.created_at.desc(), Mapping.id.desc())
        .offset(10)
        .all()
    )
    if old_ids:
        db.query(Mapping).filter(Mapping.id.in_([row[0] for row in old_ids])).delete(
            synchronize_session=False
        )
        db.commit()
        logger.info("Old mappings pruned: %s", [row[0] for row in old_ids])
    return [MappingOut.model_validate(item) for item in created]


@router.get("", response_model=list[MappingOut])
def list_mappings(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = (
        db.query(Mapping)
        .join(Project, Project.id == Mapping.project_id)
        .filter(Mapping.project_id == project_id, Project.owner_id == current_user.id)
        .order_by(Mapping.created_at.desc())
        .all()
    )
    return [MappingOut.model_validate(item) for item in items]
