from __future__ import annotations

from typing import Iterable

from ..schemas import GuardError


MAX_LIMIT = 100


def _whitelist(query_ontology: list[dict]) -> set[str]:
    names = set()
    for cls in query_ontology:
        names.add(cls.get("class", ""))
        for prop in cls.get("properties", []):
            if prop.get("name"):
                names.add(prop["name"])
    return {name for name in names if name}


def validate_dsl(dsl, query_ontology: list[dict]) -> GuardError | None:
    whitelist = _whitelist(query_ontology)
    if dsl.targetClass not in whitelist:
        return GuardError(code="GUARD_NOT_IN_WHITELIST", message="类不在白名单")

    def check_props(props: Iterable[str]) -> GuardError | None:
        for prop in props:
            if prop not in whitelist:
                return GuardError(code="GUARD_NOT_IN_WHITELIST", message="属性不在白名单", details={"property": prop})
        return None

    error = check_props(dsl.select)
    if error:
        return error

    filter_props = [item.property for item in dsl.filters]
    error = check_props(filter_props)
    if error:
        return error

    error = check_props(dsl.groupBy)
    if error:
        return error

    order_props = [item.property for item in dsl.orderBy]
    error = check_props(order_props)
    if error:
        return error

    agg_props = [item.property for item in dsl.aggregations]
    error = check_props(agg_props)
    if error:
        return error

    if dsl.limit is None or dsl.limit <= 0 or dsl.limit > MAX_LIMIT:
        return GuardError(code="GUARD_MISSING_LIMIT", message="LIMIT 超过默认上限", details={"limit": dsl.limit})

    if not dsl.filters:
        return GuardError(code="GUARD_MISSING_FILTER", message="缺少过滤条件")

    for agg in dsl.aggregations:
        if agg.op not in {"COUNT", "SUM", "AVG"}:
            return GuardError(code="GUARD_FORBIDDEN_AGG", message="不允许的聚合", details={"op": agg.op})

    return None
