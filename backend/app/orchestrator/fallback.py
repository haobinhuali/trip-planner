"""降级策略 - 集中管理所有 fallback 逻辑"""

from datetime import datetime, timedelta
from typing import List

from loguru import logger

from ..models.schemas import (
    TripPlan, DayPlan, Attraction, Hotel, Meal,
    WeatherInfo, Location, RouteInfo, Budget,
)
from .context import TripPlanningContext


def fallback_empty_attractions(ctx: TripPlanningContext) -> List[Attraction]:
    logger.warning(f"[FALLBACK] 景点搜索结果为空，生成通用景点建议 | city={ctx.request.city}")
    ctx.add_fallback_reason("景点搜索结果为空，使用通用建议")
    return [
        Attraction(
            name=f"{ctx.request.city}热门景点{i+1}",
            address=f"{ctx.request.city}市",
            location=Location(longitude=116.397128 + i * 0.01, latitude=39.916527 + i * 0.01),
            visit_duration=120,
            description=f"{ctx.request.city}的著名景点，建议游览2小时",
            category="景点",
        )
        for i in range(min(ctx.request.travel_days * 2, 6))
    ]


def fallback_weather(ctx: TripPlanningContext) -> List[WeatherInfo]:
    logger.warning(f"[FALLBACK] 天气查询失败，返回默认天气 | city={ctx.request.city}")
    ctx.add_fallback_reason("天气信息暂不可用")
    start_date = datetime.strptime(ctx.request.start_date, "%Y-%m-%d")
    return [
        WeatherInfo(
            date=(start_date + timedelta(days=i)).strftime("%Y-%m-%d"),
            day_weather="未知",
            night_weather="未知",
            day_temp=0,
            night_temp=0,
            wind_direction="未知",
            wind_power="未知",
        )
        for i in range(ctx.request.travel_days)
    ]


def fallback_hotel(ctx: TripPlanningContext) -> Hotel:
    logger.warning(f"[FALLBACK] 酒店推荐失败，返回通用建议 | city={ctx.request.city}")
    ctx.add_fallback_reason("酒店推荐暂不可用，使用通用建议")
    return Hotel(
        name=f"{ctx.request.city}{ctx.request.accommodation}",
        address=f"{ctx.request.city}市中心",
        type=ctx.request.accommodation,
        price_range="请查询实时价格",
    )


def fallback_route(origin: str, destination: str, route_type: str = "walking") -> RouteInfo:
    logger.warning(f"[FALLBACK] 路线规划失败 | {origin} → {destination}")
    return RouteInfo(
        origin=origin,
        destination=destination,
        route_type=route_type,
        route_available=False,
        description="路线规划暂不可用",
    )


def fallback_trip_plan(ctx: TripPlanningContext) -> TripPlan:
    logger.warning(f"[FALLBACK] LLM 行程生成失败，返回最小可用行程 | city={ctx.request.city}")
    ctx.add_fallback_reason("LLM 行程生成失败，使用最小可用行程")

    start_date = datetime.strptime(ctx.request.start_date, "%Y-%m-%d")
    days: List[DayPlan] = []

    for i in range(ctx.request.travel_days):
        current_date = start_date + timedelta(days=i)
        attractions = ctx.attractions[i * 2 : (i + 1) * 2] if ctx.attractions else [
            Attraction(
                name=f"{ctx.request.city}景点{j+1}",
                address=f"{ctx.request.city}市",
                location=Location(longitude=116.397128 + i * 0.01 + j * 0.005, latitude=39.916527 + i * 0.01 + j * 0.005),
                visit_duration=120,
                description=f"{ctx.request.city}的著名景点",
                category="景点",
            )
            for j in range(2)
        ]

        days.append(DayPlan(
            date=current_date.strftime("%Y-%m-%d"),
            day_index=i,
            description=f"第{i+1}天行程",
            transportation=ctx.request.transportation,
            accommodation=ctx.request.accommodation,
            hotel=ctx.hotels[0] if ctx.hotels else fallback_hotel(ctx),
            attractions=attractions,
            meals=[
                Meal(type="breakfast", name=f"第{i+1}天早餐", description="当地特色早餐", estimated_cost=30),
                Meal(type="lunch", name=f"第{i+1}天午餐", description="午餐推荐", estimated_cost=50),
                Meal(type="dinner", name=f"第{i+1}天晚餐", description="晚餐推荐", estimated_cost=80),
            ],
        ))

    weather = ctx.weather_info if ctx.weather_info else fallback_weather(ctx)

    return TripPlan(
        city=ctx.request.city,
        start_date=ctx.request.start_date,
        end_date=ctx.request.end_date,
        days=days,
        weather_info=weather,
        overall_suggestions=f"这是为您规划的{ctx.request.city}{ctx.request.travel_days}日游行程，建议提前查看各景点开放时间。",
    )
