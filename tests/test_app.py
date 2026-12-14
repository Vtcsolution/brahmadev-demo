"""The demo end to end, with a made-up model so no key and no network are needed."""

import json
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CLIENT_NAME"):
        monkeypatch.setenv(key, "")
    from app import main

    for limiter in (main.chat_limit, main.address_limit, main.start_limit):
        limiter.hits.clear()
    with TestClient(main.app) as c:
        yield c


class FakeModel:
    """Plays back scripted answers: a list of tool calls and/or text per model turn."""

    def __init__(self, turns):
        self.turns, self.seen = list(turns), []
        self.messages = self

    def create(self, **kw):
        self.seen.append(kw)
        turn = self.turns.pop(0)
        blocks = [SimpleNamespace(type="text", text=p) if isinstance(p, str) else SimpleNamespace(type="tool_use", id=f"t{len(self.seen)}{n}", name=p[0], input=p[1])
                  for n, p in enumerate(turn)]
        return SimpleNamespace(content=blocks, stop_reason="tool_use" if any(not isinstance(p, str) for p in turn) else "end_turn")


def open_day(days=1):
    from app import shop as S

    d = S.now().date() + timedelta(days=days)
    while d.weekday() not in S.OPEN_DAYS:
        d += timedelta(days=1)
    return d


def visit(**more):
    return {"service": "computer_repair", "name": "Arun Kumar", "phone": "9840012345", "area": "Anna Nagar", "address": "12, 4th Avenue",
            "day": str(open_day()), "slot": "10:00-12:00", "details": "Laptop does not switch on", **more}


def visitor_of(client):
    return client.post("/chat/start", json={"visitor": ""}).json()


def test_price_ranges_are_ranges_in_rupees():
    from app import shop as S

    assert S.money(150000) == "1,50,000" and S.money(4000) == "4,000" and S.span(30000, 45000) == "Rs 30,000 to 45,000"
    assert [p["item"] for p in S.find_prices("gaming laptop")] == ["Gaming laptop"]
    assert [p["item"] for p in S.find_prices("ink tank printer")] == ["Ink tank printer"]
    assert "8 camera system, installed" in [p["item"] for p in S.find_prices("cctv 8 camera")]
    cheap = S.find_prices("laptop", 50000)
    assert cheap and all("Gaming" not in p["item"] and "Creator" not in p["item"] for p in cheap)
    assert S.find_prices("helicopter") == []


def test_visits_only_in_opening_hours_and_not_on_sunday():
    from app import shop as S

    day = open_day()
    assert S.slots(day)[0] == "10:00-12:00" and S.slots(day)[-1] == "18:00-20:00"
    assert S.slot_ok(day, "10:00-12:00") is None
    assert S.slot_ok(day, "08:00-10:00") and S.slot_ok(day, "20:00-22:00") and S.slot_ok(day - timedelta(days=9), "10:00-12:00")
    sunday = day + timedelta(days=(6 - day.weekday()) % 7)
    assert S.slots(sunday) == [] and "Sunday" in S.slot_ok(sunday, "10:00-12:00") and S.next_open_day(sunday).weekday() == 0


def test_the_page_is_blue_english_and_marked_as_a_demo(client):
    r = client.get("/")
    assert r.status_code == 200 and r.headers["x-robots-tag"].startswith("noindex")
    for word in ("Shree Brahmadev Infotech", "AI Assistant Demo", "Demo by Greatodeal", "sample values", "demo.js?v=", 'lang="en"'):
        assert word in r.text
    assert "--primary: #1d4ed8" in client.get("/static/colors.css").text
    assert client.get("/api/config").json()["ai_on"] is False and client.get("/health").json() == {"ok": True}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_script_has_no_syntax_error(tmp_path):
    copy = tmp_path / "demo.mjs"
    copy.write_text((ROOT / "app" / "web" / "assets" / "demo.js").read_text(encoding="utf-8"), encoding="utf-8")
    done = subprocess.run(["node", "--check", str(copy)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_greeting_and_the_hello_by_name(client, monkeypatch):
    d = visitor_of(client)
    assert "Brahmadev Infotech" in d["greeting"] and d["intro"] == "" and d["messages"] == []
    monkeypatch.setenv("CLIENT_NAME", "Mr Kumar")
    assert visitor_of(client)["intro"].startswith("Hi Mr Kumar, we created this demo for you")


def test_without_a_key_the_chat_says_so(client):
    v = visitor_of(client)["visitor"]
    d = client.post("/chat/send", json={"visitor": v, "text": "Hello"}).json()
    assert [m["from"] for m in d["messages"]] == ["me", "them"] and d["messages"][1]["kind"] == "notice"
    assert client.post("/chat/send", json={"visitor": "x", "text": "hi"}).status_code == 400


def test_the_agent_looks_up_a_range_then_books_a_visit(client):
    from app import chat
    from app.db import session

    v = visitor_of(client)["visitor"]
    model = FakeModel([[("price_range", {"query": "laptop repair"})], [("book_visit", visit())], ["Booked. Your reference is on the card."]])
    with session() as db:
        new = chat.send(db, v, "My laptop is dead, please send someone", client=model)
        assert [(m.role, m.kind) for m in new] == [("customer", "text"), ("ai", "text"), ("system", "booked")]
        card = json.loads(new[2].data)
    assert card["ref"].startswith("BD-") and card["service_label"] == "Computer or laptop repair" and "Rs 300 to 500" in card["estimate"]
    system = model.seen[0]["system"]
    assert "Gaming laptop: Rs 65,000 to 1,50,000" in system and "English only" in system and "Closed on Sunday" in system
    assert {t["name"] for t in model.seen[0]["tools"]} == {"price_range", "visit_slots", "book_visit", "save_lead"}
    assert "Laptop or desktop repair" in model.seen[1]["messages"][2]["content"][0]["content"]
    board = client.get(f"/api/dashboard?visitor={v}").json()
    assert board["visits"][0]["yours"] and board["visits"][0]["ref"] == card["ref"] and len(board["visits"]) == 11


def test_visit_and_lead_rules(client):
    from app.db import session
    from app.tools import Ctx, run

    with session() as db:
        ctx = Ctx(visitor="v" * 20)
        assert "Still needed" in run(db, ctx, "book_visit", visit(address=""))["problem"]
        assert "10 digits" in run(db, ctx, "book_visit", visit(phone="12345"))["problem"]
        assert run(db, ctx, "book_visit", visit(slot="07:00-09:00"))["ok"] is False
        assert "must be one of" in run(db, ctx, "book_visit", visit(service="car_wash"))["problem"]
        assert run(db, ctx, "book_visit", visit(service="cctv_installation", details="4 cameras for a shop"))["cost"].startswith("Free site survey")
        assert "Still needed" in run(db, ctx, "save_lead", {"name": "Ravi"})["problem"]
        assert run(db, ctx, "save_lead", {"name": "Ravi", "phone": "9840011111", "interest": "Office laptop", "budget": "Rs 60,000", "ready_to_buy": True})["ok"]
        assert ctx.cards[-1]["data"]["heat"] == "hot" and run(db, ctx, "drop_tables", {})["ok"] is False
        far = run(db, ctx, "price_range", {"query": "laptop", "budget": 10000})
        assert far["ranges"] and "nearest" in far["note"]


def test_a_buyer_becomes_a_lead_card_and_shows_on_the_dashboard(client):
    from app import chat
    from app.db import session

    v = visitor_of(client)["visitor"]
    model = FakeModel([[("save_lead", {"name": "Bright Minds", "phone": "9840022222", "interest": "Desktop computers for a lab", "budget": "Rs 35,000 each", "quantity": "10"})],
                       ["Thank you. Our team will call you today."]])
    with session() as db:
        assert [m.kind for m in chat.send(db, v, "I want 10 computers", client=model)] == ["text", "text", "lead"]
    mine, other = client.get(f"/api/dashboard?visitor={v}").json(), client.get("/api/dashboard").json()
    assert mine["leads"][0]["yours"] and mine["leads"][0]["quantity"] == "10" and len(mine["leads"]) == 6
    assert len(other["leads"]) == 5 and len(other["visits"]) == 10 and not any(x["yours"] for x in other["leads"])
    assert {x["status"] for x in other["visits"]} == {"booked", "confirmed", "done"} and other["stats"]["hot"] == 2


def test_the_openai_key_is_used_first(client, monkeypatch):
    from app import chat
    from app.db import session
    from app.openai_chat import OpenAIChat

    sent = []

    def post(body):
        sent.append(body)
        if len(sent) == 1:
            return {"choices": [{"message": {"content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "book_visit", "arguments": json.dumps(visit())}}]}}]}
        return {"choices": [{"message": {"content": "Booked. See the card."}}]}

    v = visitor_of(client)["visitor"]
    with session() as db:
        new = chat.send(db, v, "Book a repair visit", client=OpenAIChat("sk-test", "gpt-4.1", post=post))
        assert [(m.role, m.kind) for m in new] == [("customer", "text"), ("ai", "text"), ("system", "booked")]
    assert sent[0]["model"] == "gpt-4.1" and sent[0]["tools"][0]["type"] == "function" and sent[1]["messages"][-1]["role"] == "tool"
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    assert isinstance(chat._client(), OpenAIChat) and client.get("/api/config").json()["ai_on"] is True


def test_chat_messages_are_rate_limited(client):
    from app import main

    v = visitor_of(client)["visitor"]
    main.chat_limit.count = 2
    try:
        last = [client.post("/chat/send", json={"visitor": v, "text": "hi"}).json()["messages"][-1]["text"] for _ in range(3)]
    finally:
        main.chat_limit.count = 20
    assert "very fast" in last[2] and "very fast" not in last[1]
