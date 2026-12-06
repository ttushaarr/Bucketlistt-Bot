from pathlib import Path
from datetime import date as _date
import qrcode
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas
from ..config import S
from . import catalog_service as C
from .dates import label as date_label, time_label

def build_ticket(booking) -> str:
    act = C.get(booking.activity_id)
    cob = C.get(booking.combo_id) if booking.combo_id else None
    out_dir = Path(S.tickets_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{booking.ref}.pdf"
    W, H = 420, 595  # A5 portrait
    c = canvas.Canvas(str(path), pagesize=(W, H))

    # Orange header band
    c.setFillColorRGB(0.95, 0.45, 0.10); c.rect(0, H - 70, W, 70, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 22); c.drawString(24, H - 40, "BUCKETLISTT")
    c.setFont("Helvetica", 9); c.drawString(24, H - 56, "Adventure Booking Ticket • bucketlistt.com")
    c.setFillColorRGB(0.10, 0.68, 0.35); c.roundRect(W - 108, H - 48, 86, 24, 6, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1); c.setFont("Helvetica-Bold", 10); c.drawCentredString(W - 65, H - 41, "CONFIRMED")

    # Booking ref
    c.setFillColorRGB(0, 0, 0); c.setFont("Helvetica-Bold", 16); c.drawString(24, H - 104, booking.ref)

    rows = [
        ("Activity", act["name"] + (f" + {cob['label']}" if cob else "")),
        ("Date", date_label(_date.fromisoformat(booking.date_iso))),
        ("Slot", time_label(booking.slot)),
        ("Pax", f"{booking.pax} person"),
        ("Amount Paid", C.money(booking.total)),
    ]
    y = H - 132
    for k, v in rows:
        c.setFillColorRGB(0.45, 0.45, 0.45); c.setFont("Helvetica", 9); c.drawString(24, y, k)
        c.setFillColorRGB(0, 0, 0); c.setFont("Helvetica-Bold", 11)
        for seg in simpleSplit(v, "Helvetica-Bold", 11, 180):
            c.drawString(110, y, seg); y -= 15
        y -= 3

    # QR code (phone se scan karke string dikhegi)
    qr_data = f"BUCKETLISTT|{booking.ref}|{act['id']}|{booking.date_iso} {booking.slot}|{booking.pax}PAX"
    img = qrcode.make(qr_data)
    pil = getattr(img, "_img", img)  # underlying PIL image nikalo
    pil = pil.resize((130, 130))
    c.drawImage(ImageReader(pil), W - 154, H - 300, width=130, height=130)
    c.setFont("Helvetica", 8); c.drawCentredString(W - 89, H - 312, "Scan at reporting point")

    # Reporting instructions
    rep = act["reporting"]
    y2 = 300
    c.setFont("Helvetica-Bold", 12); c.drawString(24, y2, "Reporting Instructions"); y2 -= 18
    lines = [
        f"Reach {rep['minutes_before']} minutes before slot time.",
        f"Point: {rep['point']}",
        f"Maps: {rep['maps']}",
        "Wear: " + ", ".join(act["wear"][:2]),
        "Carry: " + ", ".join(act["carry"][:3]),
        f"Coordinator: {act['coordinator']['name']} — {act['coordinator']['phone']}",
    ]
    for ln in lines:
        c.setFont("Helvetica", 9)
        for seg in simpleSplit(ln, "Helvetica", 9, W - 48):
            c.drawString(24, y2, seg); y2 -= 12
        y2 -= 2

    c.setFillColorRGB(0.45, 0.45, 0.45); c.setFont("Helvetica", 8)
    c.drawString(24, 40, "Carry a govt photo ID + this QR. Free reschedule once, up to 24h before slot.")
    c.save()
    return str(path)