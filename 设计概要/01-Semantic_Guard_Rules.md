# Semantic Guard 规则清单（给 LLM 的查询安全护栏）

## 目的

防止大模型生成： - 高代价查询 - 非法语义查询 - 越权访问 - 不可控 SPARQL

Semantic Guard 位于 **LLM/Skill 与 Ontop 之间**。

------------------------------------------------------------------------

## 1. 类与属性白名单

-   只允许 Query Ontology 中暴露的类与属性
-   禁止使用 owl:Thing、rdf:\* 等泛化概念

## 2. 关系跳数限制

-   默认最大 2 跳 object property
-   禁止可变长度路径（property path `* + ?`）

## 3. 结果规模限制

-   默认 `LIMIT <= 100`
-   禁止无 LIMIT 的 SELECT

## 4. 聚合限制

-   允许：COUNT / SUM / AVG
-   禁止：复杂子查询嵌套

## 5. 时间与数值过滤

-   必须带 WHERE/FILTER
-   禁止全表扫描式查询

## 6. 黑名单示例

-   SERVICE
-   GRAPH
-   OPTIONAL + 大范围 join

------------------------------------------------------------------------

## 实施建议

-   Guard 在 DSL 层校验
-   不直接校验 SPARQL 文本
