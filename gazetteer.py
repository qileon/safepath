"""A place-name index built from the downloaded OpenStreetMap file.

It lets the "Ask SafePath" box understand any named place on the map (bus stops, neighbourhoods,
streets, shops, schools), not only the 16 places in the drop-down list.
The index is built once from data/nicosia.osm and saved to data/places.json.
"""
import difflib
import json
import os
import re
import xml.etree.ElementTree as ET

OSM_FILE, OUT_FILE = "data/nicosia.osm", "data/places.json"

# which tags make a named feature worth finding, and how it is described (lower rank = preferred)
KINDS = [("place", "area", 0), ("amenity", None, 1), ("highway", "bus stop", 2), ("shop", "shop", 3),
         ("leisure", None, 3), ("tourism", None, 3), ("office", "office", 4), ("highway", "street", 5)]


def fold(s):
    s = s.lower()
    for a, b in zip("çğıöşüâî", "cgiosuai"):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def _describe(tags):
    for key, label, rank in KINDS:
        v = tags.get(key)
        if not v:
            continue
        if key == "highway":
            if v == "bus_stop" and label == "bus stop":
                return label, rank
            if v != "bus_stop" and label == "street":
                return label, rank
            continue
        return (label or v.replace("_", " ")), rank
    return None, None


def build():
    nodes, out = {}, []
    for _, el in ET.iterparse(OSM_FILE, events=("end",)):
        if el.tag == "node":
            lat, lon = float(el.get("lat")), float(el.get("lon"))
            nodes[el.get("id")] = (lat, lon)
            tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
            if tags.get("name"):
                kind, rank = _describe(tags)
                if kind:
                    out.append((tags["name"], kind, rank, lat, lon))
            el.clear()
        elif el.tag == "way":
            tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
            if tags.get("name"):
                kind, rank = _describe(tags)
                pts = [nodes[n.get("ref")] for n in el.findall("nd") if n.get("ref") in nodes]
                if kind and pts:
                    out.append((tags["name"], kind, rank, sum(p[0] for p in pts) / len(pts),
                                sum(p[1] for p in pts) / len(pts)))
            el.clear()
    # one entry per name: keep the most useful kind (an area before a shop before a street)
    best = {}
    for name, kind, rank, lat, lon in out:
        if name not in best or rank < best[name]["rank"]:
            best[name] = {"name": name, "kind": kind, "rank": rank, "lat": round(lat, 6), "lon": round(lon, 6)}
    entries = sorted(best.values(), key=lambda e: e["name"])
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False)
    return entries


_INDEX = None


def index():
    global _INDEX
    if _INDEX is None:
        if os.path.exists(OUT_FILE):
            with open(OUT_FILE, encoding="utf-8") as f:
                entries = json.load(f)
        else:
            entries = build()
        _INDEX = [(fold(e["name"]), e) for e in entries if len(fold(e["name"])) >= 3]
    return _INDEX


def lookup(text):
    """Best match for a place name the user typed, or None. Returns {"name", "kind", "lat", "lon"}."""
    q = fold(text or "")
    if len(q) < 3:
        return None
    idx = index()
    exact = [e for f, e in idx if f == q]
    if exact:
        return min(exact, key=lambda e: e["rank"])
    # "cangar" also matches "Çangar Motors", but the shorter, better-ranked name wins
    starts = [e for f, e in idx if f.startswith(q + " ") or q.startswith(f + " ")]
    if starts:
        return min(starts, key=lambda e: (e["rank"], len(e["name"])))
    names = [f for f, _ in idx]
    hit = difflib.get_close_matches(q, names, n=1, cutoff=0.82)
    return dict(idx)[hit[0]] if hit else None


def find_in_text(text):
    """Named places that appear in a sentence, in reading order. Only names of 5+ letters, to avoid noise."""
    f = " " + fold(text) + " "
    hits = []
    for name, e in index():
        if len(name) >= 5:
            m = re.search(r"\b" + re.escape(name), f)  # no end boundary: Turkish suffixes (cangara, cangardan)
            if m:
                hits.append((m.start(), -len(name), e))
    hits.sort(key=lambda h: (h[0], h[1]))
    out, last_end = [], -1
    for start, neg_len, e in hits:  # drop shorter names inside a longer match
        if start >= last_end:
            out.append(e)
            last_end = start - neg_len
    return out


if __name__ == "__main__":
    print(len(build()), "named places saved to", OUT_FILE)
