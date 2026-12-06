import re
from ..services.dates import parse_date_hint, today as _today

CITY_ALIASES = {"rishikesh": "rishikesh", "risikesh": "rishikesh", "shivpuri": "rishikesh",
                "bir billing": "bir billing", "bir": "bir billing", "billing": "bir billing",
                "manali": "manali", "solang": "manali", "kheerganga": "manali", "kasol": "manali",
                "mussoorie": "mussoorie", "dehradun": "mussoorie",
                "tehri": "tehri", "tehri dam": "tehri", "tehri lake": "tehri",
                "corbett": "jim corbett", "jim corbett": "jim corbett", "dhikala": "jim corbett",
                "jaipur": "jaipur"}
ACT_KEYS = {"rafting": ["rafting", "raft"], "bungee": ["bungee", "bungy"], "swing": ["giant swing", "swing"],
            "paragliding": ["paragliding", "paraglide", "para glide", "gliding"], "camping": ["camping", "camp"],
            "zipline": ["zipline", "zip line", "zip-line", "flying fox"], "safari": ["safari", "tiger"],
            "balloon": ["hot air balloon", "balloon", "ballooning"], "jetski": ["jetski", "jet ski", "jet-ski"],
            "parasailing": ["parasailing", "parasail"], "kayak": ["kayak", "canoe"],
            "trek": ["trek", "trekking", "hike", "hiking", "kheerganga"]}
HINGLISH_MARKS = ["kal", "aaj", "kitna", "chahiye", "karna", "log", "baje", "bhai", "kya", "nahi", "mera", "hai "]

def detect_city(t: str) -> str | None:
    best, ln = None, 0
    for k, v in CITY_ALIASES.items():
        if k in t and len(k) > ln: best, ln = v, len(k)
    return best

def detect_tags(t: str) -> list[str]:
    return [tag for tag, keys in ACT_KEYS.items() if any(k in t for k in keys)]

def detect_pax(t: str) -> int | None:
    m = re.search(r"(\d{1,2})\s*(?:log|logon|people|pax|persons|members|guests|bande|aadmi)", t) \
        or re.search(r"(?:for|of|ke liye)\s+(\d{1,2})\b", t) \
        or re.search(r"\b(\d{1,2})\s*(?:ka|ke)\s*(?:liye|group)", t)
    if m:
        n = int(m.group(1))
        return n if 1 <= n <= 30 else None
    return None

def date_hint_of(t: str) -> str | None:
    d = parse_date_hint(t)
    if not d: return None
    diff = (d - _today()).days
    return {0: "today", 1: "tomorrow", 2: "day_after"}.get(diff, d.isoformat())

def parse(text: str) -> dict:
    t = (text or "").lower().strip()
    q = {"intent": "other", "city": detect_city(t), "activities": detect_tags(t), "date_hint": date_hint_of(t),
         "pax": detect_pax(t), "question": text, "lang": "hinglish" if any(k in t for k in HINGLISH_MARKS) else "en"}
    if not t: return q
    if re.fullmatch(r"(hi+|hey+|hello+|namaste|namaskar|start|menu|reset)[!.\s]*", t):
        q["intent"] = "greeting"; return q
    if any(k in t for k in ("agent", "expert", "human", "call me", "baat karo", "baat karni", "customer care", "representative")):
        q["intent"] = "escalate"; return q
    if any(k in t for k in ("cancel", "reschedule", "refund", "my booking", "meri booking", "booking status", "bookings")):
        q["intent"] = "manage"; return q
    if any(k in t for k in ("weather", "mausam", "open hai", "band hai", "band hogi", "chalega", "rain", "wind", "storm")):
        q["intent"] = "weather"; return q
    faq_keys = ("age", "weight", "kg", "swim", "swimming", "medical", "pregnan", "heart", "wear", "bring", "le ja",
                "gopro", "video", "photo", "camera", "safe", "insurance", "certified", "gear", "dress", "shoes",
                "price", "rate", "cost", "kitna", "limit")
    if any(k in t for k in faq_keys):
        q["intent"] = "faq"; return q
    if q["activities"] or q["city"] or any(k in t for k in ("activity", "activities", "package", "trip", "adventure", "suggest", "recommend", "karna hai", "chahiye")):
        q["intent"] = "search"; return q
    if len(t.split()) <= 3: q["intent"] = "greeting"
    return q

def parse_slot_time(text: str, slots: list[str]) -> str | None:
    t = text.lower().replace(" baje", " ").replace(" bje", " ")
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if not m: return None
    h = int(m.group(1)); mi = int(m.group(2) or 0)
    ap = m.group(3)
    if ap == "pm" and h < 12: h += 12
    if ap == "am" and h == 12: h = 0
    for s in slots:
        sh, sm = map(int, s.split(":"))
        if sh == h and (mi == 0 or sm == mi): return s
    return None

def parse_pax_text(text: str) -> int | None:
    m = re.search(r"\b(\d{1,2})\b", text)
    if m:
        n = int(m.group(1))
        return n if 1 <= n <= 30 else None
    return None

def yes_no(text: str) -> bool | None:
    t = text.lower().strip()
    if any(k in t for k in ("yes", "haan", "ha ", "haa", "ok", "confirm", "kar do", "cancel it", "yep")): return True
    if any(k in t for k in ("no", "nahi", "na ", "keep", "cancel nahi", "nope")): return False
    return None

_RULE_FAQ = {
    "age": "👤 Age limit: {min_age}–{max_age} yrs. Kids ke liye {kid_note}",
    "weight": "⚖️ Weight: {wline}. Safety ke liye strict hai — weigh-in on site.",
    "swim": "🏊 Swimming zaroori NAHI — life jacket + guide hamesha saath. First-timers welcome! ✅",
    "medical": "🩺 Restrictions: {medical}. Koi doubt ho to expert se confirm kar lena.",
    "gopro": "📸 GoPro video + photos included — trip ke 24 hrs mein WhatsApp pe mil jayenge ✅",
    "wear": "👕 Wear: {wear}. Carry: {carry}.",
    "price": "💸 {money}/person • {duration}. Group discount 4+ logon pe auto lag jata hai ✨",
    "safety": "🛡 Certified instructors, branded gear (UIAA/CE), safety briefing before every run. 12k+ guests, zero major incidents ✅",
}

TOPIC_KEYS = {
    "age": ("age", "umar", "kid", "child", "bachcha"),
    "weight": ("weight", "kg", "wajan"),
    "swim": ("swim", "swimming"),
    "medical": ("medical", "pregnan", "heart", "injur"),
    "gopro": ("gopro", "video", "photo", "camera"),
    "wear": ("wear", "pehen", "dress", "shoes", "bring", "carry"),
    "price": ("price", "rate", "cost", "kitna"),
    "safety": ("safe", "insurance", "certified", "gear"),
}

def faq_answer(question: str, act: dict | None) -> str | None:
    t = question.lower()
    if not act: return None
    topic = None
    for name, keys in TOPIC_KEYS.items():
        if any(k in t for k in keys):
            topic = name; break
    if not topic: return None
    wline = f"{act['min_weight_kg']}–{act['max_weight_kg']} kg" if act.get("min_weight_kg") else "no strict limit"
    kid_note = "family-friendly slots available" if act["min_age"] <= 10 else "minimum age strict hai"
    if topic == "swim": return _RULE_FAQ["swim"]
    return _RULE_FAQ[topic].format(
        min_age=act["min_age"], max_age=act["max_age"], wline=wline, kid_note=kid_note,
        medical=act["medical"], wear=", ".join(act["wear"][:2]), carry=", ".join(act["carry"][:3]),
        money=f"₹{act['price']:,}", duration=act["duration"])
AGE_WORDS = ("years old", "year old", "saal", "sal", "age", "umr", "umar", "old")

def detect_age(text: str) -> int | None:
    """'i am 8 years old' / 'meri age 25' / '8 saal ka' -> 8 | warna None"""
    t = (text or "").lower()
    age_ctx = any(k in t for k in AGE_WORDS) or re.search(r"\b(i\s*am|i'm|meri\s*(age|umr|umar))\b", t)
    if not age_ctx: return None
    m = re.search(r"\b(\d{1,2})\b", t)
    if not m: return None
    n = int(m.group(1))
    return n if 1 <= n <= 99 else None