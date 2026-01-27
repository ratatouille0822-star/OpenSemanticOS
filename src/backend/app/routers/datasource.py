from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import DataSource, Project, User
from ..schemas import DataSourceOut
from ..utils.storage import save_upload

router = APIRouter(prefix="/api/datasource", tags=["datasource"])


@router.post("/upload", response_model=DataSourceOut)
def upload_datasource(
    project_id: int = Form(...),
    name: str | None = Form(None),
    type: str = Form(...),
    file: UploadFile | None = File(None),
    jdbc_url: str | None = Form(None),
    jdbc_user: str | None = Form(None),
    jdbc_password: str | None = Form(None),
    table_name: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DataSourceOut:
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if type not in {"file", "jdbc"}:
        raise HTTPException(status_code=400, detail="Invalid datasource type")

    file_path = None
    if type == "file" and file:
        file_path = save_upload(file, "uploads/datasource")
        if not name:
            name = file.filename or "datasource"
    if type == "file" and not file_path:
        raise HTTPException(status_code=400, detail="File is required for file datasource")
    if type == "jdbc" and not jdbc_url:
        raise HTTPException(status_code=400, detail="JDBC URL is required")
    if type == "jdbc" and not name:
        raise HTTPException(status_code=400, detail="Name is required for JDBC datasource")

    datasource = DataSource(
        project_id=project_id,
        name=name or "datasource",
        type=type,
        file_path=file_path,
        jdbc_url=jdbc_url,
        jdbc_user=jdbc_user,
        jdbc_password=jdbc_password,
        table_name=table_name,
    )
    db.add(datasource)
    db.commit()
    db.refresh(datasource)
    return DataSourceOut.model_validate(datasource)


@router.get("", response_model=list[DataSourceOut])
def list_datasources(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = (
        db.query(DataSource)
        .join(Project, Project.id == DataSource.project_id)
        .filter(DataSource.project_id == project_id, Project.owner_id == current_user.id)
        .order_by(DataSource.created_at.desc())
        .all()
    )
    return [DataSourceOut.model_validate(item) for item in items]
