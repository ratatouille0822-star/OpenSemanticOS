from __future__ import annotations

from typing import Any, List, Literal, Optional, Union

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="OpenSemanticOS API", version="0.1.0")


class DSLFilter(BaseModel):
    property: str
    op: Literal["=", "!=", ">", ">=", "<", "<=", "in", "between", "like"]
    value: Union[str, int, float, bool]
    valueType: Literal["number", "string", "date", "enum"] = "string"


class DSLAggregation(BaseModel):
    op: Literal["COUNT", "SUM", "AVG"]
    property: str
    alias: str = Field("value", alias="as")


class DSLOrder(BaseModel):
    property: str
    direction: Literal["asc", "desc"] = "asc"


class DSLQuery(BaseModel):
    targetClass: str
    select: List[str] = []
    filters: List[DSLFilter] = []
    groupBy: List[str] = []
    aggregations: List[DSLAggregation] = []
    orderBy: List[DSLOrder] = []
    limit: int = 100
    offset: int = 0


class NLQueryRequest(BaseModel):
    nl: str
    context: Optional[dict[str, Any]] = None


class GuardError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = {}


class GuardResult(BaseModel):
    pass_: bool = Field(..., alias="pass")
    error: Optional[GuardError] = None


class CompileResult(BaseModel):
    sparql: str


class ExecuteResult(BaseModel):
    columns: List[str]
    rows: List[List[Any]]
    summary: str


@app.get("/api/admin/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "services": {
            "gateway": "ok",
            "llm": "unknown",
            "ontop": "unknown",
            "cache": "disabled",
        },
    }


@app.post("/api/query/nl-to-dsl")
def nl_to_dsl(payload: NLQueryRequest) -> DSLQuery:
    # TODO: integrate LLM + Query Ontology
    return DSLQuery(
        targetClass="设备",
        select=["设备名称", "压力值"],
        filters=[
            DSLFilter(property="压力值", op=">", value=7, valueType="number")
        ],
        limit=100,
    )


@app.post("/api/query/guard")
def guard_dsl(dsl: DSLQuery) -> GuardResult:
    if dsl.limit > 100:
        return GuardResult(
            **{
                "pass": False,
                "error": GuardError(
                    code="GUARD_MISSING_LIMIT",
                    message="LIMIT 超过默认上限",
                    details={"limit": dsl.limit},
                ),
            }
        )
    return GuardResult(**{"pass": True})


@app.post("/api/query/compile")
def compile_dsl(dsl: DSLQuery) -> CompileResult:
    # TODO: DSL -> SPARQL compiler
    sparql = (
        "SELECT ?d WHERE {\n"
        "  ?d a :设备 ;\n"
        "     :压力值 ?p .\n"
        "  FILTER(?p > 7)\n"
        "}\n"
        "LIMIT 100"
    )
    return CompileResult(sparql=sparql)


@app.post("/api/query/execute")
def execute_query(_: CompileResult) -> ExecuteResult:
    # TODO: send SPARQL to Ontop
    return ExecuteResult(columns=["设备"], rows=[], summary="0 条结果")


@app.post("/api/ontology/upload")
def upload_ontology() -> dict[str, Any]:
    # TODO: handle file upload and versioning
    return {"ontologyId": "onto_001", "version": 1}


@app.post("/api/datasource/upload")
def upload_datasource() -> dict[str, Any]:
    # TODO: handle file upload or JDBC config
    return {"datasourceId": "ds_001"}


@app.post("/api/mapping/auto-match")
def auto_match_mapping() -> dict[str, Any]:
    # TODO: implement matching strategy
    return {"mappingId": "map_001", "status": "pending"}


@app.post("/api/materialize")
def materialize_rdf() -> dict[str, Any]:
    # TODO: materialize RDF file for short mode
    return {"rdfPath": "/data/materialized.rdf"}
