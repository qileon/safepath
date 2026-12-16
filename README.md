# SafePath - Nicosia

**Live demo:** https://safepath-nicosia.streamlit.app

**School project:** a walking-route web app that suggests a safer way home after dark in northern Nicosia.

A walking-route prototype for anyone who walks home after dark. It finds the **best-rated** route, not just
the shortest, using street lighting, street type, nearby venues, and user reports.

## Run

```powershell
pip install -r requirements.txt
```

```powershell
python -m streamlit run app.py
```

Optional, for the "Ask SafePath" box and the route explanations: install [Ollama](https://ollama.com) and run
`ollama pull qwen2.5:3b-instruct`. Without it the app uses simple rules instead. The CLIP model (about 600 MB) is
downloaded from Hugging Face the first time a photo is analysed.

Open `http://localhost:8501`. The street data is already in `data/graph.pkl`, so it works offline except for the
map tiles. To refresh the data: `python prep.py`.

## How ratings work

Every street segment gets a 0–100 rating:

| Input | Weight | Source |
|---|---|---|
| Lighting | 40% | OpenStreetMap `lit` tag. If missing: street type + nearby lamps + lit neighbouring streets |
| Street type | 20% | main road, residential street, isolated footpath |
| Nearby venues | 25% | pharmacies, shops, cafes, fuel stations and police within 150 m |
| Surroundings | 15% | buildings within 50 m ("eyes on the street"), empty land / parks / building sites, dead ends (`surroundings.py`) |
| User reports | ± | "dark" −0.25, "well lit" +0.10 per report, capped at −0.5 / +0.2 per street |

Route cost is `length × (1 + k × (1 − score))`. `k` comes from the **Safety priority** slider
(Low = 0.1, Medium = 0.3, High = 0.5, Maximum = 1.5; the shortest route uses 0). Routes only change in this small range,
because the ratings are far apart.

Ratings depend on the **walking time** (`timeofday.py`): venues count only while open (OpenStreetMap opening hours
for 18 venues, typical hours by venue type for the rest), and lighting only counts after sunset, which is calculated
for the day. The same street rates differently at 18:00 and at 02:00.

Every route also shows a **data confidence** level: the share of its length with measured lighting data or a user
report, instead of an estimate. After a walk, users can answer "Did this route feel safe?"; the answers are saved to
`data/feedback.json` and compared with the ratings on the Safety Data page.

## The AI part

- **Lighting from a photo:** zero-shot classification with CLIP (a pretrained image-text model). The photo is
  compared with three descriptions (brightly lit / dim / very dark street). No training data is needed. The result can
  be added to the map as a report.
- **Estimating missing lighting data:** about 91% of streets have no `lit` tag in OpenStreetMap. For those, the
  rating is estimated from street type and from the lighting of neighbouring streets.

- **Language model (Qwen 2.5, 3B):** runs locally with [Ollama](https://ollama.com) (`ollama pull qwen2.5:3b-instruct`).
  The "Ask SafePath" box turns a sentence such as "Lemar to Near East Uni, it's late" into From, To and a safety
  priority, and the "Why this route?" card explains the route. Places outside the drop-down list (bus stops,
  neighbourhoods, streets, shops) are found in a name index built from the OpenStreetMap file (`gazetteer.py`,
  about 2,700 names). A place Qwen returns is only used if it is actually mentioned in the sentence. Qwen never chooses the route: the rating engine does.
  Every number in Qwen's explanation is checked against the engine's numbers; if one does not match, or Ollama is
  not running, a rule-based text is shown instead.

## Limits

- No crime data is used. Ratings describe *perceived* safety and are not a guarantee.
- OpenStreetMap lighting data is incomplete. Reports and photos exist to fill that gap.
- A report can only move a street so far, so one person cannot blacklist an area.
- Coverage: northern Nicosia.

## Demo flow

1. **Home**: press "Plan a safe route".
2. **Route Planner**: pick two places (or press a "Try an example" button, for example Ortaköy to Gönyeli Municipality) or click them on the map.
   Compare the two route cards, the score ring and the breakdown on the right.
3. Move the **Safety priority** slider from Low to Maximum: the route gets longer step by step and the score rises (e.g. Ortaköy to Gönyeli: 51 → 77 → 85 → 89).
4. **Reports**: choose "Dark spot", click a street on the green route, press "Submit report". Go back to the planner:
   the route now avoids that street.
5. Switch on **Street safety ratings** for the colour-coded map (the first time takes about 10 seconds).
6. **AI Analysis**: upload a night street photo and show the lighting rating, confidence and class probabilities.
7. **Safety Data**: data coverage, rating distribution, method and limits.

## Related work

Sites such as Safrom show city-level safety scores. They do not plan street-level routes or take user reports.

## Data

Street, lighting, building and venue data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors,
available under the Open Database License (ODbL). The files in `data/` are derived from it.

Additional shops, cafes and restaurants come from [Overture Maps](https://overturemaps.org) places data
(CDLA Permissive 2.0), see `overture.py`.
