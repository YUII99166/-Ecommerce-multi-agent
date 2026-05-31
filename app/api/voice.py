"""voice — 语音 API 路由

- POST /api/voice/asr  — 上传音频，返回识别文字
- POST /api/voice/tts  — 发送文字，返回音频文件
- POST /api/voice/clone — 上传语音样本，创建音色克隆
"""
import logging
from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from fastapi.responses import Response

from app.services.voice import (
    asr_transcribe,
    tts_speak,
    clone_voice,
)

log = logging.getLogger("voice")

router = APIRouter(prefix="/voice", tags=["voice"])

MAX_AUDIO_SIZE = 25 * 1024 * 1024  # 25 MB


@router.post("/asr")
async def speech_to_text(
    file: UploadFile = File(..., description="音频文件（wav/mp3/m4a，≤25MB，≤30秒）"),
):
    """语音识别 — GLM-ASR-2512

    上传音频文件，返回识别出的文字。
    """
    audio_data = await file.read()
    if len(audio_data) > MAX_AUDIO_SIZE:
        raise HTTPException(status_code=413, detail="文件大小超过 25MB 限制")

    filename = file.filename or "audio.wav"
    try:
        text = await asr_transcribe(audio_data, filename)
        return {"text": text}
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/tts")
async def text_to_speech(
    text: str = Form(..., description="要合成语音的文字"),
    voice_name: str = Form("", description="克隆音色名称（留空用默认音色）"),
    speed: float = Form(1.0, description="语速 0.5~2.0"),
    output_format: str = Form("wav", description="输出格式 wav/mp3"),
):
    """语音合成 — GLM-TTS / GLM-TTS-Clone

    将文字转为语音，返回音频文件。
    """
    if not text:
        raise HTTPException(status_code=422, detail="文字内容不能为空")
    if len(text) > 2000:
        raise HTTPException(status_code=422, detail="文字过长，请限制在 2000 字以内")

    try:
        audio_bytes = await tts_speak(text, voice_name, speed, output_format)
        media_type = "audio/wav" if output_format == "wav" else "audio/mpeg"
        return Response(content=audio_bytes, media_type=media_type)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/clone")
async def voice_clone(
    file: UploadFile = File(..., description="语音样本（≥3秒，wav/mp3/m4a）"),
    text: str = Form("", description="样本对应的文字内容（可选，可提升克隆质量）"),
    voice_name: str = Form("cloned_voice", description="自定义音色名称"),
):
    """音色克隆 — GLM-TTS-Clone

    上传 3 秒以上的语音样本，创建一个音色克隆。
    之后在 TTS 接口传入 voice_name 即可使用该音色。
    """
    audio_data = await file.read()
    if len(audio_data) > MAX_AUDIO_SIZE:
        raise HTTPException(status_code=413, detail="文件大小超过 25MB 限制")

    filename = file.filename or "sample.wav"
    try:
        name = await clone_voice(audio_data, text, voice_name, filename)
        return {"voice_name": name, "message": "音色克隆成功"}
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
