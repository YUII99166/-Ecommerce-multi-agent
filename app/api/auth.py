"""auth — 登录 / 注册 / 用户信息"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth.jwt import create_token, require_auth

router = APIRouter(prefix="/auth", tags=["auth"])

# 演示用内存用户存储（生产环境替换为数据库）
_users: dict[str, dict] = {
    "demo": {"password": "", "user_id": "U-10086", "role": "buyer", "nickname": "体验用户"},
    "test": {"password": "", "user_id": "U-TEST", "role": "buyer", "nickname": "测试用户"},
    "agent": {"password": "", "user_id": "CS-001", "role": "customer_service", "nickname": "客服小张"},
    "admin": {"password": "", "user_id": "A-001", "role": "admin", "nickname": "管理员"},
}


class LoginRequest(BaseModel):
    username: str
    password: str = ""


class RegisterRequest(BaseModel):
    username: str
    password: str = ""


class UserInfo(BaseModel):
    user_id: str
    username: str
    role: str
    nickname: str


@router.post("/login")
async def login(req: LoginRequest):
    user = _users.get(req.username)
    if not user or user["password"] != req.password:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_token(user["user_id"], user["role"])
    return {
        "token": token,
        "user": UserInfo(
            user_id=user["user_id"],
            username=req.username,
            role=user["role"],
            nickname=user["nickname"],
        ),
    }


@router.post("/register")
async def register(req: RegisterRequest):
    if req.username in _users:
        raise HTTPException(status_code=409, detail="用户名已存在")
    user_id = f"U-{10000 + len(_users)}"
    _users[req.username] = {
        "password": req.password,
        "user_id": user_id,
        "role": "buyer",
        "nickname": req.username,
    }
    token = create_token(user_id, "buyer")
    return {
        "token": token,
        "user": UserInfo(
            user_id=user_id,
            username=req.username,
            role="buyer",
            nickname=req.username,
        ),
    }


@router.get("/me")
async def me(payload: dict = Depends(require_auth)):
    """返回当前用户信息"""
    for name, user in _users.items():
        if user["user_id"] == payload["user_id"]:
            return UserInfo(
                user_id=user["user_id"],
                username=name,
                role=user["role"],
                nickname=user["nickname"],
            )
    raise HTTPException(status_code=404, detail="用户不存在")
