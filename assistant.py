"""Qwen (a local large language model, run with Ollama) as a language layer on top of the route engine.

Two jobs:
  parse_request(text)  "lemar to near east, it's late"  ->  {"from", "to", "priority"}
  explain_route(...)   the route numbers                ->  two or three plain sentences

Qwen never decides the route itself: it only turns words into settings and numbers into words.
The route is still computed by the rating engine. If Ollama is not running, both functions fall back
to simple rules, so the app keeps working.
"""
import difflib
import json
import re
import urllib.request

import gazetteer

OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen2.5:3b-instruct"
PRIORITIES = ["Low", "Medium", "High", "Maximum"]

# short names people actually type, written without Turkish letters (see _fold)
ALIASES = {
    "near east": "Near East University", "neu": "Near East University", "yakin dogu": "Near East University",
    "akdeniz karpaz": "Akdeniz Karpaz University", "akun": "Akdeniz Karpaz University",
    "bahcesehir": "Bahçeşehir Cyprus University", "bau": "Bahçeşehir Cyprus University",
    "anadolu": "Anadolu University Nicosia Campus", "onbes kasim": "Onbeş Kasım Cyprus University",
    "final": "Final International University",
    "bus terminal": "Nicosia Bus Terminal", "otogar": "Nicosia Bus Terminal", "terminal": "Nicosia Bus Terminal",
    "lemar": "Lemar Shopping Mall", "mall": "Lemar Shopping Mall", "avm": "Lemar Shopping Mall",
    "hospital": "Dr. Burhan Nalbantoğlu State Hospital", "hastane": "Dr. Burhan Nalbantoğlu State Hospital",
    "omorfita": "Omorfita Gate", "gonyeli": "Gönyeli Municipality", "kizilbas": "Kızılbaş",
    "ortakoy": "Ortaköy", "fazil kucuk": "Dr. Fazıl Küçük Park", "hamitkoy": "Hamitköy",
    "turkish municipality": "Nicosia Turkish Municipality", "lefkosa belediye": "Nicosia Turkish Municipality",
}
HURRY = ("hurry", "late for", "quick", "fast", "acele", "hizli", "gec kald")
SCARED = ("scared", "afraid", "unsafe", "worried", "alone", "korkuyorum", "tedirgin", "yalniz", "guvende degil")
LIT = ("lit", "light", "safe", "busy", "aydinlik", "isikli", "guvenli", "kalabalik",
       "night", "late", "dark", "gece", "karanlik", "gec oldu", "aksam")


def _fold(s):
    s = s.lower()
    for a, b in zip("çğıöşüâî", "cgiosuai"):
        s = s.replace(a, b)
    return s


def _chat(messages, json_mode=False, timeout=60):
    body = {"model": MODEL, "messages": messages, "stream": False, "options": {"temperature": 0.1}}
    if json_mode:
        body["format"] = "json"
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["message"]["content"]


def available():
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=2) as r:
            return any(m["name"] == MODEL for m in json.load(r)["models"])
    except Exception:
        return False


# ------------------------------------------------------------------ words -> settings
def _preset(name, places):
    """A name from the drop-down list, or None."""
    if not name:
        return None
    if name in places:
        return name
    f = _fold(name)
    for alias, place in ALIASES.items():
        if re.search(r"\b" + re.escape(alias) + r"\b", f):
            return place
    hit = difflib.get_close_matches(name, list(places), n=1, cutoff=0.75)
    return hit[0] if hit else None


def _resolve(name, places):
    """Any place name -> {"name", "lat", "lon", "preset"}: the drop-down list first, then every named
    place on the map (gazetteer.py), e.g. a bus stop like Çangar or a neighbourhood like Kumsal."""
    p = _preset(name, places)
    if p:
        return {"name": p, "lat": places[p][0], "lon": places[p][1], "preset": True}
    g = gazetteer.lookup(name)
    if g:
        return {"name": g["name"], "kind": g["kind"], "lat": g["lat"], "lon": g["lon"], "preset": False}
    return None


def _mentioned(place, text):
    """True if the place (or one of its short names) is actually in the user's sentence.
    Stops the model from inventing a destination the user never wrote."""
    f = _fold(text)
    names = [place["name"]] + [a for a, p in ALIASES.items() if p == place["name"]]
    for n in names:
        for w in _fold(n).split():
            if len(w) >= 3 and re.search(r"\b" + re.escape(w[:5]), f):
                if w not in ("university", "municipality", "cyprus", "nicosia", "state", "park", "gate", "campus"):
                    return True
    return False


def _rule_places(text, places):
    """Places mentioned in the text, in reading order (rule-based, no model)."""
    f = _fold(text)
    found = []
    keys = {**ALIASES, **{_fold(p): p for p in places}}
    for key, place in keys.items():
        m = re.search(r"\b" + re.escape(key), f)  # no end boundary: Turkish adds suffixes (doguya, otogardan)
        if m:
            found.append((m.start(), _resolve(place, places)))
    g = gazetteer.fold(text)
    for e in gazetteer.find_in_text(text):
        pos = g.find(gazetteer.fold(e["name"]))
        if not any(abs(pos - p) < 3 for p, _ in found):
            found.append((pos, {"name": e["name"], "kind": e["kind"], "lat": e["lat"], "lon": e["lon"],
                                "preset": False}))
    out = []
    for _, r in sorted(found, key=lambda x: x[0]):
        if r["name"] not in [o["name"] for o in out]:
            out.append(r)
    return out


def _rule_priority(text):
    f = _fold(text)
    if any(w in f for w in SCARED):
        return "Maximum"
    if any(w in f for w in HURRY):
        return "Low"
    if any(re.search(r"\b" + w, f) for w in LIT):
        return "High"
    return "Medium"


def _rule_hour(text):
    """A walking time in the sentence ("at 2am", "11 pm", "23:30", "saat 22", "gece 2'de"), or None."""
    f = _fold(text)
    if re.search(r"midnight|gece yarisi", f):
        return 0
    m = re.search(r"\b(\d{1,2})(?:[:.](\d\d))?\s*(am|pm)\b", f)
    if m:
        h = int(m.group(1)) % 12
        return h + 12 if m.group(3) == "pm" else h
    m = re.search(r"\b(\d{1,2})[:.](\d\d)\b", f) or re.search(r"\bsaat\s*(\d{1,2})", f)
    if m and int(m.group(1)) < 24:
        return int(m.group(1))
    m = re.search(r"\b(gece|aksam|night|tonight)\s*(?:at\s*)?(\d{1,2})(?!\d)", f)
    if m:
        h = int(m.group(2))
        return h if h < 6 else (h + 12) % 24  # "gece 2" = 02:00, "gece 11" = 23:00
    return None


_SHOTS = [
    ("from the mall to near east, I'm in a hurry",
     {"from": "Lemar Shopping Mall", "to": "Near East University", "priority": "Low"}),
    ("kizilbastan otogara gidecegim", {"from": "Kızılbaş", "to": "Nicosia Bus Terminal", "priority": "Medium"}),
    ("walk me to Akdeniz Karpaz Uni on lit streets",
     {"from": None, "to": "Akdeniz Karpaz University", "priority": "High"}),
    ("I'm alone and scared, Hamitköy to Gönyeli",
     {"from": "Hamitköy", "to": "Gönyeli Municipality", "priority": "Maximum"}),
    ("i'm at kumsal, i want to go to the marmara bus stop",
     {"from": "Kumsal", "to": "Marmara", "priority": "Medium"}),
]


def parse_request(text, places):
    """Returns {"from", "to", "priority", "by"}; from/to are {"name", "lat", "lon", "preset"} or None."""
    out, by = {}, "rules"
    try:
        system = ("You turn a walking request (English or Turkish) into JSON with keys from, to and priority. "
                  "from is where the user starts and to is where they want to go. If a place is in PLACES, use its "
                  "exact name from PLACES. Otherwise copy the place name as the user wrote it, without Turkish "
                  "suffixes (cangara -> Cangar). Use null if a place is not mentioned. priority is one of Low, "
                  "Medium, High, Maximum: Low if the user is in a hurry, Medium if they say nothing about it, High "
                  "if they ask for lit, busy or safe streets, Maximum only if they say they feel scared or unsafe. "
                  "PLACES: " + "; ".join(places))
        msgs = [{"role": "system", "content": system}]
        for q, a in _SHOTS:
            msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": json.dumps(a, ensure_ascii=False)}]
        msgs.append({"role": "user", "content": text})
        out = json.loads(_chat(msgs, json_mode=True, timeout=60))
        by = "Qwen"
    except Exception:
        pass
    frm = _resolve(out.get("from"), places) if isinstance(out.get("from"), str) else None
    to = _resolve(out.get("to"), places) if isinstance(out.get("to"), str) else None
    frm = frm if frm and _mentioned(frm, text) else None
    to = to if to and _mentioned(to, text) else None
    # the model can miss a name or write one the map does not know: fill the gaps from the rules
    found = [f for f in _rule_places(text, places) if f]
    used = {x["name"] for x in (frm, to) if x}
    rest = [f for f in found if f["name"] not in used]
    if to is None and rest:
        to = rest.pop(-1)
    if frm is None and rest and len(found) >= 2:
        frm = rest.pop(0)
    # clear words ("in a hurry", "scared", "at night") decide; the model may only raise Medium to a safer level
    rule = _rule_priority(text)
    prio = out["priority"] if rule == "Medium" and out.get("priority") in ("High", "Maximum") else rule
    return {"from": frm, "to": to, "priority": prio, "hour": _rule_hour(text), "by": by}


# ------------------------------------------------------------------ numbers -> words
def _reasons(safe, short):
    """What the safer route does better, biggest gain first. Worked out in code, not by the model."""
    out = []
    for key, text in (("pct_lit", "lit along {b}% of the way instead of {a}%"),
                      ("pct_main", "{b}% on main or residential streets instead of {a}%"),
                      ("n_venues", "{b} shops or services within 150 m instead of {a}")):
        a, b = short[key], safe[key]
        if b > a:
            gain = (b - a) / max(a, 1) if key == "n_venues" else (b - a) / 100
            out.append((gain, text.format(a=a, b=b)))
    if short["pct_isolated"] > safe["pct_isolated"]:
        a, b = short["pct_isolated"], safe["pct_isolated"]
        out.append(((a - b) / 100, f"only {b}% of it runs next to empty land, fields or parks instead of {a}%"))
    if short["dark_reports"] > safe["dark_reports"]:
        out.append((1.0, f"it avoids {short['dark_reports'] - safe['dark_reports']} reported dark spot(s)"))
    return [t for _, t in sorted(out, reverse=True)[:2]]


def _rule_text(safe, short, reasons):
    extra = safe["meters"] - short["meters"]
    why = " and ".join(reasons) if reasons else "its streets score higher overall"
    return (f"The safer route is {extra} m longer (about {safe['minutes'] - short['minutes']} min) and rated "
            f"{safe['rating']} instead of {short['rating']}, because it is {why}.")


def explain_route(safe, short, priority):
    """Returns (text, by). Qwen only words the facts; the facts and the reasons come from the engine."""
    if safe["meters"] == short["meters"] and safe["rating"] == short["rating"]:
        return "Both options follow the same streets here, so the shortest route is also the best rated one.", "rules"
    reasons = _reasons(safe, short)
    facts = (f"The safer route is {safe['meters'] - short['meters']} m longer, about "
             f"{safe['minutes'] - short['minutes']} min more. It is rated {safe['rating']}/100, the shortest route "
             f"{short['rating']}/100. Reasons: " + ("; ".join(reasons) or "its streets score higher overall") + ".")
    try:
        text = _chat([
            {"role": "system", "content": "Rewrite the facts as 2 short, friendly sentences for someone deciding "
                                          "how to walk home. Keep every number exactly as given and do not add "
                                          "new facts or reasons. Never say a route is safe, only rated safer."},
            {"role": "user", "content": facts}], timeout=90).strip()
        # guardrail: every number Qwen writes must appear in the facts, otherwise use the rule-based text
        if text and set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", facts)):
            return text, "Qwen"
    except Exception:
        pass
    return _rule_text(safe, short, reasons), "rules"
