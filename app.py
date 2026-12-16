import io
import json
import os
from datetime import datetime

import folium
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

import assistant
import pricing
import timeofday
import ui
from project import page_project
from engine import WEIGHTS, SafetyGraph
from vision import rate_lighting

st.set_page_config(page_title="SafePath · Nicosia", layout="wide", initial_sidebar_state="collapsed")
ui.inject_css()

PAGES = ["Home", "Route Planner", "Reports", "AI Analysis", "Safety Data", "Project", "Pricing"]
PLACEHOLDER, PIN = "Choose a place or click the map", "Pin on map"
PLACES = {
    "Near East University": (35.22794, 33.32357),
    "Akdeniz Karpaz University": (35.20389, 33.35211),
    "Bahçeşehir Cyprus University": (35.19364, 33.34853),
    "Anadolu University Nicosia Campus": (35.18965, 33.35282),
    "Onbeş Kasım Cyprus University": (35.19021, 33.3425),
    "Final International University": (35.20197, 33.33513),
    "Nicosia Bus Terminal": (35.18947, 33.36598),
    "Nicosia Turkish Municipality": (35.19002, 33.36346),
    "Lemar Shopping Mall": (35.19592, 33.36863),
    "Dr. Burhan Nalbantoğlu State Hospital": (35.20678, 33.33063),
    "Omorfita Gate": (35.19075, 33.37831),
    "Gönyeli Municipality": (35.20496, 33.3171),
    "Kızılbaş": (35.19802, 33.35419),
    "Ortaköy": (35.20065, 33.33871),
    "Dr. Fazıl Küçük Park": (35.2052, 33.34955),
    "Hamitköy": (35.2197, 33.37558),
}
# extra cost per metre of a poorly rated street; the routes only change below about 1, so the steps are small
WEIGHT = {"Low": 0.1, "Medium": 0.3, "High": 0.5, "Maximum": 1.5}
REPORT_KIND = {"Dark spot": "dark", "Well-lit spot": "safe"}


@st.cache_resource(show_spinner="Loading the Nicosia street network...")
def load_graph():
    return SafetyGraph()


sg = load_graph()


@st.cache_resource
def warm_up_vision_model():
    """Load CLIP in the background so the first photo is rated instantly."""
    import threading

    import vision

    threading.Thread(target=vision._load, daemon=True).start()
    return True


warm_up_vision_model()


@st.cache_data(show_spinner="Preparing street ratings...")
def heat_geojson(reports_key, hour):
    return sg.edge_geojson(hour)


@st.cache_data(show_spinner="Running the vision model...")
def rate_bytes(data: bytes):
    return rate_lighting(io.BytesIO(data))


ss = st.session_state
for key, val in {"page": "Home", "start": None, "end": None, "from_pick": PLACEHOLDER, "to_pick": PLACEHOLDER,
                 "click_target": "From", "route_pick": "safest", "weight": "High", "report_kind": "Dark spot",
                 "report_point": None, "report_ver": 0, "walk_time": "22:00", "toast": None, "_pending": {}}.items():
    ss.setdefault(key, val)
for k, v in ss._pending.items():  # values for widgets that already exist are applied before they are created
    ss[k] = v
ss._pending = {}
if ss.toast:
    st.toast(ss.toast)
    ss.toast = None


# ------------------------------------------------------------------ callbacks
def go(page):
    ss.page = page


def pick(which):
    v = ss.from_pick if which == "from" else ss.to_pick
    ss["start" if which == "from" else "end"] = PLACES.get(v)


def swap():
    ss.start, ss.end = ss.end, ss.start
    ss.from_pick, ss.to_pick = ss.to_pick, ss.from_pick


def clear_route():
    ss.start = ss.end = None
    ss.from_pick = ss.to_pick = PLACEHOLDER
    ss.click_target = "From"


EXAMPLES = [("Ortaköy", "Gönyeli Municipality"), ("Lemar Shopping Mall", "Bahçeşehir Cyprus University")]


def example(a, b):
    ss.from_pick, ss.to_pick = a, b
    ss.start, ss.end = PLACES[a], PLACES[b]
    ss.route_pick = "safest"


WALK_TIMES = ["Now"] + [f"{h:02d}:00" for h in (8, 12, 16, 18, 20, 22, 0, 2, 4)]


def walk_hour():
    t = ss.get("walk_time", "22:00")
    return round(timeofday.now_hour(), 2) if t == "Now" else int(t[:2])


def ask_qwen():
    """Turns the sentence in the "Ask SafePath" box into route settings."""
    text = (ss.get("ask_text") or "").strip()
    if not text:
        return
    p = assistant.parse_request(text, PLACES)
    for side, pick_key, pt_key in (("from", "from_pick", "start"), ("to", "to_pick", "end")):
        place = p[side]
        if place:
            ss[pt_key] = (place["lat"], place["lon"])
            ss[pick_key] = place["name"] if place["preset"] else PIN  # map places outside the list become a pin

    def label(place, fallback):
        if not place:
            return fallback
        return place["name"] if place["preset"] else f'{place["name"]} ({place["kind"]})'

    ss.weight, ss.route_pick = p["priority"], "safest"
    if p.get("hour") is not None:  # "at 2am", "gece 11'de": pick the closest time in the list
        fixed = [int(t[:2]) for t in WALK_TIMES[1:]]
        ss.walk_time = WALK_TIMES[1 + min(range(len(fixed)), key=lambda i: min(abs(fixed[i] - p["hour"]),
                                                                               24 - abs(fixed[i] - p["hour"])))]
    when = f', walking at <b>{ss.walk_time}</b>' if p.get("hour") is not None else ""
    ss.ask_msg = (f'{p["by"]} understood: <b>{label(p["from"], "your current start" if ss.start else "?")}</b> → '
                  f'<b>{label(p["to"], "?")}</b>, safety priority <b>{p["priority"]}</b>{when}.')
    if not (ss.start and ss.end):
        ss.ask_msg += " Pick the missing place below or click it on the map."


@st.cache_data(show_spinner=False)
def route_text(safe, short, priority):
    return assistant.explain_route(safe, short, priority)


FEEDBACK_FILE = "data/feedback.json"


def load_feedback():
    if os.path.exists(FEEDBACK_FILE):
        with open(FEEDBACK_FILE, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_feedback(r, felt_safe):
    """Stores "did this route feel safe?" with the route's rating, so the ratings can be checked later."""
    rows = load_feedback()
    rows.append({"time": datetime.now().isoformat(timespec="minutes"), "felt_safe": felt_safe,
                 "rating": r["rating"], "meters": r["meters"], "pct_lit": r["pct_lit"],
                 "pct_isolated": r["pct_isolated"], "pct_measured": r["pct_measured"]})
    os.makedirs("data", exist_ok=True)
    with open(FEEDBACK_FILE, "w", encoding="utf-8") as f:
        json.dump(rows, f)
    ss.toast = "Thanks! Your answer was saved."


def new_click(out, name):
    """Returns (lat, lon) once per map click, or None."""
    click = out.get("last_clicked") if out else None
    if click and click != ss.get(f"_last_{name}"):
        ss[f"_last_{name}"] = click
        return click["lat"], click["lng"]
    return None


def in_area(pt):
    return sg.nearest_node(*pt)[1] <= 300


# ------------------------------------------------------------------ map helpers
MAP_CSS = """<style>
.leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) brightness(.98) contrast(.92) saturate(.55);}
.leaflet-container{background:#0B1713; font-family:'Segoe UI',system-ui,sans-serif;}
.leaflet-control-zoom a{background:#0E1F19 !important; color:#E9F4EF !important; border-color:#1E3A2F !important;}
.leaflet-control-attribution{background:rgba(7,18,14,.75) !important; color:#8CA79B !important;}
.leaflet-control-attribution a{color:#8CA79B !important;}
.leaflet-control-scale-line{background:rgba(7,18,14,.7) !important; color:#8CA79B !important; border-color:#8CA79B !important;}
.leaflet-tooltip{background:#0E1F19; color:#E9F4EF; border:1px solid #1E3A2F; box-shadow:none;}
.maplabel{background:#0E1F19; color:#E9F4EF; border:1px solid var(--c); border-radius:8px; padding:3px 9px;
  font:600 11px/1.35 'Segoe UI',system-ui,sans-serif; white-space:nowrap; transform:translate(-50%,-130%);
  box-shadow:0 2px 10px rgba(0,0,0,.5);}
.maplabel span{font-weight:500; color:#A9BFB5;}
</style>"""


def base_map():
    m = folium.Map(location=(sg.lat0, sg.lon0), zoom_start=14, tiles="OpenStreetMap", control_scale=True)
    m.get_root().header.add_child(folium.Element(MAP_CSS))
    return m


def pin(label, bg, fg):
    return folium.DivIcon(
        html=(f'<div style="width:28px;height:28px;border-radius:50%;background:{bg};color:{fg};'
              f'font:700 13px/28px Segoe UI,system-ui,sans-serif;text-align:center;border:2px solid #07120E;'
              f'box-shadow:0 0 0 2px {bg}55,0 2px 8px rgba(0,0,0,.6)">{label}</div>'),
        icon_size=(28, 28), icon_anchor=(14, 14))


def add_reports(m):
    for r in sg.reports:
        c = ui.RED if r["kind"] == "dark" else ui.ACCENT
        folium.CircleMarker((r["lat"], r["lon"]), radius=6, color="#07120E", weight=2, fill=True, fill_color=c,
                            fill_opacity=1, tooltip=("Dark spot" if r["kind"] == "dark" else "Well-lit spot")
                            + (f": {r['note']}" if r.get("note") and r["note"] != "photo" else "")).add_to(m)


def heat_layer(m):
    def style(f):
        s = f["properties"]["s"]
        c = "#F0605D" if s < 0.28 else "#F4B93E" if s < 0.36 else "#9BD94A" if s < 0.5 else "#34E3A0"
        return {"color": c, "weight": 2.4, "opacity": 0.8}

    folium.GeoJson(heat_geojson(str(sg.reports), walk_hour()), style_function=style).add_to(m)


def venue_layer(m):
    opened = sg.state(walk_hour())["open"]
    for j, (lat, lon, kind, name) in enumerate(sg.venues):
        on = bool(opened[j])
        folium.CircleMarker((lat, lon), radius=4, color="#07120E", weight=1, fill=True,
                            fill_color=ui.AMBER if on else "#5B6B64", fill_opacity=0.95 if on else 0.6,
                            tooltip=(name or kind.replace("_", " ").title())
                            + ("" if on else f" (closed at {timeofday.fmt(walk_hour())})")).add_to(m)


def map_label(m, coords, frac, title, detail, color):
    lat, lon = coords[int(len(coords) * frac)]
    folium.Marker((lat, lon), icon=folium.DivIcon(
        html=f'<div class="maplabel" style="--c:{color}"><b>{title}</b><br><span>{detail}</span></div>',
        icon_size=(0, 0))).add_to(m)


pricing.read_link(in_area, PIN, WALK_TIMES)

# ------------------------------------------------------------------ header
hl, hr = st.columns([2.5, 3.5], vertical_alignment="center")
with hl:
    st.markdown(f'<div class="brand">{ui.logo()}<b>SafePath</b>'
                '<div class="tag">A Safer Walking Experience</div></div>', unsafe_allow_html=True)
with hr:
    st.segmented_control("Navigate", PAGES, key="page", label_visibility="collapsed", width="stretch")
page = ss.page or ss.get("_last_page", "Home")
ss._last_page = page


# ------------------------------------------------------------------ pages
def page_home():
    L, R = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with L:
        st.markdown(
            f'<div class="hero"><span class="pill">{ui.icon("pin", 16)}Northern Nicosia</span>'
            '<h1>Walk safer.<br>Get home <em>smarter.</em></h1>'
            '<p>SafePath finds the safest walking routes at night in northern Nicosia by combining street '
            'lighting, street type, nearby shops and services, and reports from other people.</p></div>',
            unsafe_allow_html=True)
        c1, c2 = st.columns([1.1, 0.9])
        c1.button("Plan a safe route  →", type="primary", on_click=go, args=("Route Planner",), width="stretch")
        c2.button("How it works", on_click=go, args=("Safety Data",), width="stretch")
    with R:
        st.markdown(HERO_SVG, unsafe_allow_html=True)
    cols = st.columns(3, gap="medium")
    feats = [("bulb", "Smart safety scoring", "Lighting, street type and nearby venues combined into one rating per street."),
             ("users", "Report and improve", "Share dark or well-lit spots so the next route is better for everyone."),
             ("image", "AI lighting analysis", "Upload a night photo and a vision model (CLIP) rates the lighting.")]
    for col, (ic, t, d) in zip(cols, feats):
        with col, st.container(border=True, height="stretch"):
            st.markdown(f'<div class="feat"><div class="ic">{ui.icon(ic, 22)}</div><div><b>{t}</b>'
                        f'<span class="sub">{d}</span></div></div>', unsafe_allow_html=True)


HERO_SVG = """
<div class="vis"><svg viewBox="0 0 620 440" width="100%" xmlns="http://www.w3.org/2000/svg">
<defs>
 <pattern id="g" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#14281F" stroke-width="1"/></pattern>
 <radialGradient id="l"><stop offset="0" stop-color="#F4B93E" stop-opacity=".5"/><stop offset="1" stop-color="#F4B93E" stop-opacity="0"/></radialGradient>
 <filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="5"/></filter>
</defs>
<rect width="620" height="440" fill="url(#g)"/>
<g stroke="#183429" stroke-width="10" fill="none" stroke-linecap="round">
 <path d="M-10 120 L250 180 L420 90 L640 140"/><path d="M90 450 L180 250 L360 330 L640 300"/><path d="M300 -10 L330 200 L470 450"/><path d="M-10 300 L200 400"/>
</g>
<g fill="url(#l)"><circle cx="150" cy="300" r="46"/><circle cx="262" cy="214" r="46"/><circle cx="380" cy="238" r="46"/><circle cx="470" cy="152" r="46"/></g>
<path d="M70 360 C190 340 150 235 262 214 S410 262 470 152 S545 95 556 78" stroke="#34E3A0" stroke-width="10" fill="none" opacity=".55" filter="url(#glow)"/>
<path d="M70 360 C190 340 150 235 262 214 S410 262 470 152 S545 95 556 78" stroke="#34E3A0" stroke-width="5" fill="none" stroke-linecap="round"/>
<path d="M70 360 C120 400 300 380 420 330 S500 200 556 78" stroke="#8CA79B" stroke-width="3" fill="none" stroke-dasharray="3 9" stroke-linecap="round" opacity=".7"/>
<circle cx="70" cy="360" r="11" fill="#34E3A0" stroke="#07120E" stroke-width="3"/>
<g transform="translate(556 78)"><path d="M0 0c-13-18-20-27-20-37a20 20 0 0 1 40 0c0 10-7 19-20 37z" fill="#F0605D" stroke="#07120E" stroke-width="3"/><circle cy="-37" r="7" fill="#07120E"/></g>
<g transform="translate(230 130)"><rect width="150" height="46" rx="10" fill="#0E1F19" stroke="#34E3A0"/>
 <text x="14" y="21" fill="#E9F4EF" font-family="Segoe UI,system-ui" font-size="14" font-weight="700">Safest route</text>
 <text x="14" y="37" fill="#8CA79B" font-family="Segoe UI,system-ui" font-size="12">well lit · busy streets</text></g>
</svg></div>
"""


def page_planner():
    L, M, R = st.columns([1, 2, 1])

    with L:
        with st.container(border=True):
            st.markdown(ui.card_title("Ask SafePath", "spark"), unsafe_allow_html=True)
            st.text_input("Where do you want to go?", key="ask_text", label_visibility="collapsed",
                          placeholder="e.g. Lemar to Near East Uni, it's late", on_change=ask_qwen)
            st.button("Plan it with Qwen", on_click=ask_qwen, type="primary", width="stretch")
            if ss.get("ask_msg"):
                st.markdown(f'<div class="sub">{ss.ask_msg}</div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(ui.card_title("Plan your route", "route"), unsafe_allow_html=True)
            opts = [PLACEHOLDER] + list(PLACES) + [PIN]
            st.selectbox("From", opts, key="from_pick", on_change=pick, args=("from",))
            st.selectbox("To", opts, key="to_pick", on_change=pick, args=("to",))
            time_col, target_col = st.columns(2)
            time_col.selectbox("Walking at", WALK_TIMES, key="walk_time",
                               format_func=lambda t: f"Now ({timeofday.fmt(timeofday.now_hour())})" if t == "Now" else t)
            target_col.segmented_control("Next map click sets", ["From", "To"], key="click_target", width="stretch")
            b1, b2 = st.columns(2)
            b1.button("Swap", on_click=swap, width="stretch")
            b2.button("Clear", on_click=clear_route, width="stretch")
            st.markdown('<div class="lbl">Try an example</div>', unsafe_allow_html=True)
            for i, (ea, eb) in enumerate(EXAMPLES):
                st.button(f"**{ea}**  \n→ {eb}", key=f"ex{i}", on_click=example, args=(ea, eb), width="stretch")

        H = walk_hour()
        result = sg.route(*ss.start, *ss.end, WEIGHT[ss.weight], hour=H) if (ss.start and ss.end) else None
        a = result and result["shortest"]
        b = result and result["safest"]

        with st.container(border=True):
            st.markdown(ui.card_title("Route options", "shield"), unsafe_allow_html=True)
            if a and b:
                names = {"safest": ("Safest route", b), "shortest": ("Shortest route", a)}

                def fmt(k):
                    n, r = names[k]
                    return f"**{n}**  \n{r['minutes']} min · {r['meters']} m  ·  **{r['rating']}/100**"

                st.radio("Route", ["safest", "shortest"], key="route_pick", format_func=fmt,
                         label_visibility="collapsed", width="stretch")
                dm, dr = b["meters"] - a["meters"], b["rating"] - a["rating"]
                if dm == 0 and dr == 0:
                    cmp = "Both routes are identical here."
                else:
                    cmp = (f"The safest route is <b>{abs(dm)} m {'longer' if dm >= 0 else 'shorter'}</b> "
                           f"(about {abs(b['minutes'] - a['minutes'])} min) and rated "
                           f"<b>{abs(dr)} points {'higher' if dr >= 0 else 'lower'}</b>.")
                st.markdown(f'<div class="sub">{cmp}</div>', unsafe_allow_html=True)
            elif ss.start and ss.end:
                st.markdown('<div class="sub">No walkable route was found between these two points.</div>',
                            unsafe_allow_html=True)
            else:
                st.markdown('<div class="sub">Choose a start and a destination, or click them on the map.</div>',
                            unsafe_allow_html=True)
            st.select_slider("Safety priority of the safest route", list(WEIGHT), key="weight")
            S = sg.state(H)
            _, sunset = timeofday.sun_times()
            light_txt = (f"Daylight at {timeofday.fmt(H)}, so lighting does not count." if S["daylight"] else
                         f"Dark at {timeofday.fmt(H)} (sunset {timeofday.fmt(sunset)}), so lighting counts.")
            st.markdown(f'<div class="sub">{ui.icon("moon", 14)} {light_txt} Venues count only if open: real '
                        f'opening hours for {S["osm_hours"]} of {len(sg.venues)} venues, typical hours for the rest.'
                        '</div>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown(ui.card_title("Map layers", "pin"), unsafe_allow_html=True)
            heat = st.toggle("Street safety ratings", key="heat")
            venues = st.toggle("Nearby venues", key="venues")

    with M:
        m = base_map()
        if heat:
            heat_layer(m)
        if venues:
            venue_layer(m)
        add_reports(m)
        sel = ss.route_pick if (a and b) else None
        if a and b:
            for key, color, frac, title in (("shortest", "#C6D3CD", 0.3, "Shortest route"),
                                            ("safest", ui.ACCENT, 0.65, "Safest route")):
                r = result[key]
                on = key == sel
                if on:
                    folium.PolyLine(r["coords"], color=color, weight=13, opacity=0.18).add_to(m)
                folium.PolyLine(r["coords"], color=color, weight=6 if on else 4, opacity=1 if on else 0.55).add_to(m)
                map_label(m, r["coords"], frac, title, f"{r['minutes']} min · {r['meters']} m", color)
            lats = [p[0] for p in a["coords"] + b["coords"]]
            lons = [p[1] for p in a["coords"] + b["coords"]]
            m.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]], padding=(50, 50))
        if ss.start:
            folium.Marker(ss.start, icon=pin("A", ui.ACCENT, "#06231A"), tooltip="From").add_to(m)
        if ss.end:
            folium.Marker(ss.end, icon=pin("B", ui.RED, "#fff"), tooltip="To").add_to(m)
        out = st_folium(m, height=690, use_container_width=True, returned_objects=["last_clicked"], key="map_planner")
        pt = new_click(out, "planner")
        if pt:
            if not in_area(pt):
                ss.toast = "That spot is outside the mapped area. Click on a street inside the map."
            elif ss.click_target == "From":
                ss.start = pt
                ss._pending = {"from_pick": PIN, "click_target": "To"}
            else:
                ss.end = pt
                ss._pending = {"to_pick": PIN}
            st.rerun()

    with R:
        if not (a and b):
            with st.container(border=True):
                st.markdown(ui.card_title("Route safety score", "shield"), unsafe_allow_html=True)
                st.markdown('<div class="sub">Pick two points to see how each route scores for lighting, street '
                            'type, nearby venues and reports.</div>', unsafe_allow_html=True)
            return
        r = result[sel]
        color, badge, desc = ui.rating_style(r["rating"])
        with st.container(border=True):
            st.markdown(ui.card_title("Route safety score", "shield"), unsafe_allow_html=True)
            st.markdown(
                f'<div class="ringwrap">{ui.ring(r["rating"], color)}<div>'
                f'<span class="badge" style="--c:{color}">{badge}</span>'
                f'<div class="sub" style="margin-top:.5rem">{desc}</div></div></div>'
                '<div class="lbl">Score breakdown</div>'
                + ui.bar("sun", "Lighting", r["light"]) + ui.bar("road", "Street type", r["road"])
                + ui.bar("store", "Nearby venues", r["venues"]) + ui.bar("home", "Surroundings", r["surroundings"])
                + ui.bar("users", "User reports", r["reports"])
                + ui.confidence(r["pct_measured"]),
                unsafe_allow_html=True)
        pricing.share_card()
        with st.container(border=True):
            st.markdown(ui.card_title("Did this route feel safe?", "users"), unsafe_allow_html=True)
            st.markdown('<div class="sub">Walked it? Your answer is saved anonymously and used to check whether '
                        'the ratings match how routes really feel.</div>', unsafe_allow_html=True)
            f1, f2 = st.columns(2)
            f1.button("Yes", width="stretch", on_click=save_feedback, args=(r, True), key="fb_yes")
            f2.button("No", width="stretch", on_click=save_feedback, args=(r, False), key="fb_no")
        with st.container(border=True):
            st.markdown(ui.card_title("Why this route?", "spark"), unsafe_allow_html=True)
            with st.spinner("Qwen is writing..."):
                text, by = route_text(b, a, ss.weight)
            st.markdown(f'<div class="sub" style="color:var(--text)">{text}</div>'
                        f'<div class="sub" style="margin-top:.35rem;font-size:.74rem">Written by '
                        f'{"Qwen 2.5 (3B), running on this computer" if by == "Qwen" else "the rule-based fallback"}'
                        f' from the route numbers.</div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(ui.card_title("Key highlights", "check"), unsafe_allow_html=True)
            items = [
                ui.check(f"Well lit along about <b>{r['pct_lit']}%</b> of the route", r["pct_lit"] < 50),
                ui.check(f"<b>{r['pct_main']}%</b> on main or residential streets", r["pct_main"] < 60),
                ui.check(f"<b>{r['n_venues']}</b> shops, cafes or services open within 150 m at "
                         f"{timeofday.fmt(H)}", r["n_venues"] < 3),
                ui.check(f"<b>{r['pct_built']}%</b> lined with buildings (people nearby)", r["pct_built"] < 40),
                ui.check(f"<b>{r['pct_isolated']}%</b> next to empty land: fields, parks or building sites",
                         r["pct_isolated"] > 20),
                ui.check(f"Lighting confirmed in OpenStreetMap on <b>{r['pct_tagged']}%</b>, the rest is estimated"),
            ]
            if r["dark_reports"]:
                items.append(ui.check(f"<b>{r['dark_reports']}</b> dark-spot report(s) along this route", True))
            elif r["lit_reports"]:
                items.append(ui.check(f"<b>{r['lit_reports']}</b> well-lit report(s) along this route"))
            else:
                items.append(ui.check("No reports along this route yet"))
            st.markdown("".join(items), unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(ui.card_title("What the scores mean", "bulb"), unsafe_allow_html=True)
            st.markdown(
                '<div class="sub"><b>Lighting:</b> OpenStreetMap lamp data, estimated where it is missing. It only '
                'counts after dark.</div>'
                '<div class="sub" style="margin-top:.4rem"><b>Street type:</b> main roads score high, '
                'footpaths and service roads low.</div>'
                '<div class="sub" style="margin-top:.4rem"><b>Nearby venues:</b> shops, cafes, pharmacies and '
                'similar places within 150 m that are open at the chosen time. The score is averaged over every segment, so it can be low even '
                'when a few venues are close.</div>'
                '<div class="sub" style="margin-top:.4rem"><b>Surroundings:</b> buildings along the street (people '
                'who could see you) score high; empty land, parks at night and dead ends score low.</div>'
                '<div class="sub" style="margin-top:.4rem"><b>Data confidence:</b> how much of the route has '
                'measured lighting data or a user report instead of an estimate.</div>'
                '<div class="sub" style="margin-top:.4rem"><b>User reports:</b> added on the Reports tab, '
                'anonymous, they move streets within about 45 m.</div>',
                unsafe_allow_html=True)


def photo_card(up, key):
    """Shared preview + model result for an uploaded photo. Returns the rating dict or None."""
    if up is None:
        return None
    st.image(up, width="stretch")
    return rate_bytes(up.getvalue())


def page_reports():
    L, M = st.columns([1.15, 2.6], gap="medium")
    ver = ss.report_ver
    with L:
        with st.container(border=True):
            st.markdown(ui.card_title("Report a spot", "moon"), unsafe_allow_html=True)
            st.markdown('<div class="sub">Help make walking in northern Nicosia safer for everyone.</div>',
                        unsafe_allow_html=True)
            st.segmented_control("Type", list(REPORT_KIND), key="report_kind", label_visibility="collapsed",
                                 width="stretch")
            st.markdown('<div class="lbl">Location</div>', unsafe_allow_html=True)
            if ss.report_point:
                st.markdown(f'<div class="check">{ui.icon("pin", 16)}<span>Pin dropped at '
                            f'{ss.report_point[0]:.5f}, {ss.report_point[1]:.5f}</span></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="sub">Click the map to drop a pin.</div>', unsafe_allow_html=True)
            up = st.file_uploader("Add a photo (optional)", type=["jpg", "jpeg", "png"], key=f"rep_photo_{ver}")
            rating = photo_card(up, "report")
            eff_kind = ss.report_kind or "Dark spot"
            if rating:  # the photo decides the type: a dim photo becomes a dark spot, a bright one a well-lit spot
                eff_kind = "Dark spot" if rating["score"] < 0.5 else "Well-lit spot"
                st.caption(f"Photo lighting: {rating['label']} (score {rating['score']:.2f}). "
                           f"This report will be saved as: {eff_kind}.")
            note = st.text_area("Additional details (optional)", key=f"rep_note_{ver}", max_chars=200,
                                placeholder="e.g. No street light, feels isolated at night...", height=90)
            c1, c2 = st.columns(2)
            if c1.button("Cancel", width="stretch"):
                ss.report_point = None
                ss.report_ver += 1
                st.rerun()
            if c2.button("Submit report", type="primary", width="stretch", disabled=not ss.report_point):
                kind = REPORT_KIND[eff_kind]
                n = sg.add_report(*ss.report_point, kind, note=note.strip() or ("photo" if rating else ""))
                ss.toast = f"Report added, {n} street segments re-rated."
                ss.report_point = None
                ss.report_ver += 1
                st.rerun()
        with st.container(border=True):
            st.markdown(ui.card_title(f"Recent reports ({len(sg.reports)})", "users"), unsafe_allow_html=True)
            if not sg.reports:
                st.markdown('<div class="sub">No reports yet. Reports change street ratings and routes immediately.</div>',
                            unsafe_allow_html=True)
            for r in reversed(sg.reports[-5:]):
                c = ui.RED if r["kind"] == "dark" else ui.ACCENT
                txt = "Dark spot" if r["kind"] == "dark" else "Well-lit spot"
                extra = f' <span class="t">· {r["note"]}</span>' if r.get("note") and r["note"] != "photo" else ""
                st.markdown(f'<div class="rrow"><span class="dot" style="background:{c}"></span><span>{txt}{extra}</span></div>',
                            unsafe_allow_html=True)
            if sg.reports and st.button("Clear all reports"):
                sg.clear_reports()
                st.rerun()
    with M:
        m = base_map()
        add_reports(m)
        if ss.report_point:
            c = ui.RED if eff_kind == "Dark spot" else ui.ACCENT
            folium.CircleMarker(ss.report_point, radius=9, color="#fff", weight=2, fill=True, fill_color=c,
                                fill_opacity=1, tooltip="New report").add_to(m)
        out = st_folium(m, height=700, use_container_width=True, returned_objects=["last_clicked"], key="map_reports")
        pt = new_click(out, "reports")
        if pt:
            if in_area(pt):
                ss.report_point = pt
            else:
                ss.toast = "That spot is outside the mapped area."
            st.rerun()


def page_ai():
    L, R = st.columns(2, gap="medium")
    with L:
        with st.container(border=True, height="stretch"):
            st.markdown(ui.card_title("AI lighting analysis (CLIP)", "image"), unsafe_allow_html=True)
            st.markdown('<div class="sub">Upload a night photo of a street and a vision model (CLIP) will estimate '
                        'the lighting quality.</div>', unsafe_allow_html=True)
            up = st.file_uploader("Night street photo", type=["jpg", "jpeg", "png"], key="ai_photo",
                                  label_visibility="collapsed")
            rating = photo_card(up, "ai")
            if not up:
                st.markdown(
                    '<div class="lbl" style="margin-top:.8rem">How it works</div>'
                    + ui.check("The photo is compared with three descriptions: a brightly lit street, a dimly lit "
                               "street and a very dark street.")
                    + ui.check("CLIP scores how well the photo matches each one. No training data is needed.")
                    + ui.check("The lighting score is the probability-weighted average, from 0 (dark) to 1 (bright)."),
                    unsafe_allow_html=True)
    with R:
        with st.container(border=True, height="stretch"):
            st.markdown(ui.card_title("Analysis result", "bulb"), unsafe_allow_html=True)
            if not rating:
                st.markdown('<div class="sub">Upload a photo to see the lighting rating, the model confidence and '
                            'the probability of each class.</div>', unsafe_allow_html=True)
            else:
                col = {"High": ui.ACCENT, "Moderate": ui.AMBER, "Low": ui.RED}[rating["label"]]
                conf = f'<span class="conf">Confidence: {rating["confidence"]:.2f}</span>' if rating["confidence"] else ""
                st.markdown(
                    f'<div class="sub">Lighting rated</div><div style="display:flex;justify-content:space-between;'
                    f'align-items:center"><div class="big" style="color:{col}">{rating["label"]}</div>{conf}</div>'
                    f'<div class="scale"><i style="left:{rating["score"] * 100:.0f}%;background:{col}"></i></div>'
                    '<div class="scalelbl"><span>Low</span><span>Moderate</span><span>High</span></div>'
                    f'<div class="sub" style="margin-top:.4rem">Lighting score {rating["score"]:.2f} (0 to 1)</div>',
                    unsafe_allow_html=True)
                if rating["probs"]:
                    cols = [ui.RED, ui.AMBER, ui.ACCENT][::-1]
                    rows = "".join(
                        f'<div class="rrow"><span class="dot" style="background:{c}"></span><span>{n}</span>'
                        f'<span class="t" style="margin-left:auto">{p * 100:.0f}%</span></div>'
                        for (n, p), c in zip(rating["probs"].items(), cols))
                    st.markdown('<div class="lbl" style="margin-top:1rem">Model insights</div>' + rows,
                                unsafe_allow_html=True)
                st.caption(f"Method: {rating['method']}")
            st.markdown('<div class="lbl" style="margin-top:1rem">Use it on the map</div>'
                        '<div class="sub">To place a photo on the map, attach it to a report. A dim photo becomes a dark spot and a '
                        'bright one a well-lit spot, the streets nearby are re-rated and routes update.</div>', unsafe_allow_html=True)
            st.button("Go to Reports", on_click=go, args=("Reports",))


def page_data():
    n = len(sg.edges)
    tiles = [(f"{n:,}", "street segments analysed"),
             (f"{100 * sg.lit_known.mean():.0f}%", "have a lighting tag in OpenStreetMap"),
             (f"{len(sg.venues)}", "venues counted (shops, cafes, services)"),
             (f"{len(sg.reports)}", "user reports")]
    ui.stat_grid(tiles)
    L, R = st.columns([1.3, 1], gap="medium")
    with L:
        with st.container(border=True):
            st.markdown(ui.card_title("Street ratings across northern Nicosia", "shield"), unsafe_allow_html=True)
            st.markdown('<div class="sub">Number of street segments per rating band, before user reports.</div>',
                        unsafe_allow_html=True)
            counts, _ = np.histogram(sg.base * 100, bins=range(0, 101, 10))
            df = pd.DataFrame({"segments": counts}, index=[f"{i}-{i + 10}" for i in range(0, 100, 10)])
            st.bar_chart(df, color=ui.ACCENT, height=260)
    with R:
        with st.container(border=True):
            st.markdown(ui.card_title("How ratings work", "bulb"), unsafe_allow_html=True)
            rows = [("sun", "Lighting", "light"), ("road", "Street type", "road"), ("store", "Nearby venues", "poi"),
                    ("home", "Surroundings", "env")]
            st.markdown(
                "".join(f'<div class="brow" style="grid-template-columns:118px 1fr 40px">'
                        f'<div class="n">{ui.icon(ic, 16)}{name}</div><div class="track"><i style="width:'
                        f'{100 * WEIGHTS[k]:.0f}%"></i></div><div class="v"><b>{100 * WEIGHTS[k]:.0f}%</b></div></div>'
                        for ic, name, k in rows)
                + '<div class="sub" style="margin-top:.6rem">Where OpenStreetMap has no lighting tag, lighting is '
                  'estimated from street type, nearby lamps and lit neighbouring streets. For surroundings: '
                  f'{(sg.n_buildings >= 6).mean() * 100:.0f}% of street segments here are lined with '
                  f'buildings and {sg.isolated.mean() * 100:.0f}% run next to empty land. User reports and photo ratings '
                  'then move the score, but one street can only move so far.</div>',
                unsafe_allow_html=True)
    fb = load_feedback()
    with st.container(border=True):
        st.markdown(ui.card_title("Do the ratings match how routes feel?", "check"), unsafe_allow_html=True)
        if len(fb) < 3:
            st.markdown(f'<div class="sub">{len(fb)} answer(s) so far. After a walk, people answer "Did this route '
                        'feel safe?" on the Route Planner. With enough answers this card compares the ratings of '
                        'routes that felt safe with those that did not: if the ratings are right, the first group '
                        'should score clearly higher.</div>', unsafe_allow_html=True)
        else:
            yes = [x["rating"] for x in fb if x["felt_safe"]]
            no = [x["rating"] for x in fb if not x["felt_safe"]]
            avg = lambda v: f"{sum(v) / len(v):.0f}" if v else "-"
            c1, c2, c3 = st.columns(3)
            c1.markdown(f'<div class="stat"><b>{len(fb)}</b><span>answers collected</span></div>',
                        unsafe_allow_html=True)
            c2.markdown(f'<div class="stat"><b>{avg(yes)}</b><span>average rating, felt safe ({len(yes)})</span>'
                        '</div>', unsafe_allow_html=True)
            c3.markdown(f'<div class="stat"><b>{avg(no)}</b><span>average rating, did not ({len(no)})</span>'
                        '</div>', unsafe_allow_html=True)
            st.markdown('<div class="sub" style="margin-top:.5rem">A clear gap between the two averages means the '
                        'ratings agree with people\'s experience. A small sample proves nothing yet.</div>',
                        unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(ui.card_title("Limits you should know about", "alert"), unsafe_allow_html=True)
        st.markdown(
            ui.check("No crime data is used. Ratings describe <b>perceived</b> safety and are not a guarantee.", True)
            + ui.check("OpenStreetMap lighting data is incomplete, so many ratings are estimates. Each route shows "
                       "a data confidence level for this reason.", True)
            + ui.check("A lit, busy street can still be unsafe. The factors are proxies from safety research, "
                       "checked against what users answer after a walk.", True)
            + ui.check("A single report cannot blacklist an area: its effect on a street is capped.")
            + ui.check("Coverage: northern Nicosia, north of the buffer zone."), unsafe_allow_html=True)


# Streamlit reuses children at the same layout position during a rerun. Give
# each view a fixed position and clear inactive views before drawing any body.
for name in PAGES:
    if name == page:
        body = st.container(key="view_" + name.lower().replace(" ", "_"))
    else:
        st.empty()

with body:
    {"Home": page_home, "Route Planner": page_planner, "Reports": page_reports,
     "AI Analysis": page_ai, "Safety Data": page_data, "Project": lambda: page_project(sg),
     "Pricing": pricing.page}[page]()
