import hashlib, hmac
import httpx
from sqlalchemy import select
from .. import models
from ..config import S

def create_payment_link(booking: models.Booking, db) -> dict:
    if S.rzp_live:
        payload = {
            "amount": booking.total * 100, "currency": "INR", "accept_partial": False,
            "reference_id": booking.ref,
            "description": f"Bucketlistt {booking.activity_id} x{booking.pax}",
            "customer": {"name": "Guest", "contact": f"+{booking.user_phone}"},
            "notify": {"sms": False, "email": False}, "reminder_enable": True,
            "notes": {"booking": booking.ref, "phone": booking.user_phone},
        }
        r = httpx.post("https://api.razorpay.com/v1/payment_links", json=payload,
                       auth=(S.rzp_key_id, S.rzp_key_secret), timeout=12)
        r.raise_for_status()
        data = r.json()
        booking.rzp_link_id = data["id"]
        db.commit()
        return {"url": data["short_url"], "id": data["id"], "live": True}
    # Dry-run mode: local link, payment simulated via simulator
    booking.rzp_link_id = f"simlink_{booking.ref}"
    db.commit()
    return {"url": f"{S.base_url}/simulator", "id": booking.rzp_link_id, "live": False}

def verify_signature(raw: bytes, signature: str) -> bool:
    if not S.rzp_webhook_secret: return True  # dev mode without secret
    expected = hmac.new(S.rzp_webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")

def extract_booking_ref(event_payload: dict) -> str | None:
    try:
        ent = event_payload.get("payload", {})
        if "payment_link" in ent:
            e = ent["payment_link"]["entity"]
            return e.get("reference_id") or e.get("notes", {}).get("booking")
        if "payment" in ent:
            return ent["payment"]["entity"].get("notes", {}).get("booking")
    except Exception:
        return None
    return None

def fetch_link_status(link_id: str) -> str:
    try:
        r = httpx.get(f"https://api.razorpay.com/v1/payment_links/{link_id}",
                      auth=(S.rzp_key_id, S.rzp_key_secret), timeout=8)
        return r.json().get("status", "")
    except Exception:
        return ""

def pending_booking(phone: str, db) -> models.Booking | None:
    return db.execute(
        select(models.Booking).where(models.Booking.user_phone == phone,
                                     models.Booking.status == "pending_payment")
        .order_by(models.Booking.created_at.desc())
    ).scalars().first()

def get_booking(ref: str, db) -> models.Booking | None:
    return db.get(models.Booking, ref)

def fulfill(booking: models.Booking, db) -> bool:
    """Idempotent: only transitions pending_payment -> confirmed."""
    if booking.status != "pending_payment": return False
    booking.status = "confirmed"
    db.commit()
    return True