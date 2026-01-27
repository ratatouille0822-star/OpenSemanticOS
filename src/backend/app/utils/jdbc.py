from __future__ import annotations

import re


POSTGRES_PATTERN = re.compile(r"^jdbc:postgresql://(?P<host>[^:/]+)(:(?P<port>\d+))?/(?P<db>[^?]+)")


def jdbc_to_sqlalchemy(jdbc_url: str, user: str, password: str) -> str:
    match = POSTGRES_PATTERN.match(jdbc_url)
    if match:
        host = match.group("host")
        port = match.group("port") or "5432"
        db = match.group("db")
        return f"postgresql://{user}:{password}@{host}:{port}/{db}"
    raise ValueError("Unsupported JDBC URL")
