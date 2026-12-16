"""Extra venues from Overture Maps (https://overturemaps.org), an open map with many more shops and
cafes in northern Nicosia than OpenStreetMap has.

Download once (about 5 MB):
  overturemaps download --bbox=33.27,35.19,33.40,35.25 -f geojson --type=place -o data/external/overture/place.geojson
then run  python overture.py  to keep the venues that can be open in the evening in data/venues_overture.json.
"""
import json
import os

IN_FILE, OUT_FILE = "data/external/overture/place.geojson", "data/venues_overture.json"
MIN_CONFIDENCE = 0.6  # Overture's own estimate that the place exists

# Overture category -> the venue kinds used by the engine. Overture "hospital" also covers small
# clinics, so hospitals are taken from OpenStreetMap only.
KIND = {
    "restaurant": "restaurant", "casual_eatery": "fast_food", "fast_food_restaurant": "fast_food",
    "cafe": "cafe", "coffee_shop": "cafe", "bar": "bar", "pharmacy_and_drug_store": "pharmacy",
    "convenience_store": "convenience", "food_and_beverage_store": "convenience",
    "gas_station": "fuel", "fueling_station": "fuel", "police_station": "police",
}


def build():
    with open(IN_FILE, encoding="utf-8") as f:
        features = json.load(f)["features"]
    out = []
    for feat in features:
        p = feat["properties"]
        kind = KIND.get(p.get("basic_category"))
        if not kind or (p.get("confidence") or 0) < MIN_CONFIDENCE:
            continue
        lon, lat = feat["geometry"]["coordinates"]
        name = (p.get("names") or {}).get("primary") or ""
        out.append({"lat": round(lat, 6), "lon": round(lon, 6), "kind": kind, "name": name})
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def load():
    if os.path.exists(OUT_FILE):
        with open(OUT_FILE, encoding="utf-8") as f:
            return json.load(f)
    return []


if __name__ == "__main__":
    print(len(build()), "venues saved to", OUT_FILE)
