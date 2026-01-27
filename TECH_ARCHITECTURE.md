# 技术架构文档：语义查询操作系统

## 1. 总体目标
- 提供面向业务用户的自然语言数据查询能力。
- 通过 DSL 与 Semantic Guard 保证查询可控、可审计。
- 支持长模式（虚拟化查询）与短模式（物化问答）两条链路。

## 2. 模块拆分
### 2.1 前端（React）
- 登录与权限入口。
- 工程页：本体/数据源上传、匹配结果与对话区。
- 管理后台：用户/权限/敏感词/LLM 配置与服务监控。
- SPARQL 展示：仅查看，编辑需管理员开关。
- JDBC 掩码展示：前端遮蔽敏感字段。

### 2.2 后端总控（Python）
- 作为业务编排层，提供统一 API 与权限校验。
- 调度 Ontop、LLM、缓存与存储服务。

### 2.3 网关（Gateway）
- 认证鉴权与权限控制。
- 查询成本控制与违规拦截。
- 对接 Semantic Guard 与 DSL 编译。

### 2.4 LLM 服务
- NL -> DSL 生成。
- 支持连通性测试。
- 提示词注入 Query Ontology 与约束。

### 2.5 Semantic Guard
- DSL 层校验：白名单、跳数限制、LIMIT 要求、聚合限制等。
- 拦截高风险或越权查询。

### 2.6 DSL 编译器
- DSL -> SPARQL 转换。
- 统一生成模板，保证可审计性。

### 2.7 Ontology Service
- 管理 TBox 文件上传与版本。
- 抽取 Query Ontology，提供给 LLM 与 Guard。

### 2.8 Mapping Service
- 负责本体与数据源字段的匹配策略。
- 产出可供 Ontop 使用的映射配置。

### 2.9 OBDA 引擎（Ontop）
- SPARQL -> SQL 转换与执行。
- 生成虚拟 ABOX 并支持推理。

### 2.10 物化推理服务（短模式）
- 将数据与推理结果输出为 RDF 文件。
- 支持本地文件问答。

### 2.11 缓存（可选）
- ABOX 缓存到图数据库（Neo4j）。
- 支持定时刷新与手动刷新。

## 3. 关键数据对象
- TBox：OWL/RDF/TTL。
- Query Ontology：最小可查询语义接口（JSON）。
- Mapping：本体属性与数据源字段映射。
- DSL：结构化查询中间表达。
- SPARQL：由 DSL 编译生成。
- RDF 物化文件：短模式产物。

## 4. 关键流程
### 4.1 通用查询链路
1. 前端提交 NL 查询。
2. LLM 生成 DSL。
3. Semantic Guard 校验。
4. DSL 编译为 SPARQL。
5. Ontop 执行并返回结果。
6. LLM 输出自然语言解释。

### 4.2 长模式链路
1. 上传 TBox 与数据源。
2. 生成 Mapping，启动 Ontop。
3. NL -> DSL -> Guard -> SPARQL。
4. 结果与 SPARQL 展示。

### 4.3 短模式链路
1. 上传 TBox 与数据源。
2. 生成 Mapping。
3. 物化推理输出 RDF。
4. 基于 RDF 的问答链路。

## 5. 模块接口（建议）
- `POST /api/ontology/upload`
- `POST /api/datasource/upload`
- `POST /api/mapping/auto-match`
- `POST /api/query/nl-to-dsl`
- `POST /api/query/guard`
- `POST /api/query/compile`
- `POST /api/query/execute`
- `POST /api/materialize`
- `GET /api/admin/health`

## 6. 安全与审计
- 认证鉴权与角色权限控制。
- Guard 在 DSL 层强约束，禁止高成本或越权查询。
- 查询全链路记录：NL、DSL、SPARQL、SQL、结果摘要。
- JDBC 明文存储由权限控制保护，前端掩码展示。

## 7. 运行与部署
- 前后端分离部署。
- Ontop 作为独立服务运行。
- Neo4j 可选部署。
- 项目内虚拟环境管理依赖。

## 8. 非功能性要求
- 可扩展性：Ontology/Mapping/Guard/Skill 可独立迭代。
- 可观测性：服务心跳、请求链路与错误日志。
- 性能：缓存启用条件与刷新策略可配置。

## 9. 接口与数据结构
### 9.1 DSL Schema（JSON）
```json
{
  "targetClass": "设备",
  "select": ["设备名称", "压力值"],
  "filters": [
    {"property": "压力值", "op": ">", "value": 7, "valueType": "number"}
  ],
  "groupBy": ["设备类型"],
  "aggregations": [
    {"op": "COUNT", "property": "设备ID", "as": "设备数量"}
  ],
  "orderBy": [{"property": "压力值", "direction": "desc"}],
  "limit": 100,
  "offset": 0
}
```
- `op` 允许：`= != > >= < <= in between like`
- `valueType` 允许：`number`、`string`、`date`、`enum`

### 9.2 Query Ontology Schema（JSON）
```json
[
  {
    "class": "设备",
    "label": "设备",
    "description": "工业设备实例",
    "properties": [
      {"name": "压力值", "type": "DatatypeProperty", "range": "xsd:decimal"},
      {"name": "属于", "type": "ObjectProperty", "range": "系统"}
    ]
  }
]
```

### 9.3 Guard 错误码（示例）
- `GUARD_NOT_IN_WHITELIST`：类或属性不在 Query Ontology 白名单。
- `GUARD_TOO_MANY_HOPS`：关系跳数超限。
- `GUARD_MISSING_LIMIT`：缺少 LIMIT 或超限。
- `GUARD_FORBIDDEN_PATH`：使用了 property path。
- `GUARD_FORBIDDEN_AGG`：不允许的聚合或子查询。
- `GUARD_MISSING_FILTER`：缺少 WHERE/FILTER。
- `GUARD_BLACKLISTED_KEYWORD`：命中黑名单关键字。

### 9.4 接口说明（关键字段）
- `POST /api/auth/login`：登录，返回 JWT。
- `GET /api/auth/me`：获取当前用户信息。
- `POST /api/auth/users`：管理员创建用户。
- `POST /api/projects`：创建工程（长/短模式）。
- `GET /api/projects`：获取用户工程列表。
- `POST /api/ontology/upload`：上传 TBox，返回 `ontologyId` 与版本号。
- `POST /api/datasource/upload`：上传文件或 JDBC 配置，返回 `datasourceId`。
- `POST /api/mapping/auto-match`：输入 `ontologyId` 与 `datasourceId`，返回 Mapping。
- `POST /api/query/nl-to-dsl`：输入 `nl` 与上下文，返回 DSL。
- `POST /api/query/guard`：输入 DSL，返回 `pass` 或错误对象。
- `POST /api/query/compile`：输入 DSL，返回 SPARQL。
- `POST /api/query/execute`：输入 SPARQL，返回结果集与摘要。
- `POST /api/materialize`：输入 Mapping，输出 RDF 文件地址。
- `GET /api/admin/health`：返回各服务心跳与状态。
- `POST /api/admin/llm-config`：配置 LLM（通义）参数。
- `POST /api/admin/llm-test`：LLM 连通性测试。
- `GET /api/admin/sensitive-words`：获取敏感词列表。
- `POST /api/admin/sensitive-words`：新增敏感词。
- `GET /api/admin/skills`：获取 Skill 列表。
- `POST /api/admin/skills`：新增 Skill。

## 10. 模块输入输出与依赖矩阵
| 模块 | 主要输入 | 主要输出 | 依赖 |
| --- | --- | --- | --- |
| 前端 | 用户操作、API 响应 | 上传请求、NL 查询 | 后端总控 |
| 后端总控 | 前端请求、配置 | 统一 API 响应 | 网关、LLM、Ontop、存储 |
| 网关 | NL/DSL、权限 | 受控 DSL/请求 | Guard、DSL 编译器 |
| LLM 服务 | NL、Query Ontology | DSL | Query Ontology |
| Semantic Guard | DSL、白名单 | 通过/错误 | Query Ontology |
| DSL 编译器 | DSL | SPARQL | 映射规则 |
| Ontology Service | TBox | Query Ontology | 存储 |
| Mapping Service | TBox、数据源 | Mapping | Ontology Service |
| Ontop | SPARQL、Mapping | 查询结果 | 数据源 |
| 物化推理 | Mapping、数据源 | RDF 文件 | 存储 |
| 缓存 | ABOX 数据 | 图缓存 | Ontop |

## 11. 部署拓扑（逻辑）
```
[Browser]
   |
[Frontend] -----> [Backend API]
                       |
         +-------------+-------------+
         |             |             |
      [LLM]        [Ontop]        [Storage]
         |             |
    [Guard+DSL]     [Database]
         |
   [Query Ontology]
         |
      [TBox]
```
- Ontop、LLM、存储、数据库可独立部署。
- Neo4j 缓存按需接入后端总控。

## 12. 运行手册（简版）
### 12.1 启动顺序
1. 启动数据库与存储。
2. 启动 Ontop 服务。
3. 启动 LLM 服务与 Guard/DSL 组件。
4. 启动后端总控。
5. 启动前端。

### 12.2 健康检查
- 使用 `GET /api/admin/health` 获取服务状态。
- 关键依赖不可用时前端提示“只读/不可查询”。

### 12.3 日志与审计
- 记录 NL、DSL、SPARQL、SQL、结果摘要。
- Guard 拒绝记录原因与错误码。

### 12.4 数据更新
- TBox 或 Mapping 变更后触发 Query Ontology 重建。
- 需要物化时触发 `POST /api/materialize`。

### 12.5 安全提醒
- JDBC 明文存储受权限控制保护，前端仅做掩码展示。
