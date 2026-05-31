"""digital_human — 数字人 API 路由

- POST /api/digital-human/speak — 文字转数字人播报视频
"""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.digital_human import generate_video_save, AVATARS

log = logging.getLogger("digital_human")
router = APIRouter(prefix="/digital-human", tags=["digital-human"])


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500, description="播报文本")
    avatar_id: str = Field("female01", description="形象ID")
    language: str = Field("zh-CN", description="语种")


class SpeakResponse(BaseModel):
    url: str = Field(..., description="视频访问URL")
    avatar_id: str = Field(..., description="使用的形象")


@router.post("/speak", response_model=SpeakResponse)
async def digital_human_speak(req: SpeakRequest):
    """文字转数字人播报视频"""
    if req.avatar_id not in AVATARS:
        raise HTTPException(status_code=400, detail=f"不支持的形象，可选: {AVATARS}")

    try:
        info = await generate_video_save(req.text, req.avatar_id, req.language)
        return SpeakResponse(url=info["url"], avatar_id=req.avatar_id)
    except Exception as e:
        log.error("digital_human speak error: %s", str(e)[:120])
        raise HTTPException(status_code=502, detail=f"数字人生成失败: {str(e)[:100]}")
