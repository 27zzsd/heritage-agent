import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def load_llm() -> ChatOpenAI:
    """按项目 .env 中的配置创建并返回通义千问模型。"""
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("没有在项目 .env 中读取到 DASHSCOPE_API_KEY")

    return ChatOpenAI(
        model=os.getenv("DASHSCOPE_MODEL", "qwen4-max"),
        api_key=api_key,
        base_url=os.getenv(
            "DASHSCOPE_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        ),
        streaming=True,
        temperature=0.7,
    )
