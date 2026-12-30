from fastapi import APIRouter, Query

from chat.entity.EmailCodeEntity import EmailCodeRequest, VerifyEmailCodeRequest
from chat.service import userservice


user_router = APIRouter()


@user_router.post(
    path="/sendEmailCode",
    summary="发送邮箱验证码",
)
def send_email_code(request: EmailCodeRequest):
    return userservice.send_email(request.email)


@user_router.get(
    path="/sendEmail",
    summary="发送登录验证码",
)
def send_email(email: str = Query(..., min_length=3, max_length=255)):
    return userservice.send_login_code(email)


@user_router.post(
    path="/verifyEmailCode",
    summary="验证邮箱验证码",
)
def verify_email_code(request: VerifyEmailCodeRequest):
    return userservice.verify_email_code(request.email, request.code)


@user_router.post(
    path="/checkCode",
    summary="校验邮箱验证码",
)
def check_code(request: VerifyEmailCodeRequest):
    return userservice.check_login_code(request.email, request.code)
