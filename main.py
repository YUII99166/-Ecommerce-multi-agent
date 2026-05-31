import asyncio
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage
from app.graph.state import AgentState

from app.config import get_settings
from app.graph.graph import graph
from app.graph.state import AgentState
from app.graph import stream as stream_queue
from app.memory import get_recent_messages
from app.logger import log
from app.api import api_router
from app.trace import TraceLogger, set_trace, get_trace

settings = get_settings()

# 每个 session 的打断信号（优雅打断，不用 task.cancel() 避免损坏 checkpoint）
_session_cancel: dict[str, asyncio.Event] = {}
_session_task: dict[str, asyncio.Task] = {}

app = FastAPI(
    title="电商助手多Agent系统",
    version="0.2.0",
    description="基于 LangChain + LangGraph 的电商多Agent协作系统",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 路由
app.include_router(api_router)

# 前端页面
STATIC_DIR = Path(__file__).parent / "static"

@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")

# 挂载静态文件 — 确保在其他路由之后，避免覆盖 API 路由
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户消息")
    user_id: str = Field(default="anonymous", description="用户 ID")
    session_id: str = Field(default="", description="会话 ID（留空自动生成）")
    stream: bool = Field(default=False, description="是否流式输出（预留）")


class ChatResponse(BaseModel):
    reply: str = Field(..., description="Agent 回答")
    intent: str | None = Field(None, description="识别到的意图")
    agent: str | None = Field(None, description="处理的 Agent")
    confidence: float = Field(0.0, description="意图置信度")
    session_id: str = Field("", description="会话 ID")
    human_in_loop: bool = Field(False, description="是否转人工挂起")
    structured_data: list = Field([], description="结构化数据（订单卡片/升级卡片等）")
    trace_id: str = Field("", description="追踪 ID（用于提交反馈）")


class ForkRequest(BaseModel):
    session_id: str = Field(..., description="原会话 ID")
    checkpoint_id: str = Field(..., description="从哪个检查点分支")
    message: str = Field(..., min_length=1, description="新用户消息（替代原消息继续执行）")
    user_id: str = Field(default="anonymous", description="用户 ID")


class ReplayRequest(BaseModel):
    session_id: str = Field(..., description="会话 ID")
    checkpoint_id: str = Field(..., description="检查点 ID")
    stream: bool = Field(default=False, description="是否 SSE 流式输出")


def _run_config(session_id: str) -> dict:
    """构造带 thread_id 的运行配置（时间旅行/断点恢复用）"""
    return {"configurable": {"thread_id": session_id}}


# 多轮消息通过 Redis 持久化（session_id → messages）
def _redis_to_message(d: dict):
    """Redis JSON → LangChain Message"""
    role = d.get("role", "")
    content = d.get("content", "")
    if role in ("human", "user"):
        return HumanMessage(content=content)
    elif role in ("ai", "assistant"):
        return AIMessage(content=content)
    return HumanMessage(content=content)


def _build_state(user_msg: str, user_id: str, session_id: str) -> AgentState:
    history_dicts = get_recent_messages(session_id)
    history = [_redis_to_message(m) for m in history_dicts]
    return {
        "messages": [*history, HumanMessage(content=user_msg)],
        "round_count": len(history) + 1,
        "user_info": {"user_id": user_id, "session_id": session_id},
        "user_profile": "",
        "conversation_summaries": "",
        "recent_messages": [],
        "rewritten_query": "",
        "coarse_intent": None,
        "intent": None,
        "topic": None,
        "current_agent": None,
        "intent_confidence": 0.0,
        "awaiting_clarification": False,
        "clarify_question": "",
        "clarify_options": [],
        "query_rewritten": False,
        "sub_queries": [],
        "sub_query_index": 0,
        "sub_query_results": [],
        "extracted_entities": {},
        "agent_output": None,
        "validation_pass": False,
        "validation_reason": "",
        "retry_count": 0,
        "human_in_loop": False,
        "escalation_reason": "",
        "escalation_user_id": "",
        "escalation_session_id": "",
        "key_entities": {},
        "rag_context": "",
        "structured_data": [],
        "path_level": "normal",
        "l2_validation_pending": False,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """对话接口 — 接收用户消息，返回 Agent 回答"""
    session_id = req.session_id or uuid.uuid4().hex[:12]
    config = _run_config(session_id)

    # 创建 TraceLogger
    trace = TraceLogger()
    set_trace(trace)
    trace.request_start(req.message, session_id, req.user_id)

    # 如果会话处于中断状态，先取消转人工
    current_state = await graph.aget_state(config)
    if current_state and hasattr(current_state, "next") and current_state.next:
        from langgraph.types import Command
        log.info("chat auto-cancel handoff  session=%s", session_id)
        await graph.ainvoke(Command(resume="user_cancelled"), config)
        config = _run_config(session_id)

    state = _build_state(req.message, req.user_id, session_id)

    t0 = asyncio.get_event_loop().time()
    try:
        result = await graph.ainvoke(state, config)
    except Exception as e:
        trace.error("api/chat", str(e))
        trace.request_done(trace.total_duration())
        trace.save()
        set_trace(None)
        raise

    # 检查是否中断（interrupt() 内部消化异常，通过 state 检测）
    current = await graph.aget_state(config)
    is_paused = bool(current.next) if hasattr(current, "next") else False

    duration = asyncio.get_event_loop().time() - t0
    trace.request_done(duration * 1000)
    # 非阻塞保存
    asyncio.create_task(trace.save_async())

    if is_paused:
        log.info("chat interrupt  user=%s  session=%s  duration=%.1fs",
                 req.user_id, session_id, duration)
        set_trace(None)
        return ChatResponse(
            reply=current.values.get("agent_output") or "正在为您转接人工客服，请稍候...",
            intent=current.values.get("intent"),
            agent=current.values.get("current_agent"),
            confidence=current.values.get("intent_confidence", 0.0),
            session_id=session_id,
            human_in_loop=True,
            structured_data=current.values.get("structured_data", []),
            trace_id=trace.trace_id,
        )

    log.info("chat response  user=%s  intent=%s  agent=%s  duration=%.1fs",
             req.user_id, result.get("intent"), result.get("current_agent"), duration)

    set_trace(None)
    return ChatResponse(
        reply=result.get("agent_output") or "",
        intent=result.get("intent"),
        agent=result.get("current_agent"),
        confidence=result.get("intent_confidence", 0.0),
        session_id=session_id,
        structured_data=result.get("structured_data", []),
        trace_id=trace.trace_id,
    )


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """流式对话接口 — SSE 逐 token 输出 + 转人工中断通知"""
    session_id = req.session_id or uuid.uuid4().hex[:12]
    config = _run_config(session_id)

    # 如果会话处于中断状态（human_handoff），先取消转人工再处理新消息
    current_state = await graph.aget_state(config)
    if current_state and hasattr(current_state, "next") and current_state.next:
        from langgraph.types import Command
        log.info("chat/stream auto-cancel handoff  session=%s", session_id)
        await graph.ainvoke(Command(resume="user_cancelled"), config)
        config = _run_config(session_id)

    state = _build_state(req.message, req.user_id, session_id)
    queue: asyncio.Queue = asyncio.Queue()

    # 通知旧请求优雅退出（不 cancel task，避免损坏 checkpoint）
    old_event = _session_cancel.pop(session_id, None)
    if old_event:
        old_event.set()
    cancel_event = asyncio.Event()
    _session_cancel[session_id] = cancel_event

    async def sse_generate():
        stream_queue.set_queue(queue)

        # 创建并设置 TraceLogger
        trace = TraceLogger()
        set_trace(trace)
        trace.request_start(req.message, session_id, req.user_id)

        try:
            # 1) meta 事件
            yield f"data: {json.dumps({'type': 'meta', 'session_id': session_id})}\n\n"

            # 2) 启动图（不 cancel 旧的 task，只是丢弃其 SSE 输出）
            task = asyncio.create_task(graph.ainvoke(state, config))
            _session_task[session_id] = task

            interrupted = False
            # 3) 消费 token 队列，直至图完成或被打断
            while True:
                # 被新请求打断时优雅退出
                if cancel_event.is_set():
                    log.info("chat/stream graceful cancel  session=%s", session_id)
                    return

                try:
                    event_type, data = await asyncio.wait_for(queue.get(), timeout=0.5)
                except asyncio.TimeoutError:
                    if task.done():
                        # 检查是否被中断（检查 state，非异常方式）
                        current = await graph.aget_state(config)
                        if current and hasattr(current, "next") and current.next:
                            interrupted = True
                        else:
                            # 确保取到异常
                            exc = task.exception()
                            if exc:
                                raise exc

                        # 最后清空队列
                        while not queue.empty():
                            try:
                                et, d = queue.get_nowait()
                                if et == "token":
                                    yield f"data: {json.dumps({'type': 't', 'c': d})}\n\n"
                            except asyncio.QueueEmpty:
                                break
                        break
                    continue

                if event_type == "token":
                    yield f"data: {json.dumps({'type': 't', 'c': data})}\n\n"
                elif event_type == "agent_done":
                    yield f"data: {json.dumps({'type': 'agent_done'})}\n\n"
                elif event_type == "stage":
                    yield f"data: {json.dumps({'type': 'stage', 'node': data['node'], 'status': data['status']})}\n\n"
                elif event_type == "trace":
                    yield f"data: {json.dumps({'type': 'trace', **data})}\n\n"

            if interrupted:
                # 发送中断事件，前端可据此显示"是否需要转人工"确认卡片
                current = await graph.aget_state(config)
                values = current.values if hasattr(current, "values") else {}
                ask_confirm = True
                try:
                    iv = getattr(current, "interrupt_values", None)
                    if iv:
                        iv_data = iv[0] if isinstance(iv, (list, tuple)) else iv
                        if isinstance(iv_data, dict) and iv_data.get("ask_confirm") is False:
                            ask_confirm = False
                except Exception:
                    pass
                yield f"data: {json.dumps({
                    'type': 'interrupt',
                    'reason': values.get('escalation_reason', '需人工处理'),
                    'human_in_loop': True,
                    'session_id': session_id,
                    'structured_data': values.get('structured_data', []),
                    'trace_id': trace.trace_id,
                    'ask_confirm': ask_confirm,
                })}\n\n"
            else:
                # 4) 正常完成 — 取结果
                result = await task
                yield f"data: {json.dumps({
                    'type': 'done',
                    'reply': result.get('agent_output') or '',
                    'intent': result.get('intent'),
                    'agent': result.get('current_agent'),
                    'confidence': result.get('intent_confidence', 0.0),
                    'confidence_text': result.get('confidence_text', ''),
                    'structured_data': result.get('structured_data', []),
                    'trace_id': trace.trace_id,
                    'session_id': session_id,
                    'human_in_loop': result.get('human_in_loop', False),
                    'awaiting_clarification': result.get('awaiting_clarification', False),
                    'clarify_question': result.get('clarify_question', ''),
                    'clarify_options': result.get('clarify_options', []),
                })}\n\n"

            # 5) Trace 完成事件 + 数据飞轮持久化（异步非阻塞）
            trace_dur = trace.total_duration()
            trace.request_done(trace_dur)
            asyncio.create_task(trace.save_async())
            trace_list = trace.to_list()
            yield f"data: {json.dumps({'type': 'trace_done', 'trace': trace_list, 'total_duration_ms': trace_dur})}\n\n"

        except Exception as e:
            log.error("chat/stream error", exc_info=e)
            trace.request_done(trace.total_duration())
            asyncio.create_task(trace.save_async())
            yield f"data: {json.dumps({'type': 'error', 'msg': str(e)})}\n\n"
        finally:
            if _session_task.get(session_id) is task:
                _session_task.pop(session_id, None)
            if _session_cancel.get(session_id) is cancel_event:
                _session_cancel.pop(session_id, None)
            stream_queue.set_queue(None)
            set_trace(None)

    return StreamingResponse(sse_generate(), media_type="text/event-stream")


@app.post("/chat/resume")
async def chat_resume(session_id: str, resume_value: str = "approved"):
    """恢复被中断的会话（人工审核通过后继续执行）"""
    from langgraph.types import Command

    config = _run_config(session_id)
    current = await graph.aget_state(config)

    if not current or not hasattr(current, "next") or not current.next:
        raise HTTPException(status_code=404, detail="没有中断的会话")
    if "human_handoff" not in current.next:
        raise HTTPException(status_code=400, detail="会话不在转人工等待状态")

    t0 = asyncio.get_event_loop().time()
    result = await graph.ainvoke(Command(resume=resume_value), config)
    duration = asyncio.get_event_loop().time() - t0

    log.info("chat resume  session=%s  duration=%.1fs", session_id, duration)
    return ChatResponse(
        reply=result.get("agent_output") or "",
        intent=result.get("intent"),
        agent=result.get("current_agent"),
        confidence=result.get("intent_confidence", 0.0),
        session_id=session_id,
        structured_data=result.get("structured_data", []),
    )


@app.get("/chat/history/{session_id}")
async def chat_history(session_id: str):
    """获取会话的检查点历史（时间旅行用）"""
    config = _run_config(session_id)
    states = []
    async for s in graph.aget_state_history(config):
        msgs = s.values.get("messages", [])
        last_msg = ""
        if msgs:
            last = msgs[-1]
            if hasattr(last, "content") and isinstance(last.content, str):
                last_msg = last.content[:80]
        cp = {
            "checkpoint_id": s.config["configurable"].get("checkpoint_id", ""),
            "parent_id": s.config["configurable"].get("parent_id", ""),
            "next_node": list(s.next) if hasattr(s, "next") else [],
            "timestamp": str(s.metadata.get("created_at", "")),
            "agent": s.values.get("current_agent", ""),
            "intent": s.values.get("intent", ""),
            "depth": s.metadata.get("step", 0),
            "last_message": last_msg,
        }
        states.append(cp)
    return {"session_id": session_id, "checkpoints": states}


@app.post("/chat/replay")
async def chat_replay(session_id: str, checkpoint_id: str):
    """从指定检查点重放（时间旅行）"""
    config = _run_config(session_id)
    config["configurable"]["checkpoint_id"] = checkpoint_id

    state_at = await graph.aget_state(config)
    has_interrupt = bool(getattr(state_at, "interrupt_values", None))

    if has_interrupt:
        from langgraph.types import Command
        result = await graph.ainvoke(Command(resume="replay"), config)
    else:
        result = await graph.ainvoke(dict(state_at.values), config)

    return ChatResponse(
        reply=result.get("agent_output") or "",
        intent=result.get("intent"),
        agent=result.get("current_agent"),
        confidence=result.get("intent_confidence", 0.0),
        session_id=session_id,
        structured_data=result.get("structured_data", []),
    )


@app.post("/chat/replay/stream")
async def chat_replay_stream(req: ReplayRequest):
    """流式重放 — 从指定检查点重新执行，SSE 逐 token 输出"""
    session_id = req.session_id
    config = _run_config(session_id)
    config["configurable"]["checkpoint_id"] = req.checkpoint_id

    state_at = await graph.aget_state(config)
    has_interrupt = bool(getattr(state_at, "interrupt_values", None))

    queue: asyncio.Queue = asyncio.Queue()
    trace = TraceLogger()
    set_trace(trace)
    trace.request_start(f"[重放] checkpoint={req.checkpoint_id[:12]}", session_id, "replay")

    async def _replay_stream():
        stream_queue.set_queue(queue)
        try:
            yield f"data: {json.dumps({'type': 'meta', 'session_id': session_id, 'replay': True})}\n\n"

            if has_interrupt:
                from langgraph.types import Command
                task = asyncio.create_task(graph.ainvoke(Command(resume="replay"), config))
            else:
                task = asyncio.create_task(graph.ainvoke(dict(state_at.values), config))

            while True:
                try:
                    event_type, data = await asyncio.wait_for(queue.get(), timeout=0.5)
                except asyncio.TimeoutError:
                    if task.done():
                        exc = task.exception()
                        if exc:
                            raise exc
                        while not queue.empty():
                            try:
                                et, d = queue.get_nowait()
                                if et == "token":
                                    yield f"data: {json.dumps({'type': 't', 'c': d})}\n\n"
                            except asyncio.QueueEmpty:
                                break
                        break
                    continue

                if event_type == "token":
                    yield f"data: {json.dumps({'type': 't', 'c': data})}\n\n"
                elif event_type == "agent_done":
                    yield f"data: {json.dumps({'type': 'agent_done'})}\n\n"
                elif event_type == "stage":
                    yield f"data: {json.dumps({'type': 'stage', 'node': data['node'], 'status': data['status']})}\n\n"
                elif event_type == "trace":
                    yield f"data: {json.dumps({'type': 'trace', **data})}\n\n"

            result = await task
            yield f"data: {json.dumps({
                'type': 'done',
                'reply': result.get('agent_output') or '',
                'intent': result.get('intent'),
                'agent': result.get('current_agent'),
                'structured_data': result.get('structured_data', []),
            })}\n\n"

            trace.request_done(trace.total_duration())
            yield f"data: {json.dumps({'type': 'trace_done', 'trace': trace.to_list(), 'total_duration_ms': trace.total_duration()})}\n\n"

        except Exception as e:
            log.error("chat/replay/stream error", exc_info=e)
            yield f"data: {json.dumps({'type': 'error', 'msg': str(e)})}\n\n"
        finally:
            stream_queue.set_queue(None)
            set_trace(None)

    return StreamingResponse(_replay_stream(), media_type="text/event-stream")


@app.get("/chat/state/{session_id}")
async def chat_state(session_id: str, checkpoint_id: str | None = None):
    """查看指定检查点的完整状态（消息、当前节点、Agent 等）"""
    config = _run_config(session_id)
    if checkpoint_id:
        config["configurable"]["checkpoint_id"] = checkpoint_id

    state = await graph.aget_state(config)
    if not state:
        raise HTTPException(status_code=404, detail="检查点不存在")

    messages = []
    for m in state.values.get("messages", []):
        if hasattr(m, "type") and hasattr(m, "content"):
            messages.append({
                "role": m.type,
                "content": m.content[:500] if isinstance(m.content, str) else str(m.content)[:500],
            })

    return {
        "session_id": session_id,
        "checkpoint_id": state.config["configurable"].get("checkpoint_id", ""),
        "parent_id": state.config["configurable"].get("parent_id", ""),
        "next_node": list(state.next) if hasattr(state, "next") else [],
        "interrupted": bool(getattr(state, "interrupt_values", None)),
        "messages": messages,
        "current_agent": state.values.get("current_agent"),
        "intent": state.values.get("intent"),
        "path_level": state.values.get("path_level"),
        "retry_count": state.values.get("retry_count", 0),
    }


@app.post("/chat/fork")
async def chat_fork(req: ForkRequest):
    """从指定检查点分支：回到历史节点，注入新消息，继续执行（SSE 流式）"""
    fork_id = f"{req.session_id}_fork_{uuid.uuid4().hex[:8]}"
    fork_config = _run_config(fork_id)

    src_config = _run_config(req.session_id)
    src_config["configurable"]["checkpoint_id"] = req.checkpoint_id
    state_at = await graph.aget_state(src_config)

    if not state_at:
        raise HTTPException(status_code=404, detail="检查点不存在")

    from langchain_core.messages import HumanMessage
    forked_values = dict(state_at.values)
    old_msgs = list(forked_values.get("messages", []))
    old_msgs.append(HumanMessage(content=req.message))
    forked_values["messages"] = old_msgs
    forked_values["user_id"] = req.user_id

    queue: asyncio.Queue = asyncio.Queue()
    trace = TraceLogger()
    set_trace(trace)
    trace.request_start(f"[分支] {req.message[:50]}", fork_id, req.user_id)

    async def _fork_stream():
        stream_queue.set_queue(queue)
        try:
            yield f"data: {json.dumps({'type': 'meta', 'session_id': fork_id, 'fork_from': req.session_id})}\n\n"

            task = asyncio.create_task(graph.ainvoke(forked_values, fork_config))

            while True:
                try:
                    event_type, data = await asyncio.wait_for(queue.get(), timeout=0.5)
                except asyncio.TimeoutError:
                    if task.done():
                        exc = task.exception()
                        if exc:
                            raise exc
                        while not queue.empty():
                            try:
                                et, d = queue.get_nowait()
                                if et == "token":
                                    yield f"data: {json.dumps({'type': 't', 'c': d})}\n\n"
                            except asyncio.QueueEmpty:
                                break
                        break
                    continue

                if event_type == "token":
                    yield f"data: {json.dumps({'type': 't', 'c': data})}\n\n"
                elif event_type == "agent_done":
                    yield f"data: {json.dumps({'type': 'agent_done'})}\n\n"
                elif event_type == "stage":
                    yield f"data: {json.dumps({'type': 'stage', 'node': data['node'], 'status': data['status']})}\n\n"
                elif event_type == "trace":
                    yield f"data: {json.dumps({'type': 'trace', **data})}\n\n"

            result = await task
            yield f"data: {json.dumps({
                'type': 'done',
                'reply': result.get('agent_output') or '',
                'intent': result.get('intent'),
                'agent': result.get('current_agent'),
                'structured_data': result.get('structured_data', []),
                'fork_session_id': fork_id,
            })}\n\n"

            trace.request_done(trace.total_duration())
            yield f"data: {json.dumps({'type': 'trace_done', 'trace': trace.to_list(), 'total_duration_ms': trace.total_duration()})}\n\n"

        except Exception as e:
            log.error("chat/fork error", exc_info=e)
            yield f"data: {json.dumps({'type': 'error', 'msg': str(e)})}\n\n"
        finally:
            stream_queue.set_queue(None)
            set_trace(None)

    return StreamingResponse(_fork_stream(), media_type="text/event-stream")


@app.get("/health")
async def health():
    """健康检查 — 连通性测试"""
    results = {"status": "ok", "version": "0.1.0", "checks": {}}

    # 测试 LLM 连通性
    try:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url or None,
            timeout=10,
        )
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(None, lambda: llm.invoke("回复ok"))
        results["checks"]["llm"] = {
            "status": "ok",
            "provider": settings.llm_provider,
            "model": settings.llm_model,
        }
    except Exception as e:
        results["status"] = "degraded"
        results["checks"]["llm"] = {"status": "error", "detail": str(e)}

    # 测试存储层连通性
    try:
        from app.memory import check_storage_health
        results["checks"]["storage"] = check_storage_health()
        if any(v["status"] == "error" for v in results["checks"]["storage"].values()):
            results["status"] = "degraded"
    except Exception as e:
        results["checks"]["storage"] = {"status": "error", "detail": str(e)}

    return results
