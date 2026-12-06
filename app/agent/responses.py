import random
from datetime import date as _date
from ..config import S
from ..services import catalog_service as C
from ..services.dates import label as date_label, time_label

def _btn(i, t): return {"id": i, "title": t}

def text(body): return {"kind": "text", "body": body}
def buttons(body, btns, footer=None): return {"kind": "buttons", "body": body, "buttons": btns, "footer": footer}
def image(url, caption): return {"kind": "image", "url": url, "caption": caption}
def doc(url, filename, caption=""): return {"kind": "doc", "url": url, "filename": filename, "caption": caption}

GREETINGS = [
    "Namaste! 🙌 Main Bucketlistt ka trip bot hoon — slots, safety, booking, payment — sab yahin, 60 seconds mein 🚀",
    "Arre wah, aaye! 😎 Bolo — rafting, paragliding ya camping? Sab 60s mein book!",
    "Hello adventurer! 🏔️ Main hoon tumhara Bucketlistt buddy — kahan ka plan hai?",
    "Namaste! 🙌 Ready for adventure? Prices, slots, safety — sab check karke book kara dunga 🚀",
]

def main_menu(greet=False):
    body = (random.choice(GREETINGS) if greet else "Kya karna hai? 👇")
    return buttons(body, [_btn("menu_activities", "🔎 Explore Activities"),
                          _btn("menu_bookings", "📅 My Bookings"),
                          _btn("menu_help", "🛡 Help & Expert")])
def fallback_menu():
    return [text("Ye samajh nahi aaya 🤔 — menu se choose karo:"), main_menu()]

def activity_list(acts, intro="Ye raha best matching options 👇"):
    rows = [{"id": f"book:{a['id']}", "title": f"{a['emoji']} {a['name']}"[:24],
             "description": f"{C.money(a['price'])}/pp • {a['city']} • {a['duration']}"} for a in acts[:10]]
    return {"kind": "list", "header": "Bucketlistt Activities", "body": intro,
            "button": "View options", "sections": [{"title": "Top Picks", "rows": rows}]}

def activity_card(act):
    cap = (f"*{act['emoji']} {act['name']}* ({act['city']})\n"
           f"{C.money(act['price'])}/person • {act['duration']} • ⭐{act['rating']} ({act['reviews']:,})\n"
           f"✅ {act['inclusions'][0]}")
    return [image(act["image"], cap),
            buttons("Ready? 👇", [_btn(f"slots:{act['id']}", "🎟 See Slots"),
                                  _btn(f"safety:{act['id']}", "🛡 Safety & Gear"),
                                  _btn("menu", "↩ Menu")])]

def ask_date(act):
    return buttons(f"📅 *{act['name']}* — kab aana hai?",
                   [_btn("date:today", "Today"), _btn("date:tomorrow", "Tomorrow"), _btn("date:other", "🗓 Other Date")],
                   footer="Ya date likh do: '28 Mar', 'kal', 'next Sunday'")

def ask_date_text(): return text("Date likho 📅 — e.g. *28 Mar*, *kal*, *next Sunday*")

def slots_list(act, d, rows):
    body = f"⏰ *{act['emoji']} {act['name']}* — {date_label(d)}\nLive availability (tap to pick):"
    secs = [{"title": "Available Slots",
             "rows": [{"id": f"slot:{r['slot']}", "title": f"{time_label(r['slot'])} • {r['left']} left"} for r in rows if r["left"] > 0][:10]}]
    return {"kind": "list", "header": "Slot Selection", "body": body, "button": "Pick slot", "sections": secs}

def slots_full(act, d, next_d):
    nd = f"\n📅 Agla open day: *{date_label(next_d)}*" if next_d else ""
    return text(f"Sab slots full ho gaye 😢 {nd}\nKal try karein ya date badlein?")

def season_closed(act, d):
    return buttons(f"🏕 *{act['name']}* is season me band hai.\nSeason: *{act['season']['label']}* only.",
                   [_btn("menu_activities", "🔎 Other Activities"), _btn("menu", "↩ Menu")])

def pax_list():
    rows = [{"id": f"pax:{n}", "title": f"👥 {n} {'person' if n == 1 else 'people'}"}
            for n in (1, 2, 3, 4, 5, 6, 8, 10, 12)]
    rows.append({"id": "pax:0", "title": "➕ More / custom"})
    return {"kind": "list", "header": "Group Size", "body": "👥 Kitne log aa rahe hain?",
            "button": "Select", "sections": [{"title": "Headcount", "rows": rows}]}

def ask_pax_text(): return text("Kitne log? Number likh do (e.g. *5*)")

def combo_offer(act, cob, combo_pp, q):
    body = (f"💸 Ab tak: *{C.money(q['subtotal'] - q['discount'])}*\n\n"
            f"🔥 *Combo idea:* add *{cob['label']}*\n➕ {C.money(combo_pp)}/pp ({cob['discount_pct']}% off) → total *{C.money(q['total'])}*")
    return buttons(body, [_btn(f"combo:{cob['with']}", f"➕ Add {cob['label']}"[:20]), _btn("combo_skip", "No, thanks")])

def confirm_card(act, cob, q, d):
    combo_line = f"\n➕ {cob['label']}: +{C.money(q['combo_add'])}" if cob else ""
    disc_line = f"\n🎟 Group discount: −{C.money(q['discount'])}" if q["discount"] else ""
    title = f"{act['emoji']} *{act['name']}*" + (f" + {cob['label']}" if cob else "")
    body = (f"*✅ Final Check*\n{title}\n📅 {date_label(d)} • {time_label(q['slot'])}\n"
            f"👥 {q['pax']} pax • {C.money(act['price'])}/pp{disc_line}{combo_line}\n"
            f"💰 *Total {C.money(q['total'])}*")
    return buttons(body, [_btn("pay", "💳 Pay & Confirm"), _btn("change", "✏ Change"), _btn("menu", "↩ Menu")])

def payment_msg(url, total):
    return buttons(f"🔒 *{C.money(total)}* — secure Razorpay link:\n{url}\n\nPay hote hi 🎟 ticket + 📍 reporting details auto aayenge ✅",
                   [_btn("paid", "✅ I've Paid"), _btn("pay_issue", "⚠ Payment Issue")])

def payment_not_received(): return text("Payment abhi reflect nahi hua ⏳ — 30–60 sec baad *I've Paid* dabao ya 'paid' likho 🙏")

def payment_issue():
    return buttons("Koi baat nahi 👇", [_btn("relink", "🔁 New Payment Link"), _btn("menu_expert", "🎧 Talk to Expert")])

def ticket_payloads(booking, act):
    url = f"{S.base_url}/tickets/{booking.ref}.pdf"
    doc_p = doc(url, f"Bucketlistt-{booking.ref}.pdf",
                f"🎟 *Booking confirmed!* {booking.ref} — ticket + QR attached. Phone pe dikha dena bas 🎉")
    rep = act["reporting"]
    guide = (f"📍 *Reporting:* {time_label(booking.slot)} ({rep['minutes_before']} min pehle pahuncho)\n"
             f"🗺 {rep['point']}\n👕 Wear: {', '.join(act['wear'][:2])}\n"
             f"🧰 Carry: {', '.join(act['carry'][:3])}\n"
             f"📞 Coordinator: {act['coordinator']['name']} — {act['coordinator']['phone']}")
    btns = buttons(guide, [_btn(f"maps:{act['id']}", "📍 Open Maps"),
                           _btn(f"reschedule:{booking.ref}", "📅 Reschedule"),
                           _btn("menu", "↩ Menu")])
    return [doc_p, btns]

def maps_msg(act):
    rep = act["reporting"]
    return text(f"🗺 *{rep['point']}*\n👉 {rep['maps']}\n📞 Coordinator: {act['coordinator']['name']} — {act['coordinator']['phone']}")

def weather_msg(act, d, w):
    body = f"🌤 *{act['city']} — {date_label(d)}*\n{w['line']}\n{act['emoji']} {act['name']}"
    if w["open"]:
        return buttons(body, [_btn(f"slots:{act['id']}", "🎟 See Slots"), _btn("menu", "↩ Menu")])
    return buttons(body + "\nSlot aaj band hai — safety first! 🙏", [_btn("slots_next", "📅 Next Open Day"), _btn("menu", "↩ Menu")])

def faq_menu():
    rows = [{"id": "faq_safety", "title": "🛡 Safety & Gear Guide"},
            {"id": "faq_limits", "title": "👤 Age / Weight / Health"},
            {"id": "faq_weather", "title": "🌤 Weather & Activity Status"},
            {"id": "faq_cancel", "title": "💸 Cancellation & Refunds"},
            {"id": "faq_pay", "title": "💳 Payment Help"},
            {"id": "menu_expert", "title": "🎧 Talk to Expert"}]
    return {"kind": "list", "header": "Help Center", "body": "Kya jaanna hai? 👇", "button": "Choose",
            "sections": [{"title": "FAQs", "rows": rows}]}

def faq_answer_msg(body):
    return buttons(body, [_btn("menu_help", "❓ More FAQs"), _btn("menu_activities", "🔎 Explore"), _btn("menu", "↩ Menu")])

def safety_card(act):
    wline = f"{act['min_weight_kg']}–{act['max_weight_kg']} kg" if act.get("min_weight_kg") else "no strict limit"
    body = (f"🛡 *{act['name']} — Safety*\n"
            f"👤 Age {act['min_age']}–{act['max_age']} • ⚖ {wline} • 🏊 {'swim needed' if act['swimming_required'] else 'no swimming needed'}\n"
            f"🩺 {act['medical']}\n✅ Certified instructor + briefing before start")
    return buttons(body, [_btn(f"slots:{act['id']}", "🎟 See Slots"), _btn("menu_help", "❓ More FAQs"), _btn("menu", "↩ Menu")])

def limits_msg(act):
    wline = f"{act['min_weight_kg']}–{act['max_weight_kg']} kg" if act.get("min_weight_kg") else "no strict weight cap"
    body = (f"👤 Age: {act['min_age']}–{act['max_age']} yrs\n⚖ Weight: {wline}\n"
            f"🏊 {'Swimming required' if act['swimming_required'] else 'Swimming NOT required (life jacket provided)'}\n"
            f"🩺 {act['medical']}")
    return faq_answer_msg(body)

def cancel_policy_msg():
    return faq_answer_msg("💸 *Cancellation policy*\n48h+ pehle: 100% refund\n24–48h: 50% refund\n<24h: non-refundable (1 free reschedule)\nRefunds source account mein 5–7 din mein 💫")

def payment_help_msg():
    return buttons("💳 Payments Razorpay se hote hain — UPI/card/netbanking.\nLink expire? *My Bookings* → pay again.\nStuck paisa auto-refund hota hai 5–7 din mein.",
                   [_btn("menu_expert", "🎧 Talk to Expert"), _btn("menu", "↩ Menu")])

def no_bookings():
    return buttons("Koi active booking nahi mili 😅", [_btn("menu_activities", "🔎 Explore Activities"), _btn("menu", "↩ Menu")])

def manage_list(bookings):
    rows = [{"id": f"bm:{b.ref}", "title": f"{b.ref} • {b.status}"[:24],
             "description": f"{b.activity_id} • {date_label(_date.fromisoformat(b.date_iso))} {time_label(b.slot)} • {b.pax}p"}
            for b in bookings[:10]]
    return {"kind": "list", "header": "My Bookings", "body": "🎟 Tumhari bookings 👇", "button": "Manage",
            "sections": [{"title": "Active", "rows": rows}]}

def manage_actions(b):
    act = C.get(b.activity_id)
    body = (f"🎟 *{b.ref}* — {act['emoji']} {act['name']}\n📅 {date_label(_date.fromisoformat(b.date_iso))} • {time_label(b.slot)} • 👥 {b.pax}\nStatus: *{b.status}*")
    return buttons(body, [_btn(f"reschedule:{b.ref}", "📅 Reschedule"),
                          _btn(f"cancel:{b.ref}", "❌ Cancel"),
                          _btn(f"refund:{b.ref}", "💸 Refund Status")],
                   footer="Type *menu* to go back")

def cancel_confirm(b, note):
    return buttons(f"❌ Cancel *{b.ref}*?\n{note}", [_btn(f"cancel_yes:{b.ref}", "Yes, cancel"), _btn("cancel_no", "Keep it!")])

def cancel_done(b, refund_amt):
    if refund_amt > 0:
        return text(f"✅ {b.ref} cancelled.\n💸 *{C.money(refund_amt)}* refund initiated — source account mein 5–7 working days. Tracker yahin milega 🙏")
    return text(f"✅ {b.ref} cancelled (last-minute slot tha, isliye non-refundable). Next time 48h+ pehle cancel = 100% refund! 🙏")

def refund_status_msg(b, rt):
    if not rt: return text(f"💸 {b.ref} pe koi refund pending nahi hai ✅")
    return text(f"💸 Refund *{C.money(rt.amount)}* — {b.ref}\nStatus: *{rt.status.upper()}* • ETA: {rt.eta_text}\nUpdate yahin pe milega ✨")

def escalate_msg(): return text("🎧 Expert *Rohit* connect ho gaya! 2–4 min mein yahin pe reply aayega. Tab tak sawaal likhte raho 🙌")

def ask_activity_for_weather(): return text("Kis activity ka status? e.g. '*bir paragliding kal*' ya '*rafting aaj*' 🌤")

def no_slots_week(): return text("Agla 14 din full hai 😳 — Expert se baat karwau? Type *expert* 🎧")

def missed_call_template():
    return {"kind": "template", "name": "bucketlistt_missed_call", "lang": "en", "params": ["there"],
            "quick_replies": [{"id": "menu_activities", "title": "See Activities"},
                              {"id": "menu_expert", "title": "Talk to Expert"}],
            "fallback_text": "Hi! 👋 You tried calling Bucketlistt — experts busy the. Reply here & main sab help kar dunga — activities, slots, safety, booking, payment! 🚀"}

def oops(): return text("Oops! Tech hiccup 🤖 — type *menu* and main wapas se shuru kar deta hoon.")
def age_reply(act, age, ok, alts):
    if ok:
        body = (f"✅ {age} saal ke liye *{act['name']}* PERFECT hai!\n"
                f"👤 Allowed age: {act['min_age']}–{act['max_age']} yrs.\n"
                f"Ab date batao ya button dabao 👇")
        return buttons(body, [_btn("date:today", "Today"), _btn("date:tomorrow", "Tomorrow"),
                              _btn("date:other", "🗓 Other Date")])
    if not alts:
        return text(f"👶 {age} saal ke liye abhi koi activity available nahi hai.\n"
                    f"🎧 Expert se baat karo — custom plan bana denge! Type *expert*")
    rows = [{"id": f"book:{a['id']}", "title": f"{a['emoji']} {a['name']}"[:24],
             "description": f"{C.money(a['price'])}/pp • min age {a['min_age']} • {a['city']}"} for a in alts]
    return {"kind": "list", "header": "Kid-Friendly Options",
            "body": f"👶 {age} saal ke liye *{act['name']}* allowed nahi (age {act['min_age']}–{act['max_age']} yrs).\n"
                    f"Par ye options tumhare liye hain 👇",
            "button": "See options", "sections": [{"title": f"Age {age} ke liye safe", "rows": rows}]}