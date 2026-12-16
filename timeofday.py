"""Time of day: which venues are open, and is it dark?

Opening hours come from OpenStreetMap where a venue has them (18 venues in northern Nicosia).
For the rest we use the typical hours of that type of venue: where OSM has several venues of the
same type with hours, the typical hours below follow them; the others are assumptions and are
marked as such in the app. Sunrise and sunset are calculated, no data needed.
"""
import math
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Nicosia")
LAT, LON = 35.19, 33.36

# (open, close) in hours; close may pass midnight (e.g. 1.0 = 01:00 next day). None = open all day.
TYPICAL_HOURS = {
    "supermarket": (7, 22),     # from 6 OSM supermarkets: 06:00-07:30 to 21:00-23:00
    "convenience": (6.5, 22),   # from OSM: 06:30-22:00
    "cafe": (8, 23),            # from 3 OSM cafes: 08:00-10:00 to 22:00-00:00
    "restaurant": (11.5, 22.5),  # from 4 OSM restaurants: 08:00-12:00 to 22:00-23:00
    "pharmacy": (9, 19),        # OSM: 09:00-17:30; assumption: open until about 19:00
    "fast_food": (10, 1),       # assumption
    "fuel": (6, 23),            # assumption
    "bar": (18, 2), "pub": (18, 2),  # assumption
    "hospital": None, "police": None,  # open all day
}
FROM_OSM_TYPES = {"supermarket", "convenience", "cafe", "restaurant"}
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]


def _in(h, start, end):
    return start <= h < end if end > start else (h >= start or h < end)


def _days(spec):
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            if a in DAYS and b in DAYS:
                i, j = DAYS.index(a), DAYS.index(b)
                out.update(DAYS[i:j + 1] if i <= j else DAYS[i:] + DAYS[:j + 1])
        elif part in DAYS:
            out.add(part)
    return out


def parse_osm(oh, weekday, hour):
    """True / False if an OSM opening_hours string says open or closed, None if it cannot be read."""
    oh = oh.strip()
    if oh == "24/7":
        return True
    known = False
    for rule in oh.split(";"):
        m = re.match(r"\s*([A-Za-z,\- ]+)\s+(\d\d):(\d\d)-(\d\d):(\d\d)\s*$", rule)
        if not m:
            continue
        known = True
        days = _days(m.group(1).replace("PH", ""))
        s, e = int(m.group(2)) + int(m.group(3)) / 60, int(m.group(4)) + int(m.group(5)) / 60
        # after midnight the venue may still be open from the day before
        prev = DAYS[(DAYS.index(weekday) - 1) % 7]
        if weekday in days and _in(hour, s, e) and (e > s or hour >= s):
            return True
        if e <= s and prev in days and hour < e:
            return True
    return False if known else None


def is_open(kind, oh, weekday, hour):
    """Returns (open, source) with source "osm" or "typical"."""
    if isinstance(oh, str) and oh:
        r = parse_osm(oh, weekday, hour)
        if r is not None:
            return r, "osm"
    hrs = TYPICAL_HOURS.get(kind, (8, 22))
    return (True if hrs is None else _in(hour, *hrs)), "typical"


def sun_times(day=None):
    """Sunrise and sunset in local hours (NOAA approximation, accurate to a few minutes)."""
    day = day or date.today()
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    lat = math.radians(LAT)
    ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(lat) * math.cos(decl))
                                - math.tan(lat) * math.tan(decl)))
    offset = datetime(day.year, day.month, day.day, 12, tzinfo=TZ).utcoffset().total_seconds() / 3600
    rise = (720 - 4 * (LON + ha) - eqt) / 60 + offset
    sset = (720 - 4 * (LON - ha) - eqt) / 60 + offset
    return rise, sset


def is_daylight(hour, day=None):
    rise, sset = sun_times(day)
    return rise + 0.5 <= hour < sset - 0.5  # dusk and dawn count as dark


def fmt(h):
    h = h % 24
    return f"{int(h):02d}:{int(round((h % 1) * 60)) % 60:02d}"


def today_weekday():
    return DAYS[datetime.now(TZ).weekday()]


def now_hour():
    t = datetime.now(TZ)
    return t.hour + t.minute / 60


if __name__ == "__main__":
    r, s = sun_times()
    print("today: sunrise", fmt(r), "sunset", fmt(s))
    for d in (date(2026, 6, 21), date(2026, 12, 21)):
        r, s = sun_times(d)
        print(d, "sunrise", fmt(r), "sunset", fmt(s))
    print(parse_osm("Mo-Su 18:00-01:00", "Tu", 0.5), parse_osm("Mo-Th 10:00-23:00; Fr,Sa 10:00-00:00", "Sa", 23.5),
          parse_osm("Mo-Fr 09:00-17:30; Sa 09:00-13:30", "Su", 10), parse_osm("Mo-Su,PH 07:00-22:00", "Mo", 21))
