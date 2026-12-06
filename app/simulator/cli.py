import os
os.environ.setdefault("DB_URL", "sqlite:///./bucketlistt.db")
from rich.console import Console
from rich.panel import Panel
from ..db import SessionLocal, init_db
from .. import models
from ..agent.state_machine import bot
from ..services import payments
from .render import render

console = Console()

def show(msgs):
    for m in msgs:
        if m["kind"] == "text":
            console.print(Panel(m["text"], border_style="orange3"))
        elif m["kind"] in ("image", "video"):
            console.print(Panel(f"[📷 Activity Card]\n{m['caption']}", border_style="cyan"))
        elif m["kind"] == "doc":
            console.print(Panel(f"[📄 {m['filename']}]  → {m['url']}\n{m['caption']}", border_style="green3"))
        elif m["kind"] == "options":
            console.print(Panel(m["text"], border_style="orange3"))
            for i, o in enumerate(m["options"], 1):
                d = f" — {o['desc']}" if o.get("desc") else ""
                console.print(f"  [bold cyan][{i}][/bold cyan] {o['label']}{d}")
    return msgs[-1]["options"] if msgs and msgs[-1]["kind"] == "options" else []

def main():
    init_db()
    console.print(Panel.fit("[bold]Bucketlistt WhatsApp Simulator[/bold]\n"
                            "Type normally, or number to tap a button.\n"
                            "[cyan]/call[/cyan] missed-call  [cyan]/pay[/cyan] simulate payment  "
                            "[cyan]/reset[/cyan]  [cyan]/quit[/cyan]", border_style="orange3"))
    phone = console.input("Your WhatsApp number [919000000001]: ").strip() or "919000000001"
    options, db = [], SessionLocal()
    try:
        options = show(render(bot.process(phone, {"type": "text", "text": "hi"}, db)))
        while True:
            raw = console.input("[bold green]You:[/bold green] ").strip()
            if not raw: continue
            if raw == "/quit": break
            if raw == "/reset":
                obj = db.get(models.ChatSession, phone)
                if obj: db.delete(obj); db.commit()
                options = show(render(bot.process(phone, {"type": "text", "text": "hi"}, db)))
                continue
            if raw == "/call":
                options = show(render(bot.missed_call_greeting(phone, db)))
                continue
            if raw == "/pay":
                out = bot.simulate_payment(phone, db)
                if not out:
                    console.print("[red]koi pending payment nahi mila[/red]")
                    continue
                options = show(render(out))
                continue
            if raw.isdigit() and options and 1 <= int(raw) <= len(options):
                msg = {"type": "button", "id": options[int(raw) - 1]["value"]}
            else:
                msg = {"type": "text", "text": raw}
            options = show(render(bot.process(phone, msg, db)))
            if payments.pending_booking(phone, db):
                console.print("[dim]💡 payment pending — type /pay to simulate Razorpay webhook[/dim]")
    finally:
        db.close()

if __name__ == "__main__":
    main()