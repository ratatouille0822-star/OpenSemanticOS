from __future__ import annotations

from typing import Any

import requests

from ..config import settings


def execute_sparql(sparql: str, ontop_url: str | None = None) -> tuple[list[str], list[list[Any]]]:
    url = ontop_url or settings.ontop_url
    headers = {"Accept": "application/sparql-results+json"}
    resp = requests.post(url, data={"query": sparql}, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    vars_ = data.get("head", {}).get("vars", [])
    rows = []
    for item in data.get("results", {}).get("bindings", []):
        row = [item.get(var, {}).get("value") for var in vars_]
        rows.append(row)
    return vars_, rows
