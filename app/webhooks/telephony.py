from fastapi import APIRouter, Request
from ..config import S
from ..db import SessionLocal
from ..utils import normalize_phone
from ..agent.state_machine import bot
from ..whatsapp.client import CloudTransport

router = APIRouter()
MISSED = ("no-answer", "busy", "failed", "canceled", "cancelled", "voicemail", "missed")

@router.post("/webhooks/telephony/{provider}")
async def call_status(provider: str, request: Request):
    """Exotel: CallSid/CallFrom/DialCallStatus/DialCallDuration/Digits
       Twilio:  CallSid/From/CallStatus/CallDuration/Digits"""
    try:
        form = dict(await request.form())
    except Exception:
        form = {}
    if not form:
        try: form = await request.json()
        except Exception: form = {}
    status = (form.get("DialCallStatus") or form.get("CallStatus") or "").lower()
    try: dur = int(form.get("DialCallDuration") or form.get("CallDuration") or 0)
    except ValueError: dur = 0
    digits = (form.get("Digits") or "").strip()
    caller = form.get("CallFrom") or form.get("From") or ""

    is_missed = status in MISSED or dur == 0
    pressed_1 = digits in ("1", "press1")
    if (is_missed or pressed_1) and caller:
        phone = normalize_phone(caller)
        db = SessionLocal()
        try:
            out = bot.missed_call_greeting(phone, db)
            if S.wa_live: CloudTransport().send(out, phone)
        finally:
            db.close()
    return {"ok": True}