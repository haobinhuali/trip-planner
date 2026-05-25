"""LLM 服务封装"""

from typing import Optional
from hello_agents import HelloAgentsLLM
from loguru import logger

from ..config import get_settings


_llm_instance: Optional[HelloAgentsLLM] = None


def get_llm() -> HelloAgentsLLM:
    global _llm_instance
    if _llm_instance is not None:
        return _llm_instance

    settings = get_settings()
    _llm_instance = HelloAgentsLLM(
        timeout=settings.llm_timeout,
        max_retries=settings.llm_max_retries,
    )

    logger.info(
        f"LLM 服务初始化 | provider={_llm_instance.provider} | "
        f"model={_llm_instance.model}"
    )
    return _llm_instance


def reset_llm() -> None:
    global _llm_instance
    _llm_instance = None
