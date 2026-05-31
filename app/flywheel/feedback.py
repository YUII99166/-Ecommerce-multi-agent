"""flywheel/feedback.py — 反馈数据模型"""

from pydantic import BaseModel, Field


class FeedbackCreate(BaseModel):
    trace_id: str = Field(..., description="trace ID")
    score: int = Field(..., ge=1, le=5, description="评分 1-5")
    category: str = Field(default="", description="反馈分类")
    comment: str = Field(default="", max_length=500, description="反馈文本")


class Feedback(BaseModel):
    id: int
    trace_id: str
    score: int
    category: str
    comment: str
    created_at: str
