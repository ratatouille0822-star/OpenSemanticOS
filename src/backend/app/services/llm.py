from __future__ import annotations

import json
import re
from typing import Any

import requests
from sqlalchemy.orm import Session

from ..config import settings
from ..models import LLMConfig


def get_llm_config(db: Session) -> LLMConfig | None:
    return db.query(LLMConfig).order_by(LLMConfig.id.desc()).first()


def _chat_completion(messages: list[dict[str, str]], config: LLMConfig) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.model_name,
        "messages": messages,
        "temperature": 0.2,
    }
    resp = requests.post(f"{config.base_url}/chat/completions", headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()


def nl_to_dsl(nl: str, query_ontology: list[dict], config: LLMConfig | None) -> dict[str, Any]:
    if not config or not config.api_key:
        return {
            "targetClass": "设备",
            "select": ["设备名称", "压力值"],
            "filters": [{"property": "压力值", "op": ">", "value": 7, "valueType": "number"}],
            "limit": 100,
            "offset": 0,
        }

    system_prompt = (
        "你是语义查询系统的 DSL 生成器。\n"
        "只输出 JSON，不要包含任何解释性文字。\n"
        "必须遵循以下 DSL schema 字段：targetClass, select, filters, groupBy, aggregations, orderBy, limit, offset。\n"
        "filters 中的 op 仅允许 = != > >= < <= in between like。\n"
        "limit 必须 <= 100。\n"
    )
    user_prompt = {
        "query_ontology": query_ontology,
        "question": nl,
    }
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_prompt, ensure_ascii=False)},
    ]
    data = _chat_completion(messages, config)
    content = data["choices"][0]["message"]["content"]
    payload = _extract_json(content)
    return json.loads(payload)


def _extract_json(content: str) -> str:
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if match:
        return match.group(0)
    return content.strip()
