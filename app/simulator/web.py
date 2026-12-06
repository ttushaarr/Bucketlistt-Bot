from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from ..db import SessionLocal
from ..agent.state_machine import bot
from ..services import payments
from .render import render

router = APIRouter()

class ChatIn(BaseModel):
    phone: str
    text: str | None = None
    action: str | None = None

HTML = """<!doctype html><html><head><meta charset=utf-8><title>Bucketlistt WhatsApp Simulator</title>
<style>
body{font-family:'Segoe UI',system-ui;background:#0b141a;margin:0;display:flex;justify-content:center}
#app{width:420px;height:100vh;display:flex;flex-direction:column;background:#0b141a}
#hdr{background:#075e54;color:#fff;padding:14px 16px;font-weight:600}
#hdr button{float:right;background:#25d366;border:0;border-radius:6px;color:#fff;padding:5px 9px;margin-left:6px;cursor:pointer;font-size:12px}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:8px}
.msg{max-width:82%;padding:8px 11px;border-radius:10px;white-space:pre-wrap;font-size:14px;line-height:1.35}
.bot{background:#202c33;color:#e9edef;align-self:flex-start}
.user{background:#005c4b;color:#fff;align-self:flex-end}
.opt{background:#1f2c34;border:1px solid #25d366;color:#25d366;border-radius:18px;padding:6px 12px;margin:2px 4px;cursor:pointer;font-size:13px;align-self:flex-start}
.opt small{display:block;color:#8696a0}
img.card{max-width:100%;border-radius:8px}
a{color:#53bdeb} #foot{display:flex;padding:10px;background:#0b141a}
#inp{flex:1;background:#2a3942;border:0;border-radius:20px;color:#e9edef;padding:10px 14px;font-size:14px}
#snd{background:#25d366;border:0;border-radius:50%;width:42px;height:42px;color:#fff;font-size:18px;margin-left:8px;cursor:pointer}
</style></head><body><div id=app>
<div id=hdr>Bucketlistt Bot Simulator
<button onclick=missed()>📞 Missed Call</button><button onclick=paysim()>💳 Simulate Payment</button></div>
<div id=chat></div>
<div id=foot><input id=inp placeholder="Type a message… e.g. kal subah rishikesh rafting 4 log">
<button id=snd onclick=send()>➤</button></div></div>
<script>
const P='919000000003';let opts=[];
const chat=document.getElementById('chat'),inp=document.getElementById('inp');
function bubble(t,cls){const d=document.createElement('div');d.className='msg '+cls;d.innerText=t;chat.appendChild(d);chat.scrollTop=1e6;return d}
function render(msgs){opts=[];msgs.forEach(m=>{
 if(m.kind==='text')bubble(m.text,'bot');
 else if(m.kind==='image'||m.kind==='video'){const b=bubble('','bot');const im=document.createElement('img');im.className='card';im.src=m.url;b.appendChild(im);const c=document.createElement('div');c.innerText=m.caption;b.appendChild(c)}
 else if(m.kind==='doc'){bubble('📄 '+m.filename+'\\n'+m.caption+'\\n'+m.url,'bot')}
 else if(m.kind==='options'){bubble(m.text,'bot');m.options.forEach(o=>{const b=document.createElement('button');b.className='opt';b.innerHTML=o.label+(o.desc?'<small>'+o.desc+'</small>':'');b.onclick=()=>{bubble(o.label,'user');post({phone:P,action:o.value})};chat.appendChild(b);opts.push(o)});}
 chat.scrollTop=1e6})}
async function post(body){const r=await fetch('/api/simulate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();render(d.messages);if(d.pending)bubble('💡 payment pending — click "Simulate Payment" above','bot')}
function send(){const t=inp.value.trim();if(!t)return;inp.value='';bubble(t,'user');post({phone:P,text:t})}
inp.addEventListener('keydown',e=>{if(e.key==='Enter')send()});
async function missed(){await fetch('/api/simulate/missed',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:P})}).then(r=>r.json()).then(d=>render(d.messages))}
async function paysim(){const r=await fetch('/api/simulate/pay',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:P})});const d=await r.json();if(d.error)bubble(d.error,'bot');else render(d.messages)}
window.onload=async()=>{const r=await fetch('/api/simulate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:P,text:'hi'})});render((await r.json()).messages)};
</script></body></html>"""

@router.get("/simulator", response_class=HTMLResponse)
def simulator(): return HTML

@router.post("/api/simulate")
def chat(body: ChatIn):
    db = SessionLocal()
    try:
        msg = {"type": "button", "id": body.action} if body.action else {"type": "text", "text": body.text or ""}
        out = bot.process(body.phone, msg, db)
        return {"messages": render(out), "pending": bool(payments.pending_booking(body.phone, db))}
    finally:
        db.close()

@router.post("/api/simulate/missed")
def missed(body: ChatIn):
    db = SessionLocal()
    try:
        return {"messages": render(bot.missed_call_greeting(body.phone, db))}
    finally:
        db.close()

@router.post("/api/simulate/pay")
def pay(body: ChatIn):
    db = SessionLocal()
    try:
        out = bot.simulate_payment(body.phone, db)
        if not out: return {"error": "no pending payment found"}
        return {"messages": render(out), "pending": False}
    finally:
        db.close()