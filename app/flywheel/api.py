"""flywheel/api.py — 数据飞轮 API 端点"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.flywheel.db import get_db
from app.flywheel.feedback import FeedbackCreate, Feedback

router = APIRouter(prefix="/flywheel", tags=["flywheel"])


@router.post("/feedback")
async def submit_feedback(fb: FeedbackCreate) -> dict:
    """提交用户反馈（评分 1-5）。"""
    db = get_db()
    ok = db.save_feedback(trace_id=fb.trace_id, score=fb.score,
                          category=fb.category, comment=fb.comment)
    if not ok:
        raise HTTPException(status_code=404, detail=f"trace_id {fb.trace_id} 不存在")
    return {"status": "ok", "trace_id": fb.trace_id, "score": fb.score}


@router.get("/stats")
async def flywheel_stats() -> dict:
    """飞轮数据概览。"""
    return get_db().stats()


@router.get("/low-scores")
async def low_scores(min_score: int = 3, limit: int = 50) -> list[dict]:
    """低分请求列表。"""
    return get_db().get_low_score_requests(min_score=min_score, limit=limit)


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str) -> dict:
    """获取指定请求的 trace 详情。"""
    req = get_db().get_request(trace_id)
    if not req:
        raise HTTPException(status_code=404, detail="trace_id 不存在")
    traces = get_db().get_request_traces(trace_id)
    return {"request": req, "events": traces}
