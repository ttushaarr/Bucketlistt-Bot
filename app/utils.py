import re, secrets
from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

def ist_now() -> datetime:
    return datetime.now(IST)

def normalize_phone(raw: str) -> str:
    """+91 98765 43210 / 09876543210 / 9876543210 -> 919876543210"""
    d = re.sub(r"\D", "", raw or "")
    if len(d) == 10: return "91" + d
    if len(d) == 11 and d.startswith("0"): return "91" + d[1:]
    if len(d) == 12 and d.startswith("91"): return d
    if len(d) > 12 and d.startswith("91"): return d[-12:]
    return d

def gen_ref() -> str:
    """Booking ref: BK-X7K2M9 jaisa (confusing letters hata diye)"""
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    return "BK" + "".join(secrets.choice(alphabet) for _ in range(6))
