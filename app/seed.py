"""Sample visits and leads, so the dashboard looks like a working shop. All of it is invented."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import shop as S
from .models import Lead, Visit

# service, name, area, address, details, status, days from today, slot
VISITS = [
    ("cctv_installation", "Karthik Raman", "Anna Nagar", "12, 4th Avenue", "4 cameras for a ground floor shop, phone viewing", "booked", 1, "10:00-12:00"),
    ("computer_repair", "Priya Venkatesh", "T. Nagar", "Flat 3B, Usman Road", "Laptop does not switch on after a power cut", "booked", 1, "14:00-16:00"),
    ("printer_service", "Mohammed Farook", "Royapettah", "45, Whites Road", "Laser printer prints lines on every page", "confirmed", 0, "16:00-18:00"),
    ("cctv_service", "Lakshmi Narayanan", "Adyar", "8, Gandhi Nagar 2nd Main", "Two cameras show no picture at night", "confirmed", 0, "12:00-14:00"),
    ("cctv_installation", "Green Leaf Restaurant", "Velachery", "100 Feet Bypass Road", "8 cameras, dining hall, kitchen and billing counter", "confirmed", 2, "10:00-12:00"),
    ("computer_repair", "Arun Kumar", "Porur", "22, Kundrathur Main Road", "Desktop is very slow, wants SSD upgrade", "done", -1, "10:00-12:00"),
    ("printer_service", "Sri Vidya School", "Mylapore", "Luz Church Road", "Ink tank printer, head cleaning for 3 printers", "done", -1, "14:00-16:00"),
    ("cctv_service", "Deepa Suresh", "Tambaram", "14, Rajaji Road", "DVR hard disk full, recordings missing", "done", -2, "16:00-18:00"),
    ("computer_repair", "Vignesh Babu", "Chromepet", "5, GST Road", "Laptop screen cracked, needs replacement quote", "done", -3, "12:00-14:00"),
    ("cctv_installation", "Meenakshi Textiles", "Purasawalkam", "210, Purasawalkam High Road", "16 IP cameras across two floors", "done", -4, "10:00-12:00"),
]
# name, interest, budget, quantity, note, heat
LEADS = [
    ("Ramesh Iyer", "Office laptop, i5, 16 GB RAM", "Rs 60,000", "", "Wants delivery this week", "hot"),
    ("Bright Minds Tuition Centre", "Desktop computers for a lab", "Rs 35,000 each", "10", "Needs GST invoice and a bulk quote", "hot"),
    ("Anitha Joseph", "Ink tank printer for home", "Rs 12,000", "", "", "warm"),
    ("Suresh Traders", "8 camera CCTV system for a warehouse", "Rs 50,000", "", "Asked for a site survey next week", "warm"),
    ("Naveen Prakash", "Gaming laptop, RTX graphics", "Rs 90,000", "", "Comparing two models", "warm"),
]


def seed(db: Session) -> int:
    """Add the sample data once. Returns how many visits were added."""
    if db.scalar(select(Visit.id).where(Visit.visitor == "").limit(1)) is not None:
        return 0
    today = S.now().date()
    for n, (service, name, area, address, details, status, offset, slot) in enumerate(VISITS):
        day = today + timedelta(days=offset)
        if day.weekday() not in S.OPEN_DAYS:        # never show a sample visit on a closed day
            day += timedelta(days=1 if offset >= 0 else -1)
        db.add(Visit(ref=f"BD-{1030 - n}", visitor="", service=service, name=name, phone=f"98400 550{n:02d}", area=area, address=address,
                     day=day.isoformat(), slot=slot, details=details, estimate=S.SERVICES[service][1], status=status))
    for n, (name, interest, budget, quantity, note, heat) in enumerate(LEADS):
        db.add(Lead(visitor="", name=name, phone=f"98410 551{n:02d}", interest=interest, budget=budget, quantity=quantity, note=note, heat=heat))
    return len(VISITS)
