"""flywheel/db.py — SQLite 持久化层

三张表：
  - flywheel_requests: 请求级摘要（用户、意图、Agent、耗时）
  - flywheel_traces:    Trace 事件明细（关联 request_id）
  - flywheel_feedback:  用户反馈（关联 request_id）
"""

import sqlite3
import json
import os
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import get_settings

_DB_PATH: Path | None = None
_local = threading.local()


def _get_connection() -> sqlite3.Connection:
    """每个线程独立连接，避免跨线程共用。"""
    if not hasattr(_local, "conn") or _local.conn is None:
        path = _db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        _local.conn = conn
    return _local.conn


def _db_path() -> Path:
    global _DB_PATH
    if _DB_PATH is None:
        base = get_settings().chroma_persist_path.rstrip("/\\")
        _DB_PATH = Path(base).parent / "data" / "flywheel.db"
    return _DB_PATH


# ─── Schema ───

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS flywheel_requests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id        TEXT NOT NULL UNIQUE,
    session_id      TEXT NOT NULL DEFAULT '',
    user_id         TEXT NOT NULL DEFAULT '',
    message         TEXT NOT NULL DEFAULT '',
    intent          TEXT DEFAULT '',
    agent           TEXT DEFAULT '',
    confidence      REAL DEFAULT 0.0,
    path_level      TEXT DEFAULT '',
    duration_ms     REAL DEFAULT 0.0,
    token_count     INTEGER DEFAULT 0,
    feedback_score  INTEGER DEFAULT NULL,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS flywheel_traces (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id      INTEGER NOT NULL REFERENCES flywheel_requests(id),
    seq             INTEGER NOT NULL,
    event_type      TEXT NOT NULL,
    event_data      TEXT NOT NULL DEFAULT '{}',
    duration_ms     REAL DEFAULT 0.0,
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_traces_request ON flywheel_traces(request_id);
CREATE INDEX IF NOT EXISTS idx_traces_type ON flywheel_traces(event_type);
CREATE INDEX IF NOT EXISTS idx_requests_feedback ON flywheel_requests(feedback_score);
CREATE INDEX IF NOT EXISTS idx_requests_created ON flywheel_requests(created_at);

CREATE TABLE IF NOT EXISTS flywheel_feedback (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id      INTEGER NOT NULL REFERENCES flywheel_requests(id),
    trace_id        TEXT NOT NULL,
    score           INTEGER NOT NULL CHECK(score >= 1 AND score <= 5),
    category        TEXT DEFAULT '',
    comment         TEXT DEFAULT '',
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_feedback_request ON flywheel_feedback(request_id);

CREATE TABLE IF NOT EXISTS flywheel_patterns (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    query           TEXT NOT NULL,
    intent          TEXT NOT NULL DEFAULT '',
    agent           TEXT DEFAULT '',
    confidence      REAL DEFAULT 0.0,
    score           INTEGER NOT NULL,
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_patterns_created ON flywheel_patterns(created_at);
"""


class FlywheelDB:
    """数据飞轮存储操作。"""

    def __init__(self):
        conn = _get_connection()
        conn.executescript(SCHEMA_SQL)

    # ─── 请求写入 ───

    def save_request(self, trace_id: str, data: dict) -> int:
        """写入请求摘要，返回 request_id。"""
        conn = _get_connection()
        conn.execute("""
            INSERT OR IGNORE INTO flywheel_requests
                (trace_id, session_id, user_id, message, intent, agent,
                 confidence, path_level, duration_ms, token_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            trace_id,
            data.get("session_id", ""),
            data.get("user_id", ""),
            data.get("message", "")[:500],
            data.get("intent", ""),
            data.get("agent", ""),
            data.get("confidence", 0.0),
            data.get("path_level", ""),
            data.get("duration_ms", 0.0),
            data.get("token_count", 0),
            data.get("created_at", datetime.now(timezone.utc).isoformat()),
        ))
        conn.commit()
        row = conn.execute("SELECT id FROM flywheel_requests WHERE trace_id = ?", (trace_id,)).fetchone()
        return row["id"] if row else 0

    def update_request(self, trace_id: str, updates: dict):
        """更新请求记录（如补填 intent、duration）。"""
        if not updates:
            return
        sets = []
        params = []
        for k, v in updates.items():
            sets.append(f"{k} = ?")
            params.append(v)
        params.append(trace_id)
        conn = _get_connection()
        conn.execute(f"UPDATE flywheel_requests SET {', '.join(sets)} WHERE trace_id = ?", params)
        conn.commit()

    # ─── Trace 事件写入 ───

    def save_traces(self, request_id: int, events: list[dict]):
        """批量写入 trace 事件。"""
        conn = _get_connection()
        now = datetime.now(timezone.utc).isoformat()
        rows = []
        for ev in events:
            rows.append((
                request_id,
                ev.get("seq", 0),
                ev.get("type", ""),
                json.dumps(ev.get("data", {}), ensure_ascii=False, default=str),
                ev.get("duration_ms", 0.0),
                now,
            ))
        conn.executemany("""
            INSERT INTO flywheel_traces
                (request_id, seq, event_type, event_data, duration_ms, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, rows)
        conn.commit()

    # ─── 反馈写入 ───

    def save_feedback(self, trace_id: str, score: int, category: str = "", comment: str = "") -> bool:
        """保存用户反馈，同时更新 requests 表的 feedback_score。"""
        conn = _get_connection()
        row = conn.execute("SELECT id FROM flywheel_requests WHERE trace_id = ?", (trace_id,)).fetchone()
        if not row:
            return False
        request_id = row["id"]
        now = datetime.now(timezone.utc).isoformat()
        conn.execute("""
            INSERT INTO flywheel_feedback
                (request_id, trace_id, score, category, comment, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (request_id, trace_id, score, category, comment, now))
        conn.execute("UPDATE flywheel_requests SET feedback_score = ? WHERE id = ?", (score, request_id))
        conn.commit()

        # 低分反馈自动存入 pattern 表
        if score < 3:
            try:
                req = conn.execute(
                    "SELECT message, intent, agent, confidence FROM flywheel_requests WHERE id = ?",
                    (request_id,)
                ).fetchone()
                if req and req["message"]:
                    conn.execute("""
                        INSERT INTO flywheel_patterns (query, intent, agent, confidence, score, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (req["message"], req["intent"], req["agent"], req["confidence"], score, now))
                    conn.commit()
            except Exception:
                pass

        return True

    # ─── 查询 ───

    def get_request(self, trace_id: str) -> dict | None:
        row = _get_connection().execute(
            "SELECT * FROM flywheel_requests WHERE trace_id = ?", (trace_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_low_score_requests(self, min_score: int = 3, limit: int = 50) -> list[dict]:
        rows = _get_connection().execute("""
            SELECT * FROM flywheel_requests
            WHERE feedback_score IS NOT NULL AND feedback_score <= ?
            ORDER BY created_at DESC LIMIT ?
        """, (min_score, limit)).fetchall()
        return [dict(r) for r in rows]

    def get_request_traces(self, trace_id: str) -> list[dict]:
        rows = _get_connection().execute("""
            SELECT t.* FROM flywheel_traces t
            JOIN flywheel_requests r ON t.request_id = r.id
            WHERE r.trace_id = ?
            ORDER BY t.seq ASC
        """, (trace_id,)).fetchall()
        return [dict(r) for r in rows]

    def stats(self) -> dict:
        conn = _get_connection()
        total = conn.execute("SELECT COUNT(*) as c FROM flywheel_requests").fetchone()["c"]
        with_feedback = conn.execute(
            "SELECT COUNT(*) as c FROM flywheel_requests WHERE feedback_score IS NOT NULL"
        ).fetchone()["c"]
        avg_score = conn.execute(
            "SELECT AVG(feedback_score) as a FROM flywheel_requests WHERE feedback_score IS NOT NULL"
        ).fetchone()["a"]
        avg_duration = conn.execute(
            "SELECT AVG(duration_ms) as a FROM flywheel_requests WHERE duration_ms > 0"
        ).fetchone()["a"]
        intent_dist = conn.execute("""
            SELECT intent, COUNT(*) as c FROM flywheel_requests
            WHERE intent != '' GROUP BY intent ORDER BY c DESC LIMIT 10
        """).fetchall()
        return {
            "total_requests": total,
            "with_feedback": with_feedback,
            "avg_score": round(avg_score, 2) if avg_score else 0,
            "avg_duration_ms": round(avg_duration, 1) if avg_duration else 0,
            "top_intents": [{"intent": r["intent"], "count": r["c"]} for r in intent_dist],
        }

    def low_score_patterns(self, min_score: int = 3, limit: int = 100) -> list[dict]:
        """分析低分请求的失败模式。"""
        rows = _get_connection().execute("""
            SELECT r.*, f.score, f.comment, f.category
            FROM flywheel_requests r
            JOIN flywheel_feedback f ON r.id = f.request_id
            WHERE f.score <= ?
            ORDER BY f.created_at DESC LIMIT ?
        """, (min_score, limit)).fetchall()
        return [dict(r) for r in rows]


@lru_cache(maxsize=1)
def get_db() -> FlywheelDB:
    return FlywheelDB()
