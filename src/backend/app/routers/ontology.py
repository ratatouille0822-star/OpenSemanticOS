from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import Ontology, Project, User
from ..schemas import OntologyClassOut, OntologyOut
from ..services.query_ontology import build_tbox_graph, extract_query_ontology
from ..utils.storage import save_upload

router = APIRouter(prefix="/api/ontology", tags=["ontology"])
logger = logging.getLogger(__name__)


@router.post("/upload", response_model=OntologyOut)
def upload_ontology(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OntologyOut:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    file_path = save_upload(file, "uploads/ontology")
    try:
        query_ontology = extract_query_ontology(file_path)
    except Exception as exc:
        logger.exception("Failed to parse ontology file: %s", file_path)
        raise HTTPException(
            status_code=400,
            detail="本体解析失败，请确认文件为有效的 OWL/RDF/TTL 格式。",
        ) from exc
    ontology = Ontology(
        project_id=project_id,
        name=file.filename or "ontology",
        file_path=file_path,
        version=1,
        query_ontology=query_ontology,
    )
    db.add(ontology)
    db.commit()
    db.refresh(ontology)
    return OntologyOut.model_validate(ontology)


@router.get("", response_model=list[OntologyOut])
def list_ontologies(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = (
        db.query(Ontology)
        .join(Project, Project.id == Ontology.project_id)
        .filter(Ontology.project_id == project_id, Project.owner_id == current_user.id)
        .order_by(Ontology.created_at.desc())
        .all()
    )
    return [OntologyOut.model_validate(item) for item in items]


@router.get("/classes", response_model=list[OntologyClassOut])
def list_ontology_classes(
    ontology_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ontology = (
        db.query(Ontology)
        .join(Project, Project.id == Ontology.project_id)
        .filter(Ontology.id == ontology_id, Project.owner_id == current_user.id)
        .first()
    )
    if not ontology:
        raise HTTPException(status_code=404, detail="Ontology not found")
    classes = []
    for item in ontology.query_ontology or []:
        props = [
            prop.get("name")
            for prop in item.get("properties", [])
            if prop.get("type") == "DatatypeProperty"
        ]
        class_name = item.get("class") or item.get("label") or "Class"
        classes.append(OntologyClassOut(class_name=class_name, data_properties=props))
    return classes


@router.get("/graph")
def get_ontology_graph(
    ontology_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    ontology = (
        db.query(Ontology)
        .join(Project, Project.id == Ontology.project_id)
        .filter(Ontology.id == ontology_id, Project.owner_id == current_user.id)
        .first()
    )
    if not ontology:
        raise HTTPException(status_code=404, detail="Ontology not found")
    return build_tbox_graph(ontology.query_ontology or [])
