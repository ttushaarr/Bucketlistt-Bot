import json, traceback
from datetime import timedelta, date as _date
from sqlalchemy import select
from .. import models
from ..config import S
from ..utils import gen_ref
from ..services import catalog_service as C
from ..services import availability as av, weather, payments, tickets, dates
from ..services.escalation import escalate_and_notify
from . import llm, nlu
from . import responses as R

MAX_PAX = 30

class Bot:

    # ---------------- entrypoints ----------------
    def process(self, phone: str, msg: dict, db) -> list[dict]:
        s = self._session(phone, db)
        self._log(db, phone, "in", f"{msg.get('type')}:{msg.get('text') or msg.get('id')}")
        if s.handoff:
            db.commit()
            return []
        try:
            if msg.get("type") in ("button", "list"):
                out = self._on_action(s, msg.get("id", ""), db)
            else:
                out = self._on_text(s, (msg.get("text") or "").strip(), db)
        except Exception:
            traceback.print_exc()
            out = [R.oops()]
        self._log_out(db, phone, out)
        db.commit()
        return out

    def missed_call_greeting(self, phone: str, db) -> list[dict]:
        s = self._session(phone, db)
        ctx = self._ctx(s); ctx["source"] = "missed_call"; self._save_ctx(s, ctx)
        out = [R.missed_call_template()]
        self._log_out(db, phone, out); db.commit()
        return out

    def notify_paid(self, phone: str, booking, db) -> list[dict]:
        s = self._session(phone, db)
        out = self._ticket_flow(s, booking, db)
        self._log_out(db, phone, out); db.commit()
        return out

    def simulate_payment(self, phone: str, db) -> list[dict] | None:
        b = payments.pending_booking(phone, db)
        if not b or not payments.fulfill(b, db): return None
        return self.notify_paid(phone, b, db)

    # ---------------- session helpers ----------------
    def _session(self, phone, db):
        s = db.get(models.ChatSession, phone)
        if not s:
            s = models.ChatSession(user_phone=phone, ctx_json=json.dumps({"source": "whatsapp"}))
            db.add(s); db.commit()
        return s

    def _ctx(self, s): return json.loads(s.ctx_json or "{}")
    def _save_ctx(self, s, ctx): s.ctx_json = json.dumps(ctx, ensure_ascii=False)
    def _set(self, s, state): s.state = state
    def _log(self, db, phone, direction, body):
        db.add(models.MessageLog(user_phone=phone, direction=direction, body=body[:500]))

    def _log_out(self, db, phone, out):
        for p in out:
            body = p.get("body") or p.get("caption") or p.get("kind", "")
            self._log(db, phone, "out", f"{p['kind']}:{body}"[:500])

    # ---------------- text routing ----------------
    def _on_text(self, s, t, db):
        low = t.lower()
        if low in ("menu", "reset", "start", "/menu"): return self.main_menu(s, db)
        st = s.state
        if st == "PICK_DATE": return self._date_from_text(s, t, db)
        if st == "PICK_SLOT":
            act = C.get(self._ctx(s).get("last_activity"))
            slot = nlu.parse_slot_time(t, act["slots"]) if act else None
            return self._slot_chosen(s, slot, db) if slot else self._reask_slots(s, db)
        if st == "PICK_PAX":
            n = nlu.parse_pax_text(t)
            return self._pax_chosen(s, n, db) if n else [R.ask_pax_text()]
        if st == "COMBO_OFFER":
            if nlu.yes_no(low) is False: return self._after_combo(s, db)
            return self._route_intent(s, t, db)
        if st == "CONFIRM":
            if any(k in low for k in ("pay", "confirm", "haan", "yes", "ok", "book")):
                return self.start_payment(s, db)
            return self._show_confirm(s, db)
        if st == "PAYMENT":
            if any(k in low for k in ("paid", "done", "ho gaya", "complete", "pay ho")): return self.check_paid(s, db)
            if any(k in low for k in ("issue", "problem", "fail", "nahi hua", "stuck")): return [R.payment_issue()]
            return [R.payment_not_received()]
        if st == "CANCEL_CONFIRM":
            ref = self._ctx(s).get("cancel_ref")
            yn = nlu.yes_no(low)
            if yn is True: return self.do_cancel(s, ref, db, confirmed=True)
            if yn is False: return self.main_menu(s, db)
            return self.cancel_preview(s, ref, db)
        return self._route_intent(s, t, db)

    def _route_intent(self, s, t, db):
        age = nlu.detect_age(t)
        if age is not None and self._ctx(s).get("last_activity"):
            return self._age_check(s, age, db)
        q = llm.parse(t, dates.ist_now().isoformat(timespec="seconds")) or nlu.parse(t)
        intent = q.get("intent")
        if intent == "greeting": return self.main_menu(s, db, greet=True)
        if intent == "escalate": return self.escalate(s, db, reason="user requested expert")
        if intent == "manage": return self.manage_list(s, db)
        if intent == "weather": return self._weather_intent(s, q, t, db)
        if intent == "faq": return self._faq_intent(s, q, t, db)
        matches = C.search(q)
        if not matches: return self._no_match(s, db)
        ctx = self._ctx(s)
        d = dates.from_hint(q.get("date_hint"))
        if d: ctx["date_iso"] = d.isoformat()
        if q.get("pax"): ctx["pax"] = min(int(q["pax"]), MAX_PAX)
        self._save_ctx(s, ctx)
        if len(matches) == 1: return self.show_activity(s, matches[0], db)
        return [R.activity_list(matches)]

    def _no_match(self, s, db):
        return [R.activity_list(C.popular(6), intro="Wo exact combo nahi mila 🤔 — ye popular options dekho:")]

    # ---------------- actions ----------------
    def _on_action(self, s, action, db):
        ctx = self._ctx(s)
        if action == "menu": return self.main_menu(s, db)
        if action == "menu_activities":
            self._set(s, "MAIN_MENU"); return [R.activity_list(C.popular(8))]
        if action == "menu_bookings": return self.manage_list(s, db)
        if action == "menu_help":
            self._set(s, "FAQ"); return [R.faq_menu()]
        if action == "menu_expert": return self.escalate(s, db, reason="requested expert from menu")
        if action.startswith("book:"): return self.show_activity(s, C.get(action[5:]), db)
        if action.startswith("slots:"):
            act = C.get(action[6:])
            ctx["last_activity"] = act["id"]; self._save_ctx(s, ctx)
            return self.ask_date(s, act, db)
        if action.startswith("safety:"):
            ctx["faq_activity"] = action[7:]; self._save_ctx(s, ctx); self._set(s, "FAQ")
            return [R.safety_card(C.get(action[7:]))]
        if action == "date:today": return self._slots_for_offset(s, 0, db)
        if action == "date:tomorrow": return self._slots_for_offset(s, 1, db)
        if action == "date:other":
            self._set(s, "PICK_DATE"); return [R.ask_date_text()]
        if action == "slots_next":
            act = C.get(ctx.get("last_activity"))
            nd = av.next_open_day(act, dates.today() + timedelta(days=1), db)
            return self._show_slots(s, act, nd, db) if nd else [R.no_slots_week()]
        if action.startswith("slot:"): return self._slot_chosen(s, action[5:], db)
        if action.startswith("pax:"):
            n = int(action[4:])
            if n == 0:
                self._set(s, "PICK_PAX"); return [R.ask_pax_text()]
            return self._pax_chosen(s, n, db)
        if action.startswith("combo:"):
            ctx["combo_id"] = action[6:]; self._save_ctx(s, ctx); return self._after_combo(s, db)
        if action == "combo_skip":
            ctx["combo_id"] = None; self._save_ctx(s, ctx); return self._after_combo(s, db)
        if action == "change": return self.ask_date(s, C.get(ctx["last_activity"]), db)
        if action == "pay": return self.start_payment(s, db)
        if action == "paid": return self.check_paid(s, db)
        if action == "pay_issue": return [R.payment_issue()]
        if action == "relink": return self.start_payment(s, db, relink=True)
        if action.startswith("maps:"): return [R.maps_msg(C.get(action[5:]))]
        if action.startswith("reschedule:"): return self.reschedule_start(s, action[11:], db)
        if action.startswith("cancel:"): return self.cancel_preview(s, action[7:], db)
        if action.startswith("cancel_yes:"): return self.do_cancel(s, action[11:], db, confirmed=True)
        if action == "cancel_no": return self.main_menu(s, db)
        if action.startswith("refund:"):
            b = payments.get_booking(action[7:], db)
            rt = self._latest_refund(b.ref, db) if b else None
            return [R.refund_status_msg(b, rt)] if b else self.main_menu(s, db)
        if action.startswith("bm:"): return self.manage_actions(s, action[3:], db)
        if action.startswith("faq_"): return self._faq_topic(s, action, db)
        if action.startswith("weather:"): return self._weather_flow(s, C.get(action[8:]), dates.today(), db)
        return self.main_menu(s, db)

    # ---------------- discovery & booking funnel ----------------
    def main_menu(self, s, db, greet=False):
        self._set(s, "MAIN_MENU")
        return [R.main_menu(greet=greet)]

    def show_activity(self, s, act, db):
        ctx = self._ctx(s); ctx["last_activity"] = act["id"]; self._save_ctx(s, ctx)
        self._set(s, "ACTIVITY_CARD")
        return R.activity_card(act)

    def ask_date(self, s, act, db):
        self._set(s, "PICK_DATE")
        return [R.ask_date(act)]

    def _slots_for_offset(self, s, offset, db):
        act = C.get(self._ctx(s)["last_activity"])
        d = dates.today() + timedelta(days=offset)
        return self._show_slots(s, act, d, db)

    def _date_from_text(self, s, t, db):
        age = nlu.detect_age(t)
        if age is not None:
            return self._age_check(s, age, db)
        d = dates.parse_date_hint(t)
        if not d:
            reason = dates.date_reject_reason(t)
            if reason: return [R.text(reason)]
            return [R.ask_date_text()]
        act = C.get(self._ctx(s)["last_activity"])
        return self._show_slots(s, act, d, db)

    def _age_check(self, s, age, db):
        ctx = self._ctx(s)
        act = C.get(ctx.get("last_activity")) or C.popular(1)[0]
        ok = act["min_age"] <= age <= act["max_age"]
        alts = [a for a in C.ACTIVITIES if a["min_age"] <= age][:3]
        return [R.age_reply(act, age, ok, alts)]
    def _show_slots(self, s, act, d, db):
        if not av.in_season(act, d):
            self._set(s, "MAIN_MENU"); return [R.season_closed(act, d)]
        rows = av.slots_for(act, d.isoformat(), db)
        ctx = self._ctx(s); ctx["date_iso"] = d.isoformat(); self._save_ctx(s, ctx)
        if not any(r["left"] > 0 for r in rows):
            nd = av.next_open_day(act, d + timedelta(days=1), db)
            return [R.slots_full(act, d, nd)]
        self._set(s, "PICK_SLOT")
        return [R.slots_list(act, d, rows)]

    def _reask_slots(self, s, db):
        return self._slots_for_offset(s, 0, db)

    def _slot_chosen(self, s, slot, db):
        ctx = self._ctx(s); ctx["slot"] = slot; self._save_ctx(s, ctx)
        if ctx.get("reschedule_ref"):   # reschedule flow: slot milte hi booking update
            return self._slot_chosen_reschedule(s, slot, db)
        self._set(s, "PICK_PAX")
        return [R.pax_list()]

    def _slot_chosen_reschedule(self, s, slot, db):
        ctx = self._ctx(s)
        b = payments.get_booking(ctx["reschedule_ref"], db)
        b.date_iso, b.slot = ctx["date_iso"], slot
        db.commit()
        ctx["reschedule_ref"] = None; self._save_ctx(s, ctx)
        return self._ticket_flow(s, b, db)  # naya ticket + reporting guide

    def _pax_chosen(self, s, n, db):
        if not n or n < 1 or n > MAX_PAX: return [R.ask_pax_text()]
        ctx = self._ctx(s); ctx["pax"] = n; self._save_ctx(s, ctx)
        act = C.get(ctx["last_activity"])
        combos = act.get("combos", [])
        if combos and n >= 2:
            self._set(s, "COMBO_OFFER")
            cob = C.get(combos[0]["with"])
            q = self._compute_quote(ctx)
            combo_pp = cob["price"] * (100 - combos[0]["discount_pct"]) // 100
            q["total"] += combo_pp * n
            return [R.combo_offer(act, combos[0], combo_pp, q)]
        return self._after_combo(s, db)

    def _after_combo(self, s, db):
        self._set(s, "CONFIRM")
        return self._show_confirm(s, db)

    def _compute_quote(self, ctx):
        act = C.get(ctx["last_activity"])
        pax = int(ctx.get("pax") or 1)
        sub = act["price"] * pax
        pct = C.group_discount_pct(pax)
        disc = sub * pct // 100
        combo_add = 0
        if ctx.get("combo_id"):
            cob = C.get(ctx["combo_id"]); cfg = C.combo_cfg(act, ctx["combo_id"])
            combo_add = cob["price"] * (100 - cfg["discount_pct"]) // 100 * pax
        return {"act_id": act["id"], "pax": pax, "subtotal": sub, "discount": disc,
                "combo_add": combo_add, "total": sub - disc + combo_add,
                "slot": ctx.get("slot"), "date_iso": ctx.get("date_iso"),
                "combo_id": ctx.get("combo_id") or None}

    def _show_confirm(self, s, db):
        ctx = self._ctx(s)
        act = C.get(ctx["last_activity"])
        cob = C.get(ctx["combo_id"]) if ctx.get("combo_id") else None
        q = self._compute_quote(ctx)
        return [R.confirm_card(act, cob, q, _date.fromisoformat(q["date_iso"]))]

    def start_payment(self, s, db, relink=False):
        ctx = self._ctx(s)
        act = C.get(ctx["last_activity"])
        d, slot, pax = ctx.get("date_iso"), ctx.get("slot"), int(ctx.get("pax") or 0)
        if not (act and d and slot and pax):
            return self.ask_date(s, act or C.popular(1)[0], db)
        if not av.has_space(act, d, slot, pax, db):
            return self._show_slots(s, act, _date.fromisoformat(d), db)
        q = self._compute_quote(ctx)
        ref = ctx.get("pending_ref") if relink else None
        if not ref:
            ref = gen_ref()
            db.add(models.Booking(ref=ref, user_phone=s.user_phone, activity_id=act["id"],
                                  combo_id=q["combo_id"] or "", date_iso=d, slot=slot, pax=pax,
                                  subtotal=q["subtotal"], discount=q["discount"], combo_add=q["combo_add"],
                                  total=q["total"], status="pending_payment"))
         
        b = payments.get_booking(ref, db)
        b.date_iso, b.slot, b.pax = d, slot, pax
        link = payments.create_payment_link(b, db)
        ctx["pending_ref"] = ref; self._save_ctx(s, ctx)
        self._set(s, "PAYMENT")
        return [R.payment_msg(link["url"], b.total)]

    def check_paid(self, s, db):
        ctx = self._ctx(s)
        b = payments.get_booking(ctx.get("pending_ref") or "", db) if ctx.get("pending_ref") else None
        if not b: return self.main_menu(s, db)
        if b.status == "confirmed": return self._ticket_flow(s, b, db)
        if S.rzp_live and payments.fetch_link_status(b.rzp_link_id) == "paid":
            payments.fulfill(b, db)
            return self._ticket_flow(s, b, db)
        return [R.payment_not_received()]

    def _ticket_flow(self, s, b, db):
        tickets.build_ticket(b)
        act = C.get(b.activity_id)
        ctx = self._ctx(s)
        ctx["booking_ref"] = b.ref; ctx["last_activity"] = b.activity_id; ctx["pending_ref"] = None
        self._save_ctx(s, ctx); self._set(s, "BOOKED")
        return R.ticket_payloads(b, act)

    # ---------------- manage: list / reschedule / cancel / refund ----------------
    def active_bookings(self, phone, db):
        return db.execute(select(models.Booking).where(
            models.Booking.user_phone == phone,
            models.Booking.status.in_(["confirmed", "pending_payment"]))
            .order_by(models.Booking.created_at.desc())).scalars().all()

    def manage_list(self, s, db):
        bs = self.active_bookings(s.user_phone, db)
        if not bs:
            self._set(s, "MAIN_MENU"); return [R.no_bookings()]
        self._set(s, "MANAGE_ACTION")
        return [R.manage_list(bs)]

    def manage_actions(self, s, ref, db):
        b = payments.get_booking(ref, db)
        if not b: return self.manage_list(s, db)
        self._set(s, "MANAGE_ACTION")
        return [R.manage_actions(b)]

    def reschedule_start(self, s, ref, db):
        b = payments.get_booking(ref, db)
        if not b: return self.manage_list(s, db)
        ctx = self._ctx(s)
        ctx["reschedule_ref"] = ref; ctx["last_activity"] = b.activity_id
        self._save_ctx(s, ctx)
        return self.ask_date(s, C.get(b.activity_id), db)

    def cancel_preview(self, s, ref, db):
        b = payments.get_booking(ref, db)
        if not b: return self.manage_list(s, db)
        ctx = self._ctx(s); ctx["cancel_ref"] = ref; self._save_ctx(s, ctx)
        self._set(s, "CANCEL_CONFIRM")
        days_left = (_date.fromisoformat(b.date_iso) - dates.ist_now().date()).days
        if b.status == "pending_payment":
            note = "Ye payment-pending booking hai — cancel karo to link expire ho jayega."
        elif days_left >= 2: note = "✅ 48h+ pehle hai → *100% refund* (5–7 working days)."
        elif days_left >= 1: note = "⚠ 24–48h pehle hai → *50% refund*."
        else: note = "⚠ 24h se kam hai → non-refundable (1 free reschedule available)."
        return [R.cancel_confirm(b, note)]

    def do_cancel(self, s, ref, db, confirmed=False):
        b = payments.get_booking(ref, db)
        if not b: return self.manage_list(s, db)
        if not confirmed: return self.cancel_preview(s, ref, db)
        refund_amt = 0
        if b.status == "confirmed":
            days_left = (_date.fromisoformat(b.date_iso) - dates.ist_now().date()).days
            pct = 100 if days_left >= 2 else (50 if days_left >= 1 else 0)
            refund_amt = b.total * pct // 100
            if refund_amt > 0:
                db.add(models.RefundTicket(booking_ref=b.ref, amount=refund_amt, status="processing"))
        b.status = "cancelled"; db.commit()
        ctx = self._ctx(s); ctx["cancel_ref"] = None; self._save_ctx(s, ctx)
        self._set(s, "MAIN_MENU")
        return [R.cancel_done(b, refund_amt)]

    def _latest_refund(self, ref, db):
        return db.execute(select(models.RefundTicket).where(models.RefundTicket.booking_ref == ref)
                          .order_by(models.RefundTicket.id.desc())).scalars().first()

    # ---------------- FAQ / weather / escalation ----------------
    def _faq_intent(self, s, q, t, db):
        ctx = self._ctx(s)
        act = C.get(ctx.get("faq_activity")) or C.get(ctx.get("last_activity")) \
              or (C.search(q) or [None])[0]
        ans = llm.faq_answer(t, json.dumps(act, ensure_ascii=False) if act else "")
        ans = ans or nlu.faq_answer(t, act) or \
              "🛡 Certified instructors, branded gear aur safety briefing har activity ke saath. Specific poochho — 'bungee weight limit' jaisa! 🙌"
        self._set(s, "FAQ")
        return [R.faq_answer_msg(ans)]

    def _faq_topic(self, s, action, db):
        ctx = self._ctx(s)
        act = C.get(ctx.get("faq_activity") or ctx.get("last_activity"))
        if action == "faq_safety":
            return [R.safety_card(act)] if act else [R.faq_answer_msg("🛡 Har activity me certified instructors, branded UIAA/CE gear aur pre-run safety briefing hoti hai. 12k+ guests, zero major incidents ✅")]
        if action == "faq_limits":
            return [R.limits_msg(act)] if act else [R.faq_answer_msg("Kis activity ke liye? e.g. '*bungee weight limit*' likh do 👇")]
        if action == "faq_weather":
            if act: return self._weather_flow(s, act, dates.today(), db)
            return [R.ask_activity_for_weather()]
        if action == "faq_cancel": return [R.cancel_policy_msg()]
        if action == "faq_pay": return [R.payment_help_msg()]
        return [R.faq_menu()]

    def _weather_intent(self, s, q, t, db):
        ctx = self._ctx(s)
        act = (C.search(q) or [None])[0] or C.get(ctx.get("last_activity"))
        if not act: return [R.ask_activity_for_weather()]
        d = dates.from_hint(q.get("date_hint")) or dates.today() + timedelta(days=1)
        return self._weather_flow(s, act, d, db)

    def _weather_flow(self, s, act, d, db):
        ctx = self._ctx(s); ctx["last_activity"] = act["id"]; self._save_ctx(s, ctx)
        self._set(s, "FAQ")
        return [R.weather_msg(act, d, weather.status_for(act, d))]

    def escalate(self, s, db, reason="general"):
        escalate_and_notify(s.user_phone, reason, db)
        s.handoff = True
        self._set(s, "ESCALATED")
        return [R.escalate_msg()]


bot = Bot()