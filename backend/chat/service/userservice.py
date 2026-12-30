import os
import re
import secrets
import smtplib
from email.mime.text import MIMEText
from pathlib import Path

from dotenv import load_dotenv

from chat.dao import UserDao
from ai.load_redis import close_redis_conn, get_redis_conn
from common.security import create_access_token


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

CODE_TTL_SECONDS = 60
CODE_KEY_PREFIX = "email:code:"
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _generate_code():
    return f"{secrets.randbelow(10000):04d}"


def _code_key(email):
    return f"{CODE_KEY_PREFIX}{email}"


def _save_code(email, code):
    """把验证码写入 Redis，并设置 60 秒过期。重复发送会覆盖旧验证码。"""
    conn = None
    try:
        conn = get_redis_conn()
        conn.setex(_code_key(email), CODE_TTL_SECONDS, code)
    finally:
        close_redis_conn(conn)


def send_email(email):
    """生成 4 位验证码发送到指定邮箱，并保存 60 秒有效期。"""
    email = (email or "").strip().lower()
    if not EMAIL_PATTERN.match(email):
        return {"code": 400, "msg": "邮箱格式不正确", "data": None}

    sender = (os.getenv("SENDER_EMAIL") or "").strip()
    sender_pwd = os.getenv("SENDER_EMAIL_PASSWORD") or ""
    smtp_host = (os.getenv("SMTP_HOST") or "").strip()
    smtp_port_text = (os.getenv("SMTP_PORT") or "").strip()
    if not all([sender, sender_pwd, smtp_host, smtp_port_text]):
        return {"code": 500, "msg": "邮件服务未配置完整", "data": None}

    try:
        smtp_port = int(smtp_port_text)
    except ValueError:
        return {"code": 500, "msg": "SMTP端口配置不正确", "data": None}

    code = _generate_code()
    content = f"你的验证码为：{code}，有效期 {CODE_TTL_SECONDS} 秒，请勿泄露给他人。"
    message = MIMEText(content, "plain", "utf-8")
    message["From"] = sender
    message["To"] = email
    message["Subject"] = "世界遗产时空图谱智能体 - 邮箱验证码"

    smtp = None
    try:
        smtp = smtplib.SMTP(host=smtp_host, port=smtp_port, timeout=20)
        smtp.starttls()
        smtp.login(sender, sender_pwd)
        smtp.sendmail(sender, [email], message.as_string())
    except Exception as exc:
        print(f"邮件发送失败：{type(exc).__name__}: {exc}")
        return {"code": 500, "msg": "发送失败", "data": None}
    finally:
        if smtp is not None:
            try:
                smtp.quit()
            except Exception:
                pass

    try:
        _save_code(email, code)
    except Exception as exc:
        print(f"验证码保存失败：{type(exc).__name__}: {exc}")
        return {"code": 500, "msg": "验证码保存失败", "data": None}

    return {"code": 200, "msg": "发送成功", "data": {"expires_in": CODE_TTL_SECONDS}}


def send_login_code(email):
    """邮箱验证码登录：只给 users 表中已登记的邮箱发验证码。"""
    email = (email or "").strip().lower()
    if not EMAIL_PATTERN.match(email):
        return {"code": 400, "msg": "邮箱格式不正确", "data": None}
    try:
        users = UserDao.check_email(email)
    except Exception as exc:
        print(f"查询用户失败：{type(exc).__name__}: {exc}")
        return {"code": 500, "msg": "用户查询失败", "data": None}
    if not users:
        return {"code": 400, "msg": "邮箱未注册，请联系管理员添加用户", "data": None}

    result = send_email(email)
    if result.get("code") == 200:
        return {"code": 200, "msg": "发送成功", "data": users[0]["username"]}
    return result


def verify_email_code(email, code):
    """检查验证码是否一致、未使用且未超过 60 秒有效期。"""
    email = (email or "").strip().lower()
    code = (code or "").strip()
    if not EMAIL_PATTERN.match(email):
        return {"code": 400, "msg": "邮箱格式不正确", "data": None}
    if not code:
        return {"code": 400, "msg": "请输入验证码", "data": None}

    conn = None
    try:
        conn = get_redis_conn()
        key = _code_key(email)
        stored_code = conn.get(key)
        if stored_code is None:
            return {"code": 400, "msg": "验证码不存在或已过期", "data": None}
        if str(stored_code) != code:
            return {"code": 400, "msg": "验证码错误", "data": None}

        # 验证成功后立即删除，保证验证码只能使用一次
        conn.delete(key)
        return {"code": 200, "msg": "验证成功", "data": {"verified": True}}
    except Exception as exc:
        print(f"验证码校验失败：{type(exc).__name__}: {exc}")
        return {"code": 500, "msg": "验证码校验失败", "data": None}
    finally:
        close_redis_conn(conn)


def check_login_code(email, code):
    """验证码正确时返回用户信息，供邮箱验证码登录使用。"""
    normalized_email = (email or "").strip().lower()
    result = verify_email_code(normalized_email, code)
    if result.get("code") != 200:
        return result

    try:
        users = UserDao.check_email(normalized_email)
    except Exception as exc:
        print(f"查询用户失败：{type(exc).__name__}: {exc}")
        return {"code": 500, "msg": "用户查询失败", "data": None}
    if not users:
        return {"code": 400, "msg": "邮箱未注册", "data": None}

    user = users[0]
    access_token = create_access_token(user)
    return {
        "code": 200,
        "msg": "验证码正确",
        "data": {
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": user["id"],
            "username": user["username"],
            "email": normalized_email,
        },
    }


if __name__ == "__main__":
    # 直接运行时给自己发一封测试邮件
    print(send_email(os.getenv("SENDER_EMAIL", "")))
