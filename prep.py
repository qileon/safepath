"""Downloads the Nicosia street network and night-time venues from OpenStreetMap into data/.
Run once; afterwards the app works without re-downloading.

The public Overpass servers are often overloaded, so raw data is fetched from the main OSM API in
small tiles and merged.
"""
import os
import pickle
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import geopandas as gpd
import osmnx as ox

ox.settings.useful_tags_way = list(set(ox.settings.useful_tags_way + ["lit", "surface"]))

# (west, south, east, north): northern Nicosia, north of the buffer zone
BBOX = (33.27, 35.19, 33.40, 35.25)
STEP = 0.02
os.makedirs("data", exist_ok=True)


def fetch(w, s, e, n, depth=0):
    """Download one tile; if it is too dense (HTTP 400), split it into four."""
    url = f"https://api.openstreetmap.org/api/0.6/map?bbox={w:.5f},{s:.5f},{e:.5f},{n:.5f}"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "safepath-prototype"})
            return [ET.fromstring(urllib.request.urlopen(req, timeout=120).read())]
        except urllib.error.HTTPError as err:
            if err.code == 400 and depth < 3:
                mx, my = (w + e) / 2, (s + n) / 2
                out = []
                for a, b, c, d in ((w, s, mx, my), (mx, s, e, my), (w, my, mx, n), (mx, my, e, n)):
                    out += fetch(a, b, c, d, depth + 1)
                return out
            print("   HTTP", err.code, "retrying...", flush=True)
        except Exception as ex:
            print("   error:", type(ex).__name__, "retrying...", flush=True)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Could not download tile: {url}")


def frange(a, b, step):
    x = a
    while x < b - 1e-9:
        yield x, min(x + step, b)
        x += step


roots = []
tiles = [(w, s, e, n) for w, e in frange(BBOX[0], BBOX[2], STEP) for s, n in frange(BBOX[1], BBOX[3], STEP)]
for i, (w, s, e, n) in enumerate(tiles, 1):
    print(f"Downloading tile {i}/{len(tiles)}...", flush=True)
    roots += fetch(w, s, e, n)
    time.sleep(1)

# merge tiles (the same node or way can appear in several tiles)
nodes, ways, rels = {}, {}, {}
for r in roots:
    for el in r:
        if el.tag == "node":
            nodes[el.get("id")] = el
        elif el.tag == "way":
            ways[el.get("id")] = el
        elif el.tag == "relation":
            rels[el.get("id")] = el
merged = ET.Element("osm", version="0.6")
for d in (nodes, ways, rels):
    merged.extend(d.values())
ET.ElementTree(merged).write("data/nicosia.osm", encoding="utf-8", xml_declaration=True)
print("Merged:", len(nodes), "nodes,", len(ways), "ways", flush=True)

print("Building the street graph...", flush=True)
G = ox.graph_from_xml("data/nicosia.osm", bidirectional=True, simplify=True, retain_all=False)
# drop roads people cannot walk on
bad = {"motorway", "motorway_link", "trunk", "trunk_link", "construction", "proposed", "raceway", "bus_guideway"}
# the XML import also keeps buildings, land-use outlines etc. as edges: keep only real streets and paths
def hw(d):
    h = d.get("highway")
    return h[0] if isinstance(h, list) else h


rm = [(u, v, k) for u, v, k, d in G.edges(keys=True, data=True) if hw(d) is None or hw(d) in bad]
G.remove_edges_from(rm)
G.remove_nodes_from(list(__import__("networkx").isolates(G)))
G = ox.truncate.largest_component(G, strongly=False)
print("Nodes:", len(G.nodes), "Edges:", len(G.edges), flush=True)

print("Extracting nearby venues...", flush=True)
tags = {
    "amenity": ["pharmacy", "cafe", "fast_food", "restaurant", "fuel", "bar", "pub", "police", "hospital"],
    "shop": ["convenience", "supermarket"],
}
pois = ox.features_from_xml("data/nicosia.osm", tags=tags)
keep = ["geometry"] + [c for c in ("amenity", "shop", "name", "opening_hours") if c in pois.columns]
pois = pois[keep].copy()
pois["geometry"] = pois.geometry.centroid
print("Venues:", len(pois), flush=True)

try:
    lamps = ox.features_from_xml("data/nicosia.osm", tags={"highway": ["street_lamp"]})
    lamps = lamps[["geometry"]].copy()
    lamps["geometry"] = lamps.geometry.centroid
except Exception:
    lamps = gpd.GeoDataFrame({"geometry": []}, geometry="geometry", crs="EPSG:4326")
print("Street lamps:", len(lamps), flush=True)

with open("data/graph.pkl", "wb") as f:
    pickle.dump({"G": G, "pois": pois, "lamps": lamps}, f)
print("Saved: data/graph.pkl", flush=True)

print("Building the place-name index...", flush=True)
import gazetteer  # noqa: E402

print(len(gazetteer.build()), "named places saved to", gazetteer.OUT_FILE, flush=True)

print("Extracting buildings and empty land...", flush=True)
import surroundings  # noqa: E402

_s = surroundings.build()
print(len(_s["buildings"]), "buildings,", len(_s["isolated"]), "empty areas saved to", surroundings.OUT_FILE, flush=True)
