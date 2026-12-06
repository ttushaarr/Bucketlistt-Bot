import json
from fastapi import APIRouter, Request, HTTPException
from ..config import S
from ..db import SessionLocal
from ..services import payments
from ..agent.state_machine import bot
from ..whatsapp.client import CloudTransport

router = APIRouter()

@router.post("/webhooks/razorpay")
async def razorpay_hook(request: Request):
    raw = await request.body()
    if not payments.verify_signature(raw, request.headers.get("x-razorpay-signature", "")):
        raise HTTPException(status_code=400, detail="bad signature")
    payload = json.loads(raw)
    event = payload.get("event", "")
    ref = payments.extract_booking_ref(payload)
    if event in ("payment_link.paid", "payment.captured", "order.paid") and ref:
        db = SessionLocal()
        try:
            b = payments.get_booking(ref, db)
            if b and payments.fulfill(b, db):  # idempotent
                out = bot.notify_paid(b.user_phone, b, db)
                if S.wa_live: CloudTransport().send(out, b.user_phone)
        finally:
            db.close()
    return {"ok": True}