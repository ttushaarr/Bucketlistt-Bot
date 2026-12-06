import json
from pathlib import Path

_FILE = Path(__file__).resolve().parent.parent / "catalog" / "activities.json"
_raw = json.loads(_FILE.read_text(encoding="utf-8"))
ACTIVITIES: list[dict] = _raw["activities"]
CATALOG: dict[str, dict] = {a["id"]: a for a in ACTIVITIES}

GROUP_TIERS = [(10, 15), (6, 10), (4, 5)]  # (min_pax, discount%)

def get(aid: str) -> dict | None:
    return CATALOG.get(aid)

def money(n: int) -> str:
    return f"₹{n:,}"

def group_discount_pct(pax: int) -> int:
    for min_p, pct in GROUP_TIERS:
        if pax >= min_p: return pct
    return 0

def _in_season(a: dict, date_iso: str) -> bool:
    try: month = int(date_iso[5:7])
    except Exception: return True
    return month in a["season"]["months"]

def search(q: dict, limit: int = 6) -> list[dict]:
    """q = {'city': 'rishikesh', 'activities': ['rafting'], 'date_iso': optional}"""
    tokens = [t.lower() for t in (q.get("activities") or [])]
    city = (q.get("city") or "").lower()
    scored = []
    for a in ACTIVITIES:
        s = 0
        ac = a["city"].lower()
        if city and (city in ac or ac in city): s += 4
        for t in tokens:
            if t in a["tags"] or t == a["id"]: s += 5
            elif any(t in tag or tag in t for tag in a["tags"]): s += 2
        if q.get("date_iso") and _in_season(a, q["date_iso"]): s += 1
        if s > 0: scored.append((s, a))
    scored.sort(key=lambda x: (-x[0], -x[1]["rating"]))
    return [a for _, a in scored[:limit]]

def popular(limit: int = 8) -> list[dict]:
    return sorted(ACTIVITIES, key=lambda a: -a["rating"])[:limit]

def combo_cfg(act: dict, combo_id: str) -> dict | None:
    for c in act.get("combos", []):
        if c["with"] == combo_id: return c
    return None