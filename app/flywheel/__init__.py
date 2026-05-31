"""flywheel — 数据飞轮模块

数据飞轮闭环：
  用户请求 → Agent 响应 → 用户反馈 → 持久化分析 → 优化迭代

存储：
  SQLite 零依赖，存储于 ./data/flywheel.db
"""

from app.flywheel.db import FlywheelDB, get_db
from app.flywheel.feedback import Feedback, FeedbackCreate

__all__ = ["FlywheelDB", "get_db", "Feedback", "FeedbackCreate"]
