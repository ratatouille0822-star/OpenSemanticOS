from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from difflib import SequenceMatcher
import json
import logging
import math
import re
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import requests
from sqlalchemy import create_engine, text

from .llm import _chat_completion
from ..utils.jdbc import jdbc_to_sqlalchemy
from ..utils.text import normalize_name

logger = logging.getLogger(__name__)


def _similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


LLM_BATCH_SIZE = 10
DEFAULT_MATCH_THRESHOLD = 0.5


@dataclass
class IriItem:
    iri: str
    label: str | None = None
    local_name: str | None = None


@dataclass
class PropertyItem:
    iri: str
    label: str | None = None
    local_name: str | None = None
    domains: list[IriItem] = field(default_factory=list)
    ranges: list[IriItem] = field(default_factory=list)


@dataclass
class FieldCandidate:
    table_name: str
    field: str
    samples: list


@dataclass
class MatchItem:
    property_iri: str
    property_label: str | None = None
    table_name: str | None = None
    field: str | None = None
    score: float | None = None
    reason: str | None = None


def _normalize_text(text: str) -> str:
    value = text.lower().strip()
    value = re.sub(r"[_\-]+", " ", value)
    value = re.sub(r"[^a-z0-9\s]", "", value)
    return re.sub(r"\s+", " ", value).strip()


def _normalize_rows(rows: list[dict]) -> list[dict]:
    return [{key: _normalize_value(value) for key, value in row.items()} for row in rows]


def _normalize_value(value):
    if value is None:
        return None
    try:
        flag = pd.isna(value)
    except Exception:
        flag = False
    if isinstance(flag, (bool, np.bool_)) and flag:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, pd.Timedelta):
        return str(value)
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, bytes):
        return value.decode(errors="ignore")
    return value


def extract_columns_from_file(path: str) -> list[str]:
    if path.endswith(".csv"):
        df = pd.read_csv(path, nrows=1)
    else:
        df = pd.read_excel(path, nrows=1)
    return [str(col) for col in df.columns]


def extract_columns_from_jdbc(jdbc_url: str, user: str, password: str, table_name: str) -> list[str]:
    sqlalchemy_url = jdbc_to_sqlalchemy(jdbc_url, user, password)
    engine = create_engine(sqlalchemy_url)
    with engine.connect() as conn:
        query = text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = :table_name ORDER BY ordinal_position"
        )
        rows = conn.execute(query, {"table_name": table_name}).fetchall()
    return [row[0] for row in rows]


def build_table_from_datasource(datasource) -> dict[str, Any]:
    if datasource.type == "file" and datasource.file_path:
        file_path = Path(datasource.file_path)
        table_name = file_path.stem or datasource.name
        if file_path.suffix.lower() == ".csv":
            df = pd.read_csv(file_path, nrows=50)
        else:
            df = pd.read_excel(file_path, nrows=50)
        columns = [str(col) for col in df.columns]
        rows = _normalize_rows(df.to_dict(orient="records"))
        return {
            "id": datasource.id,
            "name": datasource.name,
            "type": datasource.type,
            "table_name": table_name,
            "file_name": file_path.name,
            "columns": columns,
            "sample_rows": rows[:5],
        }

    if datasource.type == "jdbc" and datasource.jdbc_url and datasource.jdbc_user and datasource.table_name:
        table_name = datasource.table_name
        if not re.match(r"^[A-Za-z0-9_]+$", table_name):
            raise ValueError("Invalid table name for sampling")
        sqlalchemy_url = jdbc_to_sqlalchemy(
            datasource.jdbc_url,
            datasource.jdbc_user,
            datasource.jdbc_password or "",
        )
        engine = create_engine(sqlalchemy_url)
        query = text(f"SELECT * FROM {table_name} LIMIT 5")
        df = pd.read_sql_query(query, engine)
        columns = [str(col) for col in df.columns]
        rows = _normalize_rows(df.to_dict(orient="records"))
        return {
            "id": datasource.id,
            "name": datasource.name,
            "type": datasource.type,
            "table_name": table_name,
            "file_name": "",
            "columns": columns,
            "sample_rows": rows[:5],
        }

    raise ValueError("Unsupported datasource for table sampling")


def build_tables_from_payloads(datasources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    for item in datasources:
        table_name = item.get("table_name") or item.get("file_name") or item.get("name") or ""
        tables.append(
            {
                "name": table_name,
                "fields": item.get("columns", []),
                "sample_rows": item.get("sample_rows", []),
                "datasource_id": item.get("id"),
            }
        )
    return tables


def auto_match_properties(query_ontology: list[dict], columns: list[str]) -> dict[str, Any]:
    properties = []
    class_name = query_ontology[0]["class"] if query_ontology else "Entity"
    for cls in query_ontology:
        for prop in cls.get("properties", []):
            properties.append({"class": cls.get("class"), "name": prop.get("name")})

    normalized_columns = {col: normalize_name(col) for col in columns}
    matches = []
    unmatched_props = []

    for prop in properties:
        prop_name = prop.get("name") or ""
        prop_norm = normalize_name(prop_name)
        best_col = None
        best_score = 0.0
        for col, col_norm in normalized_columns.items():
            score = _similarity(prop_norm, col_norm)
            if score > best_score:
                best_score = score
                best_col = col
        if best_col and best_score >= 0.6:
            matches.append(
                {
                    "class": prop.get("class") or class_name,
                    "property": prop_name,
                    "column": best_col,
                    "score": round(best_score, 3),
                }
            )
        else:
            unmatched_props.append(prop_name)

    unmatched_columns = [col for col in columns if col not in {m["column"] for m in matches}]

    return {
        "class": class_name,
        "mappings": matches,
        "unmatched_properties": unmatched_props,
        "unmatched_columns": unmatched_columns,
    }


def _extract_json(content: str) -> str:
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if match:
        return match.group(0)
    return content.strip()


def _class_property_map(query_ontology: list[dict]) -> dict[str, list[str]]:
    class_map: dict[str, list[str]] = {}
    for item in query_ontology or []:
        class_name = item.get("class") or item.get("label") or "Class"
        props = [
            prop.get("name")
            for prop in item.get("properties", [])
            if prop.get("type") == "DatatypeProperty" and prop.get("name")
        ]
        class_map[class_name] = props
    return class_map


def _build_property_items_by_class(query_ontology: list[dict]) -> dict[str, list[PropertyItem]]:
    by_class: dict[str, list[PropertyItem]] = {}
    for item in query_ontology or []:
        class_name = item.get("class") or item.get("label") or "Class"
        properties = []
        for prop in item.get("properties", []) or []:
            if prop.get("type") != "DatatypeProperty":
                continue
            prop_name = prop.get("name") or ""
            if not prop_name:
                continue
            iri = f"{class_name}::{prop_name}"
            domains = [IriItem(iri=class_name, label=class_name, local_name=class_name)]
            ranges = []
            if prop.get("range"):
                range_name = str(prop.get("range"))
                ranges.append(IriItem(iri=range_name, label=range_name, local_name=range_name))
            properties.append(
                PropertyItem(
                    iri=iri,
                    label=prop_name,
                    local_name=prop_name,
                    domains=domains,
                    ranges=ranges,
                )
            )
        if properties:
            by_class[class_name] = properties
    return by_class


def load_r2rml_skill_doc() -> str | None:
    root = Path(__file__).resolve().parents[4]
    skill_path = root / "make-r2rml" / "SKILLS" / "r2rml" / "SKILL.md"
    if not skill_path.exists():
        return None
    try:
        return skill_path.read_text(encoding="utf-8")
    except Exception:
        logger.exception("Failed to read r2rml skill doc")
        return None


def _extract_llm_confidence(item: dict | None) -> float | None:
    if not item:
        return None
    value = item.get("confidence")
    if value is None:
        value = item.get("score")
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return None
    if confidence > 1 and confidence <= 100:
        confidence = confidence / 100
    if confidence < 0:
        return None
    if confidence > 1:
        confidence = 1.0
    return round(confidence, 4)


def _candidate_from_response(item: dict, candidates: list[FieldCandidate]) -> FieldCandidate | None:
    table_name = item.get("table_name")
    field = item.get("field")
    if not table_name or not field:
        return None
    for candidate in candidates:
        if candidate.table_name == table_name and candidate.field == field:
            return candidate
    return None


def _best_candidate(
    prop: PropertyItem,
    candidates: list[FieldCandidate],
) -> tuple[FieldCandidate, float] | None:
    best_candidate = None
    best_score = 0.0

    for candidate in candidates:
        score = _score_candidate(prop, candidate)
        if score > best_score:
            best_score = score
            best_candidate = candidate

    if not best_candidate:
        return None
    return best_candidate, best_score


def _select_candidates_for_property(
    prop: PropertyItem,
    candidates: list[FieldCandidate],
    tables: list[dict],
) -> list[FieldCandidate]:
    preferred_tables = _rank_tables_for_property(prop, tables)
    if not preferred_tables:
        return candidates
    return [item for item in candidates if item.table_name in preferred_tables]


def _score_candidate(prop: PropertyItem, candidate: FieldCandidate) -> float:
    name_score = _name_similarity(candidate.field, [prop.label, prop.local_name])
    domain_score = _domain_similarity(candidate.table_name, prop.domains)
    sample_score = _sample_similarity(candidate.samples, prop)

    return 0.6 * name_score + 0.2 * domain_score + 0.2 * sample_score


def _name_similarity(text: str, candidates: Iterable[str | None]) -> float:
    best = 0.0
    normalized_text = _normalize_text(text)
    for value in candidates:
        if not value:
            continue
        normalized_value = _normalize_text(value)
        if not normalized_value:
            continue
        score = SequenceMatcher(None, normalized_text, normalized_value).ratio()
        if score > best:
            best = score
    return best


def _domain_similarity(table_name: str, domains: list[IriItem]) -> float:
    if not domains:
        return 0.5
    candidates = []
    for domain in domains:
        candidates.append(domain.label)
        candidates.append(domain.local_name)
    return _name_similarity(table_name, candidates)


def _sample_similarity(samples: list, prop: PropertyItem) -> float:
    hints = _property_type_hints(prop)
    sample_type = _infer_sample_type(samples)

    if not hints:
        return 0.5
    if sample_type in hints:
        return 1.0
    if sample_type == "unknown":
        return 0.5
    return 0.0


def _property_type_hints(prop: PropertyItem) -> set[str]:
    hints: set[str] = set()
    labels = [prop.label, prop.local_name]
    for value in labels:
        if not value:
            continue
        text = value.lower()
        if "email" in text or "邮箱" in text:
            hints.add("email")
        if "date" in text or "time" in text or "日期" in text or "时间" in text:
            hints.add("date")
        if "url" in text or "link" in text or "链接" in text:
            hints.add("url")
        if "phone" in text or "mobile" in text or "电话" in text or "手机号" in text:
            hints.add("phone")
        if "age" in text or "年龄" in text:
            hints.add("number")
        if "amount" in text or "price" in text or "金额" in text or "价格" in text:
            hints.add("number")

    for item in prop.ranges:
        text = (item.local_name or item.label or item.iri).lower()
        if "boolean" in text:
            hints.add("boolean")
        if "date" in text or "time" in text:
            hints.add("date")
        if any(token in text for token in ["int", "decimal", "float", "double", "number"]):
            hints.add("number")
        if "string" in text:
            hints.add("text")

    return hints


def _infer_sample_type(samples: list) -> str:
    values = [value for value in samples if value not in (None, "")]
    if not values:
        return "unknown"

    email_count = 0
    url_count = 0
    number_count = 0
    date_count = 0
    phone_count = 0
    bool_count = 0

    for value in values:
        text = str(value).strip()
        if _looks_like_email(text):
            email_count += 1
        if _looks_like_url(text):
            url_count += 1
        if _looks_like_number(text):
            number_count += 1
        if _looks_like_date(text):
            date_count += 1
        if _looks_like_phone(text):
            phone_count += 1
        if _looks_like_bool(text):
            bool_count += 1

    total = len(values)
    if email_count / total >= 0.6:
        return "email"
    if url_count / total >= 0.6:
        return "url"
    if phone_count / total >= 0.6:
        return "phone"
    if bool_count / total >= 0.6:
        return "boolean"
    if date_count / total >= 0.6:
        return "date"
    if number_count / total >= 0.6:
        return "number"
    return "text"


def _looks_like_email(text: str) -> bool:
    return bool(re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", text))


def _looks_like_url(text: str) -> bool:
    return text.startswith("http://") or text.startswith("https://") or text.startswith("www.")


def _looks_like_number(text: str) -> bool:
    return bool(re.match(r"^-?\d+(\.\d+)?$", text))


def _looks_like_date(text: str) -> bool:
    return bool(re.match(r"^\d{4}[-/年]\d{1,2}[-/月]\d{1,2}", text))


def _looks_like_phone(text: str) -> bool:
    return bool(re.match(r"^\+?\d{7,}$", text))


def _looks_like_bool(text: str) -> bool:
    return text.lower() in {"true", "false", "yes", "no", "0", "1"}


def _build_candidates(tables: list[dict]) -> list[FieldCandidate]:
    candidates: list[FieldCandidate] = []
    for table in tables:
        table_name = _table_value(table, "name", "")
        fields = _table_value(table, "fields", [])
        sample_rows = _table_value(table, "sample_rows", [])
        for field in fields:
            samples = [row.get(field) for row in sample_rows if isinstance(row, dict)]
            candidates.append(FieldCandidate(table_name=table_name, field=field, samples=samples))
    return candidates


def _table_value(table, key: str, default):
    if isinstance(table, dict):
        return table.get(key, default)
    return getattr(table, key, default)


def _rank_tables_for_property(prop: PropertyItem, tables: list[dict]) -> list[str]:
    if not tables or not prop.domains:
        return []
    scored: list[tuple[str, float]] = []
    for table in tables:
        name = table.get("name") or ""
        if not name:
            continue
        scored.append((name, _domain_similarity(name, prop.domains)))
    if not scored:
        return []
    scored.sort(key=lambda item: item[1], reverse=True)
    selected = [name for name, score in scored if score >= 0.35]
    if not selected:
        selected = [scored[0][0]]
    return selected[:3]


def _build_table_summary(tables: list) -> list[dict]:
    summary: list[dict] = []
    for table in tables:
        name = _table_value(table, "name", "")
        fields = _table_value(table, "fields", [])
        sample_rows = _table_value(table, "sample_rows", [])
        summary.append(
            {
                "name": name,
                "fields": fields,
                "sample_rows": sample_rows[:3] if isinstance(sample_rows, list) else [],
            }
        )
    return summary


def _infer_relations(tables: list[dict]) -> list[dict]:
    relations: list[dict] = []
    for i, left in enumerate(tables):
        left_fields = set(left.get("fields") or [])
        for right in tables[i + 1 :]:
            right_fields = set(right.get("fields") or [])
            shared = sorted(left_fields & right_fields)
            if shared:
                relations.append(
                    {
                        "left_table": left.get("name"),
                        "right_table": right.get("name"),
                        "shared_fields": shared[:5],
                    }
                )
    return relations


def _extract_json_response(text: str):
    match = re.search(r"\{.*\}|\[.*\]", text, re.DOTALL)
    if not match:
        raise ValueError("No JSON found in response")
    return json.loads(match.group(0))


def _llm_match_properties(
    properties: list[PropertyItem],
    candidates: list[FieldCandidate],
    tables: list[dict],
    relations: list[dict],
    config,
    skill_doc: str | None,
) -> list[dict]:
    system_parts = [
        "你是一个通用智能体，具备理解和逻辑推理的强大能力。",
        "你是一个能力很强但绝对服从命令的员工，必须严格遵循技能文档执行。",
        "除技能文档明确要求外，不要擅自添加规则或更改输出格式。",
    ]
    if skill_doc:
        system_parts.append("以下是技能说明，请遵循：\\n" + skill_doc)

    user_payload = {
        "properties": [
            {
                "iri": prop.iri,
                "label": prop.label,
                "local_name": prop.local_name,
                "domains": [
                    {"iri": item.iri, "label": item.label, "local_name": item.local_name}
                    for item in prop.domains
                ],
                "ranges": [
                    {"iri": item.iri, "label": item.label, "local_name": item.local_name}
                    for item in prop.ranges
                ],
            }
            for prop in properties
        ],
        "tables": tables,
        "relations": relations,
        "candidates": [
            {
                "table_name": candidate.table_name,
                "field": candidate.field,
                "sample_values": candidate.samples[:3],
            }
            for candidate in candidates
        ],
    }
    payload_preview = json.dumps(user_payload, ensure_ascii=False)
    if len(payload_preview) > 1600:
        payload_preview = payload_preview[:1600] + "...(truncated)"
    logger.info(
        "LLM match request: model=%s properties=%d tables=%d candidates=%d relations=%d preview=%s",
        config.model_name,
        len(properties),
        len(tables),
        len(candidates),
        len(relations),
        payload_preview,
    )

    payload = {
        "model": config.model_name,
        "messages": [
            {"role": "system", "content": "\\n".join(system_parts)},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "temperature": 0.2,
    }

    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }
    url = config.base_url.rstrip("/") + "/chat/completions"
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        parsed = _extract_json_response(content)
        matches = parsed.get("matches", []) if isinstance(parsed, dict) else parsed
    except Exception:
        logger.exception("LLM match request failed")
        raise

    if not isinstance(matches, list):
        raise ValueError("Invalid LLM response format")
    logger.info("LLM match response items: %d", len(matches))
    return matches


def match_properties(
    properties: list[PropertyItem],
    candidates: list[FieldCandidate],
    tables: list[dict],
    relations: list[dict],
    threshold: float,
    skill_doc: str | None,
    config,
) -> list[MatchItem]:
    logger.info(
        "Match start: properties=%d candidates=%d tables=%d relations=%d threshold=%.2f",
        len(properties),
        len(candidates),
        len(tables),
        len(relations),
        threshold,
    )
    total_batches = (len(properties) + LLM_BATCH_SIZE - 1) // LLM_BATCH_SIZE
    response_map: dict[str, dict] = {}
    for index in range(total_batches):
        batch = properties[index * LLM_BATCH_SIZE : (index + 1) * LLM_BATCH_SIZE]
        logger.info(
            "Match batch %d/%d: batch_properties=%d",
            index + 1,
            total_batches,
            len(batch),
        )
        response = _llm_match_properties(batch, candidates, tables, relations, config, skill_doc)
        for item in response:
            property_iri = item.get("property_iri")
            if property_iri:
                response_map[property_iri] = item

    results: list[MatchItem] = []
    for prop in properties:
        item = response_map.get(prop.iri)
        reason = item.get("reason") if item else None
        llm_confidence = _extract_llm_confidence(item)
        explicit_null = (
            item is not None and item.get("table_name") is None and item.get("field") is None
        )
        candidate = None
        if item and not explicit_null:
            candidate = _candidate_from_response(item, candidates)
        if candidate:
            score = _score_candidate(prop, candidate)
        elif explicit_null:
            score = llm_confidence or 0.0
        elif item is not None:
            score = llm_confidence or 0.0
        else:
            scoped = _select_candidates_for_property(prop, candidates, tables)
            best = _best_candidate(prop, scoped)
            candidate = best[0] if best else None
            score = best[1] if best else 0.0
            if candidate and not reason:
                reason = "启发式匹配"
            elif not candidate and not reason:
                reason = "未匹配"

        if llm_confidence is not None:
            score = llm_confidence

        if candidate and score >= threshold:
            results.append(
                MatchItem(
                    property_iri=prop.iri,
                    property_label=prop.label or prop.local_name,
                    table_name=candidate.table_name,
                    field=candidate.field,
                    score=round(score, 4),
                    reason=reason,
                )
            )
        else:
            results.append(
                MatchItem(
                    property_iri=prop.iri,
                    property_label=prop.label or prop.local_name,
                    table_name=None,
                    field=None,
                    score=round(score, 4) if score else None,
                    reason=reason,
                )
            )

    matched_count = sum(1 for item in results if item.table_name and item.field)
    logger.info(
        "Match complete: matched=%d unmatched=%d",
        matched_count,
        len(results) - matched_count,
    )
    return results


def _datasource_signature(datasource: dict[str, Any]) -> list[str]:
    candidates = [
        datasource.get("name") or "",
        datasource.get("table_name") or "",
        datasource.get("file_name") or "",
    ]
    return [normalize_name(item) for item in candidates if item]


def _best_datasource_for_name(name: str, datasource_map: dict[int, dict[str, Any]]) -> int | None:
    best_score = 0.0
    best_ds = None
    class_norm = normalize_name(name)
    for ds_id, ds in datasource_map.items():
        for candidate in _datasource_signature(ds):
            score = _similarity(class_norm, candidate)
            if class_norm in candidate or candidate in class_norm:
                score = max(score, 0.8)
            if score > best_score:
                best_score = score
                best_ds = ds_id
    if best_ds is None and datasource_map:
        best_ds = next(iter(datasource_map.keys()))
    return best_ds


def _resolve_datasource_id(item: dict[str, Any], datasource_map: dict[int, dict[str, Any]]) -> int | None:
    raw_id = item.get("datasource_id")
    if raw_id is not None:
        try:
            ds_id = int(raw_id)
        except (TypeError, ValueError):
            ds_id = None
        if ds_id in datasource_map:
            return ds_id

    name = item.get("datasource") or item.get("datasource_name") or ""
    if name:
        target = normalize_name(name)
        for ds_id, ds in datasource_map.items():
            for sig in _datasource_signature(ds):
                if target == sig or target in sig or sig in target:
                    return ds_id
    return None


def _assign_classes(
    class_map: dict[str, list[str]],
    mappings: list[dict[str, Any]],
    datasource_map: dict[int, dict[str, Any]],
    llm_assignments: list[dict[str, Any]] | None,
) -> dict[str, int | None]:
    class_to_ds: dict[str, int | None] = {}
    if llm_assignments:
        for item in llm_assignments:
            class_name = item.get("class")
            if class_name not in class_map:
                continue
            ds_id = _resolve_datasource_id(item, datasource_map)
            if ds_id is not None:
                class_to_ds[class_name] = ds_id

    if len(class_to_ds) < len(class_map):
        counts: dict[tuple[str, int], int] = {}
        for item in mappings:
            class_name = item.get("class")
            ds_id = item.get("datasource_id")
            if class_name in class_map and ds_id in datasource_map:
                counts[(class_name, ds_id)] = counts.get((class_name, ds_id), 0) + 1
        for class_name in class_map:
            if class_name in class_to_ds:
                continue
            candidates = [(ds_id, count) for (cls, ds_id), count in counts.items() if cls == class_name]
            if candidates:
                class_to_ds[class_name] = max(candidates, key=lambda item: item[1])[0]

    for class_name in class_map:
        if class_name in class_to_ds:
            continue
        class_to_ds[class_name] = _best_datasource_for_name(class_name, datasource_map)

    return class_to_ds


def _normalize_llm_result(
    llm_result: dict[str, Any],
    query_ontology: list[dict],
    columns: list[str],
) -> dict[str, Any]:
    class_map = _class_property_map(query_ontology)
    mappings = []

    for item in llm_result.get("mappings", []) or []:
        class_name = item.get("class")
        prop = item.get("property")
        column = item.get("column")
        if (
            not class_name
            or not prop
            or not column
            or class_name not in class_map
            or prop not in class_map.get(class_name, [])
            or column not in columns
        ):
            continue
        mappings.append(
            {
                "class": class_name,
                "property": prop,
                "column": column,
                "score": item.get("score"),
                "reason": item.get("reason", ""),
            }
        )

    if not mappings and llm_result.get("classes"):
        for cls in llm_result.get("classes", []):
            class_name = cls.get("class")
            for prop in cls.get("properties", []):
                prop_name = prop.get("name")
                for match in prop.get("matches", []) or []:
                    column = match.get("column") if isinstance(match, dict) else match
                    if (
                        class_name
                        and prop_name
                        and column
                        and class_name in class_map
                        and prop_name in class_map.get(class_name, [])
                        and column in columns
                    ):
                        mappings.append(
                            {
                                "class": class_name,
                                "property": prop_name,
                                "column": column,
                                "score": match.get("score") if isinstance(match, dict) else None,
                                "reason": match.get("reason", "") if isinstance(match, dict) else "",
                            }
                        )

    class_entries = []
    for class_name, props in class_map.items():
        prop_entries = []
        for prop in props:
            matches = [item for item in mappings if item["class"] == class_name and item["property"] == prop]
            prop_entries.append(
                {
                    "name": prop,
                    "matches": [
                        {
                            "column": match["column"],
                            "score": match.get("score"),
                            "reason": match.get("reason", ""),
                        }
                        for match in matches
                    ],
                }
            )
        class_entries.append({"class": class_name, "properties": prop_entries})

    all_props = {prop for props in class_map.values() for prop in props}
    matched_props = {item["property"] for item in mappings}
    unmatched_props = sorted(all_props - matched_props)

    matched_columns = {item["column"] for item in mappings}
    unmatched_columns = [col for col in columns if col not in matched_columns]

    default_class = next(iter(class_map.keys()), "Entity")
    return {
        "version": "r2rml-match-v1",
        "class": llm_result.get("class", default_class),
        "groups": llm_result.get("groups", []),
        "classes": class_entries,
        "mappings": mappings,
        "unmatched_properties": llm_result.get("unmatched_properties", unmatched_props),
        "unmatched_columns": llm_result.get("unmatched_columns", unmatched_columns),
    }


def _normalize_multi_llm_result(
    llm_result: dict[str, Any],
    query_ontology: list[dict],
    datasources: list[dict[str, Any]],
) -> dict[int, dict[str, Any]]:
    class_map = _class_property_map(query_ontology)
    datasource_map = {int(item["id"]): item for item in datasources}
    mappings: list[dict[str, Any]] = []

    for item in llm_result.get("mappings", []) or []:
        class_name = item.get("class")
        prop = item.get("property")
        column = item.get("column")
        ds_id = _resolve_datasource_id(item, datasource_map)
        if not class_name or not prop or not column or ds_id is None:
            continue
        columns = datasource_map[ds_id].get("columns", [])
        if class_name not in class_map or prop not in class_map.get(class_name, []) or column not in columns:
            continue
        mappings.append(
            {
                "class": class_name,
                "property": prop,
                "column": column,
                "score": item.get("score"),
                "reason": item.get("reason", ""),
                "datasource_id": ds_id,
            }
        )

    best_mapping: dict[tuple[str, str], dict[str, Any]] = {}
    for item in mappings:
        key = (item["class"], item["property"])
        score = item.get("score")
        current = best_mapping.get(key)
        current_score = current.get("score") if current else None
        if current is None:
            best_mapping[key] = item
        else:
            if score is not None and (current_score is None or score > current_score):
                best_mapping[key] = item
    mappings = list(best_mapping.values())

    class_assignments = llm_result.get("class_assignments") or []
    class_to_ds = _assign_classes(class_map, mappings, datasource_map, class_assignments)

    mapping_by_ds: dict[int, dict[str, Any]] = {}
    for ds_id, ds in datasource_map.items():
        assigned_classes = [
            class_name for class_name, assigned_id in class_to_ds.items() if assigned_id == ds_id
        ]
        class_entries = []
        used_columns = set()
        unmatched_props = []

        for class_name in assigned_classes:
            props = class_map.get(class_name, [])
            prop_entries = []
            for prop in props:
                matches = [
                    item
                    for item in mappings
                    if item["class"] == class_name
                    and item["property"] == prop
                    and item["datasource_id"] == ds_id
                ]
                for match in matches:
                    used_columns.add(match["column"])
                if not matches:
                    unmatched_props.append(prop)
                prop_entries.append(
                    {
                        "name": prop,
                        "matches": [
                            {
                                "column": match["column"],
                                "score": match.get("score"),
                                "reason": match.get("reason", ""),
                            }
                            for match in matches
                        ],
                    }
                )
            class_entries.append({"class": class_name, "properties": prop_entries})

        unmatched_columns = [col for col in ds.get("columns", []) if col not in used_columns]
        mappings_for_ds = [item for item in mappings if item["datasource_id"] == ds_id]
        default_class = assigned_classes[0] if assigned_classes else "Entity"

        mapping_by_ds[ds_id] = {
            "version": "r2rml-match-v2",
            "class": default_class,
            "datasource_id": ds_id,
            "datasource_name": ds.get("name", ""),
            "table_name": ds.get("table_name", ""),
            "file_name": ds.get("file_name", ""),
            "groups": llm_result.get("groups", []),
            "classes": class_entries,
            "mappings": mappings_for_ds,
            "unmatched_properties": unmatched_props,
            "unmatched_columns": unmatched_columns,
        }

    return mapping_by_ds


def _normalize_class_llm_result(
    llm_result: dict[str, Any],
    class_name: str,
    properties: list[str],
    datasource_map: dict[int, dict[str, Any]],
) -> tuple[int, list[dict[str, Any]], list[str]]:
    ds_id = _resolve_datasource_id(llm_result, datasource_map)
    if ds_id is None:
        ds_id = _best_datasource_for_name(class_name, datasource_map)
    if ds_id is None:
        raise ValueError("No datasource available")

    columns = datasource_map[ds_id].get("columns", [])
    mappings = []
    for item in llm_result.get("mappings", []) or []:
        prop = item.get("property")
        column = item.get("column")
        if not prop or not column:
            continue
        if prop not in properties or column not in columns:
            continue
        mappings.append(
            {
                "class": class_name,
                "property": prop,
                "column": column,
                "score": item.get("score"),
                "reason": item.get("reason", ""),
                "datasource_id": ds_id,
            }
        )

    best_mapping: dict[str, dict[str, Any]] = {}
    for item in mappings:
        key = item["property"]
        score = item.get("score")
        current = best_mapping.get(key)
        current_score = current.get("score") if current else None
        if current is None:
            best_mapping[key] = item
        else:
            if score is not None and (current_score is None or score > current_score):
                best_mapping[key] = item
    mappings = list(best_mapping.values())

    matched_props = {item["property"] for item in mappings}
    unmatched_props = [prop for prop in properties if prop not in matched_props]

    return ds_id, mappings, unmatched_props


def auto_match_properties_llm(
    query_ontology: list[dict],
    columns: list[str],
    datasource,
    config,
) -> dict[str, Any]:
    system_prompt = (
        "你是语义映射助手，负责生成 R2RML 风格的字段匹配结果。\n"
        "严格按两轮匹配规则：先分群，再群内匹配。\n"
        "匹配时先把类名/字段名翻译为英文用于语义对齐，但输出保留原始名称。\n"
        "总原则：以本体属性为锚，用表/文件字段匹配本体属性。\n"
        "只匹配 DatatypeProperty。\n"
        "只输出 JSON，不要包含任何解释性文字。\n"
    )
    user_payload = {
        "ontology": query_ontology,
        "datasource": {
            "name": getattr(datasource, "name", ""),
            "type": getattr(datasource, "type", ""),
            "table_name": getattr(datasource, "table_name", ""),
            "file_name": Path(getattr(datasource, "file_path", "")).name
            if getattr(datasource, "file_path", "")
            else "",
        },
        "columns": columns,
        "output_schema": {
            "groups": [
                {
                    "name": "group name",
                    "classes": ["class name"],
                    "properties": ["property name"],
                    "columns": ["column name"],
                    "notes": "why grouped",
                }
            ],
            "classes": [
                {
                    "class": "class name",
                    "properties": [
                        {
                            "name": "property name",
                            "matches": [
                                {"column": "column name", "score": 0.9, "reason": "synonym"}
                            ],
                        }
                    ],
                }
            ],
            "mappings": [
                {
                    "class": "class name",
                    "property": "property name",
                    "column": "column name",
                    "score": 0.9,
                    "reason": "synonym",
                }
            ],
            "unmatched_properties": [],
            "unmatched_columns": [],
        },
        "rules": [
            "分群规则：共同名字/前缀/同类归群；表名/文件名是群名子串或近义词则字段归群。",
            "群内优先匹配；子串优先；语义相近同义词/近义词匹配；最后补漏。",
        ],
    }
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    data = _chat_completion(messages, config)
    content = data["choices"][0]["message"]["content"]
    payload = _extract_json(content)
    result = json.loads(payload)
    return _normalize_llm_result(result, query_ontology, columns)


def auto_match_properties_llm_multi(
    query_ontology: list[dict],
    datasources: list[dict[str, Any]],
    config,
) -> dict[int, dict[str, Any]]:
    system_prompt = (
        "你是语义映射助手，负责生成 R2RML 风格的字段匹配结果。\n"
        "这是多数据源匹配：每个本体类只归属一个数据源。\n"
        "严格按两轮匹配规则：先分群，再群内匹配。\n"
        "匹配时先把类名/字段名翻译为英文用于语义对齐，但输出保留原始名称。\n"
        "总原则：以本体属性为锚，用表/文件字段匹配本体属性。\n"
        "只匹配 DatatypeProperty。\n"
        "每个 class.property 只能匹配一个数据源字段。\n"
        "只输出 JSON，不要包含任何解释性文字。\n"
    )
    user_payload = {
        "ontology": query_ontology,
        "datasources": datasources,
        "output_schema": {
            "class_assignments": [
                {"class": "class name", "datasource_id": 1, "reason": "name contains"}
            ],
            "mappings": [
                {
                    "class": "class name",
                    "property": "property name",
                    "column": "column name",
                    "datasource_id": 1,
                    "score": 0.9,
                    "reason": "synonym",
                }
            ],
        },
        "rules": [
            "分群规则：共同名字/前缀/同类归群；表名/文件名是群名子串或近义词则字段归群。",
            "群内优先匹配；子串优先；语义相近同义词/近义词匹配；最后补漏。",
        ],
    }
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    data = _chat_completion(messages, config)
    content = data["choices"][0]["message"]["content"]
    payload = _extract_json(content)
    result = json.loads(payload)
    return _normalize_multi_llm_result(result, query_ontology, datasources)


def auto_match_properties_llm_by_class(
    query_ontology: list[dict],
    datasources: list[dict[str, Any]],
    config,
    skill_doc: str | None = None,
    threshold: float = DEFAULT_MATCH_THRESHOLD,
) -> dict[int, dict[str, Any]]:
    properties_by_class = _build_property_items_by_class(query_ontology)
    datasource_map = {int(item["id"]): item for item in datasources}
    tables = build_tables_from_payloads(datasources)
    table_summary = _build_table_summary(tables)
    relations = _infer_relations(table_summary)
    candidates = _build_candidates(tables)
    table_name_to_ds = {table["name"]: table.get("datasource_id") for table in tables}
    valid_tables = set(table_name_to_ds.keys())
    logger.info(
        "Auto-match pipeline: classes=%d datasources=%d tables=%d candidates=%d relations=%d skill_doc=%s",
        len(properties_by_class),
        len(datasource_map),
        len(tables),
        len(candidates),
        len(relations),
        "yes" if skill_doc else "no",
    )

    mapping_by_ds: dict[int, dict[str, Any]] = {}
    used_columns: dict[int, set[str]] = {ds_id: set() for ds_id in datasource_map}

    for ds_id, ds in datasource_map.items():
        mapping_by_ds[ds_id] = {
            "version": "r2rml-match-v3",
            "class": "Entity",
            "datasource_id": ds_id,
            "datasource_name": ds.get("name", ""),
            "table_name": ds.get("table_name", ""),
            "file_name": ds.get("file_name", ""),
            "groups": [],
            "classes": [],
            "mappings": [],
            "unmatched_properties": [],
            "unmatched_columns": [],
        }

    for class_name, properties in properties_by_class.items():
        logger.info("Class match start: class=%s properties=%d", class_name, len(properties))
        try:
            matches = match_properties(
                properties,
                candidates,
                table_summary,
                relations,
                threshold,
                skill_doc,
                config,
            )
        except Exception as exc:
            raise ValueError(f"class {class_name} matching failed: {exc}") from exc

        table_scores: dict[str, float] = {}
        for match in matches:
            if match.table_name and match.field and match.table_name in valid_tables:
                table_scores[match.table_name] = table_scores.get(match.table_name, 0.0) + (
                    match.score or 0.0
                )

        primary_table = max(table_scores, key=table_scores.get) if table_scores else None
        primary_ds = table_name_to_ds.get(primary_table) if primary_table else None
        if primary_ds is None:
            primary_ds = _best_datasource_for_name(class_name, datasource_map)
        if primary_ds is None:
            logger.warning("No datasource resolved for class %s", class_name)
            continue
        logger.info(
            "Class primary target: class=%s table=%s datasource_id=%s table_score=%.3f",
            class_name,
            primary_table,
            primary_ds,
            table_scores.get(primary_table, 0.0) if primary_table else 0.0,
        )

        mapping_json = mapping_by_ds[primary_ds]
        prop_entries = []
        matched_props = set()

        for prop in properties:
            prop_name = prop.label or prop.local_name or prop.iri
            match = next(
                (
                    item
                    for item in matches
                    if item.property_iri == prop.iri
                    and item.table_name == primary_table
                    and item.field
                ),
                None,
            )
            if match:
                matched_props.add(prop_name)
                used_columns[primary_ds].add(match.field)
                logger.info(
                    "Property matched: class=%s property=%s table=%s column=%s score=%s reason=%s",
                    class_name,
                    prop_name,
                    primary_table,
                    match.field,
                    match.score,
                    match.reason,
                )
                prop_entries.append(
                    {
                        "name": prop_name,
                        "matches": [
                            {
                                "column": match.field,
                                "score": match.score,
                                "reason": match.reason or "",
                            }
                        ],
                    }
                )
                mapping_json["mappings"].append(
                    {
                        "class": class_name,
                        "property": prop_name,
                        "column": match.field,
                        "table_name": primary_table,
                        "score": match.score,
                        "reason": match.reason or "",
                    }
                )
            else:
                logger.info("Property unmatched: class=%s property=%s", class_name, prop_name)
                prop_entries.append({"name": prop_name, "matches": []})

        mapping_json["classes"].append({"class": class_name, "properties": prop_entries})
        unmatched_props = [
            prop.label or prop.local_name or prop.iri
            for prop in properties
            if (prop.label or prop.local_name or prop.iri) not in matched_props
        ]
        mapping_json["unmatched_properties"].extend(unmatched_props)
        logger.info(
            "Class match complete: class=%s matched=%d unmatched=%d datasource_id=%s",
            class_name,
            len(matched_props),
            len(unmatched_props),
            primary_ds,
        )

    for ds_id, ds in datasource_map.items():
        mapping_json = mapping_by_ds[ds_id]
        if mapping_json["classes"]:
            mapping_json["class"] = mapping_json["classes"][0]["class"]
        mapping_json["unmatched_properties"] = sorted(set(mapping_json["unmatched_properties"]))
        mapping_json["unmatched_columns"] = [
            col for col in ds.get("columns", []) if col not in used_columns[ds_id]
        ]
        logger.info(
            "Datasource summary: datasource_id=%s classes=%d mappings=%d unmatched_props=%d unmatched_cols=%d",
            ds_id,
            len(mapping_json["classes"]),
            len(mapping_json["mappings"]),
            len(mapping_json["unmatched_properties"]),
            len(mapping_json["unmatched_columns"]),
        )

    return mapping_by_ds
