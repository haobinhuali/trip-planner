"""全局错误处理器"""

from fastapi import Request
from fastapi.responses import JSONResponse
from loguru import logger

from .exceptions import TripPlannerError, ConfigError, MCPToolError, LLMError, StructuredOutputError, OrchestratorError


async def trip_planner_error_handler(request: Request, exc: TripPlannerError) -> JSONResponse:
    logger.error(f"[{type(exc).__name__}] {exc.message} | detail={exc.detail}")
    status_map = {
        ConfigError: 500,
        MCPToolError: 502,
        LLMError: 502,
        StructuredOutputError: 502,
        OrchestratorError: 500,
    }
    status_code = status_map.get(type(exc), 500)
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "message": exc.message,
            "error_type": type(exc).__name__,
            "detail": exc.detail if exc.detail else None,
        },
    )


async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(f"未捕获异常: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "服务内部错误，请稍后重试",
            "error_type": "InternalServerError",
        },
    )
