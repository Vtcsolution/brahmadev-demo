"""The "computer shop" business type: the shop's facts, price ranges and service visit times.

IMPORTANT: the opening hours and every price range below are SAMPLE values (typical for Chennai),
not the client's real ones. Replace them with the client's own before this is used for real.
The chat agent and the visit estimates all read this file, so a change here is a change everywhere.
"""

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Kolkata")
NAME = "Shree Brahmadev Infotech"
SHORT = "Brahmadev Infotech"
CITY = "Chennai"
OPEN, CLOSE = 10, 20                      # sample: 10:00 to 20:00
OPEN_DAYS = (0, 1, 2, 3, 4, 5)            # sample: Monday to Saturday
BRANDS = {
    "laptops and desktops": "HP, Dell, Lenovo, Asus, Acer",
    "printers": "HP, Canon, Epson, Brother",
    "CCTV": "Hikvision, CP Plus, Dahua",
}

# category -> [(what, from Rs, to Rs, note)]
PRICES: dict[str, list[tuple[str, int, int, str]]] = {
    "Laptops": [
        ("Student and home laptop", 30000, 45000, "Core i3 / Ryzen 3, 8 GB RAM, 512 GB SSD"),
        ("Office and business laptop", 45000, 70000, "Core i5 / Ryzen 5, 16 GB RAM, 512 GB SSD"),
        ("Creator and performance laptop", 70000, 110000, "Core i7 / Ryzen 7, 16 GB RAM, dedicated graphics"),
        ("Gaming laptop", 65000, 150000, "RTX graphics, high refresh display"),
    ],
    "Desktop computers": [
        ("Home and office desktop", 25000, 45000, "with monitor, keyboard and mouse"),
        ("Assembled performance desktop", 50000, 90000, "built to order for design, editing or gaming"),
        ("All-in-one desktop", 35000, 70000, ""),
    ],
    "Printers": [
        ("Inkjet printer", 4000, 9000, "home use"),
        ("Ink tank printer", 10000, 18000, "low cost per page"),
        ("Mono laser printer", 9000, 18000, "office printing"),
        ("Multifunction laser printer", 15000, 35000, "print, scan, copy"),
    ],
    "CCTV": [
        ("4 camera system, installed", 18000, 30000, "HD cameras, DVR, hard disk, cabling, phone viewing"),
        ("8 camera system, installed", 35000, 60000, "HD cameras, DVR, hard disk, cabling, phone viewing"),
        ("IP camera, per camera installed", 6000, 12000, "for larger sites, with NVR"),
        ("Yearly maintenance contract", 3000, 8000, "per site, per year"),
    ],
    "Service and repair": [
        ("Inspection visit", 300, 500, "adjusted in the repair bill"),
        ("Laptop or desktop repair", 500, 6000, "depends on the part"),
        ("Windows and software setup", 500, 1000, ""),
        ("Printer service", 500, 1500, "cleaning, head or roller work; parts extra"),
        ("CCTV service visit", 500, 1000, "camera, DVR or cable fault; parts extra"),
    ],
}
NOTES = [
    "These are price ranges, not quotes. The exact price depends on the model, the stock and the day's rate; the team confirms it.",
    "GST invoice and warranty as given by the brand.",
    "Bulk orders for offices, schools and shops get a separate quote.",
]
SERVICES = {
    "cctv_installation": ("CCTV installation", "Free site survey; the system price is quoted after the survey"),
    "cctv_service": ("CCTV service", "Rs 500 to 1,000 per visit, parts extra"),
    "computer_repair": ("Computer or laptop repair", "Rs 300 to 500 inspection, repair Rs 500 to 6,000 by part"),
    "printer_service": ("Printer service", "Rs 500 to 1,500, parts extra"),
}
STATUSES = ["booked", "confirmed", "done"]


def money(n: int) -> str:
    """Indian grouping: 150000 -> 1,50,000."""
    s = str(int(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(([head] if head else []) + parts + [tail])


def span(low: int, high: int) -> str:
    return f"Rs {money(low)} to {money(high)}"


def find_prices(query: str = "", budget: int = 0) -> list[dict]:
    """Price ranges whose category or name matches the words, and (when a budget is given) start within it."""
    words = [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", (query or "").lower()) if len(w) > 2]
    scored = []
    for category, rows in PRICES.items():
        for what, low, high, note in rows:
            text = f"{category} {what} {note}".lower()
            score = sum(w in text for w in words) + 2 * sum(w in what.lower() for w in words)   # the name counts more than the notes
            if (words and not score) or (budget and (low > budget or category == "Service and repair")):   # a budget means buying
                continue
            scored.append((score, {"category": category, "item": what, "price_range": span(low, high), "note": note}))
    best = max((sc for sc, _ in scored), default=0)
    return [row for sc, row in scored if sc >= best - 1] if words else [row for _, row in scored]


def now() -> datetime:
    return datetime.now(TZ)


def parse_day(text: str, today: date | None = None) -> date | None:
    today = today or now().date()
    t = (text or "").strip().lower()
    if t == "today":
        return today
    if t == "tomorrow":
        return today + timedelta(days=1)
    try:
        return date.fromisoformat(t[:10])
    except ValueError:
        return None


def slots(day: date, at: datetime | None = None) -> list[str]:
    """Two-hour visit windows still open on a day, inside opening hours."""
    at = at or now()
    if day < at.date() or day.weekday() not in OPEN_DAYS:
        return []
    return [f"{h:02d}:00-{h + 2:02d}:00" for h in range(OPEN, CLOSE - 1, 2) if not (day == at.date() and h <= at.hour)]


def next_open_day(after: date) -> date:
    d = after + timedelta(days=1)
    while d.weekday() not in OPEN_DAYS:
        d += timedelta(days=1)
    return d


def slot_ok(day: date, slot: str, at: datetime | None = None) -> str | None:
    """None when the window can be booked, otherwise the reason in words."""
    at = at or now()
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*(?:-|to)\s*(\d{1,2})(?::(\d{2}))?\s*", slot or "")
    if not m:
        return "Give the time as a window like 10:00-12:00."
    start, end = int(m.group(1)), int(m.group(3))
    if day < at.date():
        return "That day has passed."
    if day > at.date() + timedelta(days=30):
        return "Visits can be booked up to 30 days ahead."
    if day.weekday() not in OPEN_DAYS:
        return "The shop is closed on Sunday. Offer another day."
    if start < OPEN or end > CLOSE or end <= start:
        return f"Visits are between {OPEN:02d}:00 and {CLOSE:02d}:00."
    if day == at.date() and start <= at.hour:
        return "That time has passed today. Offer a later window."
    return None


def clean_slot(slot: str) -> str:
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*(?:-|to)\s*(\d{1,2})(?::(\d{2}))?\s*", slot or "")
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}-{int(m.group(3)):02d}:{m.group(4) or '00'}" if m else (slot or "").strip()


def price_list_text() -> str:
    out = []
    for category, rows in PRICES.items():
        out.append(f"{category}:")
        out += [f"  - {what}: {span(low, high)}{(' (' + note + ')') if note else ''}" for what, low, high, note in rows]
    return "\n".join(out + [f"- {n}" for n in NOTES])
