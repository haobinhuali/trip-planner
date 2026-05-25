"""FastAPI 主应用"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from ..config import get_settings, validate_config
from ..core.logger import setup_logger
from ..core.exceptions import TripPlannerError
from ..core.error_handlers import trip_planner_error_handler, generic_error_handler
from .routes import trip, poi, map as map_routes, health

setup_logger()
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于HelloAgents框架的智能旅行规划助手API - 工程化重构版",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(TripPlannerError, trip_planner_error_handler)
app.add_exception_handler(Exception, generic_error_handler)

app.include_router(health.router)
app.include_router(trip.router, prefix="/api")
app.include_router(poi.router, prefix="/api")
app.include_router(map_routes.router, prefix="/api")


@app.on_event("startup")
async def startup_event():
    logger.info(f"{'='*60}")
    logger.info(f"🚀 {settings.app_name} v{settings.app_version}")
    logger.info(f"{'='*60}")

    issues = validate_config()
    errors = [i for i in issues if "未配置" in i and "API Key" in i]
    warnings = [i for i in issues if i not in errors]

    if errors:
        for e in errors:
            logger.error(f"配置错误: {e}")
    if warnings:
        for w in warnings:
            logger.warning(f"配置警告: {w}")

    if not errors:
        logger.info("✅ 配置验证通过")

    logger.info(f"📚 API文档: http://localhost:{settings.port}/docs")
    logger.info(f"{'='*60}")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("👋 应用正在关闭...")
