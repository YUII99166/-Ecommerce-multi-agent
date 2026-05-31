#!/usr/bin/env python3
"""analyze_flywheel.py — 数据飞轮分析脚本

分析 SQLite 中沉淀的数据，输出低分模式和改进建议。

用法:
  python scripts/analyze_flywheel.py              # 概览统计
  python scripts/analyze_flywheel.py --low 3      # 低分详情（≤3分）
  python scripts/analyze_flywheel.py --trace <id>  # 单个请求 trace
"""

import sys
import json
from pathlib import Path

# 确保能找到项目根目录
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Windows 控制台编码处理
if sys.platform == "win32" and hasattr(sys.stdout, "buffer"):
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from app.flywheel.db import get_db


def print_stats():
    s = get_db().stats()
    print("=" * 50)
    print(" 数据飞轮概览")
    print("=" * 50)
    print(f"  总请求数:     {s['total_requests']}")
    print(f"  有反馈的:     {s['with_feedback']}")
    print(f"  平均评分:     {s['avg_score']} / 5.0")
    print(f"  平均耗时:     {s['avg_duration_ms']} ms")
    print(f"\n  意图分布 Top 10:")
    for item in s["top_intents"]:
        print(f"    {item['intent']}: {item['count']} 次")


def print_low(min_score: int = 3):
    rows = get_db().low_score_patterns(min_score=min_score)
    if not rows:
        print(f"[OK] 没有 ≤{min_score} 分的反馈")
        return
    print(f"\n{'=' * 50}")
    print(f" 低分请求 (≤{min_score}分) 共 {len(rows)} 条")
    print("=" * 50)

    # 按类别聚类
    from collections import Counter
    cats = Counter()
    intents = Counter()
    agents = Counter()

    for r in rows:
        cats[r["category"]] += 1
        intents[r["intent"]] += 1
        agents[r["agent"]] += 1

    if cats:
        print(f"\n  反馈分类:")
        for cat, cnt in cats.most_common():
            print(f"    {cat or '(未分类)'}: {cnt} 次")
    if intents:
        print(f"\n  意图分布:")
        for intent, cnt in intents.most_common():
            print(f"    {intent}: {cnt} 次")
    if agents:
        print(f"\n  Agent 分布:")
        for agent, cnt in agents.most_common():
            print(f"    {agent}: {cnt} 次")

    print(f"\n  低分详情:")
    for r in rows[:10]:
        print(f"\n  ── feedback#{r.get('id', '?')} ──")
        print(f"     trace_id: {r.get('trace_id', '')[:12]}...")
        print(f"     score:    {r.get('score', '?')}/5")
        print(f"     intent:   {r.get('intent', '')} → {r.get('agent', '')}")
        print(f"     message:  {r.get('message', '')[:80]}")
        print(f"     category: {r.get('category', '')}")
        print(f"     comment:  {r.get('comment', '')[:100]}")
        print(f"     duration: {r.get('duration_ms', 0):.0f}ms")


def print_trace(trace_id: str):
    db = get_db()
    req = db.get_request(trace_id)
    if not req:
        print(f"[ERR] trace_id '{trace_id}' 不存在")
        return
    traces = db.get_request_traces(trace_id)

    print(f"\n{'=' * 50}")
    print(f" Trace: {trace_id}")
    print("=" * 50)
    print(f"  session:  {req['session_id']}")
    print(f"  user:     {req['user_id']}")
    print(f"  message:  {req['message']}")
    print(f"  intent:   {req['intent']} → {req['agent']} ({req['confidence']})")
    print(f"  path:     {req['path_level']}")
    print(f"  duration: {req['duration_ms']:.0f}ms")
    print(f"  feedback: {req.get('feedback_score', '未评分')}/5")

    print(f"\n  事件序列 ({len(traces)} 条):")
    for t in traces:
        name = t.get("event_type", "")
        dur = t.get("duration_ms", 0)
        data = json.loads(t.get("event_data", "{}"))
        preview = ""
        if name == "intent":
            preview = f"{data.get('l2_intent', '?')} → {data.get('routed_agent', '?')} ({data.get('confidence', 0)})"
        elif name == "agent_start":
            preview = data.get("agent", "")
        elif name == "agent_output":
            preview = data.get("output_preview", "")[:60]
        elif name == "tool_call":
            preview = f"{data.get('tool', '')}({json.dumps(data.get('params', {}), ensure_ascii=False)[:50]})"
        elif name == "tool_result":
            preview = f"{data.get('tool', '')} → {data.get('result_length', 0)} chars ({data.get('duration_ms', 0)}ms)"
        elif name == "validation":
            preview = f"{'PASS' if data.get('passed') else 'FAIL'} {data.get('reason', '')}"
        elif name == "escalation":
            preview = f"{'TRIGGERED' if data.get('triggered') else 'OK'} {data.get('reason', '')[:50]}"
        dur_str = f" [{dur:.0f}ms]" if dur else ""
        print(f"    #{t.get('seq', 0):02d} {name}{dur_str} {preview}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="数据飞轮分析工具")
    parser.add_argument("--low", type=int, default=0, nargs="?",
                        const=3, help="显示 ≤N 分的低分请求（默认 3）")
    parser.add_argument("--trace", type=str, default="", help="查看单个 trace")
    args = parser.parse_args()

    if args.trace:
        print_trace(args.trace)
    elif args.low:
        print_low(args.low)
    else:
        print_stats()
