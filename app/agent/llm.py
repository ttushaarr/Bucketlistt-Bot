import json
import httpx
from ..config import S

SYSTEM = """You are the NLU module for Bucketlistt (Indian adventure marketplace: Rishikesh, Manali, Bir Billing, Mussoorie, Tehri, Jim Corbett, Jaipur).
Classify the user's WhatsApp message. Reply with ONLY JSON, no prose:
{"intent":"search|faq|manage|weather|escalate|greeting|other",
 "city":"rishikesh|bir billing|manali|mussoorie|tehri|jim corbett|jaipur|null",
 "activities":["rafting|bungee|swing|paragliding|camping|zipline|safari|balloon|jetski|parasailing|kayak|trek"],
 "date_hint":"today|tomorrow|day_after|YYYY-MM-DD|null",
 "pax":number|null,"question":"exact user text if faq/escalate else null","lang":"en|hinglish"}
Examples: "kal subah rishikesh mein 4 logon ke liye rafting" -> intent search, date_hint tomorrow, pax 4.
"bungee weight limit kya hai" -> intent faq. "refund kab aayega" -> intent manage."""

def _post(messages: list[dict], timeout: float = 6.0):
    return httpx.post(f"{S.openai_base_url}/chat/completions",
                      headers={"Authorization": f"Bearer {S.openai_api_key}"},
                      json={"model": S.openai_model, "messages": messages,
                            "temperature": 0.1, "response_format": {"type": "json_object"}},
                      timeout=timeout)

def parse(text: str, now_iso: str) -> dict | None:
    if not S.llm_live: return None
    try:
        r = _post([{"role": "system", "content": SYSTEM},
                   {"role": "user", "content": f"now={now_iso}\nuser_message={text}"}])
        data = json.loads(r.json()["choices"][0]["message"]["content"])
        data.setdefault("intent", "other")
        data.setdefault("activities", []); data.setdefault("pax", None)
        data.setdefault("date_hint", None); data.setdefault("city", None)
        return data
    except Exception:
        return None  # graceful fallback to rule-based NLU

def faq_answer(question: str, context: str) -> str | None:
    if not S.llm_live: return None
    try:
        r = _post([{"role": "system", "content": "You are Bucketlistt's WhatsApp trip buddy. Answer in max 3 short lines, friendly Hinglish vibe, use emoji sparingly. Stick ONLY to the facts below."},
                   {"role": "user", "content": f"FACTS:\n{context}\n\nQUESTION: {question}"}], timeout=8)
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None