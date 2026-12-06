import time
from datetime import date, timedelta
import httpx
from .dates import today as _today

_CACHE: dict[tuple, tuple[float, dict]] = {}
CODE = {0: "☀️", 1: "🌤", 2: "⛅", 3: "☁️", 45: "🌫", 48: "🌫", 51: "🌦", 53: "🌦", 55: "🌦",
        61: "🌧", 63: "🌧", 65: "🌧", 71: "🌨", 73: "🌨", 75: "🌨", 77: "🌨",
        80: "🌦", 81: "🌦", 82: "🌧", 85: "🌨", 86: "🌨", 95: "⛈", 96: "⛈", 99: "⛈"}

def _fetch(lat: float, lon: float, date_iso: str) -> dict:
    key = (lat, lon, date_iso)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 900: return hit[1]
    r = httpx.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon,
        "daily": "precipitation_sum,wind_speed_10m_max,weather_code",
        "start_date": date_iso, "end_date": date_iso, "timezone": "Asia/Kolkata",
    }, timeout=6)
    r.raise_for_status()
    d = r.json()["daily"]
    w = {"rain": float(d["precipitation_sum"][0] or 0), "wind": float(d["wind_speed_10m_max"][0] or 0),
         "code": int(d["weather_code"][0] or 0)}
    _CACHE[key] = (time.time(), w)
    return w

def status_for(activity: dict, d: date) -> dict:
    season = activity["season"]
    if d.month not in season["months"]:
        return {"open": False, "line": f"🏕 Season band hai ({season['label']} hi chalta hai)", "reason": "season"}
    horizon = _today() + timedelta(days=15)
    if d > horizon:
        return {"open": True, "line": "Forecast abhi final nahi — booking se 1 din pehle weather update bhejenge ✅", "reason": ""}
    try:
        lat, lon = activity["reporting"]["maps"].split("q=")[1].split(",")
        w = _fetch(float(lat), float(lon), d.isoformat())
    except Exception:
        return {"open": True, "line": "Weather API busy — slot OPEN dikh raha hai ✅", "reason": ""}
    rules = activity.get("weather_rules", {})
    emoji = CODE.get(w["code"], "🌡")
    base = f"{emoji} {w['rain']:.1f}mm rain • {w['wind']:.0f} km/h wind"
    closed = []
    if rules.get("wind_max_kmh") and w["wind"] > rules["wind_max_kmh"]:
        closed.append(f"wind {w['wind']:.0f} km/h (limit {rules['wind_max_kmh']})")
    if rules.get("rain_close_mm") and w["rain"] > rules["rain_close_mm"]:
        closed.append(f"rain {w['rain']:.0f}mm")
    if closed:
        return {"open": False, "line": f"{base}\n❌ CLOSED for safety: {', '.join(closed)}", "reason": "weather"}
    return {"open": True, "line": f"{base}\n✅ OPEN — conditions perfect!", "reason": ""}