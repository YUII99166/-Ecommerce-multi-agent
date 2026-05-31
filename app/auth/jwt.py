"""JWT 鉴权 — 签发 + 验证"""

from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from fastapi import Header, HTTPException

from app.config import get_settings


def create_token(user_id: str, role: str = "buyer") -> str:
    settings = get_settings()
    payload = {
        "user_id": user_id,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_token(token: str) -> dict | None:
    try:
        settings = get_settings()
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


async def require_auth(authorization: str = Header("")) -> dict:
    """FastAPI 依赖注入 — 要求登录"""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或 token 无效")
    payload = verify_token(authorization[7:])
    if not payload:
        raise HTTPException(status_code=401, detail="token 已过期或无效")
    return payload


async def optional_auth(authorization: str = Header("")) -> dict | None:
    """可选鉴权 — 有 token 就解析，没有也不报错"""
    if not authorization.startswith("Bearer "):
        return None
    return verify_token(authorization[7:])
