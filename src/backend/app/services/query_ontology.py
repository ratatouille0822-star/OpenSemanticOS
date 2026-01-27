from __future__ import annotations

from rdflib import Graph, RDF, RDFS, OWL, URIRef
from rdflib.namespace import SKOS


def _local_name(uri: URIRef) -> str:
    value = str(uri)
    if "#" in value:
        return value.split("#")[-1]
    return value.rsplit("/", 1)[-1]


def _label(graph: Graph, uri: URIRef) -> str | None:
    label = graph.value(uri, RDFS.label)
    if label is None:
        label = graph.value(uri, SKOS.prefLabel)
    if label is None:
        label = graph.value(uri, SKOS.definition)
    return str(label) if label else None


def extract_query_ontology(path: str) -> list[dict]:
    graph = Graph()
    graph.parse(path)

    classes: dict[str, dict] = {}

    for cls in graph.subjects(RDF.type, OWL.Class):
        if cls == OWL.Thing:
            continue
        if isinstance(cls, URIRef):
            classes[str(cls)] = {
                "class": _local_name(cls),
                "label": _label(graph, cls) or _local_name(cls),
                "description": str(graph.value(cls, SKOS.definition) or ""),
                "properties": [],
            }

    for cls in graph.subjects(RDF.type, RDFS.Class):
        if cls == OWL.Thing:
            continue
        if isinstance(cls, URIRef) and str(cls) not in classes:
            classes[str(cls)] = {
                "class": _local_name(cls),
                "label": _label(graph, cls) or _local_name(cls),
                "description": str(graph.value(cls, SKOS.definition) or ""),
                "properties": [],
            }

    for prop_type in (OWL.DatatypeProperty, OWL.ObjectProperty):
        for prop in graph.subjects(RDF.type, prop_type):
            if not isinstance(prop, URIRef):
                continue
            domain = graph.value(prop, RDFS.domain)
            prop_item = {
                "name": _label(graph, prop) or _local_name(prop),
                "type": "DatatypeProperty" if prop_type == OWL.DatatypeProperty else "ObjectProperty",
                "range": _local_name(graph.value(prop, RDFS.range)) if graph.value(prop, RDFS.range) else None,
            }
            if domain and isinstance(domain, URIRef) and str(domain) in classes:
                classes[str(domain)]["properties"].append(prop_item)
            else:
                for item in classes.values():
                    item["properties"].append(prop_item)

    return list(classes.values())


def build_tbox_graph(query_ontology: list[dict]) -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    def add_node(node_id: str, name: str, node_type: str) -> None:
        if node_id not in nodes:
            nodes[node_id] = {"id": node_id, "name": name, "type": node_type}

    for item in query_ontology or []:
        class_name = item.get("class") or item.get("label") or "Class"
        class_id = f"class:{class_name}"
        add_node(class_id, class_name, "Class")

        for prop in item.get("properties", []) or []:
            prop_name = prop.get("name") or "property"
            prop_type = prop.get("type") or "DatatypeProperty"
            if prop_type == "DatatypeProperty":
                prop_id = f"prop:{prop_name}"
                add_node(prop_id, prop_name, "DatatypeProperty")
                edges.append(
                    {
                        "id": f"edge:{class_id}:{prop_id}",
                        "source": class_id,
                        "target": prop_id,
                        "label": prop_name,
                        "type": "DatatypeProperty",
                    }
                )
            else:
                range_name = prop.get("range") or "Class"
                range_id = f"class:{range_name}"
                add_node(range_id, range_name, "Class")
                edges.append(
                    {
                        "id": f"edge:{class_id}:{range_id}:{prop_name}",
                        "source": class_id,
                        "target": range_id,
                        "label": prop_name,
                        "type": "ObjectProperty",
                    }
                )

    return {"nodes": list(nodes.values()), "edges": edges}
