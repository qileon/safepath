"""SafePath scoring and routing engine.

Every street segment (graph edge) gets a 0-1 "perceived safety" score:
  lighting (OSM `lit` tag, nearby lamps, lit neighbours)          40%
  street type (main road vs. isolated footpath)                   20%
  nearby venues (shops, cafes, pharmacies within 150 m)            25%
  surroundings (buildings along it, empty land, dead ends)        15%
User reports then push the score up or down.

Route cost = length * (1 + k * (1 - score)). The larger k is, the more the router
prefers well-rated streets over short ones. k = 0 gives the plain shortest path.
"""
import json
import os
import pickle

import networkx as nx
import numpy as np
from scipy.spatial import cKDTree
from shapely import STRtree
from shapely.geometry import Point, Polygon

import overture
import surroundings
import timeofday

REPORT_FILE = "data/reports.json"
M_PER_DEG_LAT = 111_320.0
WEAK = 0.30  # segments scoring below this count as "poorly lit / weak"
WEIGHTS = {"light": 0.40, "road": 0.20, "poi": 0.25, "env": 0.15}

ROAD_SCORE = {
    "primary": 0.85, "secondary": 0.85, "tertiary": 0.8, "primary_link": 0.8,
    "secondary_link": 0.8, "tertiary_link": 0.75, "residential": 0.6, "living_street": 0.6,
    "pedestrian": 0.7, "unclassified": 0.5, "service": 0.3, "footway": 0.35, "path": 0.2,
    "steps": 0.25, "track": 0.15, "cycleway": 0.35, "corridor": 0.3,
}
UNKNOWN_LIGHT_BY_ROAD = {
    "primary": 0.65, "secondary": 0.65, "tertiary": 0.6, "residential": 0.4,
    "living_street": 0.4, "pedestrian": 0.5, "unclassified": 0.35,
}
NIGHT_PLACES = {"pharmacy", "cafe", "fast_food", "restaurant", "fuel", "bar", "pub", "police",
                "hospital", "convenience", "supermarket"}
LIT_YES = ("yes", "24/7", "automatic")
MAIN_ROADS = {"primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link",
              "residential", "living_street", "pedestrian"}


def _first(v):
    return v[0] if isinstance(v, list) else v


class SafetyGraph:
    def __init__(self, path="data/graph.pkl"):
        with open(path, "rb") as f:
            d = pickle.load(f)
        self.G = d["G"]
        self.lat0 = float(np.mean([n["y"] for _, n in self.G.nodes(data=True)]))
        self.lon0 = float(np.mean([n["x"] for _, n in self.G.nodes(data=True)]))
        self.kx = M_PER_DEG_LAT * np.cos(np.radians(self.lat0))
        self.ky = M_PER_DEG_LAT

        ids = list(self.G.nodes)
        self.node_ids = ids
        self.node_xy = np.array([self._xy(self.G.nodes[n]["x"], self.G.nodes[n]["y"]) for n in ids])
        self.node_tree = cKDTree(self.node_xy)

        pts = []
        self.venues = []  # (lat, lon, kind, name) for the map layer
        self.venue_hours = []  # OSM opening_hours string or None, same order as self.venues
        for _, r in d["pois"].iterrows():
            kind = r.get("amenity") if isinstance(r.get("amenity"), str) else r.get("shop")
            if kind in NIGHT_PLACES:
                pts.append(self._xy(r.geometry.x, r.geometry.y))
                name = r.get("name")
                self.venues.append((r.geometry.y, r.geometry.x, kind, name if isinstance(name, str) else ""))
                oh = r.get("opening_hours")
                self.venue_hours.append(oh if isinstance(oh, str) else None)
        self.n_osm_venues = len(self.venues)
        # venues OpenStreetMap does not have, from Overture Maps (see overture.py)
        osm = np.array(pts) if pts else np.empty((0, 2))
        osm_tree = cKDTree(osm) if len(osm) else None
        for v in overture.load():
            xy = self._xy(v["lon"], v["lat"])
            if osm_tree is not None and any(self.venues[j][2] == v["kind"] for j in osm_tree.query_ball_point(xy, 40)):
                continue  # already in OpenStreetMap
            pts.append(xy)
            self.venues.append((v["lat"], v["lon"], v["kind"], v["name"]))
            self.venue_hours.append(None)
        self.poi_tree = cKDTree(np.array(pts)) if pts else None
        lamps = d["lamps"]
        lp = [self._xy(g.x, g.y) for g in lamps.geometry] if len(lamps) else []
        self.lamp_tree = cKDTree(np.array(lp)) if lp else None

        self.edges = []  # (u, v, key)
        mids = []
        for u, v, k, data in self.G.edges(keys=True, data=True):
            self.edges.append((u, v, k))
            mids.append(self._edge_mid(u, v, data))
        self.mid_xy = np.array(mids)
        self.edge_tree = cKDTree(self.mid_xy)
        self.edge_index = {e: i for i, e in enumerate(self.edges)}

        # lighting info of neighbouring streets: used to estimate untagged streets
        self.lit_yes = np.array([1.0 if _first(self.G.edges[e].get("lit")) in LIT_YES else 0.0 for e in self.edges])
        self.lit_known = np.array([1.0 if _first(self.G.edges[e].get("lit")) is not None else 0.0
                                   for e in self.edges])

        self._surroundings()
        n = len(self.edges)
        self.base = np.zeros(n)
        self.c_light, self.c_road, self.c_poi = np.zeros(n), np.zeros(n), np.zeros(n)
        for i, e in enumerate(self.edges):
            self.base[i], self.c_light[i], self.c_road[i], self.c_poi[i] = self._score(i, self.G.edges[e])
        self.is_main = np.array([_first(self.G.edges[e].get("highway")) in MAIN_ROADS for e in self.edges])
        # venues within 150 m of each segment, used to recount venues that are open at a given hour
        self.edge_venues = (self.poi_tree.query_ball_point(self.mid_xy, 150) if self.poi_tree is not None
                            else [[] for _ in self.edges])
        self._states = {}
        self.adjust = np.zeros(len(self.edges))  # user reports
        self.reports = []
        self.load_reports()

    # ---- coordinates
    def _xy(self, lon, lat):
        return (lon * self.kx, lat * self.ky)

    def _edge_mid(self, u, v, data):
        geom = data.get("geometry")
        if geom is not None:
            c = geom.interpolate(0.5, normalized=True)
            return self._xy(c.x, c.y)
        a, b = self.G.nodes[u], self.G.nodes[v]
        return self._xy((a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2)

    # ---- surroundings: "eyes on the street" and isolated places (see surroundings.py)
    def _surroundings(self):
        d = surroundings.load()
        n = len(self.edges)
        b = np.array([self._xy(lon, lat) for lat, lon in d["buildings"]])
        bld = np.array([len(x) for x in cKDTree(b).query_ball_point(self.mid_xy, 50)]) if len(b) else np.zeros(n)
        self.n_buildings = bld
        eyes = 1 - np.exp(-bld / 6)  # about 6 buildings within 50 m already counts as "watched"
        polys = [Polygon([self._xy(lon, lat) for lat, lon in pts]) for _, pts in d["isolated"]]
        polys = [p for p in polys if p.is_valid and p.area > 0]
        self.isolated = np.zeros(n, dtype=bool)
        if polys:
            tree = STRtree(polys)
            hits = tree.query([Point(x, y).buffer(8) for x, y in self.mid_xy], predicate="intersects")
            self.isolated[np.unique(hits[0])] = True
        deg = dict(nx.Graph(self.G).degree())
        self.dead_end = np.array([deg[u] == 1 or deg[v] == 1 for u, v, _ in self.edges])
        env = 0.65 * eyes + 0.35 * (~self.isolated)
        self.c_env = np.where(self.dead_end, env * 0.6, env)  # no way out of a dead end

    # ---- scoring
    def _score(self, i, data):
        hw = _first(data.get("highway", "residential"))
        lit = _first(data.get("lit"))
        mid = self.mid_xy[i]
        lamps = len(self.lamp_tree.query_ball_point(mid, 35)) if self.lamp_tree is not None else 0
        if lit in LIT_YES:
            light = 1.0
        elif lit in ("no", "disused"):
            light = 0.1
        else:  # untagged: street type + lamps + lit neighbours
            base = UNKNOWN_LIGHT_BY_ROAD.get(hw, 0.2)
            nb = self.edge_tree.query_ball_point(mid, 90)
            known = self.lit_known[nb].sum()
            frac_lit = (self.lit_yes[nb].sum() / known) if known > 0 else 0.0
            light = min(1.0, base + 0.3 * frac_lit * min(1.0, known / 4) + 0.1 * lamps)
        road = ROAD_SCORE.get(hw, 0.45)
        poi_n = len(self.poi_tree.query_ball_point(mid, 150)) if self.poi_tree is not None else 0
        poi = 1 - float(np.exp(-poi_n / 2))
        W = WEIGHTS
        return (W["light"] * light + W["road"] * road + W["poi"] * poi + W["env"] * self.c_env[i],
                light, road, poi)

    def state(self, hour=None, weekday=None):
        """Segment ratings at a given hour. hour=None: the time-independent rating (every venue counted,
        lighting as at night). Otherwise venues count only if open, and in daylight lighting does not matter."""
        if hour is None:
            return {"base": self.base, "light": self.c_light, "poi": self.c_poi, "open": None,
                    "daylight": False, "hour": None}
        weekday = weekday or timeofday.today_weekday()
        key = (round(hour, 2), weekday)
        if key not in self._states:
            opened, src = zip(*[timeofday.is_open(v[2], oh, weekday, hour)
                                for v, oh in zip(self.venues, self.venue_hours)]) if self.venues else ((), ())
            opened = np.array(opened, dtype=bool)
            n_open = np.array([int(opened[lst].sum()) if lst else 0 for lst in self.edge_venues])
            poi = 1 - np.exp(-n_open / 2)
            day = timeofday.is_daylight(hour)
            light = np.ones(len(self.edges)) if day else self.c_light
            W = WEIGHTS
            base = W["light"] * light + W["road"] * self.c_road + W["poi"] * poi + W["env"] * self.c_env
            self._states[key] = {"base": base, "light": light, "poi": poi, "open": opened, "daylight": day,
                                 "hour": hour, "osm_hours": int(sum(s == "osm" for s in src))}
        return self._states[key]

    def score(self, i, S=None):
        base = self.base if S is None else S["base"]
        return float(np.clip(base[i] + self.adjust[i], 0.0, 1.0))

    # ---- user reports
    def add_report(self, lat, lon, kind, note="", persist=True):
        """kind: 'dark' (dark / unsafe) or 'safe' (well lit / busy)."""
        delta = {"dark": -0.25, "safe": 0.10}[kind]
        p = np.array(self._xy(lon, lat))
        idx = self.edge_tree.query_ball_point(p, 45)
        for i in idx:
            # a single street can only be moved so far (avoids stigmatising an area)
            self.adjust[i] = float(np.clip(self.adjust[i] + delta, -0.5, 0.2))
        self.reports.append({"lat": lat, "lon": lon, "kind": kind, "note": note, "n_edges": len(idx)})
        if persist:
            os.makedirs("data", exist_ok=True)
            with open(REPORT_FILE, "w", encoding="utf-8") as f:
                json.dump(self.reports, f, ensure_ascii=False)
        return len(idx)

    def load_reports(self):
        if os.path.exists(REPORT_FILE):
            for r in json.load(open(REPORT_FILE, encoding="utf-8")):
                self.add_report(r["lat"], r["lon"], r["kind"], r.get("note", ""), persist=False)

    def clear_reports(self):
        self.adjust[:] = 0
        self.reports = []
        if os.path.exists(REPORT_FILE):
            os.remove(REPORT_FILE)

    # ---- routing
    def nearest_node(self, lat, lon):
        d, i = self.node_tree.query(self._xy(lon, lat))
        return self.node_ids[i], float(d)

    def route(self, lat1, lon1, lat2, lon2, k_safety, hour=None, weekday=None):
        a, _ = self.nearest_node(lat1, lon1)
        b, _ = self.nearest_node(lat2, lon2)
        S = self.state(hour, weekday)

        def w_safe(u, v, edges):
            best = None
            for k, data in edges.items():
                i = self.edge_index[(u, v, k)]
                c = data.get("length", 1.0) * (1 + k_safety * (1 - self.score(i, S)))
                best = c if best is None else min(best, c)
            return best

        def w_short(u, v, edges):
            return min(d.get("length", 1.0) for d in edges.values())

        out = {}
        for name, w in (("shortest", w_short), ("safest", w_safe)):
            try:
                out[name] = self.describe(nx.shortest_path(self.G, a, b, weight=w), S)
            except nx.NetworkXNoPath:
                out[name] = None
        return out

    def describe(self, path, S=None):
        S = S or self.state()
        coords, lens, scs, weak, idxs = [], [], [], 0.0, []
        for u, v in zip(path[:-1], path[1:]):
            k = min(self.G[u][v], key=lambda kk: self.G[u][v][kk].get("length", 1.0))
            data = self.G[u][v][k]
            idxs.append(self.edge_index[(u, v, k)])
            s = self.score(idxs[-1], S)
            L = data.get("length", 1.0)
            lens.append(L)
            scs.append(s)
            if s < WEAK:
                weak += L
            geom = data.get("geometry")
            if geom is not None:
                pts = [(y, x) for x, y in geom.coords]
                n0 = self.G.nodes[u]  # geometry may run opposite to u -> v
                if abs(pts[0][0] - n0["y"]) + abs(pts[0][1] - n0["x"]) > \
                        abs(pts[-1][0] - n0["y"]) + abs(pts[-1][1] - n0["x"]):
                    pts = pts[::-1]
                coords.extend(pts)
            else:
                coords.append((self.G.nodes[u]["y"], self.G.nodes[u]["x"]))
                coords.append((self.G.nodes[v]["y"], self.G.nodes[v]["x"]))
        lens, scs, ix = np.array(lens), np.array(scs), np.array(idxs)
        total = float(lens.sum())
        w = lens / total if total else lens

        def avg(a):
            return round(100 * float((w * a[ix]).sum()))

        near = set()  # distinct venues within 150 m of the route (only open ones when an hour is given)
        for i in ix:
            near.update(self.edge_venues[i])
        if S["open"] is not None:
            near = {j for j in near if S["open"][j]}
        adj = self.adjust[ix]
        touched = adj != 0
        rep_len = float(lens[touched].sum())
        rep_net = float((lens[touched] * adj[touched]).sum() / rep_len) if rep_len else 0.0
        dark_n = lit_n = 0
        if self.reports and len(ix):
            tree = cKDTree(self.mid_xy[ix])
            for r in self.reports:
                if tree.query(self._xy(r["lon"], r["lat"]))[0] <= 60:
                    dark_n += r["kind"] == "dark"
                    lit_n += r["kind"] == "safe"
        return {
            "coords": coords,
            "meters": round(total),
            "minutes": max(1, round(total / 80)),  # ~4.8 km/h walking pace
            "rating": round(100 * float((lens * scs).sum() / total)) if total else 0,
            "weak_meters": round(weak),
            "light": avg(S["light"]),
            "road": avg(self.c_road),
            "venues": avg(S["poi"]),
            "surroundings": avg(self.c_env),
            "pct_isolated": round(100 * float((w * self.isolated[ix]).sum())),
            "pct_built": round(100 * float((w * (self.n_buildings[ix] >= 6)).sum())),
            # how much of the rating rests on measured data (a lighting tag or a user report), not estimates
            "pct_measured": round(100 * float((w * ((self.lit_known[ix] > 0) | touched)).sum())),
            # None when no report touches this route
            "reports": round(100 * float(np.clip(0.6 + 2 * rep_net, 0, 1))) if rep_len else None,
            "n_venues": len(near),
            "pct_lit": round(100 * float((w * (S["light"][ix] >= 0.6)).sum())),
            "daylight": S["daylight"],
            "pct_main": round(100 * float((w * self.is_main[ix]).sum())),
            "pct_tagged": round(100 * float((w * self.lit_known[ix]).sum())),
            "dark_reports": int(dark_n),
            "lit_reports": int(lit_n),
        }

    def edge_geojson(self, hour=None):
        S = self.state(hour)
        feats = []
        for i, (u, v, k) in enumerate(self.edges):
            data = self.G.edges[u, v, k]
            geom = data.get("geometry")
            if geom is not None:
                cs = [[x, y] for x, y in geom.coords]
            else:
                cs = [[self.G.nodes[u]["x"], self.G.nodes[u]["y"]], [self.G.nodes[v]["x"], self.G.nodes[v]["y"]]]
            feats.append({"type": "Feature", "properties": {"s": round(self.score(i, S), 2)},
                          "geometry": {"type": "LineString", "coordinates": cs}})
        return {"type": "FeatureCollection", "features": feats}
