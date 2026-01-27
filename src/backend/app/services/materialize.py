from __future__ import annotations

from pathlib import Path

import pandas as pd
from rdflib import Graph, Literal, Namespace, RDF
from sqlalchemy import create_engine

from ..utils.jdbc import jdbc_to_sqlalchemy


def _load_dataframe(datasource) -> pd.DataFrame:
    if datasource.type == "file" and datasource.file_path:
        if datasource.file_path.endswith(".csv"):
            return pd.read_csv(datasource.file_path)
        return pd.read_excel(datasource.file_path)
    if datasource.type == "jdbc" and datasource.jdbc_url and datasource.jdbc_user:
        sqlalchemy_url = jdbc_to_sqlalchemy(
            datasource.jdbc_url, datasource.jdbc_user, datasource.jdbc_password or ""
        )
        engine = create_engine(sqlalchemy_url)
        table = datasource.table_name or ""
        return pd.read_sql_table(table, engine)
    raise ValueError("Unsupported datasource")


def materialize_rdf(mapping_json: dict, datasource, output_path: str) -> str:
    df = _load_dataframe(datasource)
    ns = Namespace("http://example.com/ontology#")
    graph = Graph()
    class_name = mapping_json.get("class", "Entity")

    for idx, row in df.iterrows():
        subject = Namespace("http://example.com/resource/")[f"{class_name}/{idx}"]
        graph.add((subject, RDF.type, ns[class_name]))
        for item in mapping_json.get("mappings", []):
            column = item.get("column")
            prop = item.get("property")
            if column and prop and column in row:
                value = row[column]
                if pd.isna(value):
                    continue
                graph.add((subject, ns[prop], Literal(value)))

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=str(output), format="turtle")
    return str(output)
