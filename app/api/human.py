"""human — 人工客服服务

队列 + 消息转发，使用内存存储 + WebSocket 实时推送。
"""

import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from app.auth.jwt import require_auth

router = APIRouter(prefix="/human", tags=["human"])

# ── 内存存储 ──
_waiting_queue: list[dict] = []
_human_messages: dict[str, list[dict]] = {}
_active_sessions: dict[str, str] = {}

# ── WebSocket 连接池 ──
_ws_pool: dict[str, list[WebSocket]] = {}
_ws_lock = None  # 延迟初始化


def _get_lock():
    global _ws_lock
    if _ws_lock is None:
        from asyncio import Lock
        _ws_lock = Lock()
    return _ws_lock


class RespondRequest(BaseModel):
    session_id: str
    content: str


class HumanRequest(BaseModel):
    session_id: str = ""


class UserMessageRequest(BaseModel):
    session_id: str
    content: str


async def _broadcast(session_id: str, msg: dict, exclude: WebSocket = None):
    """广播消息给 session 的所有 WS 连接"""
    lock = _get_lock()
    async with lock:
        conns = _ws_pool.get(session_id, [])
        for c in conns:
            if c == exclude:
                continue
            try:
                await c.send_text(json.dumps(msg, ensure_ascii=False))
            except Exception:
                pass


@router.websocket("/ws/{session_id}")
async def ws_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    lock = _get_lock()
    async with lock:
        if session_id not in _ws_pool:
            _ws_pool[session_id] = []
        _ws_pool[session_id].append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # WS 只用于接收 ping，消息走 REST API
            if data == "ping":
                await websocket.send_text('{"type":"pong"}')
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        async with lock:
            if session_id in _ws_pool:
                _ws_pool[session_id] = [c for c in _ws_pool[session_id] if c != websocket]
                if not _ws_pool[session_id]:
                    del _ws_pool[session_id]


@router.post("/request")
async def request_human(req: HumanRequest = None, payload: dict = Depends(require_auth)):
    user_id = payload["user_id"]
    session_id = req.session_id if req and req.session_id else f"session_{user_id}_{datetime.now(timezone.utc).timestamp():.0f}"

    for item in _waiting_queue:
        if item["user_id"] == user_id and item["status"] in ("waiting", "active"):
            return {"session_id": item["session_id"], "status": item["status"], "position": _waiting_queue.index(item) + 1}

    entry = {
        "session_id": session_id, "user_id": user_id,
        "nickname": payload.get("nickname", ""),
        "requested_at": datetime.now(timezone.utc).isoformat(),
        "status": "waiting",
    }
    _waiting_queue.append(entry)
    _human_messages[session_id] = []
    return {"session_id": session_id, "status": "waiting", "position": len(_waiting_queue)}


@router.get("/queue")
async def get_queue(payload: dict = Depends(require_auth)):
    if payload.get("role") not in ("customer_service", "admin"):
        raise HTTPException(status_code=403)
    return {"queue": [item for item in _waiting_queue if item["status"] != "closed"]}


@router.post("/accept")
async def accept_session(session_id: str = Query(...), payload: dict = Depends(require_auth)):
    if payload.get("role") not in ("customer_service", "admin"):
        raise HTTPException(status_code=403)
    for item in _waiting_queue:
        if item["session_id"] == session_id and item["status"] == "waiting":
            item["status"] = "active"
            _active_sessions[session_id] = payload["user_id"]
            item["agent_id"] = payload["user_id"]
            if session_id not in _human_messages:
                _human_messages[session_id] = []
            _human_messages[session_id].append({
                "role": "system", "type": "agent_accepted",
                "content": "__agent_accepted__",
                "time": datetime.now(timezone.utc).isoformat(),
            })
            await _broadcast(session_id, {"type": "agent_accepted"})
            return {"session_id": session_id, "status": "active"}
    raise HTTPException(status_code=404, detail="会话不存在或已被接入")


@router.get("/conversation/{session_id}")
async def get_conversation(session_id: str, payload: dict = Depends(require_auth)):
    from app.memory import get_recent_messages
    history = get_recent_messages(session_id)
    human_msgs = _human_messages.get(session_id, [])
    merged = [{"role": m.get("role", "user"), "content": m.get("content", "")} for m in history]
    merged.extend(human_msgs)
    return {"session_id": session_id, "messages": merged}


@router.post("/respond")
async def respond(req: RespondRequest, payload: dict = Depends(require_auth)):
    if payload.get("role") not in ("customer_service", "admin"):
        raise HTTPException(status_code=403)
    if req.session_id not in _human_messages:
        raise HTTPException(status_code=404)
    msg = {"role": "human", "agent_id": payload["user_id"], "content": req.content, "time": datetime.now(timezone.utc).isoformat()}
    _human_messages[req.session_id].append(msg)
    await _broadcast(req.session_id, {"type": "message", "role": "human", "content": req.content, "time": msg["time"]})
    return {"status": "ok"}


@router.post("/user-message")
async def user_message(req: UserMessageRequest, payload: dict = Depends(require_auth)):
    if req.session_id not in _human_messages:
        raise HTTPException(status_code=404)
    msg = {"role": "user", "user_id": payload["user_id"], "content": req.content, "time": datetime.now(timezone.utc).isoformat()}
    _human_messages[req.session_id].append(msg)
    await _broadcast(req.session_id, {"type": "message", "role": "user", "content": req.content, "time": msg["time"]})
    return {"status": "ok"}


@router.get("/messages/{session_id}")
async def get_human_messages(session_id: str, after: int = Query(0)):
    msgs = _human_messages.get(session_id, [])
    return {"messages": msgs[after:], "total": len(msgs)}


@router.post("/close")
async def close_session(session_id: str = Query(...), payload: dict = Depends(require_auth)):
    for item in _waiting_queue:
        if item["session_id"] == session_id:
            item["status"] = "closed"
            _active_sessions.pop(session_id, None)
            return {"status": "closed"}
    raise HTTPException(status_code=404)


@router.get("/active")
async def active_sessions(payload: dict = Depends(require_auth)):
    if payload.get("role") not in ("customer_service", "admin"):
        raise HTTPException(status_code=403)
    active = [item for item in _waiting_queue if item["status"] == "active"]
    return {"sessions": active}
