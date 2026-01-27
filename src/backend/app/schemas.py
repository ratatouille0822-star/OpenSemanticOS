from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    password: str
    role: Literal["admin", "user"] = "user"


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class ProjectCreate(BaseModel):
    name: str
    mode: Literal["long", "short"] = "long"


class ProjectOut(BaseModel):
    id: int
    name: str
    mode: str
    owner_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class OntologyOut(BaseModel):
    id: int
    project_id: int
    name: str
    file_path: str
    version: int
    query_ontology: list[dict]
    created_at: datetime

    class Config:
        from_attributes = True


class OntologyClassOut(BaseModel):
    class_name: str
    data_properties: list[str]


class DataSourceOut(BaseModel):
    id: int
    project_id: int
    name: str
    type: str
    file_path: Optional[str]
    jdbc_url: Optional[str]
    jdbc_user: Optional[str]
    table_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class MappingOut(BaseModel):
    id: int
    project_id: int
    ontology_id: int
    datasource_id: int
    mapping_json: dict
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class MaterializationOut(BaseModel):
    id: int
    project_id: int
    mapping_id: int
    rdf_path: str
    created_at: datetime

    class Config:
        from_attributes = True


class LLMConfigIn(BaseModel):
    provider: str = "tongyi"
    api_key: Optional[str] = None
    base_url: str
    model_name: str


class LLMConfigOut(BaseModel):
    provider: str
    base_url: str
    model_name: str
    updated_at: datetime


class LLMTestIn(BaseModel):
    message: str


class SensitiveWordIn(BaseModel):
    word: str


class SensitiveWordOut(BaseModel):
    id: int
    word: str
    created_at: datetime

    class Config:
        from_attributes = True


class SkillIn(BaseModel):
    name: str
    description: str = ""
    content: str = ""


class SkillOut(BaseModel):
    id: int
    name: str
    description: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class DSLFilter(BaseModel):
    property: str
    op: Literal["=", "!=", ">", ">=", "<", "<=", "in", "between", "like"]
    value: Union[str, int, float, bool, list]
    valueType: Literal["number", "string", "date", "enum"] = "string"


class DSLAggregation(BaseModel):
    op: Literal["COUNT", "SUM", "AVG"]
    property: str
    alias: str = Field("value", alias="as")

    model_config = ConfigDict(populate_by_name=True)


class DSLOrder(BaseModel):
    property: str
    direction: Literal["asc", "desc"] = "asc"


class DSLQuery(BaseModel):
    targetClass: str
    select: list[str] = Field(default_factory=list)
    filters: list[DSLFilter] = Field(default_factory=list)
    groupBy: list[str] = Field(default_factory=list)
    aggregations: list[DSLAggregation] = Field(default_factory=list)
    orderBy: list[DSLOrder] = Field(default_factory=list)
    limit: int = 100
    offset: int = 0


class NLQueryRequest(BaseModel):
    project_id: int
    nl: str
    context: Optional[dict[str, Any]] = None


class GuardError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = {}


class GuardResult(BaseModel):
    pass_: bool = Field(..., alias="pass")
    error: Optional[GuardError] = None

    model_config = ConfigDict(populate_by_name=True)


class CompileResult(BaseModel):
    sparql: str


class ExecuteResult(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    summary: str
