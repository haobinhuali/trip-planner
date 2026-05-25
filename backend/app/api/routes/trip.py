"""旅行规划 API 路由"""

from fastapi import APIRouter, HTTPException
from loguru import logger

from ...models.schemas import TripRequest, TripPlanResponse, ErrorResponse
from ...orchestrator.orchestrator import get_orchestrator

router = APIRouter(prefix="/trip", tags=["旅行规划"])


@router.post(
    "/plan",
    response_model=TripPlanResponse,
    summary="生成旅行计划",
    responses={500: {"model": ErrorResponse}},
)
async def plan_trip(request: TripRequest):
    logger.info(f"收到旅行规划请求 | city={request.city} | days={request.travel_days}")
    try:
        orchestrator = get_orchestrator()
        return orchestrator.plan_trip(request)
    except Exception as e:
        logger.error(f"旅行规划失败: {e}")
        raise HTTPException(status_code=500, detail=f"生成旅行计划失败: {str(e)}")
