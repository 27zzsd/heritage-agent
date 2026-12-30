"""最小 JWT 认证：签发、解码、FastAPI 当前用户依赖。

- 不实现密码登录/角色 RBAC/刷新 token（本机课程设计不需要）；
- 用户身份由 JWT 的 sub 查 users 表得到，不信任客户端传的 username；
- 普通接口只从 Authorization: Bearer 读取；
- /chat 为了兼容 EventSource，额外允许 access_token query（仅本机演示使用）。
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from chat.dao import UserDao


BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

SECRET_KEY = (os.getenv("SECRET_KEY") or "").strip()
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120"))
ADMIN_PASSWORD = (os.getenv("ADMIN_PASSWORD") or "").strip()
ADMIN_TOKEN_EXPIRE_MINUTES = int(os.getenv("ADMIN_TOKEN_EXPIRE_MINUTES", "120"))

if not SECRET_KEY:
    raise RuntimeError("backend/.env 缺少 SECRET_KEY，请先生成随机长字符串")

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="未登录或登录已过期",
        headers={"WWW-Authenticate": "Bearer"},
    )


def create_access_token(user: dict, expires_minutes: int | None = None) -> str:
    """根据 users 行签发 JWT；sub 使用 user_id 字符串。"""
    user_id = user.get("id") if user else None
    username = (user or {}).get("username")
    if user_id is None or not username:
        raise ValueError("用户缺少 id 或 username，无法签发 token")

    now = datetime.now(timezone.utc)
    minutes = ACCESS_TOKEN_EXPIRE_MINUTES if expires_minutes is None else expires_minutes
    payload = {
        "sub": str(user_id),
        "username": username,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_admin_token(expires_minutes: int | None = None) -> str:
    """管理员 token：独立角色，不和普通用户 JWT 混用。"""
    now = datetime.now(timezone.utc)
    minutes = (
        ADMIN_TOKEN_EXPIRE_MINUTES
        if expires_minutes is None
        else expires_minutes
    )
    payload = {
        "sub": "admin",
        "username": "管理员",
        "role": "admin",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise _unauthorized() from exc
    if not payload.get("sub") or not payload.get("username"):
        raise _unauthorized()
    return payload


def _user_from_token(token: str) -> dict:
    payload = decode_token(token)
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise _unauthorized() from exc

    try:
        user = UserDao.get_by_id(user_id)
    except Exception as exc:
        print(f"[security] 查询当前用户失败：{type(exc).__name__}")
        raise HTTPException(status_code=503, detail="用户服务暂时不可用") from exc

    # 用户被删除或用户名变化后，旧 token 立即失效
    if not user or user.get("username") != payload.get("username"):
        raise _unauthorized()
    return {
        "id": user["id"],
        "username": user["username"],
        "email": user.get("email"),
    }


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """普通接口：只接受 Authorization: Bearer <token>。"""
    if credentials is None or not credentials.credentials:
        raise _unauthorized()
    return _user_from_token(credentials.credentials)


def get_current_user_allow_query(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """聊天 SSE：优先 header，其次 access_token query（仅为 EventSource 兼容）。"""
    token = credentials.credentials if credentials else None
    if not token:
        token = request.query_params.get("access_token")
    if not token:
        raise _unauthorized()
    return _user_from_token(token)


def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """管理员接口依赖：只接受 role=admin 的管理员 JWT。"""
    if credentials is None or not credentials.credentials:
        raise _unauthorized()
    payload = decode_token(credentials.credentials)
    if payload.get("role") != "admin" or payload.get("sub") != "admin":
        raise HTTPException(
            status_code=403,
            detail="需要管理员权限",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"sub": "admin", "username": "管理员", "role": "admin"}
