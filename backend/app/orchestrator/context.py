"""编排上下文 - 在编排流程各步骤间传递数据"""

from dataclasses import dataclass, field
from typing import List, Optional

from ..models.schemas import (
    TripRequest, TripPlan, Attraction, Hotel,
    WeatherInfo, RouteInfo, POIInfo,
)


@dataclass
class TripPlanningContext:
    request: TripRequest
    attractions: List[Attraction] = field(default_factory=list)
    poi_results: List[POIInfo] = field(default_factory=list)
    weather_info: List[WeatherInfo] = field(default_factory=list)
    hotels: List[Hotel] = field(default_factory=list)
    route_info: Optional[RouteInfo] = None
    llm_raw_output: str = ""
    trip_plan: Optional[TripPlan] = None
    fallback_reasons: List[str] = field(default_factory=list)
    step_results: dict = field(default_factory=dict)

    def add_fallback_reason(self, reason: str) -> None:
        self.fallback_reasons.append(reason)

    def mark_step(self, step_name: str, success: bool, detail: str = "") -> None:
        self.step_results[step_name] = {
            "success": success,
            "detail": detail,
        }
