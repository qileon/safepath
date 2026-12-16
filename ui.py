"""SafePath UI kit: dark theme CSS and small HTML helpers."""
import streamlit as st

ACCENT, AMBER, RED = "#34E3A0", "#F4B93E", "#F0605D"
MUTED = "#8CA79B"

CSS = """
<style>
:root{
  --bg:#07120E; --panel:#0E1F19; --panel2:#12281F; --line:#1E3A2F; --text:#E9F4EF; --muted:#8CA79B;
  --accent:#34E3A0; --accent-d:#0D5A41; --amber:#F4B93E; --red:#F0605D;
  --radius:14px; --control:10px; --pad:1rem; --gap:1rem;
  --selected:rgba(52,227,160,.10); --focus:rgba(52,227,160,.55);
}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stSidebar"],
[data-testid="collapsedControl"], [data-testid="stToolbar"]{display:none !important;}
.stApp{background:radial-gradient(1100px 480px at 6% -8%, rgba(52,227,160,.13), transparent 60%),
       radial-gradient(900px 420px at 100% 0%, rgba(52,227,160,.06), transparent 60%), var(--bg);}
.block-container{padding:1.25rem clamp(1rem, 2.5vw, 2.5rem) 2rem; max-width:1560px;}
html, body, .stApp{font-family:"Segoe UI",system-ui,-apple-system,Roboto,"Helvetica Neue",sans-serif;}
.stVerticalBlock{gap:var(--gap);}
.stHorizontalBlock{gap:var(--gap);}
/* Streamlit offsets the last paragraph. Our HTML blocks have no paragraph margin to cancel. */
.stMarkdown [data-testid="stMarkdownContainer"]{margin-bottom:0;}
h1,h2,h3{color:var(--text);}

/* cards */
.stVerticalBlock:has(> .stElementContainer:first-child :is(.ctitle,.feat)), .stats .stat{
  background:var(--panel); border:1px solid var(--line); border-radius:var(--radius);
  padding:var(--pad); gap:.65rem; box-shadow:0 4px 14px rgba(0,0,0,.12);}
.ctitle{font-size:1.04rem; line-height:1.35; font-weight:700; display:flex; align-items:center; gap:.5rem;}
.ctitle svg{flex:none; color:var(--accent);}
.sub{color:var(--muted); font-size:.88rem; line-height:1.5;}
.lbl{font-size:.7rem; letter-spacing:.09em; text-transform:uppercase; color:var(--muted); font-weight:600; margin-top:.2rem;}
.ctitle + :is(.sub,.check){margin-top:.55rem;}

/* brand and navigation */
.brand{display:flex; align-items:center; gap:.7rem;}
.brand svg{flex:none;}
.brand b{font-size:1.9rem; line-height:1.2; letter-spacing:-.02em; font-weight:800; color:var(--text);}
.brand .tag{color:var(--muted); font-size:.88rem; border-left:1px solid var(--line); padding-left:.9rem; margin-left:.2rem; line-height:1.3;}
.stHorizontalBlock:has(.brand){padding-bottom:1rem; border-bottom:1px solid var(--line);}
.stButtonGroup [role="radiogroup"]{gap:.35rem; padding:0; margin:0; overflow:visible; mask-image:none;}
.stButtonGroup button[data-variant]{margin:0; min-width:0; height:40px; border-radius:var(--control);
  background:var(--panel2); border:1px solid var(--line); color:var(--muted); padding:0 .6rem;}
.st-key-page [role="radiogroup"]{justify-content:flex-end; gap:.25rem;}
.st-key-page button[data-variant]{flex:0 0 auto; border-color:transparent; background:transparent;
  padding:0 clamp(.55rem,1.15vw,1.25rem); border-radius:999px;}
.stButtonGroup button[data-variant]:hover{background:rgba(52,227,160,.05); color:var(--text);}
.stButtonGroup button[data-variant][aria-checked="true"]{
  background:var(--selected); color:var(--accent); border-color:var(--focus);}
.stButtonGroup button p, .stButton button p{color:inherit; font-weight:600;}
:is(.st-key-report_kind,.st-key-click_target) [role="radiogroup"]{
  display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); width:100%;}

/* buttons and fields */
.stButton > button, .stDownloadButton > button{border-radius:var(--control); border:1px solid var(--line);
  background:var(--panel2); color:var(--text); padding:.4rem .8rem;}
.stButton > button:enabled:hover, .stDownloadButton > button:enabled:hover{border-color:var(--focus); color:var(--accent);}
.stButton > button[kind="primary"]{background:var(--accent); color:#06231A; border-color:var(--accent);}
.stButton > button[kind="primary"]:enabled:hover{background:#5DEBB4; color:#06231A;}
.stButton > button:disabled{opacity:.5;}
.stSelectbox [role="group"], [data-testid="stTextInputRootElement"], .stTextArea textarea{
  background:var(--panel2); border-color:#295040; border-radius:var(--control);}
.stSelectbox [role="group"]:focus-within, [data-testid="stTextInputRootElement"]:focus-within,
.stTextArea textarea:focus{border-color:var(--accent); box-shadow:0 0 0 3px var(--selected);}
[data-testid="stFileUploader"] section{background:var(--panel2); border:1px dashed #396652; border-radius:var(--control);}
[data-testid="stWidgetLabel"] p{color:var(--muted); font-size:.82rem;}
[data-testid="stImage"] img{max-height:300px; object-fit:contain; border-radius:var(--control); background:#050d0a;}

/* planner */
.st-key-view_route_planner{--gap:.85rem; --pad:.9rem;}
.st-key-view_route_planner .stVerticalBlock:has(> .stElementContainer .ctitle){gap:.5rem;}
.st-key-view_route_planner [data-testid="stWidgetLabel"]{min-height:0; margin-bottom:.2rem;}
:is(.st-key-view_route_planner,.st-key-view_reports) .stHorizontalBlock .stHorizontalBlock{
  display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.55rem;}
:is(.st-key-view_route_planner,.st-key-view_reports) .stColumn{width:100%; min-width:0;}
:is(.st-key-view_route_planner,.st-key-view_reports) > [data-testid="stLayoutWrapper"] > .stHorizontalBlock{
  display:grid; grid-template-columns:minmax(0,1fr);}
:is(.st-key-ex0,.st-key-ex1) button{color:#B9CEC5; padding:.35rem .7rem;}
:is(.st-key-ex0,.st-key-ex1) button > div{justify-content:flex-start;}
:is(.st-key-ex0,.st-key-ex1) button p{font-size:.85rem; font-weight:400; line-height:1.35; text-align:left;}
:is(.st-key-ex0,.st-key-ex1) strong{color:var(--text);}
iframe[title="streamlit_folium.st_folium"]{display:block; border-radius:var(--radius); outline:1px solid var(--line); outline-offset:-1px;}
@media (min-width:761px){
  .st-key-view_reports > [data-testid="stLayoutWrapper"] > .stHorizontalBlock{
    grid-template-columns:minmax(310px,1.15fr) minmax(0,2.6fr);}
  .st-key-view_route_planner > [data-testid="stLayoutWrapper"] > .stHorizontalBlock{
    grid-template-columns:minmax(310px,1fr) minmax(0,2fr) minmax(290px,1fr);}
  /* Let the top of the 690px map scroll past on short screens so the bottom stays reachable. */
  .st-key-view_route_planner .stColumn:has(iframe){
    position:sticky; top:min(1rem,calc(100dvh - 690px - 1rem)); align-self:start;}
}
@media (min-width:761px) and (max-width:1020px){
  .st-key-view_route_planner > [data-testid="stLayoutWrapper"] > .stHorizontalBlock{
    grid-template-columns:310px minmax(0,1fr);}
  .st-key-view_route_planner .stColumn:has(iframe){grid-area:1 / 2 / 3;}
  .st-key-view_project .stHorizontalBlock:has(.feat){display:grid; grid-template-columns:repeat(2,minmax(0,1fr));}
  .st-key-view_project .stColumn:has(.feat){width:100%; min-width:0;}
}
/* route option cards (radio) */
.st-key-route_pick [role="radiogroup"]{gap:.5rem; flex-direction:column;}
.st-key-route_pick [role="radiogroup"] > div{width:100%;}
.st-key-route_pick [data-testid="stRadioOption"]{width:100%; border:1px solid var(--line); background:var(--panel2);
  border-radius:var(--control); padding:.55rem .75rem; cursor:pointer; margin:0;}
.st-key-route_pick label p{margin:0; line-height:1.4; font-size:.88rem; color:var(--muted);}
.st-key-route_pick label p strong{color:var(--text); font-size:.98rem;}
.st-key-route_pick label:has(input:checked){border-color:var(--accent); background:rgba(52,227,160,.10);
  box-shadow:0 0 0 1px rgba(52,227,160,.35) inset;}

/* score ring + bars */
.ringwrap{display:flex; gap:1rem; align-items:center; margin:.2rem 0 .6rem;}
.ring{--p:80; --c:var(--accent); width:112px; height:112px; border-radius:50%; flex:none; display:grid; place-items:center;
  background:conic-gradient(var(--c) calc(var(--p)*1%), #1B3128 0); box-shadow:0 0 24px color-mix(in srgb, var(--c) 28%, transparent);}
.ring > div{width:86px; height:86px; border-radius:50%; background:var(--panel); display:flex; flex-direction:column;
  align-items:center; justify-content:center; line-height:1;}
.ring b{font-size:2.1rem; font-weight:800; color:var(--text);}
.ring span{font-size:.72rem; color:var(--muted); margin-top:.15rem;}
.badge{display:inline-block; padding:.18rem .65rem; border-radius:999px; font-size:.78rem; font-weight:700;
  background:color-mix(in srgb, var(--c) 18%, transparent); color:var(--c); border:1px solid color-mix(in srgb, var(--c) 45%, transparent);}
.brow{display:grid; grid-template-columns:118px 1fr 64px; align-items:center; gap:.6rem; margin:.5rem 0; font-size:.85rem;}
.brow .n{display:flex; align-items:center; gap:.45rem; color:var(--text);}
.brow .n svg{color:var(--muted); flex:none;}
.track{height:7px; background:#1B3128; border-radius:99px; overflow:hidden;}
.track i{display:block; height:100%; background:var(--accent); border-radius:99px;}
.brow .v{text-align:right; color:var(--muted); font-variant-numeric:tabular-nums;}
.brow .v b{color:var(--text);}
.check{display:flex; gap:.55rem; align-items:flex-start; font-size:.86rem; color:var(--text); margin:.38rem 0; line-height:1.35;}
.check svg{flex:none; margin-top:.1rem; color:var(--accent);}
.check.warn svg{color:var(--amber);}

/* home */
.st-key-view_home .stHorizontalBlock .stHorizontalBlock{max-width:23rem;}
.hero{padding:.75rem 0 .4rem;}
.pill{display:inline-flex; align-items:center; gap:.5rem; padding:.35rem .8rem; border:1px solid var(--line);
  background:rgba(14,31,25,.8); border-radius:999px; color:var(--text); font-size:.82rem;}
.pill svg{color:var(--accent);}
.hero h1{font-size:clamp(2.4rem,5.15vw,4.1rem); line-height:1.02; font-weight:800; letter-spacing:-.03em; margin:1rem 0;}
.hero h1 em{color:var(--accent); font-style:normal;}
.hero p{color:#B9CEC5; font-size:1.05rem; line-height:1.55; max-width:34rem;}
.vis{background:linear-gradient(160deg,#0B1B16,#0A1511); border:1px solid var(--line); border-radius:18px; overflow:hidden; position:relative;}
.feat{display:flex; gap:.9rem; align-items:flex-start;}
.feat .ic{width:46px; height:46px; border-radius:12px; background:rgba(52,227,160,.12); color:var(--accent);
  display:grid; place-items:center; flex:none;}
.feat b{display:block; margin-bottom:.15rem;}

/* pricing */
.plan{display:flex; flex-direction:column; gap:.55rem;}
.plan .lbl{margin-top:0;}
.plan.on .lbl{color:var(--accent);}
.plan .price{display:flex; align-items:baseline; gap:.5rem; flex-wrap:wrap; margin-bottom:.35rem;}
.plan .price b{font-size:1.9rem; line-height:1.2; font-weight:800; letter-spacing:-.02em; color:var(--text);}
.plan.on .price b{color:var(--accent);}
.plan .price span{color:var(--muted); font-size:.85rem;}
.stLinkButton a{border-radius:var(--control); font-weight:600;}

/* stat tiles */
.stats{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:var(--gap);}
.stats .stat{display:flex; flex-direction:column; gap:.3rem; line-height:1.35;}
.stats b{font-variant-numeric:tabular-nums;}
.stat b{display:block; font-size:2rem; font-weight:800; letter-spacing:-.02em;}
.stat span{color:var(--muted); font-size:.82rem;}

/* analysis scale */
.scale{position:relative; height:8px; border-radius:99px; margin:1.1rem 0 .4rem;
  background:linear-gradient(90deg,#3A4A44 0%, #F4B93E 50%, #34E3A0 100%);}
.scale i{position:absolute; top:50%; width:16px; height:16px; border-radius:50%; background:#F4B93E; border:3px solid var(--panel);
  transform:translate(-50%,-50%); box-shadow:0 0 0 1px #fff3;}
.scalelbl{display:flex; justify-content:space-between; color:var(--muted); font-size:.78rem;}
.big{font-size:2.3rem; font-weight:800; letter-spacing:-.02em; line-height:1.1;}
.conf{display:inline-block; border:1px solid var(--line); border-radius:8px; padding:.2rem .6rem; font-size:.78rem; color:var(--muted);}
.rrow{display:flex; gap:.6rem; align-items:center; padding:.5rem 0; border-top:1px solid var(--line); font-size:.84rem;}
.rrow:first-of-type{border-top:0;}
.dot{width:10px; height:10px; border-radius:50%; flex:none;}
.rrow .t{color:var(--muted);}
/* project page */
a.src{color:var(--accent) !important; font-size:.78rem; text-decoration:none; border-bottom:1px dotted var(--accent);}
.mt{overflow-x:auto; margin-top:.6rem;}
.mt table{width:100%; border-collapse:collapse; font-size:.84rem;}
.mt th{text-align:left; color:var(--muted); font-weight:600; font-size:.72rem; letter-spacing:.06em; text-transform:uppercase;
  padding:.55rem .6rem; border-bottom:1px solid var(--line);}
.mt td{padding:.6rem; border-bottom:1px solid var(--line); vertical-align:top; color:var(--text); line-height:1.4;}
.mt td.gap{color:var(--amber);}
.mt tr:last-child td{border-bottom:0;}
.vp{font-size:1.25rem; line-height:1.45; font-weight:600; padding:1.1rem 1.3rem; margin-bottom:.2rem;
  border-left:3px solid var(--accent); background:rgba(52,227,160,.06); border-radius:0 12px 12px 0;}
.arch{display:flex; align-items:stretch; gap:.5rem; margin-top:.7rem; flex-wrap:wrap;}
.arch i{align-self:center; color:var(--muted); font-style:normal;}
.ab{flex:1 1 140px; background:var(--panel2); border:1px solid var(--line); border-radius:12px; padding:.6rem .75rem;}
.ab.hl{border-color:var(--accent); background:rgba(52,227,160,.08);}
.ab b{display:block; font-size:.9rem;}
.ab span{color:var(--muted); font-size:.78rem;}
.stTabs [role="tablist"]{gap:.5rem; flex-wrap:wrap; border:0;}
.stTabs [role="tab"]{background:var(--panel); border:1px solid var(--line); border-radius:var(--control); padding:.45rem .8rem;}
.stTabs [aria-selected="true"]{background:var(--selected); border-color:var(--focus); color:var(--accent);}
.stTabs .react-aria-SelectionIndicator{display:none;}

/* Narrow layouts */
@media (max-width:1000px){
  .stHorizontalBlock:has(.brand){display:grid; grid-template-columns:1fr; gap:.75rem; padding-bottom:.75rem;}
  .stHorizontalBlock:has(.brand) .stColumn{width:100%; min-width:0;}
  .st-key-page [role="radiogroup"]{justify-content:space-between;}
  .st-key-page button[data-variant]{flex:1 0 auto;}
}
@media (max-width:760px){
  :root{--gap:.8rem; --pad:.9rem;}
  .block-container{padding-top:1rem;}
  .hero{padding:.5rem 0 0;}
  .hero h1{font-size:clamp(2.2rem,10vw,3.5rem); padding:0;}
  .hero p{margin-bottom:0;}
  .stats{grid-template-columns:repeat(2,minmax(0,1fr)); gap:.65rem;}
  .stats .stat{padding:.8rem;}
  .stats .stat b{font-size:1.75rem;}
  .st-key-view_home .stHorizontalBlock .stHorizontalBlock{max-width:none;}
}
@media (max-width:600px){
  .brand{gap:.55rem;}
  .brand b{font-size:1.6rem;}
  .brand svg{width:27px; height:34px;}
  .brand .tag{font-size:.8rem; padding-left:.65rem; margin-left:0;}
  .st-key-page [role="radiogroup"]{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:.25rem;}
  .st-key-page button[data-variant]{width:100%; padding:0 .2rem; border-radius:var(--control);}
  .st-key-page button p{font-size:.85rem;}
}

/* Interaction feedback */
.st-key-route_pick label:hover, .stTabs [role="tab"]:hover{border-color:var(--focus);}
.stButton button:focus-visible, .stButtonGroup button:focus-visible, .stTabs [role="tab"]:focus-visible,
.st-key-route_pick label:has(input:focus-visible), a.src:focus-visible{
  outline:2px solid var(--accent); outline-offset:2px;}
.stButton button:enabled:active, .stButtonGroup button:active{filter:brightness(.9);}
@media (prefers-reduced-motion:no-preference){
  .stButton button, .stButtonGroup button, .st-key-route_pick label, .stTabs [role="tab"],
  .stSelectbox [role="group"], [data-testid="stTextInputRootElement"], .stTextArea textarea{
    transition:background-color .15s, border-color .15s, color .15s, box-shadow .15s, filter .12s;}
}
@media (prefers-reduced-motion:reduce){
  .stApp *, .stApp *::before, .stApp *::after{transition:none !important; scroll-behavior:auto !important;}
}
</style>
"""


def inject_css():
    st.html(CSS)


def stat_grid(tiles):
    cards = "".join(f'<div class="stat"><b>{value}</b><span>{label}</span></div>' for value, label in tiles)
    st.markdown(f'<div class="stats">{cards}</div>', unsafe_allow_html=True)


_ICONS = {
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "road": '<path d="M4 21L8.5 3M20 21L15.5 3M12 5v3M12 11v3M12 17v3"/>',
    "store": '<path d="M3 9l1.5-5h15L21 9M3 9v11h18V9M3 9a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0M9.5 20v-6h5v6"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    "pin": '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
    "check": '<path d="M20 6L9 17l-5-5"/>',
    "alert": '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01"/>',
    "route": '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>',
    "cap": '<path d="M22 10L12 5 2 10l10 5 10-5zM6 12v5c3 2.5 9 2.5 12 0v-5"/>',
    "bulb": '<path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.2 1 2V18h6v-1.3c0-.8.4-1.5 1-2A7 7 0 0 0 12 2z"/>',
    "home": '<path d="M3 10.5L12 3l9 7.5V21h-6v-6H9v6H3z"/>',
    "spark": '<path d="M12 3l1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4L12 3zM19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"/>',
}


def icon(name, size=18, color="currentColor"):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>')


def logo(size=40):
    return (f'<svg width="{size * 0.8:.0f}" height="{size}" viewBox="3.5 1.5 17 21" fill="none">'
            f'<path d="M12 1.5l8.5 3.2v6.6c0 5.2-3.5 9.6-8.5 11.2-5-1.6-8.5-6-8.5-11.2V4.7L12 1.5z" fill="{ACCENT}"/>'
            f'<path d="M12 6.2a3.6 3.6 0 0 0-3.6 3.6c0 2.7 3.6 6.2 3.6 6.2s3.6-3.5 3.6-6.2A3.6 3.6 0 0 0 12 6.2z" fill="#06231A"/>'
            f'<circle cx="12" cy="9.8" r="1.4" fill="{ACCENT}"/></svg>')


def confidence(pct):
    """How much of a route rests on measured data rather than estimates."""
    label, c = ("High", ACCENT) if pct >= 60 else (("Medium", AMBER) if pct >= 30 else ("Low", RED))
    return (f'<div class="conf" style="margin-top:.6rem;display:flex;justify-content:space-between">'
            f'<span>Data confidence</span><span><b style="color:{c}">{label}</b> · {pct}% measured</span></div>')


def card_title(text, icon_name=None):
    ic = icon(icon_name, 18) if icon_name else ""
    return f'<div class="ctitle">{ic}{text}</div>'


def rating_style(score):
    """(css color, badge text, description) for a 0-100 rating."""
    if score >= 70:
        return ACCENT, "High safety", "A well-lit route on busy streets with shops and services nearby."
    if score >= 50:
        return AMBER, "Moderate safety", "Mixed lighting. Some stretches are quiet or poorly lit, so stay on main streets where you can."
    return RED, "Low safety", "Mostly poorly lit and quiet streets. Consider the safest option or walking with someone."


def ring(score, color):
    return (f'<div class="ring" style="--p:{score}; --c:{color}"><div><b>{score}</b><span>/100</span></div></div>')


def bar(icon_name, label, value):
    """value: 0-100 or None (no data)."""
    if value is None:
        return (f'<div class="brow"><div class="n">{icon(icon_name, 16)}{label}</div>'
                f'<div class="track"></div><div class="v">none yet</div></div>')
    return (f'<div class="brow"><div class="n">{icon(icon_name, 16)}{label}</div>'
            f'<div class="track"><i style="width:{value}%"></i></div><div class="v"><b>{value}</b>/100</div></div>')


def check(text, warn=False):
    name = "alert" if warn else "check"
    return f'<div class="check {"warn" if warn else ""}">{icon(name, 16)}<span>{text}</span></div>'
