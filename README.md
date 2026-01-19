# OpenSemanticOS

面向业务用户的“语义查询操作系统”原型，实现 NL -> DSL -> Guard -> SPARQL 的可控查询链路。

## 目录结构
- `src/backend/` 后端服务（FastAPI 原型）
- `src/frontend/` 前端页面（React 原型）
- `scripts/` 开发辅助脚本
- `tests/` 测试
- `DESIGN.md` 设计文档
- `TECH_ARCHITECTURE.md` 技术架构文档

## 快速开始（后端）
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r src/backend/requirements.txt
uvicorn src.backend.main:app --reload --port 8000
```

## 快速开始（前端）
```bash
cd src/frontend
npm install
npm run dev
```

## 说明
当前为第一版原型，接口为占位实现，后续会逐步补齐上传、匹配、Guard 与 Ontop 集成。
