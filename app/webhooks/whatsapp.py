from fastapi import APIRouter, Query
from ..config import S
from ..db import SessionLocal
from ..agent.state_machine import bot
from ..whatsapp.client import CloudTransport

router = APIRouter()

@router.get("/webhooks/whatsapp")
def verify(hub_mode: str = Query(""), hub_verify_token: str = Query(""), hub_challenge: str = Query("")):
    if hub_mode == "subscribe" and hub_verify_token == S.wa_verify_token:
        return int(hub_challenge or 0)
    return "verification failed", 403

@router.post("/webhooks/whatsapp")
def receive(data: dict):
    try:
        value = data["entry"][0]["changes"][0]["value"]
        messages = value.get("messages", [])
    except Exception:
        return {"received": True}
    db = SessionLocal()
    try:
        for m in messages:
            phone = m.get("from", "")
            mtype = m.get("type")
            if mtype == "text":
                msg = {"type": "text", "text": m["text"]["body"]}
            elif mtype == "interactive":
                ir = m["interactive"]
                if ir["type"] == "button": msg = {"type": "button", "id": ir["button_reply"]["id"]}
                else: msg = {"type": "list", "id": ir["list_reply"]["id"]}
            elif mtype == "button":  # template quick-reply
                msg = {"type": "button", "id": m["button"].get("payload") or m["button"].get("text")}
            elif mtype in ("image", "video", "audio", "sticker", "document", "location"):
                msg = {"type": "text", "text": "Media mila 📸 — abhi text/buttons use karo. Try: 'rafting' type karo!"}
            else:
                continue
            out = bot.process(phone, msg, db)
            if out and S.wa_live: CloudTransport().send(out, phone)
    finally:
        db.close()
    return {"received": True}