"""digital_human — Duix 数字人服务封装

调用 Duix.Avatar 开源版 HTTP API 生成数字人播报视频。
"""

import uuid
import logging
from pathlib import Path

import httpx

from app.config import get_settings

log = logging.getLogger("digital_human")

# 内置形象列表
AVATARS = ["female01", "female02", "male01", "male02"]

# 支持语言
LANGUAGES = ["zh-CN", "en-US", "ja-JP"]


async def generate_video(
    text: str,
    avatar_id: str = "female01",
    language: str = "zh-CN",
) -> bytes:
    """调用 Duix API 生成数字人播报视频，返回原始 MP4 字节。"""
    settings = get_settings()
    url = f"{settings.duix_base_url}/v1/video"

    payload = {
        "text": text,
        "avatar_id": avatar_id,
        "language": language,
    }

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        return resp.content


async def generate_video_save(
    text: str,
    avatar_id: str = "female01",
    language: str = "zh-CN",
) -> dict:
    """生成数字人视频并保存到静态目录，返回文件信息。"""
    settings = get_settings()
    video_bytes = await generate_video(text, avatar_id, language)

    output_dir = Path(settings.duix_output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"dh_{uuid.uuid4().hex[:12]}.mp4"
    file_path = output_dir / filename

    file_path.write_bytes(video_bytes)

    return {
        "url": f"/static/videos/{filename}",
        "filename": filename,
        "size_bytes": len(video_bytes),
        "avatar_id": avatar_id,
    }
