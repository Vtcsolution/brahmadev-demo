"""What the agent can do: look up price ranges, offer visit windows, book a service visit, save a lead.

Every tool returns plain JSON the model reads.
"""

import random
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import shop as S
from .models import Lead, Visit


@dataclass
class Ctx:
    visitor: str
    cards: list[dict] = field(default_factory=list)   # cards to show in the chat after this turn


def definitions() -> list[dict]:
    return [
        {"name": "price_range",
         "description": "Look up price ranges. Give words for what the customer wants (for example 'gaming laptop', 'ink tank printer', 'cctv 8 camera', 'laptop repair') and their budget if they said one.",
         "properties": {"query": {"type": "string", "description": "What they want, in a few words."},
                        "budget": {"type": "number", "description": "Their budget in rupees, if they gave one."}}, "required": ["query"]},
        {"name": "visit_slots",
         "description": "The two-hour visit windows still open on a day.",
         "properties": {"day": {"type": "string", "description": "YYYY-MM-DD, or today, or tomorrow."}}, "required": ["day"]},
        {"name": "book_visit",
         "description": "Book a service visit once you have the service, name, phone, area, address, day, window and what is needed.",
         "properties": {
             "service": {"type": "string", "enum": list(S.SERVICES), "description": "Which kind of visit."},
             "name": {"type": "string"}, "phone": {"type": "string"},
             "area": {"type": "string", "description": "The area of Chennai, for example Anna Nagar."},
             "address": {"type": "string", "description": "Door number, building, street."},
             "day": {"type": "string", "description": "YYYY-MM-DD, or today, or tomorrow."},
             "slot": {"type": "string", "description": "A two-hour window like 10:00-12:00."},
             "details": {"type": "string", "description": "The problem or the need, in the customer's words. For CCTV: how many cameras and what kind of place."}},
         "required": ["service", "name", "phone", "area", "address", "day", "slot", "details"]},
        {"name": "save_lead",
         "description": "Save someone who wants to buy or wants a quote, once you have their name, phone and what they want.",
         "properties": {
             "name": {"type": "string"}, "phone": {"type": "string"},
             "interest": {"type": "string", "description": "What they want, for example 'Office laptop, i5, 16 GB'."},
             "budget": {"type": "string", "description": "Their budget in words, for example 'Rs 60,000'."},
             "quantity": {"type": "string", "description": "How many, if more than one."},
             "ready_to_buy": {"type": "boolean", "description": "True if they want to buy within about a week."},
             "note": {"type": "string", "description": "Anything else the team should know."}},
         "required": ["name", "phone", "interest"]},
    ]


def _s(args: dict, key: str, limit: int = 240) -> str:
    return str(args.get(key) or "").strip()[:limit]


def new_ref(db: Session) -> str:
    for _ in range(20):
        ref = f"BD-{random.randint(2000, 9999)}"
        if db.scalar(select(Visit.id).where(Visit.ref == ref)) is None:
            return ref
    return f"BD-{(db.scalar(select(func.max(Visit.id))) or 0) + 10000}"


def visit_card(v: Visit) -> dict:
    return {"ref": v.ref, "service": v.service, "service_label": S.SERVICES.get(v.service, (v.service, ""))[0], "name": v.name, "area": v.area,
            "address": v.address, "day": v.day, "slot": v.slot, "details": v.details, "estimate": v.estimate, "status": v.status}


def lead_card(lead: Lead) -> dict:
    return {"id": lead.id, "name": lead.name, "phone": lead.phone, "interest": lead.interest, "budget": lead.budget, "quantity": lead.quantity,
            "note": lead.note, "heat": lead.heat}


def price_range(db: Session, ctx: Ctx, args: dict) -> dict:
    try:
        budget = int(float(args.get("budget") or 0))
    except (TypeError, ValueError):
        budget = 0
    found = S.find_prices(_s(args, "query", 120), budget)
    if not found and budget:
        found = S.find_prices(_s(args, "query", 120))
        return {"ok": True, "ranges": found, "note": "Nothing starts within that budget. These are the nearest ranges: say so honestly."}
    return {"ok": bool(found), "ranges": found[:8],
            "note": "Ranges only. The team confirms the exact model and price." if found else "No range for that. Offer to take their number so the team can quote."}


def visit_slots(db: Session, ctx: Ctx, args: dict) -> dict:
    day = S.parse_day(_s(args, "day", 20))
    if day is None:
        return {"ok": False, "problem": "Give the day as YYYY-MM-DD, today or tomorrow."}
    open_ = S.slots(day)
    nxt = S.next_open_day(day)
    return {"ok": True, "day": day.isoformat(), "weekday": day.strftime("%A"), "windows": open_,
            "note": "" if open_ else f"No windows on that day. The next open day is {nxt.strftime('%A')} {nxt.isoformat()}."}


def book_visit(db: Session, ctx: Ctx, args: dict) -> dict:
    service = _s(args, "service", 24)
    if service not in S.SERVICES:
        return {"ok": False, "problem": f"The service must be one of: {', '.join(S.SERVICES)}."}
    name, phone, area, address, details = _s(args, "name", 120), _s(args, "phone", 32), _s(args, "area", 80), _s(args, "address"), _s(args, "details", 400)
    missing = [k for k, v in (("name", name), ("phone", phone), ("area", area), ("address", address), ("what is needed", details)) if not v]
    if missing:
        return {"ok": False, "problem": f"Still needed: {', '.join(missing)}. Ask the customer."}
    if sum(ch.isdigit() for ch in phone) < 10:
        return {"ok": False, "problem": "A phone number has 10 digits. Ask for it again."}
    day = S.parse_day(_s(args, "day", 20))
    if day is None:
        return {"ok": False, "problem": "Give the day as YYYY-MM-DD, today or tomorrow."}
    slot = _s(args, "slot", 20)
    problem = S.slot_ok(day, slot)
    if problem:
        return {"ok": False, "problem": problem, "windows_open": S.slots(day)}
    label, estimate = S.SERVICES[service]
    visit = Visit(ref=new_ref(db), visitor=ctx.visitor, service=service, name=name, phone=phone, area=area, address=address, day=day.isoformat(),
                  slot=S.clean_slot(slot), details=details, estimate=estimate, status="booked")
    db.add(visit)
    db.flush()
    ctx.cards.append({"kind": "booked", "data": visit_card(visit)})
    return {"ok": True, "reference": visit.ref, "service": label, "day": visit.day, "weekday": day.strftime("%A"), "window": visit.slot, "cost": estimate,
            "say": "Confirm the reference, day and window, and the cost in one line. The technician calls before arriving."}


def save_lead(db: Session, ctx: Ctx, args: dict) -> dict:
    name, phone, interest = _s(args, "name", 120), _s(args, "phone", 32), _s(args, "interest", 200)
    missing = [k for k, v in (("name", name), ("phone", phone), ("what they want", interest)) if not v]
    if missing:
        return {"ok": False, "problem": f"Still needed: {', '.join(missing)}. Ask the customer."}
    if sum(ch.isdigit() for ch in phone) < 10:
        return {"ok": False, "problem": "A phone number has 10 digits. Ask for it again."}
    lead = Lead(visitor=ctx.visitor, name=name, phone=phone, interest=interest, budget=_s(args, "budget", 80), quantity=_s(args, "quantity", 40),
                note=_s(args, "note", 300), heat="hot" if args.get("ready_to_buy") is True else "warm")
    db.add(lead)
    db.flush()
    ctx.cards.append({"kind": "lead", "data": lead_card(lead)})
    return {"ok": True, "say": "Thank them and say the team will call with exact models and prices, usually the same working day."}


TOOLS = {"price_range": price_range, "visit_slots": visit_slots, "book_visit": book_visit, "save_lead": save_lead}


def run(db: Session, ctx: Ctx, name: str, args: dict) -> dict:
    if name not in TOOLS:
        return {"ok": False, "problem": "That is not available here."}
    try:
        return TOOLS[name](db, ctx, args if isinstance(args, dict) else {})
    except Exception as exc:  # noqa: BLE001 - the agent must get an answer it can use, never a crash
        return {"ok": False, "problem": f"Something went wrong ({type(exc).__name__}). Apologise and offer to take their number."}
