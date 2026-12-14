"""The server.

    uvicorn app.main:app --port 8420
"""

import logging
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import or_, select

from . import chat, prompts
from . import shop as S
from .config import settings
from .db import session
from .limits import Limiter, client_ip
from .models import Lead, Message, Visit
from .seed import seed
from .tools import lead_card, visit_card

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
WEB = Path(__file__).parent / "web"
ID = r"[A-Za-z0-9_-]{16,64}"

chat_limit = Limiter(20, 10 * 60)        # AI messages per visitor per 10 minutes
address_limit = Limiter(120, 60 * 60)    # AI messages per address per hour
start_limit = Limiter(60, 60 * 60)       # new chats per address per hour


@asynccontextmanager
async def lifespan(_: FastAPI):
    with session() as db:
        seed(db)
    yield


app = FastAPI(title="Brahmadev Infotech demo", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")   # a private demo: keep it out of search engines
    return response


def _known(value: str) -> str:
    if not re.fullmatch(ID, value or ""):
        raise HTTPException(status_code=400, detail="Open the page again.")
    return value


@app.get("/")
def page() -> HTMLResponse:
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for name in ("colors.css", "demo.css", "demo.js"):
        html = html.replace(f"/static/{name}", f"/static/{name}?v={int((WEB / 'assets' / name).stat().st_mtime)}")
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/robots.txt")
def robots() -> PlainTextResponse:
    return PlainTextResponse("User-agent: *\nDisallow: /\n")


@app.get("/api/config")
def config() -> dict:
    s = settings()
    return {"name": S.NAME, "short": S.SHORT, "city": S.CITY, "ai_on": chat.ai_on(), "greatodeal": {"whatsapp": s.greatodeal_whatsapp, "url": s.greatodeal_url}}


class StartIn(BaseModel):
    visitor: str = Field("", max_length=80)


class SendIn(BaseModel):
    visitor: str = Field(..., max_length=80)
    text: str = Field(..., min_length=1, max_length=2000)


def _messages(db, visitor: str) -> list[dict]:
    return [chat.message_json(m) for m in db.scalars(select(Message).where(Message.visitor == visitor).order_by(Message.id).limit(200))]


@app.post("/chat/start")
def chat_start(body: StartIn, request: Request) -> dict:
    visitor = body.visitor if re.fullmatch(ID, body.visitor or "") else secrets.token_urlsafe(18)
    if visitor != body.visitor and not start_limit.ok(client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many new chats from here. Try again in an hour.")
    with session() as db:
        return {"visitor": visitor, "intro": prompts.intro(), "greeting": prompts.GREETING, "messages": _messages(db, visitor)}


@app.post("/chat/send")
def chat_send(body: SendIn, request: Request) -> dict:
    visitor, ip = _known(body.visitor), client_ip(request)
    with session() as db:
        if not (chat_limit.ok(f"{visitor}|{ip}") and address_limit.ok(ip)):
            return {"messages": [chat.message_json(chat.say(db, visitor, "ai", prompts.BUSY, "notice"))]}
        return {"messages": [chat.message_json(m) for m in chat.send(db, visitor, body.text)]}


@app.get("/api/dashboard")
def dashboard(visitor: str = "") -> dict:
    """Sample visits and leads, plus what this visitor booked. Nobody sees another visitor's bookings."""
    me = visitor if re.fullmatch(ID, visitor or "") else ""
    with session() as db:
        visits = list(db.scalars(select(Visit).where(or_(Visit.visitor == "", Visit.visitor == me)).limit(80)))
        visits.sort(key=lambda v: (v.visitor == "", v.id if v.visitor == "" else -v.id))
        leads = list(db.scalars(select(Lead).where(or_(Lead.visitor == "", Lead.visitor == me)).limit(60)))
        leads.sort(key=lambda x: (x.visitor == "", x.id if x.visitor == "" else -x.id))
        return {
            "visits": [{**visit_card(v), "phone": v.phone, "yours": bool(me) and v.visitor == me} for v in visits],
            "leads": [{**lead_card(x), "yours": bool(me) and x.visitor == me} for x in leads],
            "stats": {"visits": len(visits), "waiting": sum(v.status == "booked" for v in visits), "leads": len(leads),
                      "hot": sum(x.heat == "hot" for x in leads)},
        }


app.mount("/static", StaticFiles(directory=WEB / "assets"), name="static")
