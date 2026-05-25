"""自定义异常层次结构"""


class TripPlannerError(Exception):
    """旅行规划系统基础异常"""

    def __init__(self, message: str, detail: str = ""):
        self.message = message
        self.detail = detail
        super().__init__(message)


class ConfigError(TripPlannerError):
    """配置错误"""


class MCPToolError(TripPlannerError):
    """MCP 工具调用异常"""

    def __init__(self, tool_name: str, message: str, detail: str = ""):
        self.tool_name = tool_name
        super().__init__(f"MCP工具[{tool_name}]调用失败: {message}", detail)


class LLMError(TripPlannerError):
    """LLM 调用异常"""


class StructuredOutputError(TripPlannerError):
    """结构化输出解析异常"""

    def __init__(self, message: str, raw_output: str = ""):
        self.raw_output = raw_output
        super().__init__(message)


class OrchestratorError(TripPlannerError):
    """编排流程异常"""
