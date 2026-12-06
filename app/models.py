from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .utils import ist_now as _now

class ChatSession(Base):
    __tablename__ = "chat_sessions"
    user_phone: Mapped[str] = mapped_column(String(20), primary_key=True)
    state: Mapped[str] = mapped_column(String(32), default="MAIN_MENU")
    ctx_json: Mapped[str] = mapped_column(Text, default="{}")
    handoff: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

class Booking(Base):
    __tablename__ = "bookings"
    ref: Mapped[str] = mapped_column(String(16), primary_key=True)
    user_phone: Mapped[str] = mapped_column(String(20), index=True)
    activity_id: Mapped[str] = mapped_column(String(40))
    combo_id: Mapped[str] = mapped_column(String(40), default="")
    date_iso: Mapped[str] = mapped_column(String(10))
    slot: Mapped[str] = mapped_column(String(8))
    pax: Mapped[int] = mapped_column(Integer)
    subtotal: Mapped[int] = mapped_column(Integer)
    discount: Mapped[int] = mapped_column(Integer, default=0)
    combo_add: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="pending_payment")
    rzp_link_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

class RefundTicket(Base):
    __tablename__ = "refund_tickets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_ref: Mapped[str] = mapped_column(String(16), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="processing")
    eta_text: Mapped[str] = mapped_column(String(64), default="5-7 working days")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

class MessageLog(Base):
    __tablename__ = "message_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_phone: Mapped[str] = mapped_column(String(20), index=True)
    direction: Mapped[str] = mapped_column(String(4))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)