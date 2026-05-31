"""voice — 语音识别 (ASR) + 语音合成 (TTS)

ASR: GLM-ASR-2512 — 音频转文字
TTS: GLM-TTS-Clone → GLM-TTS — 文字转语音（支持音色克隆）
"""
import json
import logging
from pathlib import Path
from typing import BinaryIO, Optional

import httpx

from app.config import get_settings

log = logging.getLogger("voice")

ASR_URL = "https://open.bigmodel.cn/api/paas/v4/audio/transcriptions"
TTS_URL = "https://open.bigmodel.cn/api/paas/v4/audio/speech"
CLONE_URL = "https://open.bigmodel.cn/api/paas/v4/voice/clone"


def _headers() -> dict:
    settings = get_settings()
    key = settings.zhipuai_api_key or settings.embedding_api_key
    if not key:
        raise RuntimeError("zhipuai_api_key 未配置（可复用 EMBEDDING_API_KEY）")
    return {"Authorization": f"Bearer {key}"}


def _guess_audio_mime(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".aac": "audio/aac",
        ".flac": "audio/flac",
        ".ogg": "audio/ogg",
        ".webm": "audio/webm",
    }.get(ext, "audio/wav")


# ─── ASR: 语音识别 ───


async def asr_transcribe(audio_data: bytes, filename: str = "audio.wav") -> str:
    """将音频数据发送到 GLM-ASR-2512 识别，返回文字。"""
    content_type = _guess_audio_mime(filename)
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            ASR_URL,
            headers=_headers(),
            data={"model": "glm-asr-2512", "stream": "false"},
            files={"file": (filename, audio_data, content_type)},
        )
    if resp.status_code != 200:
        log.error("ASR error  status=%s  body=%s", resp.status_code, resp.text[:500])
        raise RuntimeError(f"ASR 识别失败: {resp.status_code} {resp.text[:200]}")

    result = resp.json()
    return result.get("text", "") or result.get("result", "") or ""


async def asr_transcribe_stream(
    audio_data: bytes, filename: str = "audio.wav"
) -> list[str]:
    """流式 ASR，返回片段列表。"""
    chunks: list[str] = []
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream(
            "POST",
            ASR_URL,
            headers=_headers(),
            data={"model": "glm-asr-2512", "stream": "true"},
            files={"file": (filename, audio_data, "audio/wav")},
        ) as resp:
            if resp.status_code != 200:
                error_body = await resp.aread()
                raise RuntimeError(
                    f"ASR stream error: {resp.status_code} {error_body[:200]}"
                )
            async for line in resp.aiter_lines():
                line = line.strip()
                if line.startswith("data:"):
                    try:
                        payload = json.loads(line[5:].strip())
                        delta = payload.get("text", "") or payload.get("delta", "")
                        if delta:
                            chunks.append(delta)
                    except json.JSONDecodeError:
                        pass
    return chunks


# ─── TTS: 语音合成 ───


async def tts_speak(
    text: str,
    voice_name: str = "",
    speed: float = 1.0,
    output_format: str = "wav",
) -> bytes:
    """将文字转为语音，返回音频字节。

    voice_name 为空时使用默认音色，否则使用克隆的音色。
    """
    payload = {
        "model": "glm-tts",
        "input": text,
        "response_format": output_format,
        "speed": speed,
        "stream": False,
    }
    if voice_name:
        payload["voice"] = voice_name

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            TTS_URL,
            headers={**_headers(), "Content-Type": "application/json"},
            json=payload,
        )
    if resp.status_code == 429:
        raise RuntimeError("TTS 额度不足，请前往 https://bigmodel.cn 充值")
    elif resp.status_code != 200:
        log.error("TTS error  status=%s  body=%s", resp.status_code, resp.text[:500])
        raise RuntimeError(f"TTS 合成失败: {resp.status_code}")

    return resp.content


# ─── 音色克隆 ───


async def clone_voice(
    audio_data: bytes,
    text: str = "",
    voice_name: str = "cloned_voice",
    filename: str = "sample.wav",
) -> str:
    """上传 3 秒以上的语音样本进行音色克隆，返回 voice_name。"""
    settings = get_settings()
    # 先上传音频文件获取 file_id
    upload_url = "https://open.bigmodel.cn/api/paas/v4/files/upload"

    async with httpx.AsyncClient(timeout=120) as client:
        # Step 1: 上传文件
        file_resp = await client.post(
            upload_url,
            headers=_headers(),
            data={"purpose": "voice_clone"},
            files={"file": (filename, audio_data, "audio/wav")},
        )
        if file_resp.status_code != 200:
            raise RuntimeError(f"文件上传失败: {file_resp.status_code} {file_resp.text[:200]}")

        file_info = file_resp.json()
        file_id = file_info.get("id", "")

        # Step 2: 发起克隆
        clone_payload = {
            "model": "glm-tts-clone",
            "voice_name": voice_name,
            "file_id": file_id,
        }
        if text:
            clone_payload["text"] = text

        clone_resp = await client.post(
            CLONE_URL,
            headers={**_headers(), "Content-Type": "application/json"},
            json=clone_payload,
        )
        if clone_resp.status_code != 200:
            log.error(
                "Clone error  status=%s  body=%s",
                clone_resp.status_code,
                clone_resp.text[:500],
            )
            raise RuntimeError(f"音色克隆失败: {clone_resp.status_code}")

    return voice_name
