"""结构化输出处理 - LLM 输出 → Pydantic 模型"""

import json
import re
from typing import Optional, Type, TypeVar
from loguru import logger

from ..models.schemas import TripPlan
from ..core.exceptions import StructuredOutputError

T = TypeVar("T")


def extract_json_from_text(text: str) -> Optional[str]:
    if "```json" in text:
        match = re.search(r"```json\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
        if match:
            return match.group(1).strip()

    if "```" in text:
        match = re.search(r"```\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
        if match:
            return match.group(1).strip()

    brace_count = 0
    start = -1
    for i, ch in enumerate(text):
        if ch == "{":
            if brace_count == 0:
                start = i
            brace_count += 1
        elif ch == "}":
            brace_count -= 1
            if brace_count == 0 and start >= 0:
                candidate = text[start : i + 1]
                if '"city"' in candidate or '"days"' in candidate:
                    return candidate

    return None


def repair_json(json_str: str) -> str:
    repaired = json_str.strip()

    repaired = re.sub(r",\s*([}\]])", r"\1", repaired)

    repaired = re.sub(r"'([^']*)'(\s*:)", r'"\1"\2', repaired)

    repaired = re.sub(r":\s*'([^']*)'([,}\]])", r': "\1"\2', repaired)

    repaired = repaired.replace("\u200b", "").replace("\ufeff", "")

    repaired = re.sub(r"[\x00-\x1f]+", " ", repaired)

    return repaired


def parse_json_safely(text: str) -> Optional[dict]:
    json_str = extract_json_from_text(text)
    if not json_str:
        logger.warning("未能从 LLM 输出中提取 JSON")
        return None

    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    logger.info("JSON 解析失败，尝试修复...")
    repaired = repair_json(json_str)
    try:
        return json.loads(repaired)
    except json.JSONDecodeError as e:
        logger.error(f"JSON 修复后仍解析失败: {e}")
        return None


def validate_trip_plan(data: dict) -> TripPlan:
    try:
        return TripPlan(**data)
    except Exception as e:
        logger.warning(f"TripPlan Pydantic 校验失败: {e}，尝试字段修复...")
        return _repair_trip_plan_data(data)


def _repair_trip_plan_data(data: dict) -> TripPlan:
    repaired = dict(data)

    if "days" not in repaired or not isinstance(repaired["days"], list):
        repaired["days"] = []

    for day in repaired["days"]:
        if not isinstance(day, dict):
            continue
        day.setdefault("description", "")
        day.setdefault("transportation", "公共交通")
        day.setdefault("accommodation", "经济型酒店")
        day.setdefault("attractions", [])
        day.setdefault("meals", [])

        for attr in day.get("attractions", []):
            if not isinstance(attr, dict):
                continue
            attr.setdefault("address", "")
            attr.setdefault("description", "")
            attr.setdefault("visit_duration", 120)
            attr.setdefault("category", "景点")
            attr.setdefault("ticket_price", 0)
            if "location" not in attr or not isinstance(attr["location"], dict):
                attr["location"] = {"longitude": 116.397128, "latitude": 39.916527}

        for meal in day.get("meals", []):
            if not isinstance(meal, dict):
                continue
            meal.setdefault("name", "")
            meal.setdefault("estimated_cost", 0)

    repaired.setdefault("weather_info", [])
    repaired.setdefault("overall_suggestions", "")

    return TripPlan(**repaired)


def parse_structured_output(text: str) -> TripPlan:
    data = parse_json_safely(text)
    if data is None:
        raise StructuredOutputError(
            "LLM 输出无法解析为有效 JSON",
            raw_output=text[:500],
        )
    return validate_trip_plan(data)
