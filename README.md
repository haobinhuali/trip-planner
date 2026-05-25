# HelloAgents智能旅行助手 v2.0 🌍✈️

基于 **HelloAgents** 开源框架二次开发的智能旅行规划系统，集成高德地图 MCP 服务，支持用户输入目的地、日期、偏好后生成多日旅行计划。本项目在 HelloAgents 基础上重点增强了 **MCP 工具封装**、**Agent 流程编排**、**Pydantic 结构化输出校验**、**异常降级与前后端联调能力**。

> 本项目基于 [HelloAgents](https://github.com/jjyaoao/HelloAgents) 开源框架进行二次开发，保留了 SimpleAgent 的核心能力，同时进行了面向工程落地的全面重构。

---

## ✨ 功能特点

- 🤖 **AI 驱动的旅行规划**: 基于 HelloAgents 框架的 SimpleAgent，通过 TripPlannerOrchestrator 统一编排多步骤流程
- 🗺️ **高德地图 MCP 集成**: 通过 AmapMCPService 封装，统一调用 POI 搜索、天气查询、路线规划等工具
- 🔧 **结构化输出校验**: LLM 输出经过 JSON 提取 → 清洗 → Pydantic 校验 → fallback 修复的完整链路
- 🛡️ **异常降级机制**: 6 大场景 fallback 策略，确保任何工具失败都不影响整体服务可用性
- 📊 **全链路可观测性**: loguru 结构化日志覆盖每个阶段，便于调试和监控
- 🎨 **现代化前端**: Vue3 + TypeScript + Vite，响应式设计，稳定的数据结构展示

---

## 🏗️ 技术栈

### 后端
| 层次 | 技术 |
|------|------|
| Agent 框架 | HelloAgents (SimpleAgent) |
| Web 框架 | FastAPI |
| 数据校验 | Pydantic v2 / pydantic-settings |
| 配置管理 | pydantic-settings (.env) |
| 日志系统 | loguru |
| MCP 工具 | amap-mcp-server (高德地图) |
| LLM | OpenAI / DeepSeek 等 (兼容 OpenAI API) |

### 前端
| 层次 | 技术 |
|------|------|
| 框架 | Vue 3 + TypeScript |
| 构建工具 | Vite |
| UI 组件库 | Ant Design Vue |
| 地图服务 | 高德地图 JavaScript API |
| HTTP 客户端 | Axios |

---

## 📐 架构说明

### 整体架构（分层设计）

```
┌─────────────────────────────────────────────────┐
│                   Frontend (Vue3)                │
│         TypeScript Types ↔ FastAPI Response      │
└──────────────────────┬──────────────────────────┘
                       │ REST API
┌──────────────────────▼──────────────────────────┐
│              API Layer (FastAPI Routes)          │
│   trip.py  │  poi.py  │  map.py  │  health.py   │
│   (仅负责请求接收/响应返回,不承载业务逻辑)        │
└──────────────────────┬──────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────┐
│           Orchestrator Layer                     │
│     TripPlannerOrchestrator                      │
│   ┌─────────┬─────────┬─────────┬─────────┐    │
│   │参数校验 │POI搜索  │天气查询 │酒店推荐 │    │
│   ├─────────┼─────────┼─────────┼─────────┤    │
│   │路线规划 │LLM生成  │Pydantic │Fallback │    │
│   └─────────┴─────────┴─────────┴─────────┘    │
└──────────────────────┬──────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────┐
│            Service Layer                        │
│   AmapMCPService (统一 MCP 工具封装)             │
│   - search_pois()  - get_weather()              │
│   - plan_route()   - geocode()                  │
└──────────────────────┬──────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────┐
│            Model Layer                          │
│   schemas.py (TripRequest/Response/Plan...)     │
│   structured_output.py (JSON提取/修复/校验)       │
│   fallback.py (降级策略)                         │
└─────────────────────────────────────────────────┘
```

### 旅行规划流程

```
用户请求
   │
   ▼
┌──────────┐
│ 参数校验  │ ← TripRequest Pydantic 校验
└────┬─────┘
     ▼
┌──────────┐     失败     ┌──────────────┐
│ POI 搜索  │ ─────────→ │ Fallback: 空  │
│(AmapMCP)  │            │ 列表+LLM建议  │
└────┬─────┘            └──────┬───────┘
     ▼                         │
┌──────────┐     失败     ┌────▼───────┐
│ 天气查询  │ ─────────→ │ 默认Weather  │
│(AmapMCP)  │            │ "暂不可用"   │
└────┬─────┘            └──────┬───────┘
     ▼                         │
┌──────────┐     失败     ┌────▼───────┐
│ 酒店推荐  │ ─────────→ │ 通用住宿建议 │
│(LLM推理)  │            └──────┬───────┘
└────┬─────┘                    │
     ▼                         │
┌──────────┐     失败     ┌────▼───────┐
│ 路线规划  │ ─────────→ │ route_       │
│(AmapMCP)  │            │ available=  │
└────┬─────┘            │ false       │
     ▼                 └──────┬───────┘
┌──────────┐                    │
│ LLM 行程  │                    │
│ 生成      │                    │
└────┬─────┘                    │
     ▼                         │
┌──────────┐     失败     ┌────▼───────┐
│ Pydantic │ ─────────→ │ JSON修复 →  │
│ 校验      │            │ 最小可用Plan│
└────┬─────┘            └──────┬───────┘
     ▼                         │
┌──────────┐                    │
│ 返回前端  │◄──────────────────┘
│ 可渲染结构│
└──────────┘
```

---

## 📁 后端模块说明

```
backend/
├── app/
│   ├── __init__.py              # 应用入口,版本号
│   ├── config.py                # 配置管理 (pydantic-settings)
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 应用创建,中间件,异常处理器
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── trip.py          # POST /api/trip/plan
│   │       ├── poi.py           # GET/POST /api/poi/*
│   │       ├── map.py           # GET /api/map/weather, route
│   │       └── health.py        # GET /health
│   ├── orchestrator/             # 核心编排层 (新增)
│   │   ├── __init__.py
│   │   ├── context.py           # TripPlanningContext 执行上下文
│   │   ├── orchestrator.py      # TripPlannerOrchestrator 主编排器
│   │   └── fallback.py          # Fallback 降级策略集中管理
│   ├── services/                 # 服务层 (重构)
│   │   ├── __init__.py
│   │   ├── amap_mcp_service.py  # AmapMCPService 统一工具封装
│   │   └── llm_service.py       # LLM 调用封装
│   ├── models/                   # 数据模型层 (新增)
│   │   ├── __init__.py
│   │   ├── schemas.py           # Pydantic 请求/响应模型
│   │   └── structured_output.py # JSON 提取/清洗/修复/校验
│   └── core/                     # 核心基础模块 (新增)
│       ├── __init__.py
│       └── exceptions.py        # 自定义异常体系
├── run.py                       # 启动入口
├── requirements.txt
├── .env.example
└── .gitignore
```

### 关键类说明

| 类名 | 职责 | 文件 |
|------|------|------|
| `TripPlannerOrchestrator` | 编排完整旅行规划流程,协调各步骤执行 | `orchestrator/orchestrator.py` |
| `TripPlanningContext` | 执行上下文,记录每步状态和中间结果 | `orchestrator/context.py` |
| `TripPlanningResult` | 最终结果封装,含 fallback 信息 | `orchestrator/orchestrator.py` |
| `AmapMCPService` | 封装所有高德 MCP 工具调用,统一超时/异常/日志 | `services/amap_mcp_service.py` |
| `AmapToolResult` | MCP 工具调用的标准化结果容器 | `services/amap_mcp_service.py` |
| `parse_structured_output()` | 从 LLM 输出中提取并校验 JSON 的核心函数 | `models/structured_output.py` |
| `fallback_trip_plan()` | 生成最小可用降级行程计划 | `orchestrator/fallback.py` |

---

## 🔧 MCP 工具调用说明

### AmapMCPService 对外接口

```python
from app.services.amap_mcp_service import AmapMCPService

service = AmapMCPService()

# POI 景点搜索
result = await service.search_pois(city="北京", keyword="故宫", limit=10)

# 天气查询
result = await service.get_weather(city="上海")

# 路线规划 (driving/transit/walking)
result = await service.plan_route(
    origin="天安门", destination="故宫",
    mode="walking"
)

# 地理编码
result = await service.geocode(address="北京市朝阳区")
```

### 工具调用特性

- **超时控制**: 每个 MCP 调用默认 30s 超时,可配置
- **异常捕获**: 所有网络错误/MCP 错误统一捕获,不向上抛出
- **空结果处理**: 返回空列表而非 None,避免上层 NPE
- **数据清洗**: 将原始 MCP 响应转换为标准化的 `AmapToolResult`
- **调用日志**: 记录每次工具调用的输入/输出/耗时/状态

---

## 🛡️ Fallback 降级机制

### 6 大 Fallback 场景

| # | 触发场景 | Fallback 策略 | 用户感知 |
|---|---------|---------------|---------|
| 1 | **POI 搜索失败** | 返回空景点列表,允许 LLM 基于目的地知识生成通用景点建议 | 行程可能不够精确 |
| 2 | **天气查询失败** | 返回默认 WeatherInfo,提示"天气信息暂不可用" | 显示默认天气 |
| 3 | **路线规划失败** | RouteInfo.route_available=false,不中断行程生成 | 无路线信息 |
| 4 | **酒店推荐失败** | 返回通用住宿建议文本 | 显示通用建议 |
| 5 | **LLM 输出 JSON 解析失败** | JSON 修复 → 若仍失败则返回最小可用 TripPlan | 行程简化但可用 |
| 6 | **单个 Agent/工具失败** | 记录错误,主流程继续执行,最终标记 fallback_used=true | 正常+降级混合结果 |

### Fallback 设计原则

1. **集中管理**: 所有 fallback 逻辑在 `fallback.py`,不散落在各路由中
2. **数据结构稳定**: 无论是否触发 fallback,返回给前端的 `TripPlanResponse` 结构不变
3. **透明通知**: 通过 `fallback_used` 和 `fallback_reasons` 字段告知前端
4. **可观测性**: 日志中明确记录每次 fallback 触发原因

---

## 🚀 启动方式

### 前提条件

- Python 3.11+
- Node.js 18+
- 高德地图 API Key (Web 服务 + Web 端 JS API)
- LLM API Key (OpenAI / DeepSeek / 其他兼容接口)

### 后端启动

```bash
cd backend

# 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS

# 安装依赖
pip install -r requirements.txt --index-url https://pypi.org/simple/

# 配置环境变量
copy .env.example .env
# 编辑 .env,填入你的 API 密钥

# 启动服务
python run.py
# 或: uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000
```

后端启动后访问:
- API 文档: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### 前端启动

```bash
cd frontend

# 安装依赖
npm install

# 配置环境变量
copy .env.example .env
# 编辑 .env,填入高德地图 Web API Key

# 启动开发服务器
npm run dev
```

前端启动后访问: http://localhost:5173

---

## ⚙️ 环境变量说明

```bash
# ===== LLM 配置 =====
OPENAI_API_KEY=sk-xxxxx              # LLM API 密钥 (必填)
OPENAI_BASE_URL=https://api.openai.com/v1  # LLM 接口地址
OPENAI_MODEL=gpt-4o                  # 模型名称

# ===== 高德地图配置 =====
AMAP_MAPS_API_KEY=your_amap_key      # 高德 Web 服务 API Key (必填)

# ===== 应用配置 =====
APP_NAME=HelloAgents智能旅行助手
APP_VERSION=2.0.0
DEBUG=true                            # 是否开启调试模式
LOG_LEVEL=INFO                       # 日志级别 DEBUG/INFO/WARNING/ERROR

# ===== MCP 配置 =====
MCP_SERVER_COMMAND=uvx               # MCP Server 启动命令
MCP_SERVER_NAME=amap-mcp-server      # MCP Server 包名
MCP_TOOL_TIMEOUT=30                  # MCP 工具调用超时(秒)

# ===== 降级配置 =====
ENABLE_FALLBACK=true                 # 是否启用 fallback 机制
```

---

## 📄 API 文档

启动后端后访问 http://localhost:8000/docs 查看 Swagger UI。

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/trip/plan` | 生成完整旅行计划 (核心接口) |
| GET | `/api/poi/search` | 搜索景点 POI |
| POST | `/api/poi/detail` | 获取景点详情 |
| GET | `/api/map/weather` | 查询城市天气 |
| GET | `/api/map/route` | 规划交通路线 |
| GET | `/health` | 健康检查 |

### 核心请求/响应示例

**POST /api/trip/plan Request:**
```json
{
  "destination": "北京",
  "start_date": "2024-06-01",
  "days": 3,
  "budget": 3000,
  "travel_style": ["文化历史", "美食探索"],
  "transportation": "公共交通",
  "accommodation": "经济型酒店"
}
```

**Response:**
```json
{
  "success": true,
  "message": "行程规划完成",
  "data": {
    "destination": "北京",
    "total_days": 3,
    "daily_plans": [...],
    "weather_info": {...},
    "budget_estimate": {...},
    "route_available": true
  },
  "fallback_used": false,
  "fallback_reasons": []
}
```

---

## 💡 简历亮点总结

本次重构可作为以下技术亮点的工程实践:

### 1. MCP Agent 流程编排设计
- 设计并实现了 `TripPlannerOrchestrator` 编排器,将复杂的多步旅行规划拆解为 **7 个独立阶段**(参数校验→POI搜索→天气查询→酒店推荐→路线规划→LLM生成→结构化校验),每个阶段独立封装、独立容错。
- 使用 **Context 模式** (`TripPlanningContext`) 在各阶段间传递执行状态和中间结果,实现松耦合的阶段协作。

### 2. 结构化 LLM 输出处理链路
- 实现了从 LLM 原始文本到 **Pydantic 类型安全对象** 的完整处理链路:
  **Markdown 清理 → JSON 提取 → 语法修复 → Schema 校验 → 默认值填充 → Fallback兜底**
- 解决了 LLM 输出不稳定的行业痛点,确保前端始终收到结构一致的数据。

### 3. 多层次异常降级(Fallback)体系
- 设计了 **6 种场景**的 fallback 策略,遵循"部分可用优于完全不可用"原则。
- 采用 **集中式 fallback 管理**,通过 `fallback_used` + `fallback_reasons` 实现降级透明化。
- 保证在任何外部服务(MCP/LLM)异常情况下,系统仍能返回最小可用行程。

### 4. 工程化分层架构重构
- 将原示例项目重构为 **四层架构**(API层→编排层→服务层→模型层),职责清晰,边界明确。
- 统一配置管理(pydantic-settings)、结构化日志(loguru)、自定义异常体系,使项目达到可直接上 GitHub 的工程质量。

---

## 🤝 致谢

- [HelloAgents](https://github.com/jjyaoao/HelloAgents) - Agent 框架
- [Datawhale Hello-Agents](https://github.com/datawhalechina/Hello-Agents) - 智能体教程
- [amap-mcp-server](https://github.com/sugarforever/amap-mcp-server) - 高德地图 MCP 服务器
- [高德地图开放平台](https://lbs.amap.com/) - 地图服务

---

## 📜 License

CC BY-NC-SA 4.0

---

*HelloAgents 智能旅行助手 v2.0 - 让旅行计划变得简单而智能 🌈*
