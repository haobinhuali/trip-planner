"""高德地图 MCP 服务统一封装"""

import json
import re
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from hello_agents.tools import MCPTool
from loguru import logger

from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo, RouteInfo
from ..core.exceptions import MCPToolError


@dataclass
class AmapToolResult:
    success: bool
    tool_name: str
    data: Any = None
    error: Optional[str] = None
    raw_output: str = ""
    elapsed_ms: float = 0


@dataclass
class ToolCallLog:
    tool_name: str
    arguments: Dict[str, Any]
    success: bool
    error: Optional[str] = None
    elapsed_ms: float = 0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class ToolCallLogger:
    def __init__(self):
        self._logs: List[ToolCallLog] = []

    def log(self, log_entry: ToolCallLog) -> None:
        self._logs.append(log_entry)
        status = "成功" if log_entry.success else f"失败({log_entry.error})"
        logger.info(
            f"[MCP工具调用] {log_entry.tool_name} | "
            f"参数={log_entry.arguments} | {status} | "
            f"耗时={log_entry.elapsed_ms:.0f}ms"
        )

    def get_logs(self) -> List[ToolCallLog]:
        return list(self._logs)

    def get_failure_count(self) -> int:
        return sum(1 for log in self._logs if not log.success)


class AmapMCPService:
    def __init__(self):
        self._mcp_tool: Optional[MCPTool] = None
        self.call_logger = ToolCallLogger()
        self._initialized = False

    def _ensure_initialized(self) -> None:
        if self._initialized and self._mcp_tool is not None:
            return

        settings = get_settings()
        if not settings.amap_api_key:
            raise MCPToolError("amap", "高德地图 API Key 未配置")

        try:
            self._mcp_tool = MCPTool(
                name="amap",
                description="高德地图服务",
                server_command=settings.mcp_server_command,
                env={"AMAP_MAPS_API_KEY": settings.amap_api_key},
                auto_expand=True,
            )
            self._mcp_tool.expandable = True
            self._initialized = True
            tool_count = len(self._mcp_tool._available_tools) if hasattr(self._mcp_tool, "_available_tools") else 0
            logger.info(f"AmapMCPService 初始化成功, 可用工具数: {tool_count}")
        except Exception as e:
            raise MCPToolError("amap", f"MCP 工具初始化失败: {e}")

    def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> AmapToolResult:
        self._ensure_initialized()
        start = datetime.now()

        try:
            result = self._mcp_tool.run({
                "action": "call_tool",
                "tool_name": tool_name,
                "arguments": arguments,
            })

            elapsed = (datetime.now() - start).total_seconds() * 1000
            raw_output = str(result) if result else ""

            tool_log = ToolCallLog(
                tool_name=tool_name,
                arguments=arguments,
                success=True,
                elapsed_ms=elapsed,
            )
            self.call_logger.log(tool_log)

            return AmapToolResult(
                success=True,
                tool_name=tool_name,
                data=result,
                raw_output=raw_output,
                elapsed_ms=elapsed,
            )
        except Exception as e:
            elapsed = (datetime.now() - start).total_seconds() * 1000
            error_msg = str(e)

            tool_log = ToolCallLog(
                tool_name=tool_name,
                arguments=arguments,
                success=False,
                error=error_msg,
                elapsed_ms=elapsed,
            )
            self.call_logger.log(tool_log)

            return AmapToolResult(
                success=False,
                tool_name=tool_name,
                error=error_msg,
                elapsed_ms=elapsed,
            )

    def _parse_json_from_result(self, raw: str) -> Optional[dict]:
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
        json_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        return None

    def search_pois(self, city: str, keyword: str, limit: int = 10) -> List[POIInfo]:
        result = self._call_tool("maps_text_search", {
            "keywords": keyword,
            "city": city,
            "citylimit": "true",
        })

        if not result.success:
            logger.warning(f"POI 搜索失败: {result.error}")
            return []

        parsed = self._parse_json_from_result(result.raw_output)
        if not parsed:
            logger.warning("POI 搜索结果无法解析")
            return []

        pois: List[POIInfo] = []
        try:
            items = []
            if isinstance(parsed, dict):
                items = parsed.get("pois", parsed.get("results", []))
                if not items and "name" in parsed:
                    items = [parsed]
            elif isinstance(parsed, list):
                items = parsed

            for item in items[:limit]:
                if not isinstance(item, dict):
                    continue
                location = item.get("location", {})
                if isinstance(location, str) and "," in location:
                    parts = location.split(",")
                    location = {"longitude": float(parts[0]), "latitude": float(parts[1])}

                pois.append(POIInfo(
                    id=str(item.get("id", "")),
                    name=str(item.get("name", "")),
                    type=str(item.get("type", "")),
                    address=str(item.get("address", item.get("pname", ""))),
                    location=Location(
                        longitude=float(location.get("longitude", 116.397128)),
                        latitude=float(location.get("latitude", 39.916527)),
                    ) if isinstance(location, dict) else Location(),
                    tel=item.get("tel"),
                ))
        except Exception as e:
            logger.error(f"POI 数据清洗失败: {e}")

        return pois

    def get_weather(self, city: str) -> List[WeatherInfo]:
        result = self._call_tool("maps_weather", {"city": city})

        if not result.success:
            logger.warning(f"天气查询失败: {result.error}")
            return []

        parsed = self._parse_json_from_result(result.raw_output)
        if not parsed:
            logger.warning("天气查询结果无法解析")
            return []

        weather_list: List[WeatherInfo] = []
        try:
            forecasts = []
            if isinstance(parsed, dict):
                forecasts = parsed.get("forecasts", parsed.get("casts", []))
                if not forecasts and "date" in parsed:
                    forecasts = [parsed]
            elif isinstance(parsed, list):
                forecasts = parsed

            for fc in forecasts:
                if not isinstance(fc, dict):
                    continue
                weather_list.append(WeatherInfo(
                    date=str(fc.get("date", fc.get("forecast_date", ""))),
                    day_weather=str(fc.get("dayweather", fc.get("day_weather", "未知"))),
                    night_weather=str(fc.get("nightweather", fc.get("night_weather", "未知"))),
                    day_temp=fc.get("daytemp", fc.get("day_temp", 0)),
                    night_temp=fc.get("nighttemp", fc.get("night_temp", 0)),
                    wind_direction=str(fc.get("daywind", fc.get("wind_direction", "未知"))),
                    wind_power=str(fc.get("daypower", fc.get("wind_power", "未知"))),
                ))
        except Exception as e:
            logger.error(f"天气数据清洗失败: {e}")

        return weather_list

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking",
    ) -> RouteInfo:
        tool_map = {
            "walking": "maps_direction_walking_by_address",
            "driving": "maps_direction_driving_by_address",
            "transit": "maps_direction_transit_integrated_by_address",
        }
        tool_name = tool_map.get(route_type, "maps_direction_walking_by_address")

        arguments: Dict[str, Any] = {
            "origin_address": origin_address,
            "destination_address": destination_address,
        }
        if origin_city:
            arguments["origin_city"] = origin_city
        if destination_city:
            arguments["destination_city"] = destination_city

        result = self._call_tool(tool_name, arguments)

        if not result.success:
            logger.warning(f"路线规划失败: {result.error}")
            return RouteInfo(
                origin=origin_address,
                destination=destination_address,
                route_type=route_type,
                route_available=False,
                description=f"路线规划失败: {result.error}",
            )

        parsed = self._parse_json_from_result(result.raw_output)

        distance = 0.0
        duration = 0
        desc = ""
        if parsed and isinstance(parsed, dict):
            route_data = parsed.get("route", parsed.get("paths", {}))
            if isinstance(route_data, dict):
                paths = route_data.get("paths", [])
                if paths and isinstance(paths, list) and len(paths) > 0:
                    path = paths[0]
                    distance = float(path.get("distance", 0))
                    duration = int(path.get("duration", 0))

        return RouteInfo(
            origin=origin_address,
            destination=destination_address,
            distance=distance,
            duration=duration,
            route_type=route_type,
            route_available=True,
            description=desc or f"从{origin_address}到{destination_address}",
        )

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        arguments: Dict[str, Any] = {"address": address}
        if city:
            arguments["city"] = city

        result = self._call_tool("maps_geo", arguments)

        if not result.success:
            logger.warning(f"地理编码失败: {result.error}")
            return None

        parsed = self._parse_json_from_result(result.raw_output)
        if not parsed:
            return None

        try:
            geocodes = parsed.get("geocodes", [])
            if geocodes:
                loc_str = geocodes[0].get("location", "")
                if "," in loc_str:
                    lng, lat = loc_str.split(",")
                    return Location(longitude=float(lng), latitude=float(lat))
        except Exception as e:
            logger.error(f"地理编码数据清洗失败: {e}")

        return None

    def get_poi_detail(self, poi_id: str) -> Optional[Dict[str, Any]]:
        result = self._call_tool("maps_search_detail", {"id": poi_id})

        if not result.success:
            logger.warning(f"POI 详情获取失败: {result.error}")
            return None

        parsed = self._parse_json_from_result(result.raw_output)
        return parsed


_amap_mcp_service: Optional[AmapMCPService] = None


def get_amap_mcp_service() -> AmapMCPService:
    global _amap_mcp_service
    if _amap_mcp_service is None:
        _amap_mcp_service = AmapMCPService()
    return _amap_mcp_service
