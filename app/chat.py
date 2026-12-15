"""The AI chat agent: read the conversation, let the model call tools, save the answer. The same loop as the Ritter demo.

Cards (visit booked, lead saved) are added to the chat by the tools, not written by the model.
"""

import json
import logging
from datetime import datetime, time, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import prompts
from . import shop as S
from .config import settings
from .models import Lead, Message, Visit
from .tools import Ctx, definitions, run

log = logging.getLogger("chat")
HISTORY = 14          # messages the agent reads back
MAX_STEPS = 6         # tool rounds per customer message
MAX_TEXT = 600        # characters in one customer message


def say(db: Session, visitor: str, role: str, text: str, kind: str = "text", data: dict | None = None) -> Message:
    m = Message(visitor=visitor, role=role, kind=kind, text=text[:4000], data=json.dumps(data, ensure_ascii=False) if data else "")
    db.add(m)
    db.flush()
    return m


def message_json(m: Message) -> dict:
    at = m.created_at
    stamp = (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).isoformat(timespec="seconds") if at else ""
    return {"id": m.id, "from": "me" if m.role == "customer" else "them", "kind": m.kind, "text": m.text, "data": json.loads(m.data) if m.data else None, "at": stamp}


def _history(db: Session, visitor: str) -> list[dict]:
    """The conversation as the model reads it: customer = user, the agent = assistant, turns merged."""
    rows = list(db.scalars(select(Message).where(Message.visitor == visitor, Message.kind == "text").order_by(Message.id.desc()).limit(HISTORY)))[::-1]
    out: list[dict] = []
    for m in rows:
        role = "user" if m.role == "customer" else "assistant"
        if out and out[-1]["role"] == role:
            out[-1]["content"] += "\n" + m.text
        else:
            out.append({"role": role, "content": m.text})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def _tools() -> list[dict]:
    return [{"name": t["name"], "description": t["description"],
             "input_schema": {"type": "object", "properties": t["properties"], "required": t["required"]}} for t in definitions()]


def ai_on() -> bool:
    return bool(settings().openai_api_key or settings().anthropic_api_key)


def _client():
    """The OpenAI key when there is one, otherwise an Anthropic key."""
    s = settings()
    if s.openai_api_key:
        from .openai_chat import OpenAIChat

        return OpenAIChat(s.openai_api_key, s.openai_model)
    import anthropic

    return anthropic.Anthropic(api_key=s.anthropic_api_key, max_retries=2, timeout=60)


def _known(db: Session, visitor: str) -> str:
    visits = list(db.scalars(select(Visit).where(Visit.visitor == visitor).order_by(Visit.id.desc()).limit(5)))
    leads = list(db.scalars(select(Lead).where(Lead.visitor == visitor).order_by(Lead.id.desc()).limit(3)))
    lines = [f"- Visit {v.ref}: {S.SERVICES.get(v.service, (v.service,))[0]}, {v.day} {v.slot}, {v.area}" for v in visits]
    lines += [f"- Already saved as a lead: {x.name}, wants {x.interest}" for x in leads]
    return "## This customer\n" + ("\n".join(lines) if lines else "- Nothing booked or saved yet in this chat.") + "\n"


def think(db: Session, visitor: str, ctx: Ctx, client=None) -> str:  # noqa: ANN001
    """The agent's answer to the conversation so far. Tools run inside; their effects are saved."""
    messages = _history(db, visitor)
    if not messages:
        return ""
    system = prompts.chat_prompt(S.now().strftime("%A %d %B %Y, %H:%M"), _known(db, visitor))
    client = client or _client()
    words = ""
    for _ in range(MAX_STEPS):
        r = client.messages.create(model=settings().chat_model, max_tokens=500, system=system, tools=_tools(), messages=messages)
        content, calls = [], []
        for block in r.content:
            if block.type == "text":
                content.append({"type": "text", "text": block.text})
                words = block.text.strip() or words
            elif block.type == "tool_use":
                content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": block.input})
                calls.append(block)
        if r.stop_reason != "tool_use" or not calls:
            break
        messages.append({"role": "assistant", "content": content})
        results = []
        for c in calls:
            out = run(db, ctx, c.name, c.input if isinstance(c.input, dict) else {})
            results.append({"type": "tool_result", "tool_use_id": c.id, "content": json.dumps(out, ensure_ascii=False, default=str)})
        messages.append({"role": "user", "content": results})
        words = ""
    return words


def replies_today(db: Session) -> int:
    start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    return db.scalar(select(func.count(Message.id)).where(Message.role == "ai", Message.kind == "text", Message.created_at >= start)) or 0


def send(db: Session, visitor: str, text: str, client=None) -> list[Message]:  # noqa: ANN001
    """Save the customer's message, run the agent, and return every new line (the customer's, the answer, any cards)."""
    out = [say(db, visitor, "customer", text.strip()[:MAX_TEXT])]
    if (not ai_on() and client is None) or replies_today(db) >= settings().ai_replies_per_day:
        return out + [say(db, visitor, "ai", prompts.OFFLINE, "notice")]
    ctx = Ctx(visitor=visitor)
    try:
        words = think(db, visitor, ctx, client)
    except Exception:  # noqa: BLE001 - a model outage must never lose the customer's message
        log.exception("chat agent failed for visitor %s", visitor[:8])
        words = ""
    out.append(say(db, visitor, "ai", words) if words else say(db, visitor, "ai", prompts.SORRY, "notice"))
    for card in ctx.cards:   # shown even when the words failed: the booking itself was saved
        out.append(say(db, visitor, "system", "", card["kind"], card["data"]))
    return out
