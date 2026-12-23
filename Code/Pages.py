"""Small files for the live page in docs/, one for each hub and night, made from the tables in Data/.

A track becomes distances in km from the hub, along the ground and in the true direction, so rings around the
airport are real distances. Points a plane would pass anyway are left out. Nothing is counted twice: every number
the page prints comes out of these files or out of Outputs/, and the ones in the story are compared at the end.
"""
import json, os, re, numpy as np, pandas as pd
from numba import njit

HUBS = {"MEM": ("FedEx", "Memphis", "America/Chicago"), "SDF": ("UPS", "Louisville", "America/New_York"), "LEJ": ("DHL", "Leipzig", "Europe/Berlin")}
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
KM = 0.1                                                              # one step in the files, in km
SEC = 4                                                               # and in seconds

def flat(la, lo, la0, lo0):
    """East and north of the hub in km, true distance and true direction."""
    la, lo, la0, lo0 = map(np.radians, (la, lo, la0, lo0)); d = lo - lo0
    c = np.arccos(np.clip(np.sin(la0) * np.sin(la) + np.cos(la0) * np.cos(la) * np.cos(d), -1, 1)) * 6371.0
    b = np.arctan2(np.sin(d) * np.cos(la), np.cos(la0) * np.sin(la) - np.sin(la0) * np.cos(la) * np.cos(d))
    return c * np.sin(b), c * np.cos(b)

@njit(cache=True)
def thin(t, x, y, tol, hole):
    """Keep a point if the plane would be drawn more than tol km from where it was at that second."""
    n = len(t); keep = np.zeros(n, np.bool_); keep[0] = keep[-1] = True; todo = [(0, 0)]; todo.pop(); a = 0
    for i in range(n - 1):
        if hole[i]: keep[i] = keep[i + 1] = True; todo.append((a, i)); a = i + 1
    todo.append((a, n - 1))
    while todo:
        a, b = todo.pop()
        if b - a < 2: continue
        most, at = 1.0, -1
        for i in range(a + 1, b):
            f = (t[i] - t[a]) / max(t[b] - t[a], 1)
            d = np.hypot(x[i] - x[a] - (x[b] - x[a]) * f, y[i] - y[a] - (y[b] - y[a]) * f) / tol[i]
            if d > most: most = d; at = i
        if at > 0: keep[at] = True; todo.append((a, at)); todo.append((at, b))
    return keep

def pack(rows):
    """Whole numbers as text: each one as the step from the one before, five bits a letter."""
    out, last = [], [0] * len(rows[0])
    for row in rows:
        for i, v in enumerate(row):
            d = v - last[i]; last[i] = v; d = d << 1 if d >= 0 else ~(d << 1)
            while d >= 32: out.append(LETTERS[32 | d & 31]); d >>= 5
            out.append(LETTERS[d])
    return "".join(out)

def seconds(t, night):
    """Seconds after noon on the evening's date, like in the track files."""
    return None if pd.isna(t) else int(round((t - pd.Timestamp(night) - pd.Timedelta(hours=12)).total_seconds()))

def clock(s):
    """'23:28' as seconds after noon."""
    if not s: return None
    h, m = map(int, s.split(":")); return ((h - 12) % 24 * 60 + m) * 60

RAIN = {"RA": "rain", "DZ": "drizzle", "SN": "snow", "RASN": "sleet", "SNRA": "sleet", "PL": "ice pellets", "SG": "snow grains", "UP": "sleet"}

def words(codes, report):
    """An airport's own weather code in plain words: '+TSRA BR' is thunder and heavy rain."""
    codes = [] if codes in ("M", "") else codes.split(); falls = ""; thunder = any("TS" in c for c in codes)
    for c in codes:
        core = c.lstrip("+-").replace("TS", "").replace("SH", "").replace("FZ", "").replace("VC", "")
        if core in RAIN and not falls: falls = ("freezing " if "FZ" in c else "heavy " if c[0] == "+" else "light " if c[0] == "-" else "") + RAIN[core]
    if thunder: return "thunder and " + falls if falls else "thunder"
    if falls: return falls
    if any(c.endswith("FG") for c in codes): return "freezing fog" if any("FZFG" in c for c in codes) else "fog"
    layers = [(k, int(b) * 100) for k, b in re.findall(r"\b(FEW|SCT|BKN|OVC|VV)(\d{3})", report.split(" RMK ")[0])]
    solid = [b for k, b in layers if k in ("BKN", "OVC", "VV")]
    if solid: return "low cloud" if min(solid) < 1500 else "cloudy"
    if any(c == "BR" for c in codes): return "mist"
    return "some cloud" if layers else "clear sky"

def weather(hub, zone):
    """Every report as (local time, words)."""
    w = pd.read_csv(f"Data/Weather{'EDDP' if hub == 'LEJ' else hub}.csv", dtype=str, keep_default_na=False)
    return list(zip(pd.to_datetime(w.valid, utc=True).dt.tz_convert(zone).dt.tz_localize(None), [words(c, m) for c, m in zip(w.wxcodes, w.metar)]))

def night(hub, date, F, T, air, sky, row, near):
    f = F[(F.Hub == hub) & (F.Night == date) & (F.Wave == "Night")].sort_values(["Way", "OnLocal", "OffLocal"])
    where = T.indices; h = air.loc[hub]; places, flights = [], []
    for r in f.itertuples():
        k = where.get(r.Flight)
        if k is None: continue
        t = T.obj.iloc[k]; s = t.Second.to_numpy("f8"); x, y = flat(t.Lat.to_numpy("f8"), t.Lon.to_numpy("f8"), h.Lat, h.Lon); q = t.Quiet.to_numpy()
        far = np.hypot(x, y); tol = np.interp(far, [0, 60, 400, 1200, 4000], [0.12, 0.2, 0.7, 3.0, 12.0]) if near else np.interp(far, [0, 60, 400, 700, 1500], [0.3, 0.5, 1.2, 8.0, 40.0])
        keep = thin(s, x, y, tol, q); s, x, y, q = s[keep], x[keep], y[keep], q[keep]
        rows = [(round(a / SEC), round(b / KM), round(c / KM)) for a, b, c in zip(s, x, y)]
        far_end = r.From if r.Way == "In" else r.To
        if far_end not in places: places.append(far_end)
        flights.append([1 if r.Way == "In" else 0, r.Number, places.index(far_end), seconds(r.OnLocal if r.Way == "In" else r.OffLocal, date), clock(r.UsualLocal),
                        None if pd.isna(r.MinutesLate) else round(float(r.MinutesLate), 1), None if pd.isna(r.LateOtherEnd) else round(float(r.LateOtherEnd), 1), int(r.Circled),
                        [int(i) for i in np.flatnonzero(q)], pack(rows)])
    names = [air.loc[p].City if p in air.index else "" for p in places]
    noon = pd.Timestamp(date) + pd.Timedelta(hours=12); reports = []
    for t, w in sky:
        s = int((t - noon).total_seconds())
        if 6 * 3600 <= s <= 22 * 3600 and (not reports or reports[-1][1] != w): reports.append([s, w])
    return {"hub": hub, "night": date, "weekday": row.Weekday, "complete": bool(row.Complete), "weather": reports, "places": [list(p) for p in zip(places, names)], "flights": flights}, sum(len(p[-1]) for p in flights)

def late(v):
    """Minutes late as words, the way the page says them."""
    m = round(abs(v)); return "on time" if m < 1 else f"{m} minute{'s' * (m > 1)} {'late' if v > 0 else 'early'}"

def facts(F, N):
    """The numbers written on the page, each one counted here and compared with the answers in Outputs/."""
    f = F[(F.Hub == "MEM") & (F.Wave == "Night")]; out = {}; n = N[N.Hub == "MEM"].set_index("Night"); answers = pd.read_csv("Outputs/2LateByNight.csv"); answers = answers[answers.Hub == "MEM"].set_index("Night")
    for key, d in (("a", "2026-12-02"), ("b", "2026-12-03")):
        i = f[(f.Night == d) & (f.Way == "In")]; o = f[(f.Night == d) & (f.Way == "Out")]; judged = o.MinutesLate.dropna(); upto = pd.Timestamp(d) + pd.Timedelta(hours=25, minutes=59)
        out |= {key + "In": len(i), key + "Out": len(o), key + "Landed": int((i.OnLocal <= upto).sum()), key + "Circled": int(i.Circled.sum()), key + "Judged": len(judged), key + "OutLate": int((judged > 15).sum()), key + "InMiddle": late(i.MinutesLate.median()), key + "OutMiddle": late(judged.median()), key + "FarMiddle": late(o.LateOtherEnd.median())}
        assert (len(i), len(o), int(i.Circled.sum())) == (int(n.PlanesIn[d]), int(n.PlanesOut[d]), int(n.Circled[d]))
        for v, c in ((i.MinutesLate.median(), "LateIn"), (judged.median(), "LateOut")): assert abs(v - answers[c][d]) < 0.06
        assert abs(o.LateOtherEnd.median() - float(n.LateLanding[d])) < 0.06
        if key == "b": out["middle"] = round(judged.median()); out["middleFar"] = round(o.LateOtherEnd.median())
    air = pd.read_csv("Outputs/8InTheAir.csv").set_index("Hub"); whole = set(zip(N.Hub, N.Night)); g = F[(F.Way == "Out") & (F.Wave == "Night") & (F.Kind == "Weeknight") & (F.Night != "2026-12-17")].dropna(subset=["MinutesLate", "LateOtherEnd"])
    g = g[(g.MinutesLate >= 30) & np.array([k in whole for k in zip(g.Hub, g.Night)])]; left = int(air.Left30Late["All"])
    assert 0 <= len(g) - left <= 3                                    # Data/ is rounded to 0.1 minutes, so a plane at 30.0 can fall on either side
    return out | {"left30": left, "nights": N.Night.nunique()}

if __name__ == "__main__":
    F = pd.read_parquet("Data/Flights.parquet"); F["Night"] = F.Night.astype(str)
    for c in ("From", "To", "Hub", "Way", "Wave", "Number", "Kind"): F[c] = F[c].astype(str)
    N = pd.read_csv("Data/Nights.csv", keep_default_na=False); air = pd.read_csv("Data/Airports.csv", keep_default_na=False).drop_duplicates("Code").set_index("Code")
    fine = pd.read_parquet("Data/Tracks.parquet").groupby("Flight"); rough = pd.read_parquet("Data/TracksAllNights.parquet").groupby("Flight")
    total = 0; sky = {h: weather(h, v[2]) for h, v in HUBS.items()}; rows = []; num = lambda v: None if v == "" else float(v)
    for r in N.itertuples():
        near = r.Hub == "MEM" and r.Night in ("2026-12-02", "2026-12-03")
        d, n = night(r.Hub, r.Night, F, fine if near else rough, air, sky[r.Hub], r, near); path = f"docs/Data/{r.Hub.title()}{r.Night.replace('-', '')}.json"
        json.dump(d, open(path, "w"), separators=(",", ":"), ensure_ascii=False); total += os.path.getsize(path)
        rows.append([r.Hub, r.Night, r.Weekday, int(r.Complete), int(r.PlanesIn), int(r.PlanesOut), num(r.LateIn), num(r.LateOut), int(r.Circled)])
    json.dump({"nights": rows}, open("docs/Data/Nights.json", "w"), separators=(",", ":"))
    A = facts(F, N); page = open("docs/index.html").read(); used = re.findall(r'data-n="(\w+)"', page); print("not known:", [k for k in used if k not in A])
    page = re.sub(r'(data-n="(\w+)"[^>]*>)[^<]*', lambda m: m[1] + str(A[m[2]]), page); open("docs/index.html", "w").write(page)
    print(A); print("nights", total // 1000, "KB")
