"""Stats API — LLM call tracking dashboard."""
from __future__ import annotations

import json
from pathlib import Path
from fastapi import APIRouter, Query

router = APIRouter(prefix="/stats", tags=["stats"])


def _stats_path() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "logs" / "stats.jsonl"


def _load() -> list[dict]:
    p = _stats_path()
    if not p.exists():
        return []
    records = []
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try: records.append(json.loads(line))
                except json.JSONDecodeError: continue
    return records


def _filter(recs: list[dict], agent="", model="", session="", date_from="", date_to="") -> list[dict]:
    if agent: recs = [r for r in recs if r.get("agent_name") == agent]
    if model: recs = [r for r in recs if r.get("model") == model]
    if session: recs = [r for r in recs if r.get("session_id") == session]
    if date_from: recs = [r for r in recs if (r.get("timestamp") or "")[:10] >= date_from]
    if date_to: recs = [r for r in recs if (r.get("timestamp") or "")[:10] <= date_to]
    return recs


@router.get("/filters")
async def filters():
    recs = _load()
    return {
        "agents": sorted({r.get("agent_name") for r in recs if r.get("agent_name")}),
        "models": sorted({r.get("model") for r in recs if r.get("model")}),
        "sessions": sorted({r.get("session_id") for r in recs if r.get("session_id")}),
    }


@router.get("/summary")
async def summary(
    agent="", model="", session="", date_from="", date_to="",
    limit: int = 20, offset: int = 0,
):
    recs = _filter(_load(), agent, model, session, date_from, date_to)
    recent = sorted(recs, key=lambda r: r.get("timestamp", ""), reverse=True)[offset:offset + limit]

    agents_map: dict[str, dict] = {}
    models_map: dict[str, dict] = {}
    for r in recs:
        an = r.get("agent_name", "unknown")
        mn = r.get("model", "unknown")
        if an not in agents_map:
            agents_map[an] = {"agent_name": an, "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0, "duration_ms": 0, "models": {}}
        if mn not in models_map:
            models_map[mn] = {"model": mn, "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0, "duration_ms": 0}
        for m in (agents_map[an], models_map[mn]):
            m["calls"] += 1
            m["tokens_in"] += r.get("tokens_in", 0)
            m["tokens_out"] += r.get("tokens_out", 0)
            m["cost"] += round(r.get("cost_usd", 0), 6)
            m["duration_ms"] += r.get("duration_ms", 0)
        agents_map[an]["models"][mn] = agents_map[an]["models"].get(mn, 0) + 1

    return {
        "total_calls": len(recs),
        "tokens_in": sum(r.get("tokens_in", 0) for r in recs),
        "tokens_out": sum(r.get("tokens_out", 0) for r in recs),
        "total_tokens": sum(r.get("tokens_in", 0) + r.get("tokens_out", 0) for r in recs),
        "cost_usd": round(sum(r.get("cost_usd", 0) for r in recs), 6),
        "duration_ms": sum(r.get("duration_ms", 0) for r in recs),
        "by_agent": list(agents_map.values()),
        "by_model": list(models_map.values()),
        "recent": recent,
        "total": len(recs),
    }


@router.get("/sessions")
async def sessions(
    agent="", model="", session="", date_from="", date_to="",
    limit: int = 50, offset: int = 0,
):
    recs = _filter(_load(), agent, model, session, date_from, date_to)
    s_map: dict[str, dict] = {}
    for r in recs:
        sid = r.get("session_id", "default")
        if sid not in s_map:
            s_map[sid] = {"session_id": sid, "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0, "duration_ms": 0, "first_call": "", "last_call": "", "models": set()}
        s = s_map[sid]
        s["calls"] += 1
        s["tokens_in"] += r.get("tokens_in", 0)
        s["tokens_out"] += r.get("tokens_out", 0)
        s["cost"] += r.get("cost_usd", 0)
        s["duration_ms"] += r.get("duration_ms", 0)
        ts = r.get("timestamp", "")
        if ts and (not s["first_call"] or ts < s["first_call"]): s["first_call"] = ts
        if ts and (not s["last_call"] or ts > s["last_call"]): s["last_call"] = ts
        s["models"].add(r.get("model", ""))
    s_list = sorted(s_map.values(), key=lambda s: s["last_call"], reverse=True)
    total = len(s_list)
    for s in s_list[offset:offset + limit]:
        s["models"] = list(s["models"])
        s["cost"] = round(s["cost"], 6)
    return {"sessions": s_list[offset:offset + limit], "total": total}


@router.get("/trends")
async def trends(
    bucket: str = "hour", agent="", model="", date_from="", date_to="",
):
    recs = _filter(_load(), agent, model, "", date_from, date_to)
    b_map: dict[str, dict] = {}
    for r in recs:
        ts = r.get("timestamp", "")
        key = ts[:10] if bucket == "day" else (ts[:13] + ":00:00" if len(ts) >= 13 else ts[:10])
        if key not in b_map:
            b_map[key] = {"time": key, "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0}
        b = b_map[key]
        b["calls"] += 1
        b["tokens_in"] += r.get("tokens_in", 0)
        b["tokens_out"] += r.get("tokens_out", 0)
        b["cost"] += r.get("cost_usd", 0)
    for b in b_map.values(): b["cost"] = round(b["cost"], 6)
    return {"bucket": bucket, "points": sorted(b_map.values(), key=lambda x: x["time"])}


@router.get("/budget")
async def budget():
    import datetime
    recs = _load()
    today = datetime.date.today().isoformat()
    t = [r for r in recs if (r.get("timestamp") or "").startswith(today)]
    cost = round(sum(r.get("cost_usd", 0) for r in t), 6)
    return {"date": today, "total_calls": len(t), "total_cost": cost, "budget_limit": 10.0, "budget_remaining": round(10.0 - cost, 6)}


@router.post("/rate")
async def rate(record_id: str, quality: str):
    recs = _load()
    for r in recs:
        if r.get("record_id") == record_id:
            r["quality"] = quality
            break
    p = _stats_path()
    with open(p, "w", encoding="utf-8") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    return {"success": True}
