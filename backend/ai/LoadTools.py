"""兼容入口：原来的医疗/天气工具已全部替换为世界遗产只读工具。

保留这个文件名，是为了让后续接入 JWT 或旧 import 路径无需改变。
"""

from ai.heritage_tools import (  # noqa: F401
    LOCAL_SOURCE_NOTE,
    SYSTEM_PROMPT,
    TOOLS,
    llm,
    tools_map,
)

__all__ = ["LOCAL_SOURCE_NOTE", "SYSTEM_PROMPT", "TOOLS", "llm", "tools_map"]
