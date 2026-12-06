"""Edge-case test runner:  python test_edge.py"""
from app.services.dates import parse_date_hint, date_reject_reason, label
from app.agent.nlu import detect_age

CASES = [
    ("22 jan", "date"), ("jan 22", "date"), ("22nd jan", "date"), ("*22 jan*", "date"),
    ("kal", "date"), ("kal subah", "date"), ("next sunday", "date"), ("28 mar", "date"),
    ("2026-12-25", "date"), ("aaj", "date"), ("parso", "date"), ("next monday", "date"),
    ("32 jan", "reason:exist"), ("33 feb", "reason:exist"), ("99/12", "reason:exist"),
    ("31 feb", "reason:max"), ("31 april", "reason:max"),
    ("32/13", "reason:exist"), ("13/13", "reason:month"),
    ("i am 8 years old", "age:8"), ("meri age 25 hai", "age:25"), ("8 saal ka bachcha", "age:8"),
    ("i am 150 years old", "none"), ("hello", "none"), ("kfdjs", "none"), ("", "none"),
]

fails = 0
for text, exp in CASES:
    age, d = detect_age(text), parse_date_hint(text)
    if exp.startswith("age:"): ok = (age == int(exp.split(":")[1])) and d is None
    elif exp == "date": ok = d is not None
    elif exp == "none": ok = d is None and age is None
    else:
        r = date_reject_reason(text)
        ok = r is not None and exp.split(":")[1] in r
    print(("PASS ✅" if ok else "FAIL ❌"), "|", repr(text), "->",
          "date:", label(d) if d else None, "| age:", age,
          "| reason:", date_reject_reason(text) if exp.startswith("reason") else "")
    if not ok: fails += 1

print(f"\n{'🎉 ALL 26 PASS!' if fails == 0 else f'❌ {fails} FAILED'}")