import hashlib
from datetime import timedelta, date as _date
from sqlalchemy import select, func
from .. import models

def _synthetic_load(activity: dict, date_iso: str, slot: str) -> int:
    """Pseudo-realistic pre-bookings so demo availability looks alive."""
    h = hashlib.md5(f"{activity['id']}|{date_iso}|{slot}".encode()).hexdigest()
    return round(int(h[:2], 16) / 255 * activity["slot_capacity"] * 0.6)

def _booked_map(db, activity_id: str, date_iso: str) -> dict[str, int]:
    rows = db.execute(
        select(models.Booking.slot, func.count()).where(
            models.Booking.activity_id == activity_id,
            models.Booking.date_iso == date_iso,
            models.Booking.status.in_(["confirmed", "pending_payment"]),
        ).group_by(models.Booking.slot)
    ).all()
    return dict(rows)

def slots_for(activity: dict, date_iso: str, db) -> list[dict]:
    booked = _booked_map(db, activity["id"], date_iso)
    out = []
    for slot in activity["slots"]:
        cap = activity["slot_capacity"]
        used = booked.get(slot, 0) + _synthetic_load(activity, date_iso, slot)
        out.append({"slot": slot, "left": max(cap - used, 0), "cap": cap})
    return out

def has_space(activity: dict, date_iso: str, slot: str, pax: int, db) -> bool:
    for s in slots_for(activity, date_iso, db):
        if s["slot"] == slot: return s["left"] >= pax
    return False

def in_season(activity: dict, d: _date) -> bool:
    return d.month in activity["season"]["months"]

def next_open_day(activity: dict, start: _date, db, max_days: int = 14) -> _date | None:
    d = start
    for _ in range(max_days):
        if in_season(activity, d):
            if any(s["left"] > 0 for s in slots_for(activity, d.isoformat(), db)):
                return d
        d += timedelta(days=1)
    return None