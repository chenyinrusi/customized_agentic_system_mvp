"""Stats API — LLM call tracking dashboard.

Streaming-based: never loads the entire JSONL into memory.
Uses a generator to yield records one by one, aggregating on the fly.
"""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Iterator

from fastapi import APIRouter

router = APIRouter(prefix="/stats", tags=["stats"])


def _stats_path() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "logs" / "stats.jsonl"


# ── Streaming helpers ──


def _stream_records() -> Iterator[dict]:
    """Yield JSONL records one at a time — O(1) memory per record."""
    p = _stats_path()
    if not p.exists():
        return
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield json.loads(stripped)
            except json.JSONDecodeError:
                continue


def _matches(r: dict, *, agent="", model="", session="", date_from="", date_to="") -> bool:
    """Check whether a record matches the given filter criteria."""
    if agent and r.get("agent_name") != agent:
        return False
    if model and r.get("model") != model:
        return False
    if session and r.get("session_id") != session:
        return False
    ts: str = r.get("timestamp") or ""
    if date_from and ts[:10] < date_from:
        return False
    if date_to and ts[:10] > date_to:
        return False
    return True


# ── Endpoints ──


@router.get("/filters")
async def filters():
    """Return the set of known agents, models, and sessions (streaming)."""
    agents: set[str] = set()
    models: set[str] = set()
    sessions: set[str] = set()
    for r in _stream_records():
        if a := r.get("agent_name"):
            agents.add(a)
        if m := r.get("model"):
            models.add(m)
        if s := r.get("session_id"):
            sessions.add(s)
    return {
        "agents": sorted(agents),
        "models": sorted(models),
        "sessions": sorted(sessions),
    }


@router.get("/summary")
async def summary(
    agent="",
    model="",
    session="",
    date_from="",
    date_to="",
    limit: int = 20,
    offset: int = 0,
):
    """Aggregated statistics with paginated recent records (streaming).

    Streams the entire JSONL once, applies filters on the fly,
    keeps only a sliding window of recent records instead of all records.
    """
    agents_map: dict[str, dict] = {}
    models_map: dict[str, dict] = {}
    total_calls = 0
    total_tokens_in = 0
    total_tokens_out = 0
    total_cost = 0.0
    total_duration_ms = 0

    # Sliding window: keep the most recent N records for the "recent" list.
    # This is a memory cap — O(1) instead of O(total_calls).  If the caller
    # requests offset beyond this window, the "recent" list will be empty even
    # though `total` still reflects all matching records.  In practice, the
    # frontend uses "recent" for the last few calls, not deep pagination.
    recency_window = max(1000, limit + offset + 50)
    recent: deque[dict] = deque(maxlen=recency_window)

    for r in _stream_records():
        if not _matches(r, agent=agent, model=model, session=session, date_from=date_from, date_to=date_to):
            continue

        total_calls += 1
        ti = r.get("tokens_in", 0)
        to = r.get("tokens_out", 0)
        co = r.get("cost_usd", 0)
        du = r.get("duration_ms", 0)
        total_tokens_in += ti
        total_tokens_out += to
        total_cost += co
        total_duration_ms += du

        # ── Per-agent aggregation ──
        an = r.get("agent_name", "unknown")
        if an not in agents_map:
            agents_map[an] = {
                "agent_name": an, "calls": 0, "tokens_in": 0, "tokens_out": 0,
                "cost": 0.0, "duration_ms": 0, "models": {},
            }
        a = agents_map[an]
        a["calls"] += 1
        a["tokens_in"] += ti
        a["tokens_out"] += to
        a["cost"] = round(a["cost"] + co, 6)
        a["duration_ms"] += du

        mn = r.get("model", "unknown")
        a["models"][mn] = a["models"].get(mn, 0) + 1

        # ── Per-model aggregation ──
        if mn not in models_map:
            models_map[mn] = {
                "model": mn, "calls": 0, "tokens_in": 0, "tokens_out": 0,
                "cost": 0.0, "duration_ms": 0,
            }
        m = models_map[mn]
        m["calls"] += 1
        m["tokens_in"] += ti
        m["tokens_out"] += to
        m["cost"] = round(m["cost"] + co, 6)
        m["duration_ms"] += du

        # Keep record in sliding window
        recent.append(r)

    # recent is in insertion (chronological) order; reverse so newest comes first
    recent_list: list[dict] = list(recent)[::-1]
    paginated_recent = recent_list[offset: offset + limit]

    return {
        "total_calls": total_calls,
        "tokens_in": total_tokens_in,
        "tokens_out": total_tokens_out,
        "total_tokens": total_tokens_in + total_tokens_out,
        "cost_usd": round(total_cost, 6),
        "duration_ms": total_duration_ms,
        "by_agent": list(agents_map.values()),
        "by_model": list(models_map.values()),
        "recent": paginated_recent,
        "total": total_calls,
    }


@router.get("/sessions")
async def sessions(
    agent="",
    model="",
    session="",
    date_from="",
    date_to="",
    limit: int = 50,
    offset: int = 0,
):
    """Session-level aggregation with pagination (streaming)."""
    s_map: dict[str, dict] = {}

    for r in _stream_records():
        if not _matches(r, agent=agent, model=model, session=session, date_from=date_from, date_to=date_to):
            continue

        sid = r.get("session_id", "default")
        if sid not in s_map:
            s_map[sid] = {
                "session_id": sid, "calls": 0, "tokens_in": 0, "tokens_out": 0,
                "cost": 0.0, "duration_ms": 0, "first_call": "", "last_call": "",
                "models": set(),
            }
        s = s_map[sid]
        s["calls"] += 1
        s["tokens_in"] += r.get("tokens_in", 0)
        s["tokens_out"] += r.get("tokens_out", 0)
        s["cost"] = round(s["cost"] + r.get("cost_usd", 0), 6)
        s["duration_ms"] += r.get("duration_ms", 0)
        ts = r.get("timestamp", "")
        if ts:
            if not s["first_call"] or ts < s["first_call"]:
                s["first_call"] = ts
            if not s["last_call"] or ts > s["last_call"]:
                s["last_call"] = ts
        if m := r.get("model"):
            s["models"].add(m)

    s_list = sorted(s_map.values(), key=lambda s: s["last_call"], reverse=True)
    total = len(s_list)
    page = [dict(s, models=list(s["models"])) for s in s_list[offset: offset + limit]]
    return {"sessions": page, "total": total}


@router.get("/trends")
async def trends(
    bucket: str = "hour",
    agent="",
    model="",
    date_from="",
    date_to="",
):
    """Time-bucketed trend data (streaming)."""
    b_map: dict[str, dict] = {}

    for r in _stream_records():
        if not _matches(r, agent=agent, model=model, date_from=date_from, date_to=date_to):
            continue

        ts: str = r.get("timestamp") or ""
        key = ts[:10] if bucket == "day" else (ts[:13] + ":00:00" if len(ts) >= 13 else ts[:10])
        if key not in b_map:
            b_map[key] = {"time": key, "calls": 0, "tokens_in": 0, "tokens_out": 0, "cost": 0.0}
        b = b_map[key]
        b["calls"] += 1
        b["tokens_in"] += r.get("tokens_in", 0)
        b["tokens_out"] += r.get("tokens_out", 0)
        b["cost"] = round(b["cost"] + r.get("cost_usd", 0), 6)

    return {"bucket": bucket, "points": sorted(b_map.values(), key=lambda x: x["time"])}


@router.get("/budget")
async def budget():
    """Today's cost vs budget (streaming)."""
    import datetime

    today = datetime.date.today().isoformat()
    total_calls = 0
    total_cost = 0.0

    for r in _stream_records():
        ts: str = r.get("timestamp") or ""
        if ts.startswith(today):
            total_calls += 1
            total_cost += r.get("cost_usd", 0)

    total_cost = round(total_cost, 6)
    return {
        "date": today,
        "total_calls": total_calls,
        "total_cost": total_cost,
        "budget_limit": 10.0,
        "budget_remaining": round(10.0 - total_cost, 6),
    }


@router.post("/rate")
async def rate(record_id: str, quality: str):
    """Rate (tag) a single record by record_id.

    This is a write operation — it rewrites the entire JSONL file.
    Still stream-reads to find the target record, but writes everything back
    since JSONL does not support in-place updates.
    """
    p = _stats_path()
    if not p.exists():
        return {"success": False, "detail": "no stats file"}

    # Read all lines, mutate the target, write back
    path = p
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    found = False
    for i, raw in enumerate(lines):
        stripped = raw.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if obj.get("record_id") == record_id:
            obj["quality"] = quality
            lines[i] = json.dumps(obj, ensure_ascii=False) + "\n"
            found = True
            break

    if found:
        path.write_text("".join(lines), encoding="utf-8")
    return {"success": found}
