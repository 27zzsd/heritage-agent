from pydantic import BaseModel, Field


class EmailCodeRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="接收验证码的邮箱")


class VerifyEmailCodeRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="接收验证码的邮箱")
    code: str = Field(..., min_length=4, max_length=8, description="邮箱收到的验证码")
