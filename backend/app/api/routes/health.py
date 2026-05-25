"""健康检查 API 路由"""

from fastapi import APIRouter
from loguru import logger

from ...models.schemas import HealthResponse
from ...config import get_settings

router = APIRouter(tags=["健康检查"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="健康检查",
)
async def health_check():
    settings = get_settings()
    return HealthResponse(
        status="healthy",
        service=settings.app_name,
        version=settings.app_version,
        llm_configured=bool(settings.llm_api_key),
        amap_configured=bool(settings.amap_api_key),
    )


@router.get(
    "/",
    summary="服务信息",
)
async def root():
    settings = get_settings()
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
    }
