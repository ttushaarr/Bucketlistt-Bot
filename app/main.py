import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from .config import S
from .db import init_db, SessionLocal
from .models import ChatSession
from .utils import normalize_phone
from .agent.state_machine import bot
from .whatsapp.client import CloudTransport
from .webhooks import whatsapp, telephony, razorpay
from .simulator import web as sim_web

os.makedirs(S.tickets_dir, exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="Bucketlistt WhatsApp Bot", version="1.0", lifespan=lifespan)
app.include_router(whatsapp.router)
app.include_router(telephony.router)
app.include_router(razorpay.router)
app.include_router(sim_web.router)
app.mount("/tickets", StaticFiles(directory=S.tickets_dir), name="tickets")

@app.get("/health")
def health():
    return {"ok": True, "env": S.app_env, "wa_live": S.wa_live, "rzp_live": S.rzp_live, "llm_live": S.llm_live}

@app.post("/admin/agent/reply")
async def agent_reply(request: Request):
    """Human agent bot ke through reply bhejta hai & takeover release karta hai."""
    data = await request.json()
    phone, text = normalize_phone(data["phone"]), data["text"]
    db = SessionLocal()
    try:
        s = db.get(ChatSession, phone)
        if s: s.handoff = False; db.commit()
        if S.wa_live: CloudTransport().send([{"kind": "text", "body": f"🎧 *Trip Expert:* {text}"}], phone)
    finally:
        db.close()
    return {"ok": True}

@app.post("/admin/release/{phone}")
def release(phone: str):
    phone = normalize_phone(phone)
    db = SessionLocal()
    try:
        s = db.get(ChatSession, phone)
        if s: s.handoff = False; db.commit()
    finally:
        db.close()
    return {"ok": True}