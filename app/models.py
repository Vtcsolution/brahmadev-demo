"""The tables. Everything here is demo data: sample visits and leads, and what visitors book while trying the demo."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Message(Base):
    """One line in a visitor's chat. kind: text, notice, booked, lead (the last two draw a card)."""
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    visitor: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(16))            # customer, ai, system
    kind: Mapped[str] = mapped_column(String(16), default="text")
    text: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[str] = mapped_column(Text, default="")      # JSON for a card
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Visit(Base):
    """A service visit: CCTV installation or service, a computer or laptop repair, a printer service."""
    __tablename__ = "visits"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ref: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    visitor: Mapped[str] = mapped_column(String(64), index=True, default="")   # "" = a sample visit everyone sees
    service: Mapped[str] = mapped_column(String(24), default="")
    name: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(32), default="")
    area: Mapped[str] = mapped_column(String(80), default="")
    address: Mapped[str] = mapped_column(String(240), default="")
    day: Mapped[str] = mapped_column(String(10), default="")                   # YYYY-MM-DD
    slot: Mapped[str] = mapped_column(String(16), default="")                  # 10:00-12:00
    details: Mapped[str] = mapped_column(String(400), default="")
    estimate: Mapped[str] = mapped_column(String(80), default="")              # the price range, in words
    status: Mapped[str] = mapped_column(String(20), default="booked")          # booked, confirmed, done
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Lead(Base):
    """Someone interested in buying: what they want, their budget and how to reach them."""
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    visitor: Mapped[str] = mapped_column(String(64), index=True, default="")
    name: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(32), default="")
    interest: Mapped[str] = mapped_column(String(200), default="")
    budget: Mapped[str] = mapped_column(String(80), default="")
    quantity: Mapped[str] = mapped_column(String(40), default="")
    note: Mapped[str] = mapped_column(String(300), default="")
    heat: Mapped[str] = mapped_column(String(12), default="warm")              # hot, warm
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
