# Query Ontology 自动生成方案

## 目标

从完整 TBox 中提炼一份 **给 LLM 使用的最小可查询语义接口**。

------------------------------------------------------------------------

## 1. 输入

-   OWL / RDF / TTL 本体文件

## 2. 抽取内容

-   owl:Class
-   DatatypeProperty / ObjectProperty
-   rdfs:label
-   skos:definition
-   domain / range

## 3. 过滤规则

-   排除匿名类
-   排除 owl:Thing
-   排除内部系统类

## 4. 输出结构（JSON 示例）

``` json
{
  "class": "设备",
  "properties": ["压力值", "安全范围"],
  "description": "工业设备实例"
}
```

------------------------------------------------------------------------

## 5. 使用方式

-   作为 Prompt Context
-   作为 Semantic Guard 白名单
