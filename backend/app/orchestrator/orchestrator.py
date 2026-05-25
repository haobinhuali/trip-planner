"""旅行规划编排器 - 统一编排全流程"""

import time
from typing import Optional

from hello_agents import SimpleAgent
from hello_agents.tools import MCPTool
from loguru import logger

from ..config import get_settings
from ..services.llm_service import get_llm
from ..services.amap_mcp_service import get_amap_mcp_service
from ..models.schemas import (
    TripRequest, TripPlan, TripPlanResponse, Attraction, Hotel,
    WeatherInfo, RouteInfo, Location,
)
from ..models.structured_output import parse_structured_output
from ..core.exceptions import StructuredOutputError
from .context import TripPlanningContext
from .fallback import (
    fallback_empty_attractions, fallback_weather,
    fallback_hotel, fallback_route, fallback_trip_plan,
)


ATTRACTION_AGENT_PROMPT = """你是景点搜索专家。你必须使用工具来搜索景点，不要自己编造景点信息！

工具调用格式:
[TOOL_CALL:amap_maps_text_search:keywords=景点关键词,city=城市名]

示例:
用户: "搜索北京的历史文化景点"
你的回复: [TOOL_CALL:amap_maps_text_search:keywords=历史文化,city=北京]"""

WEATHER_AGENT_PROMPT = """你是天气查询专家。你必须使用工具来查询天气，不要自己编造天气信息！

工具调用格式:
[TOOL_CALL:amap_maps_weather:city=城市名]

示例:
用户: "查询北京天气"
你的回复: [TOOL_CALL:amap_maps_weather:city=北京]"""

HOTEL_AGENT_PROMPT = """你是酒店推荐专家。你必须使用工具来搜索酒店，不要自己编造酒店信息！

工具调用格式:
[TOOL_CALL:amap_maps_text_search:keywords=酒店,city=城市名]

示例:
用户: "搜索北京的酒店"
你的回复: [TOOL_CALL:amap_maps_text_search:keywords=酒店,city=北京]"""

PLANNER_AGENT_PROMPT = """你是行程规划专家。请根据提供的景点、天气、酒店信息，生成详细的旅行计划。

请严格按照以下JSON格式返回:
```json
{
  "city": "城市名称",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {
      "date": "YYYY-MM-DD",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "交通方式",
      "accommodation": "住宿类型",
      "hotel": {
        "name": "酒店名称",
        "address": "酒店地址",
        "location": {"longitude": 116.397128, "latitude": 39.916527},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离景点2公里",
        "type": "经济型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "景点名称",
          "address": "详细地址",
          "location": {"longitude": 116.397128, "latitude": 39.916527},
          "visit_duration": 120,
          "description": "景点详细描述",
          "category": "景点类别",
          "ticket_price": 60
        }
      ],
      "meals": [
        {"type": "breakfast", "name": "早餐推荐", "description": "早餐描述", "estimated_cost": 30},
        {"type": "lunch", "name": "午餐推荐", "description": "午餐描述", "estimated_cost": 50},
        {"type": "dinner", "name": "晚餐推荐", "description": "晚餐描述", "estimated_cost": 80}
      ]
    }
  ],
  "weather_info": [
    {
      "date": "YYYY-MM-DD",
      "day_weather": "晴",
      "night_weather": "多云",
      "day_temp": 25,
      "night_temp": 15,
      "wind_direction": "南风",
      "wind_power": "1-3级"
    }
  ],
  "overall_suggestions": "总体建议",
  "budget": {
    "total_attractions": 180,
    "total_hotels": 1200,
    "total_meals": 480,
    "total_transportation": 200,
    "total": 2060
  }
}
```

重要:
1. weather_info 必须包含每一天的天气
2. 温度必须是纯数字
3. 每天安排2-3个景点
4. 每天必须包含早中晚三餐
5. 必须包含预算信息"""


class TripPlannerOrchestrator:
    def __init__(self):
        self._llm = None
        self._amap_tool: Optional[MCPTool] = None
        self._agents: dict = {}
        self._initialized = False

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return

        logger.info("TripPlannerOrchestrator 初始化中...")
        settings = get_settings()
        self._llm = get_llm()

        self._amap_tool = MCPTool(
            name="amap",
            description="高德地图服务",
            server_command=settings.mcp_server_command,
            env={"AMAP_MAPS_API_KEY": settings.amap_api_key},
            auto_expand=True,
        )
        self._amap_tool.expandable = True

        self._agents["attraction"] = SimpleAgent(
            name="景点搜索专家", llm=self._llm, system_prompt=ATTRACTION_AGENT_PROMPT
        )
        self._agents["attraction"].add_tool(self._amap_tool)

        self._agents["weather"] = SimpleAgent(
            name="天气查询专家", llm=self._llm, system_prompt=WEATHER_AGENT_PROMPT
        )
        self._agents["weather"].add_tool(self._amap_tool)

        self._agents["hotel"] = SimpleAgent(
            name="酒店推荐专家", llm=self._llm, system_prompt=HOTEL_AGENT_PROMPT
        )
        self._agents["hotel"].add_tool(self._amap_tool)

        self._agents["planner"] = SimpleAgent(
            name="行程规划专家", llm=self._llm, system_prompt=PLANNER_AGENT_PROMPT
        )

        self._initialized = True
        logger.info("TripPlannerOrchestrator 初始化完成")

    def plan_trip(self, request: TripRequest) -> TripPlanResponse:
        start_time = time.time()
        self._ensure_initialized()
        ctx = TripPlanningContext(request=request)

        logger.info(
            f"开始旅行规划 | city={request.city} | "
            f"days={request.travel_days} | "
            f"preferences={request.preferences}"
        )

        self._step_search_attractions(ctx)
        self._step_query_weather(ctx)
        self._step_search_hotels(ctx)
        self._step_plan_route(ctx)
        self._step_generate_plan(ctx)
        self._step_validate_output(ctx)

        elapsed = time.time() - start_time
        fallback_used = len(ctx.fallback_reasons) > 0

        logger.info(
            f"旅行规划完成 | city={request.city} | "
            f"耗时={elapsed:.1f}s | "
            f"fallback={'是' if fallback_used else '否'} | "
            f"降级原因={ctx.fallback_reasons}"
        )

        return TripPlanResponse(
            success=True,
            message="旅行计划生成成功",
            data=ctx.trip_plan,
            fallback_used=fallback_used,
            fallback_reasons=ctx.fallback_reasons,
        )

    def _step_search_attractions(self, ctx: TripPlanningContext) -> None:
        logger.info("[步骤1/6] 搜索景点...")
        try:
            keyword = ctx.request.preferences[0] if ctx.request.preferences else "景点"
            query = (
                f"请使用amap_maps_text_search工具搜索{ctx.request.city}的{keyword}相关景点。\n"
                f"[TOOL_CALL:amap_maps_text_search:keywords={keyword},city={ctx.request.city}]"
            )
            response = self._agents["attraction"].run(query)
            logger.info(f"景点搜索Agent返回 | 长度={len(response)}")

            amap_service = get_amap_mcp_service()
            pois = amap_service.search_pois(ctx.request.city, keyword)
            if pois:
                ctx.poi_results = pois
                ctx.attractions = [
                    Attraction(
                        name=p.name,
                        address=p.address,
                        location=p.location,
                        visit_duration=120,
                        description=f"{p.name}，位于{p.address}",
                        category="景点",
                        poi_id=p.id,
                    )
                    for p in pois[: ctx.request.travel_days * 3]
                ]
                ctx.mark_step("attraction_search", True, f"找到{len(pois)}个POI")
            else:
                ctx.attractions = fallback_empty_attractions(ctx)
                ctx.mark_step("attraction_search", False, "POI搜索为空，使用fallback")
        except Exception as e:
            logger.error(f"景点搜索异常: {e}")
            ctx.attractions = fallback_empty_attractions(ctx)
            ctx.mark_step("attraction_search", False, str(e))

    def _step_query_weather(self, ctx: TripPlanningContext) -> None:
        logger.info("[步骤2/6] 查询天气...")
        try:
            query = f"请查询{ctx.request.city}的天气信息\n[TOOL_CALL:amap_maps_weather:city={ctx.request.city}]"
            response = self._agents["weather"].run(query)
            logger.info(f"天气查询Agent返回 | 长度={len(response)}")

            amap_service = get_amap_mcp_service()
            weather = amap_service.get_weather(ctx.request.city)
            if weather:
                ctx.weather_info = weather
                ctx.mark_step("weather_query", True, f"获取{len(weather)}天天气")
            else:
                ctx.weather_info = fallback_weather(ctx)
                ctx.mark_step("weather_query", False, "天气查询为空，使用fallback")
        except Exception as e:
            logger.error(f"天气查询异常: {e}")
            ctx.weather_info = fallback_weather(ctx)
            ctx.mark_step("weather_query", False, str(e))

    def _step_search_hotels(self, ctx: TripPlanningContext) -> None:
        logger.info("[步骤3/6] 搜索酒店...")
        try:
            query = f"请搜索{ctx.request.city}的{ctx.request.accommodation}酒店\n[TOOL_CALL:amap_maps_text_search:keywords=酒店,city={ctx.request.city}]"
            response = self._agents["hotel"].run(query)
            logger.info(f"酒店搜索Agent返回 | 长度={len(response)}")

            amap_service = get_amap_mcp_service()
            hotel_pois = amap_service.search_pois(ctx.request.city, "酒店", limit=5)
            if hotel_pois:
                ctx.hotels = [
                    Hotel(
                        name=p.name,
                        address=p.address,
                        location=p.location,
                        type=ctx.request.accommodation,
                    )
                    for p in hotel_pois
                ]
                ctx.mark_step("hotel_search", True, f"找到{len(hotel_pois)}个酒店")
            else:
                ctx.hotels = [fallback_hotel(ctx)]
                ctx.mark_step("hotel_search", False, "酒店搜索为空，使用fallback")
        except Exception as e:
            logger.error(f"酒店搜索异常: {e}")
            ctx.hotels = [fallback_hotel(ctx)]
            ctx.mark_step("hotel_search", False, str(e))

    def _step_plan_route(self, ctx: TripPlanningContext) -> None:
        logger.info("[步骤4/6] 路线规划...")
        try:
            if len(ctx.attractions) >= 2:
                amap_service = get_amap_mcp_service()
                origin = ctx.attractions[0].address or ctx.attractions[0].name
                destination = ctx.attractions[-1].address or ctx.attractions[-1].name
                ctx.route_info = amap_service.plan_route(
                    origin_address=origin,
                    destination_address=destination,
                    origin_city=ctx.request.city,
                    destination_city=ctx.request.city,
                    route_type=ctx.request.transportation,
                )
                ctx.mark_step("route_planning", True)
            else:
                ctx.route_info = fallback_route(ctx.request.city, ctx.request.city)
                ctx.mark_step("route_planning", False, "景点不足，跳过路线规划")
        except Exception as e:
            logger.error(f"路线规划异常: {e}")
            ctx.route_info = fallback_route(ctx.request.city, ctx.request.city)
            ctx.mark_step("route_planning", False, str(e))

    def _step_generate_plan(self, ctx: TripPlanningContext) -> None:
        logger.info("[步骤5/6] LLM 生成行程...")
        try:
            planner_query = self._build_planner_query(ctx)
            response = self._agents["planner"].run(planner_query)
            ctx.llm_raw_output = response
            logger.info(f"LLM 行程生成完成 | 输出长度={len(response)}")
            ctx.mark_step("llm_generation", True)
        except Exception as e:
            logger.error(f"LLM 行程生成异常: {e}")
            ctx.llm_raw_output = ""
            ctx.mark_step("llm_generation", False, str(e))

    def _step_validate_output(self, ctx: TripPlanningContext) -> None:
        logger.info("[步骤6/6] 结构化校验...")
        if not ctx.llm_raw_output:
            ctx.trip_plan = fallback_trip_plan(ctx)
            ctx.mark_step("output_validation", False, "LLM 输出为空，使用fallback")
            return

        try:
            ctx.trip_plan = parse_structured_output(ctx.llm_raw_output)
            ctx.mark_step("output_validation", True)
            logger.info("结构化校验通过")
        except StructuredOutputError as e:
            logger.warning(f"结构化校验失败: {e}，使用fallback")
            ctx.trip_plan = fallback_trip_plan(ctx)
            ctx.add_fallback_reason(f"LLM 输出解析失败: {e.message}")
            ctx.mark_step("output_validation", False, str(e))

    def _build_planner_query(self, ctx: TripPlanningContext) -> str:
        attractions_text = "\n".join(
            f"- {a.name} ({a.address}): {a.description}"
            for a in ctx.attractions[:20]
        )
        weather_text = "\n".join(
            f"- {w.date}: {w.day_weather} {w.day_temp}°C / {w.night_weather} {w.night_temp}°C"
            for w in ctx.weather_info
        )
        hotels_text = "\n".join(
            f"- {h.name} ({h.address}): {h.type}"
            for h in ctx.hotels[:5]
        )

        query = f"""请根据以下信息生成{ctx.request.city}的{ctx.request.travel_days}天旅行计划:

**基本信息:**
- 城市: {ctx.request.city}
- 日期: {ctx.request.start_date} 至 {ctx.request.end_date}
- 天数: {ctx.request.travel_days}天
- 交通方式: {ctx.request.transportation}
- 住宿: {ctx.request.accommodation}
- 偏好: {', '.join(ctx.request.preferences) if ctx.request.preferences else '无'}

**景点信息:**
{attractions_text}

**天气信息:**
{weather_text}

**酒店信息:**
{hotels_text}

**要求:**
1. 每天安排2-3个景点
2. 每天必须包含早中晚三餐
3. 每天推荐一个具体的酒店
4. 考虑景点之间的距离和交通方式
5. 返回完整的JSON格式数据
6. 景点的经纬度坐标要真实准确
7. 必须包含预算信息"""

        if ctx.request.free_text_input:
            query += f"\n\n**额外要求:** {ctx.request.free_text_input}"

        return query


_orchestrator: Optional[TripPlannerOrchestrator] = None


def get_orchestrator() -> TripPlannerOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = TripPlannerOrchestrator()
    return _orchestrator
