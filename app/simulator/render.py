def render(payloads: list[dict]) -> list[dict]:
    """Logical payloads -> simulator view models (CLI + web UI dono use karte hain)."""
    msgs = []
    for p in payloads:
        k = p["kind"]
        if k == "text": msgs.append({"kind": "text", "text": p["body"]})
        elif k in ("image", "video"): msgs.append({"kind": k, "url": p["url"], "caption": p.get("caption", "")})
        elif k == "doc": msgs.append({"kind": "doc", "url": p["url"], "filename": p["filename"], "caption": p.get("caption", "")})
        elif k == "buttons":
            msgs.append({"kind": "options", "text": p["body"] + (f"\n_{p['footer']}_" if p.get("footer") else ""),
                         "options": [{"label": b["title"], "value": b["id"]} for b in p["buttons"]]})
        elif k == "list":
            opts = [{"label": r["title"], "value": r["id"], "desc": r.get("description", "")}
                    for sec in p["sections"] for r in sec["rows"]]
            head = f"[{p.get('header', '')}] " if p.get("header") else ""
            msgs.append({"kind": "options", "text": head + p["body"], "options": opts})
        elif k == "template":
            msgs.append({"kind": "options", "text": p.get("fallback_text", ""),
                         "options": [{"label": q["title"], "value": q["id"]} for q in p.get("quick_replies", [])]})
    return msgs