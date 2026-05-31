"""API 路由注册"""

from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.human import router as human_router
from app.api.voice import router as voice_router
from app.api.digital_human import router as digital_human_router
from app.api.orders import router as orders_router
from app.flywheel.api import router as flywheel_router

api_router = APIRouter(prefix="/api")
api_router.include_router(auth_router)
api_router.include_router(human_router)
api_router.include_router(voice_router)
api_router.include_router(digital_human_router)
api_router.include_router(orders_router)
api_router.include_router(flywheel_router)


__all__ = ["api_router"]
