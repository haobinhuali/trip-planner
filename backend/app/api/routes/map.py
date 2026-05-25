"""地图服务 API 路由"""

from fastapi import APIRouter, HTTPException, Query
from loguru import logger

from ...models.schemas import (
    POISearchResponse, RouteRequest, RouteResponse,
    WeatherResponse, ErrorResponse,
)
from ...services.amap_mcp_service import get_amap_mcp_service

router = APIRouter(prefix="/map", tags=["地图服务"])


@router.get(
    "/poi",
    response_model=POISearchResponse,
    summary="搜索POI",
    responses={500: {"model": ErrorResponse}},
)
async def search_poi(
    keywords: str = Query(..., description="搜索关键词"),
    city: str = Query(..., description="城市"),
    citylimit: bool = Query(True, description="是否限制在城市范围内"),
):
    logger.info(f"地图POI搜索 | keywords={keywords} | city={city}")
    try:
        service = get_amap_mcp_service()
        pois = service.search_pois(city, keywords)
        return POISearchResponse(success=True, message="POI搜索成功", data=pois)
    except Exception as e:
        logger.error(f"地图POI搜索失败: {e}")
        raise HTTPException(status_code=500, detail=f"POI搜索失败: {str(e)}")


@router.get(
    "/weather",
    response_model=WeatherResponse,
    summary="查询天气",
    responses={500: {"model": ErrorResponse}},
)
async def get_weather(
    city: str = Query(..., description="城市名称"),
):
    logger.info(f"天气查询 | city={city}")
    try:
        service = get_amap_mcp_service()
        weather = service.get_weather(city)
        return WeatherResponse(success=True, message="天气查询成功", data=weather)
    except Exception as e:
        logger.error(f"天气查询失败: {e}")
        raise HTTPException(status_code=500, detail=f"天气查询失败: {str(e)}")


@router.post(
    "/route",
    response_model=RouteResponse,
    summary="规划路线",
    responses={500: {"model": ErrorResponse}},
)
async def plan_route(request: RouteRequest):
    logger.info(f"路线规划 | {request.origin_address} → {request.destination_address}")
    try:
        service = get_amap_mcp_service()
        route = service.plan_route(
            origin_address=request.origin_address,
            destination_address=request.destination_address,
            origin_city=request.origin_city,
            destination_city=request.destination_city,
            route_type=request.route_type,
        )
        return RouteResponse(success=True, message="路线规划成功", data=route)
    except Exception as e:
        logger.error(f"路线规划失败: {e}")
        raise HTTPException(status_code=500, detail=f"路线规划失败: {str(e)}")
