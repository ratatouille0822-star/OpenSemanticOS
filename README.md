# OpenSemanticOS

面向业务用户的“语义查询操作系统”原型，实现 NL -> DSL -> Guard -> SPARQL 的可控查询链路。

## 目录结构
- `src/backend/` 后端服务（FastAPI）
- `src/frontend/` 前端页面（React + Vite）
- `infra/` 本地基础设施（Postgres + Ontop）
- `data/` 本地数据与 Ontop 配置
- `scripts/` 开发辅助脚本
- `DESIGN.md` 设计文档
- `TECH_ARCHITECTURE.md` 技术架构文档

## 本地启动
### 1) 启动基础设施（Postgres + Ontop）
```bash
cd infra
docker compose up -d
```
需要本机已安装 Docker。

### 2) 初始化后端环境
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r src/backend/requirements.txt
cp .env.example .env
python scripts/init_db.py
```

### 3) 启动后端
```bash
uvicorn src.backend.main:app --reload --port 8000
```

### 4) 启动前端
```bash
cd src/frontend
npm install
npm run dev
```

可选：通过 `VITE_API_BASE` 指向后端地址（默认 `http://localhost:8000`）。

## 默认账号
- 管理员：`admin` / `admin123`

## 说明
- LLM 默认使用通义 OpenAI 兼容接口，可在管理后台配置 API Key。
- Ontop 配置位于 `data/ontop/`，如更新本体或映射需重启 Ontop 服务。
- Ontop 容器将 `data/ontop/` 挂载到 `/opt/ontop/input`，请保持 `ontop.properties` 内路径一致。
- Neo4j 缓存仅预留接口，暂未接入。
