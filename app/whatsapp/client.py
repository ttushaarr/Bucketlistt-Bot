import time
import httpx
from ..config import S

def _tr(s, n): return s if len(s) <= n else s[: n - 1] + "…"

def to_whatsapp(p: dict, to: str) -> dict:
    """Logical payload -> Meta WhatsApp Cloud API JSON (limits enforce karta hai)."""
    base = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to}
    k = p["kind"]
    if k == "text":
        return {**base, "type": "text", "text": {"preview_url": True, "body": p["body"][:4096]}}
    if k == "image":
        return {**base, "type": "image", "image": {"link": p["url"], "caption": p.get("caption", "")[:1024]}}
    if k == "video":
        return {**base, "type": "video", "video": {"link": p["url"], "caption": p.get("caption", "")[:1024]}}
    if k == "doc":
        return {**base, "type": "document", "document": {"link": p["url"], "filename": p["filename"][:64],
                "caption": p.get("caption", "")[:1024]}}
    if k == "template":
        comps = [{"type": "body", "parameters": [{"type": "text", "text": v} for v in p["params"]]}]
        for i, qr in enumerate(p.get("quick_replies", [])[:3]):
            comps.append({"type": "button", "sub_type": "quick_reply", "index": str(i),
                          "parameters": [{"type": "payload", "payload": qr["id"]}]})
        return {**base, "type": "template", "template": {"name": p["name"],
                "language": {"code": p.get("lang", "en")}, "components": comps}}
    # interactive messages
    body = {"text": p["body"][:1024]}
    if k == "buttons":
        btns = [{"type": "reply", "reply": {"id": b["id"][:200], "title": _tr(b["title"], 20)}}
                for b in p["buttons"][:3]]
        inter = {"type": "button", "body": body, "action": {"buttons": btns}}
        if p.get("footer"): inter["footer"] = {"text": _tr(p["footer"], 60)}
        return {**base, "type": "interactive", "interactive": inter}
    if k == "list":
        sections = [{"title": _tr(sec["title"], 24),
                     "rows": [{"id": r["id"][:200], "title": _tr(r["title"], 24),
                               **({"description": _tr(r["description"], 72)} if r.get("description") else {})}
                              for r in sec["rows"][:10]]} for sec in p["sections"]]
        inter = {"type": "list", "body": body, "action": {"button": _tr(p["button"], 20), "sections": sections}}
        if p.get("header"): inter["header"] = {"type": "body", "text": _tr(p["header"], 60)}
        if p.get("footer"): inter["footer"] = {"text": _tr(p["footer"], 60)}
        return {**base, "type": "interactive", "interactive": inter}
    raise ValueError(f"unknown payload kind {k}")

class CloudTransport:
    def __init__(self): self._c = httpx.Client(timeout=12)

    def send(self, payloads: list[dict], to: str):
        results = []
        for p in payloads:
            payload = to_whatsapp(p, to)
            for attempt in range(3):
                try:
                    r = self._c.post(f"https://graph.facebook.com/{S.wa_api_version}/{S.wa_phone_number_id}/messages",
                                     headers={"Authorization": f"Bearer {S.wa_token}"}, json=payload)
                    if r.status_code >= 500:
                        raise httpx.HTTPStatusError("5xx", request=r.request, response=r)
                    if r.status_code >= 400:
                        print("WA send error:", r.status_code, r.text[:400])
                    results.append(r.json() if r.status_code < 400 else {"error": r.text})
                    break
                except httpx.TransportError:
                    time.sleep(0.6 * (attempt + 1))
            else:
                results.append({"error": "unreachable"})
            time.sleep(0.15)
        return results

    def send_one(self, p: dict, to: str):
        return self.send([p], to)