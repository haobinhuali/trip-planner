"""统一配置管理模块"""

import os
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()

helloagents_env = Path(__file__).parent.parent.parent.parent / "HelloAgents" / ".env"
if helloagents_env.exists():
    load_dotenv(helloagents_env, override=False)


class Settings(BaseSettings):
    app_name: str = "HelloAgents智能旅行助手"
    app_version: str = "2.0.0"
    debug: bool = False

    host: str = "0.0.0.0"
    port: int = 8000

    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"

    amap_api_key: str = ""
    amap_mcp_command: str = "uvx"
    amap_mcp_server: str = "amap-mcp-server"
    amap_tool_timeout: int = 30

    unsplash_access_key: str = ""
    unsplash_secret_key: str = ""

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4"

    llm_timeout: int = 180
    llm_max_retries: int = 2

    enable_fallback: bool = True
    max_attractions_per_day: int = 3
    max_travel_days: int = 30

    log_level: str = "INFO"
    log_format: str = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"

    def get_cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def llm_api_key(self) -> str:
        return os.getenv("LLM_API_KEY") or self.openai_api_key

    @property
    def llm_base_url(self) -> str:
        return os.getenv("LLM_BASE_URL") or self.openai_base_url

    @property
    def llm_model(self) -> str:
        return os.getenv("LLM_MODEL_ID") or self.openai_model

    @property
    def mcp_server_command(self) -> List[str]:
        return [self.amap_mcp_command, self.amap_mcp_server]


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def validate_config() -> List[str]:
    errors = []
    warnings = []
    settings = get_settings()

    if not settings.amap_api_key:
        errors.append("AMAP_API_KEY 未配置，高德地图服务不可用")

    if not settings.llm_api_key:
        warnings.append("LLM_API_KEY 或 OPENAI_API_KEY 未配置，LLM 功能可能无法使用")

    return errors + warnings
