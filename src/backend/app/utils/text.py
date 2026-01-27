from __future__ import annotations

import re


def normalize_name(name: str) -> str:
    normalized = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", "", name.strip().lower())
    return normalized


def safe_var(name: str) -> str:
    base = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip())
    if not base or base[0].isdigit():
        base = f"v_{base}"
    return base
