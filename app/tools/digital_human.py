"""digital_human — 数字人工具

Agent 可调用此工具生成数字人播报视频。
"""

from langchain_core.tools import tool

from app.services.digital_human import generate_video_save


@tool
async def digital_human_speak(
    text: str,
    avatar_id: str = "female01",
    language: str = "zh-CN",
) -> str:
    """生成数字人播报视频。当需要以数字人形象向用户播报信息时调用此工具。

    Args:
        text: 播报文本内容（建议 200 字以内）
        avatar_id: 形象ID，可选 female01/female02/male01/male02
        language: 语种，可选 zh-CN/en-US/ja-JP
    """
    try:
        info = await generate_video_save(text, avatar_id, language)
        return f"数字人视频已生成：{info['url']}（文件大小：{info['size_bytes']} 字节）"
    except Exception as e:
        return f"数字人视频生成失败：{str(e)}"
