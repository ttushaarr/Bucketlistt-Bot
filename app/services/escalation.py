import httpx
from sqlalchemy import select
from .. import models
from ..config import S

def build_summary(db, phone: str, reason: str) -> str:
    msgs = db.execute(
        select(models.MessageLog).where(models.MessageLog.user_phone == phone)
        .order_by(models.MessageLog.id.desc()).limit(14)
    ).scalars().all()
    log = "\n".join(f"{'USER' if m.direction == 'in' else 'BOT '}: {m.body[:160]}" for m in reversed(msgs))
    bookings = db.execute(
        select(models.Booking).where(models.Booking.user_phone == phone)
        .order_by(models.Booking.created_at.desc()).limit(3)
    ).scalars().all()
    bl = "\n".join(f"{b.ref} {b.activity_id} {b.date_iso} {b.slot} x{b.pax} {b.status}" for b in bookings) or "none"
    return f"ESCALATION — {reason}\nPhone: +{phone}\n\nRecent chat:\n{log}\n\nBookings:\n{bl}"

def notify_agent(phone: str, summary: str):
    if not S.agent_webhook_url:
        print(f"[ESCALATION] expert needed for +{phone}:\n{summary}\n")  # prod me CRM ticket ban jayega
        return
    try:
        httpx.post(S.agent_webhook_url, json={"text": f"🎧 Bucketlistt escalation\n{summary}"}, timeout=5)
    except Exception as e:
        print("agent webhook failed:", e)

def escalate_and_notify(phone: str, reason: str, db) -> str:
    summary = build_summary(db, phone, reason)
    notify_agent(phone, summary)
    return summary