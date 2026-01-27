from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import settings
from ..db import get_db
from ..models import DataSource, Mapping, Materialization, Project, User
from ..schemas import MaterializationOut
from ..services.materialize import materialize_rdf

router = APIRouter(prefix="/api/materialize", tags=["materialize"])


@router.post("", response_model=MaterializationOut)
def materialize(
    project_id: int,
    mapping_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaterializationOut:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    mapping = db.query(Mapping).filter(Mapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping not found")
    datasource = db.query(DataSource).filter(DataSource.id == mapping.datasource_id).first()
    if not datasource:
        raise HTTPException(status_code=404, detail="DataSource not found")

    output_path = Path(settings.storage_root) / "materialized" / f"project_{project_id}_map_{mapping_id}.ttl"
    rdf_path = materialize_rdf(mapping.mapping_json, datasource, str(output_path))

    record = Materialization(project_id=project_id, mapping_id=mapping_id, rdf_path=rdf_path)
    db.add(record)
    db.commit()
    db.refresh(record)
    return MaterializationOut.model_validate(record)
