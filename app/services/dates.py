import re
import calendar
from datetime import date, timedelta
from ..utils import ist_now

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
HINDI_DAYS = {"somwar": 0, "mangalwar": 1, "budhwar": 2, "guruwar": 3, "guruvar": 3,
              "shukrawar": 4, "shaniwar": 5, "raviwar": 6, "itwar": 6}
MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}
MONTHS.update({"jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
               "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12})

def today() -> date:
    return ist_now().date()

def parse_date_hint(text: str, base: date | None = None) -> date | None:
    t = (text or "").lower().strip()
    base = base or today()
    if any(k in t for k in ("aaj", "today")): return base
    if "parso" in t or "day after" in t: return base + timedelta(days=2)
    if any(k in t for k in ("kal", "tomorrow", "tomo")): return base + timedelta(days=1)
    for name, wd in HINDI_DAYS.items():
        if name in t: return _next_weekday(base, wd)
    for i, name in enumerate(WEEKDAYS):
        if name in t: return _next_weekday(base, i)
    try:
        return date.fromisoformat(t)
    except ValueError:
        pass
    m = re.search(r"\b(\d{1,2})[\/\-.](\d{1,2})\b", t)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        if 1 <= d <= 31 and 1 <= mo <= 12:
            try:
                cand = date(base.year, mo, d)
                return cand if cand >= base else date(base.year + 1, mo, d)
            except ValueError:
                return None
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})\b", t) or \
        re.search(r"\b([a-z]{3,9})\s+(\d{1,2})\b", t)
    if m:
        g1, g2 = m.group(1), m.group(2)
        day_str = g1 if g1.isdigit() else g2
        mon_str = g2 if g1.isdigit() else g1
        d = int(day_str)
        mo = MONTHS.get(mon_str.lower())
        if mo and 1 <= d <= 31:
            try:
                cand = date(base.year, mo, d)
                return cand if cand >= base else date(base.year + 1, mo, d)
            except ValueError:
                return None
    return None

def _next_weekday(base: date, wd: int) -> date:
    diff = (wd - base.weekday()) % 7
    return base + timedelta(days=diff or 7)

def from_hint(hint: str | None, base: date | None = None) -> date | None:
    if not hint: return None
    h = hint.lower()
    base = base or today()
    if h == "today": return base
    if h == "tomorrow": return base + timedelta(days=1)
    if h == "day_after": return base + timedelta(days=2)
    try: return date.fromisoformat(h)
    except ValueError: return None

def label(d: date) -> str:
    return d.strftime("%a, %d %b")

def time_label(hhmm: str) -> str:
    h, m = map(int, hhmm.split(":"))
    ap = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12:02d}:{m:02d} {ap}"

def date_reject_reason(text: str, base: date | None = None) -> str | None:
    """Invalid date ka PRECISE reason: '32 jan', '31 feb', '32/13'..."""
    t = (text or "").lower().strip()
    base = base or today()
    ms = re.search(r"\b(\d{1,2})[\/\-.](\d{1,2})\b", t)
    if ms:
        d1, d2 = int(ms.group(1)), int(ms.group(2))
        if d1 > 31: return f"'{d1}' tareekh exist hi nahi karti 😅 — 1 se 31 ke beech likho"
        if d2 > 12: return f"Month '{d2}' exist nahi karta 😅 — month 1 se 12 tak hota hai"
        try:
            date(base.year, d2, d1)
        except ValueError:
            return f"Month {d2} me max {calendar.monthrange(base.year, d2)[1]} tareekh hoti hai 😅"
        return None
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})\b", t) or \
        re.search(r"\b([a-z]{3,9})\s+(\d{1,2})\b", t)
    if not m: return None
    g1, g2 = m.group(1), m.group(2)
    day_str = g1 if g1.isdigit() else g2
    mon_str = g2 if g1.isdigit() else g1
    try: d = int(day_str)
    except ValueError: return None
    if d > 31: return f"'{d}' tareekh exist hi nahi karti 😅 — 1 se 31 ke beech likho"
    mo = MONTHS.get(mon_str.lower())
    if mo is None: return f"'{mon_str}' koi month nahi hai 😅 — 'jan', 'feb', 'mar' jaise likho"
    max_day = calendar.monthrange(base.year, mo)[1]
    if d > max_day:
        return f"{mon_str.title()} me max {max_day} tareekh hoti hai 😅 — dobara likho"
    return None