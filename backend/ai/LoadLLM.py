"""兼容旧函数名：统一使用 ai.llm.load_llm 的 .env 配置。"""

from ai.llm import load_llm


def load_model():
    return load_llm()
