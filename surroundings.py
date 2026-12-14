"""What is around a street: buildings (people who could see you) and empty land (no one around).

Two ideas from urban safety research:
  * "eyes on the street" (Jane Jacobs): streets lined with buildings have people nearby who can see
    and help, so they feel safer than streets with nothing along them.
  * CPTED (crime prevention through environmental design): isolated places such as empty lots,
    industrial zones, building sites, parks and fields at night, and dead-end streets with no way out,
    feel less safe.

This module extracts building centres and isolated-area outlines from data/nicosia.osm once and
saves them to data/surroundings.pkl.
"""
import os
import pickle
import xml.etree.ElementTree as ET

OSM_FILE, OUT_FILE = "data/nicosia.osm", "data/surroundings.pkl"

# land that is usually empty at night
ISOLATED = {
    ("landuse", "industrial"), ("landuse", "construction"), ("landuse", "brownfield"),
    ("landuse", "greenfield"), ("landuse", "cemetery"), ("landuse", "farmland"),
    ("landuse", "meadow"), ("landuse", "military"), ("landuse", "quarry"), ("landuse", "railway"),
    ("natural", "scrub"), ("natural", "wood"), ("natural", "heath"), ("natural", "grassland"),
    ("leisure", "park"), ("amenity", "grave_yard"),
}


def build():
    nodes, buildings, isolated = {}, [], []
    for _, el in ET.iterparse(OSM_FILE, events=("end",)):
        if el.tag == "node":
            nodes[el.get("id")] = (float(el.get("lat")), float(el.get("lon")))
            el.clear()
        elif el.tag == "way":
            tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
            pts = [nodes[n.get("ref")] for n in el.findall("nd") if n.get("ref") in nodes]
            if pts:
                if "building" in tags:
                    buildings.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
                kind = next((f"{k}={v}" for k, v in ISOLATED if tags.get(k) == v), None)
                if kind and len(pts) >= 4 and pts[0] == pts[-1]:  # closed outlines only
                    isolated.append((kind, pts))
            el.clear()
    data = {"buildings": buildings, "isolated": isolated}
    with open(OUT_FILE, "wb") as f:
        pickle.dump(data, f)
    return data


def load():
    if os.path.exists(OUT_FILE):
        with open(OUT_FILE, "rb") as f:
            return pickle.load(f)
    return build()


if __name__ == "__main__":
    d = build()
    print(len(d["buildings"]), "buildings and", len(d["isolated"]), "isolated areas saved to", OUT_FILE)
