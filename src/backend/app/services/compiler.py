from __future__ import annotations

from ..utils.text import safe_var


PREFIX = "PREFIX : <http://example.com/ontology#>\n"


def _value_literal(value):
    if isinstance(value, str):
        return f"\"{value}\""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def compile_dsl(dsl) -> str:
    select_vars = []
    bindings = []
    used_props = set()

    if dsl.select:
        select_vars.append("?s")
        for prop in dsl.select:
            var = safe_var(prop)
            select_vars.append(f"?{var}")
            bindings.append((prop, var))
            used_props.add(prop)

    for group_prop in dsl.groupBy:
        var = safe_var(group_prop)
        if group_prop not in used_props:
            bindings.append((group_prop, var))
            used_props.add(group_prop)
        if f"?{var}" not in select_vars:
            select_vars.append(f"?{var}")

    for agg in dsl.aggregations:
        var = safe_var(agg.property)
        if agg.property not in used_props:
            bindings.append((agg.property, var))
            used_props.add(agg.property)
        alias = safe_var(agg.alias)
        select_vars.append(f"({agg.op}(?{var}) AS ?{alias})")

    for filt in dsl.filters:
        if filt.property not in used_props:
            var = safe_var(filt.property)
            bindings.append((filt.property, var))
            used_props.add(filt.property)

    for order in dsl.orderBy:
        if order.property not in used_props:
            var = safe_var(order.property)
            bindings.append((order.property, var))
            used_props.add(order.property)

    if not select_vars:
        select_vars.append("?s")

    lines = ["SELECT " + " ".join(select_vars) + " WHERE {"]
    if bindings:
        lines.append("  ?s a :%s ;" % dsl.targetClass)
        for idx, (prop, var) in enumerate(bindings):
            suffix = ";" if idx < len(bindings) - 1 else "."
            lines.append(f"     :{prop} ?{var} {suffix}")
    else:
        lines.append("  ?s a :%s ." % dsl.targetClass)

    for filt in dsl.filters:
        var = safe_var(filt.property)
        literal = _value_literal(filt.value)
        if filt.op == "like":
            lines.append(f"  FILTER(CONTAINS(LCASE(STR(?{var})), LCASE({literal})))")
        elif filt.op == "between" and isinstance(filt.value, list) and len(filt.value) == 2:
            lower = _value_literal(filt.value[0])
            upper = _value_literal(filt.value[1])
            lines.append(f"  FILTER(?{var} >= {lower} && ?{var} <= {upper})")
        elif filt.op == "in" and isinstance(filt.value, list):
            items = ", ".join(_value_literal(v) for v in filt.value)
            lines.append(f"  FILTER(?{var} IN ({items}))")
        else:
            lines.append(f"  FILTER(?{var} {filt.op} {literal})")

    lines.append("}")

    if dsl.groupBy:
        group_vars = [f"?{safe_var(prop)}" for prop in dsl.groupBy]
        lines.append("GROUP BY " + " ".join(group_vars))

    if dsl.orderBy:
        order_parts = []
        for order in dsl.orderBy:
            var = safe_var(order.property)
            direction = order.direction.lower()
            order_parts.append(f"{direction}(?{var})")
        lines.append("ORDER BY " + " ".join(order_parts))

    lines.append(f"LIMIT {dsl.limit}")
    if dsl.offset:
        lines.append(f"OFFSET {dsl.offset}")

    return PREFIX + "\n".join(lines)
