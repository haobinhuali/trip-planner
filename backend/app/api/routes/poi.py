"""POI 搜索 API 路由"""

from fastapi import APIRouter, HTTPException, Query
from loguru import logger

from ...models.schemas import POISearchResponse, ErrorResponse
from ...services.amap_mcp_service import get_amap_mcp_service
from ...services.unsplash_service import get_unsplash_service

router = APIRouter(prefix="/poi", tags=["POI"])


@router.get(
    "/search",
    summary="搜索POI",
    responses={500: {"model": ErrorResponse}},
)
async def search_poi(
    keywords: str = Query(..., description="搜索关键词"),
    city: str = Query(..., description="城市名称"),
):
    logger.info(f"POI搜索 | keywords={keywords} | city={city}")
    try:
        service = get_amap_mcp_service()
        pois = service.search_pois(city, keywords)
        return POISearchResponse(success=True, message="搜索成功", data=pois)
    except Exception as e:
        logger.error(f"POI搜索失败: {e}")
        raise HTTPException(status_code=500, detail=f"POI搜索失败: {str(e)}")


@router.get(
    "/detail/{poi_id}",
    summary="获取POI详情",
    responses={500: {"model": ErrorResponse}},
)
async def get_poi_detail(poi_id: str):
    logger.info(f"POI详情 | poi_id={poi_id}")
    try:
        service = get_amap_mcp_service()
        result = service.get_poi_detail(poi_id)
        return {"success": True, "message": "获取成功", "data": result}
    except Exception as e:
        logger.error(f"POI详情获取失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取POI详情失败: {str(e)}")


@router.get(
    "/photo",
    summary="获取景点图片",
    responses={500: {"model": ErrorResponse}},
)
async def get_attraction_photo(name: str = Query(..., description="景点名称")):
    logger.info(f"景点图片 | name={name}")
    try:
        unsplash = get_unsplash_service()
        photo_url = unsplash.get_photo_url(f"{name} China landmark")
        if not photo_url:
            photo_url = unsplash.get_photo_url(name)
        return {"success": True, "message": "获取成功", "data": {"name": name, "photo_url": photo_url}}
    except Exception as e:
        logger.error(f"景点图片获取失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取景点图片失败: {str(e)}")
