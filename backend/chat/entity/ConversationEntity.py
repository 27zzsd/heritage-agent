from typing import Optional

from pydantic import BaseModel, Field


class ConversationEntity(BaseModel):
    """前端保存一轮问答时提交的数据。"""

    question: str = Field(..., min_length=1, max_length=255)
    answer: str = Field(..., min_length=1)
    # 兼容旧请求体；实际保存时以 JWT 当前用户为准，不使用这个字段
    username: Optional[str] = Field(None, min_length=1, max_length=255)
    parent_id: int = 0
