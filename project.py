"""The "Project" page: problem, solution, market research, value, scale and deployment.

Figures that come from outside sources are linked to them. Figures about SafePath itself are
computed from the live street graph, so they stay correct if the data changes.
"""
import streamlit as st

import ui

ORTAKOY, GONYELI = (35.20065, 33.33871), (35.20496, 33.3171)


def _card(title, icon, body):
    with st.container(border=True):
        st.markdown(ui.card_title(title, icon) + body, unsafe_allow_html=True)


def _src(text, url):
    return f'<a class="src" href="{url}" target="_blank">{text}</a>'


# ------------------------------------------------------------------ problem and solution
def _problem(sg):
    lit = 100 * sg.lit_known.mean()
    L, R = st.columns(2, gap="medium")
    with L:
        _card("The problem", "alert",
              '<div class="sub">People in northern Nicosia often walk home after dark: from work, from the bus '
              'terminal, from a night out. Map apps pick the <b>shortest or fastest</b> route. They do not tell you whether '
              'a street is lit, empty or next to open shops.</div>'
              + ui.check("Fear of walking at night is common. In a UK survey, 49% of women and 15% of men felt "
                         "unsafe walking alone after dark on a quiet street near home. "
                         + _src("ONS, 2021", "https://www.ons.gov.uk/peoplepopulationandcommunity/crimeandjustice/"
                                "bulletins/perceptionsofpersonalsafetyandexperiencesofharassmentgreatbritain/"
                                "2to27june2021"), True)
              + ui.check(f"The data is missing. Only <b>{lit:.0f}%</b> of street segments here have lighting data in "
                         "OpenStreetMap, and there is no public street-level crime data for the north.", True)
              + ui.check("Incidents do happen on foot. In July 2024 a 21-year-old was assaulted and robbed "
                         "while walking on Dr. Burhan Nalbantoğlu Street at about 05:30. "
                         + _src("Kıbrıs Postası", "https://kibrispostasi.com/c140-DAILY_NEWS/n526150-two-suspects-"
                                "arrested-for-assaulting-and-robbing-young-man-in-gonyeli"), True))
    with R:
        _card("Our solution", "shield",
              '<div class="sub">SafePath plans a walking route that is <b>rated safer</b>, shows it next to the '
              'shortest route and says what the difference costs in metres and minutes.</div>'
              + ui.check("Every street segment gets a 0-100 rating from lighting, street type, nearby open "
                         "places (shops, cafes, pharmacies) and its surroundings (buildings, empty land, dead ends).")
              + ui.check("Where lighting data is missing it is estimated, and users fill the gaps with reports.")
              + ui.check("A vision model (CLIP) rates a night photo of a street, so a report can carry evidence.")
              + ui.check("A language model (Qwen 2.5, run locally) understands requests like \"Lemar to Near East, "
                         "it's late\" and explains each route in plain words.")
              + ui.check("It needs no crime data, so it works in places like northern Nicosia where that data "
                         "is not public."))
        _card("Problem → solution in one line", "route",
              '<div class="sub" style="font-size:.95rem;color:var(--text)">"I do not know which way home is '
              'safe at night" → <b>"Here are two routes, this one is 130 m longer but stays on lit, busy '
              'streets."</b></div>')


# ------------------------------------------------------------------ market research
COMPETITORS = [
    ("Google Maps", "Routes by time and distance. A street-lighting layer was found in beta code in 2019.",
     "Traffic, places", "Worldwide", "Fastest only",
     "We found no sign that the lighting layer was ever released.",
     "https://9to5google.com/2019/12/06/google-maps-light-streets-layer/"),
    ("Safrom", "City safety scores (0-100) from country-level indicators. Says it is not a crime map.",
     "Country indices, disaster alerts", "Large cities", "No",
     "City-level score: it cannot tell you which street to take.", "https://safrom.app/city/istanbul"),
    ("Safetipin", "Neighbourhood safety scores from on-site audits of 9 factors and user opinions.",
     "Audits, user reports", "Based in India", "Yes",
     "Needs audit teams in each city. We found no coverage of Cyprus.",
     "https://safetyscore.safetipin.com/apps/cityApp"),
    ("Safest Way (UCL)", "Fastest, safest or balanced walking route for London.",
     "Street lighting, CCTV, violent crime", "London", "Yes",
     "Depends on open crime and CCTV data that northern Cyprus does not publish.",
     "https://www.ucl.ac.uk/news/2025/dec/comment-whats-safest-way-walk-home-night-weve-created-ai-powered-app-shows-you"),
    ("Coolight", "Night-safety app: community reports, lighting layer, safe route planner.",
     "User reports", "Toronto (prototype)", "Yes",
     "A research prototype (2025), not a released app.", "https://arxiv.org/html/2503.20888v1"),
    ("GeoSure", "Neighbourhood safety scores for travellers.", "Data sources and user experiences",
     "Worldwide", "No", "Area scores, no walking routes.", "https://apps.apple.com/us/app/geosure/id811335043"),
    ("bSafe", "Personal safety: SOS button, live streaming to trusted contacts.", "Your phone",
     "Worldwide", "No", "Helps after something happens, does not help you choose a street.",
     "https://www.coventry.gov.uk/community-living/personal-safety-women-coventry-practical-tips-local-help-smart-tools/5"),
]


def _market():
    rows = "".join(
        f'<tr><td><b>{n}</b><div class="t">{_src("source", u)}</div></td><td>{w}</td><td>{d}</td><td>{c}</td>'
        f'<td>{r}</td><td class="gap">{g}</td></tr>' for n, w, d, c, r, g, u in COMPETITORS)
    _card("Who already works on this problem?", "users",
          '<div class="sub">Products and projects we found that help people walk safely, and what each one leaves '
          'open. Based on their own pages and app listings, not on testing every app.</div>'
          '<div class="mt"><table><thead><tr><th>Product</th><th>What it does</th><th>Data it uses</th>'
          '<th>Where</th><th>Walking routes</th><th>What is missing</th></tr></thead>'
          f'<tbody>{rows}</tbody></table></div>')
    L, R = st.columns(2, gap="medium")
    with L:
        _card("Did they solve it?", "check",
              ui.check("<b>Partly.</b> Route planners that use lighting exist, but they work in big cities with "
                       "open crime, CCTV or audit data (London, Toronto, Indian cities).")
              + ui.check("Score apps (Safrom, GeoSure) rate a whole city or area. They do not plan a walk.", True)
              + ui.check("Emergency apps (bSafe) act after something goes wrong, not before.", True)
              + ui.check("Even the best of them only measure a proxy. A lit, busy road can still be unsafe.", True))
    with R:
        _card("The gap SafePath fills", "pin",
              ui.check("<b>Small cities without open data.</b> SafePath needs only OpenStreetMap, which exists "
                       "everywhere, plus reports from users.")
              + ui.check("<b>Northern Nicosia is not covered</b> by any route planner we found.")
              + ui.check("<b>Missing lighting data is filled</b> by an estimate, by reports and by an AI photo "
                         "check, instead of being ignored.")
              + ui.check("<b>The trade-off is visible:</b> safest and shortest are shown side by side, with the "
                         "extra metres and the score gain."))


# ------------------------------------------------------------------ value
def _value(sg):
    r = sg.route(*ORTAKOY, *GONYELI, 0.5)
    a, b = r["shortest"], r["safest"]
    extra = b["meters"] - a["meters"]
    st.markdown(
        '<div class="vp">"For anyone walking home after dark in northern Nicosia, SafePath shows a route that '
        'stays on lit, busy streets and tells you exactly what it costs in extra minutes."</div>',
        unsafe_allow_html=True)
    tiles = [(f"+{extra} m", f"extra walk, Ortaköy to Gönyeli ({100 * extra / a['meters']:.0f}% longer)"),
             (f"{a['rating']} → {b['rating']}", "route rating, shortest vs safest"),
             ("< 0.1 s", "to plan both routes on a laptop"),
             ("0", "accounts or crime data needed")]
    for col, (v, t) in zip(st.columns(4, gap="medium"), tiles):
        with col, st.container(border=True):
            st.markdown(f'<div class="stat"><b>{v}</b><span>{t}</span></div>', unsafe_allow_html=True)
    who = [("route", "People walking", "Choose a route in seconds, see why it is rated safer, report dark spots in "
                                       "two taps."),
           ("users", "Family and friends", "Know the route someone takes home. Live route sharing is next on the "
                                           "roadmap."),
           ("shield", "Businesses and campuses", "Recommend routes from offices, campuses and bus stops to staff and "
                                                 "visitors. See where people report dark spots."),
           ("bulb", "Municipality", "Dark-spot reports become a list of street lamps to fix, placed on a map.")]
    cols = st.columns(4, gap="medium")
    for col, (ic, title, text) in zip(cols, who):
        with col, st.container(border=True):
            st.markdown(f'<div class="feat"><div class="ic">{ui.icon(ic, 22)}</div><div><b>{title}</b>'
                        f'<div class="sub">{text}</div></div></div>', unsafe_allow_html=True)
    _card("Why it is worth using over a normal map app", "check",
          ui.check("The cost of safety is small and visible: usually a few minutes for a much better rated route.")
          + ui.check("It gets better as people use it: every report re-rates the streets around it at once.")
          + ui.check("It is honest about its limits: ratings show perceived safety, and estimated data is marked."))


# ------------------------------------------------------------------ is it really safer?
EVIDENCE = [
    ("sun", "Lighting", "40%", "Lit streets have less crime and less fear after dark.",
     "A review of 13 studies found that better street lighting significantly reduced crime. "
     + _src("Welsh & Farrington, 2008", "https://doi.org/10.4073/csr.2008.13")),
    ("road", "Street type", "20%", "Main and residential streets have traffic and people. Footpaths and tracks are "
                                   "often empty.", "Natural surveillance, a core idea of CPTED (crime prevention "
                                                   "through environmental design)."),
    ("store", "Nearby venues", "25%", "Open shops, cafes and pharmacies mean people around and a place to ask for "
                                      "help.", "\"Eyes on the street\": Jane Jacobs, <i>The Death and Life of Great "
                                               "American Cities</i>, 1961."),
    ("home", "Surroundings", "15%", "Buildings along a street mean someone could see you. Empty land, parks at "
                                    "night and dead ends do not, and a dead end has no way out.",
     "81% of women in a UK survey felt unsafe in parks after dark. "
     + _src("ONS, 2021", "https://www.ons.gov.uk/peoplepopulationandcommunity/crimeandjustice/bulletins/"
            "perceptionsofpersonalsafetyandexperiencesofharassmentgreatbritain/2to27june2021")),
]


def _evidence(sg):
    rows = "".join(f'<tr><td><b>{ui.icon(ic, 15)} {n}</b></td><td>{w}</td><td>{why}</td><td>{src}</td></tr>'
                   for ic, n, w, why, src in EVIDENCE)
    _card("What each part of the rating stands for", "shield",
          '<div class="sub">We cannot measure safety directly: there is no street-level crime data here. So the '
          'rating combines signals that safety research links to crime and to feeling safe.</div>'
          '<div class="mt"><table><thead><tr><th>Factor</th><th>Weight</th><th>Why it matters</th>'
          f'<th>Evidence</th></tr></thead><tbody>{rows}</tbody></table></div>')
    r = sg.route(*ORTAKOY, *GONYELI, 0.5)
    a, b = r["shortest"], r["safest"]
    L, R = st.columns(2, gap="medium")
    with L:
        _card("How we keep the rating honest", "check",
              ui.check("<b>Data confidence on every route:</b> how much rests on measured data instead of "
                       f"estimates. Ortaköy to Gönyeli: {a['pct_measured']}% on the shortest route, "
                       f"{b['pct_measured']}% on the safest.")
              + ui.check("<b>\"Did this route feel safe?\"</b> after a walk. The answers are compared with the "
                         "ratings on the Safety Data page, so we can see whether the ratings are right.")
              + ui.check("<b>Reports are capped:</b> one person cannot mark an area as unsafe on their own.")
              + ui.check("<b>The language model cannot change a route,</b> and any number it writes is checked."))
    with R:
        _card("What it still cannot see", "alert",
              ui.check("Actual crimes. A lit, busy road can still be unsafe: in July 2024 a 21-year-old was robbed on "
                       "Dr. Burhan Nalbantoğlu Street, a main road.", True)
              + ui.check(f"Exact opening hours: we have them for 18 of {len(sg.venues)} venues. The rest use typical "
                         "hours for their type, taken from those 18 where possible.", True)
              + ui.check("Next step: incident data from the police or university security.", True))
    night = sg.route(*ORTAKOY, *GONYELI, 0.5, hour=23)["safest"]
    eve = sg.route(*ORTAKOY, *GONYELI, 0.5, hour=18)["safest"]
    _card("What changed in this version", "spark",
          ui.check(f"<b>Ratings depend on the time.</b> Venues count only while open, and lighting only after "
                   f"sunset (calculated for each day). Ortaköy to Gönyeli at 18:00: {eve['n_venues']} open venues "
                   f"near the safest route, rating {eve['rating']}. At 23:00: {night['n_venues']} open, rating "
                   f"{night['rating']}.") +
          ui.check(f"New <b>Surroundings</b> factor from {len(sg.n_buildings):,} street segments checked against "
                   "17,305 buildings and 663 empty areas (fields, parks, building sites, military land).")
          + ui.check(f"Ortaköy to Gönyeli: the safest route now runs next to empty land for {b['pct_isolated']}% of "
                     f"its length, against {a['pct_isolated']}% for the shortest route."))


# ------------------------------------------------------------------ scale and deployment
def _box(title, text, hl=False):
    return f'<div class="ab{" hl" if hl else ""}"><b>{title}</b><span>{text}</span></div>'


def _scale(sg):
    _card("How it works today", "route",
          '<div class="arch">'
          + _box("OpenStreetMap", "streets, lamps, shops")
          + '<i>→</i>' + _box("prep.py", "download once, build the street graph")
          + '<i>→</i>' + _box("Rating engine", "score every segment, find routes", True)
          + '<i>→</i>' + _box("Web app", "Streamlit, works on phone and laptop")
          + '</div><div class="arch">'
          + _box("User reports", "pin + type + photo")
          + '<i>→</i>' + _box("CLIP model", "rates the photo's lighting")
          + '<i>→</i>' + _box("Re-rating", "streets within 45 m change at once", True)
          + '</div><div class="arch">'
          + _box("Typed request", "\"Lemar to Near East, it's late\"")
          + '<i>→</i>' + _box("Qwen 2.5 (3B)", "runs locally with Ollama, turns words into settings")
          + '<i>→</i>' + _box("Rating engine", "computes the routes, Qwen never picks them", True)
          + '<i>→</i>' + _box("Qwen explains", "every number is checked against the engine")
          + '</div>'
          + f'<div class="sub" style="margin-top:.6rem">Northern Nicosia today: {len(sg.edges):,} street segments, '
            'a 3.7 MB graph file, routes in under 0.1 s, about 0.15 s per photo once the model is loaded.</div>')
    L, R = st.columns(2, gap="medium")
    with L:
        _card("Deployment plan", "pin",
              '<div class="lbl">Step 1: pilot</div>'
              + ui.check("Put the app on a cloud host (for example Hugging Face Spaces) so anyone gets a link and "
                         "can add it to their phone's home screen.")
              + '<div class="lbl" style="margin-top:.5rem">Step 2: real users</div>'
              + ui.check("Move reports from a file to a database (PostgreSQL with PostGIS for map queries).")
              + ui.check("Split the engine into an API so a mobile app and the website use the same backend.")
              + ui.check("Refresh OpenStreetMap data every night.")
              + '<div class="lbl" style="margin-top:.5rem">Step 3: more cities</div>'
              + ui.check("Girne, Gazimağusa, then any city: prep.py only needs a map rectangle."))
    with R:
        _card("What changes at scale, and how we handle it", "alert",
              ui.check("<b>More cities:</b> each city is its own small graph, so cities do not slow each other "
                       "down.")
              + ui.check("<b>More users:</b> routing is fast and needs no GPU, so several copies of the API can run "
                         "behind a load balancer.")
              + ui.check("<b>The photo model:</b> the first photo takes about 40 s while the model loads, so on a "
                         "server it is loaded once at start-up.", True)
              + ui.check("<b>The language model:</b> Qwen runs on the same machine, about 0.5 s per request. On a "
                         "server it needs about 2 GB of memory, or it can be swapped for a hosted model.")
              + ui.check("<b>Fake or spam reports:</b> each street's change is already capped. Next: rate limits "
                         "and a confidence score for each reporter.", True)
              + ui.check("<b>Privacy:</b> no accounts, and only the report location is stored, never the route a "
                         "person walks."))


def page_project(sg):
    tabs = st.tabs(["Problem → Solution", "Market research", "Value", "Is it really safer?", "Scale & deployment"])
    with tabs[0]:
        _problem(sg)
    with tabs[1]:
        _market()
    with tabs[2]:
        _value(sg)
    with tabs[3]:
        _evidence(sg)
    with tabs[4]:
        _scale(sg)
