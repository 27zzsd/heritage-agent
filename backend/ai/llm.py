import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


PROJECT_ROOT = Path(__file__).resolve().parent.parent
# 项目 .env 优先于系统中可能残留的同名环境变量（例如旧的 DASHSCOPE_API_KEY），
# 避免改了 backend/.env 但后端仍在使用系统里的旧 Key。
load_dotenv(PROJECT_ROOT / ".env", override=True)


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
        # 不使用 Windows 系统代理：本机系统代理访问 DashScope 会断开连接，
        # 模型接口直连可以正常返回；这里显式让 httpx 忽略环境/系统代理。
        http_client=httpx.Client(trust_env=False),
    )
