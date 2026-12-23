"""Find the airport at both ends of every flight and settle when the wheels left and touched the ground.

Reads Work/Legs.parquet, writes Work/Matched.parquet and Work/Airports.parquet.
"""
import re, duckdb, numpy as np, pandas as pd
from scipy.spatial import cKDTree

c = duckdb.connect(); c.execute("SET threads=1")
# Airports with a runway long enough for a freighter that is still in use.
ap = c.execute("""WITH r AS (SELECT airport_ident ident, max(length_ft) ft FROM read_csv('Work/runways.csv') WHERE closed=0 GROUP BY 1)
  SELECT a.ident, coalesce(iata_code,'') iata, coalesce(icao_code, gps_code, a.ident) icao, a.name, coalesce(municipality,'') city, iso_country country, iso_region region, continent, latitude_deg lat, longitude_deg lon, coalesce(elevation_ft,0) elev, type, scheduled_service sched
  FROM read_csv('Work/airports.csv') a JOIN r USING(ident) WHERE r.ft>=4000 AND (type IN ('large_airport','medium_airport') OR (type='small_airport' AND scheduled_service)) ORDER BY a.ident""").df()
xyz = lambda la, lo: np.c_[np.cos(np.radians(la)) * np.cos(np.radians(lo)), np.cos(np.radians(la)) * np.sin(np.radians(lo)), np.sin(np.radians(la))] * 6371.0
hav = lambda a, b, x, y: 12742 * np.arcsin(np.sqrt(np.clip(np.sin(np.radians(x - a) / 2) ** 2 + np.cos(np.radians(a)) * np.cos(np.radians(x)) * np.sin(np.radians(y - b) / 2) ** 2, 0, 1)))
extra = np.where(ap.type == "large_airport", 0.0, np.where(ap.sched, 1.5, 4.0)); tree = cKDTree(xyz(ap.lat, ap.lon))      # a big airport wins a near tie

def near(la, lo, alt, ground):
    ok = np.isfinite(la) & np.isfinite(lo); la, lo = np.where(ok, la, 0), np.where(ok, lo, 0)
    d, i = tree.query(xyz(la, lo), k=4); j = (d + extra[i]).argmin(1); r = np.arange(len(la)); d, i = d[r, j], i[r, j]; up = np.maximum(alt - ap.elev.values[i], 0)
    return np.where(ok & ((ground & (d < 9)) | (~ground & (alt > -2000) & (up < 5000) & (d < 9 + up / 200))), i, -1)

L = pd.read_parquet("Work/Legs.parquet"); L = L[L.call != ""].reset_index(drop=True)
g0 = L.up & L.glat0.notna(); g1 = L.down & L.glat1.notna()
o = near(np.where(g0, L.glat0, L.lat0), np.where(g0, L.glon0, L.lon0), np.where(g0, 0, L.alt0 * 25), g0.values)
d = near(np.where(g1, L.glat1, L.lat1), np.where(g1, L.glon1, L.lon1), np.where(g1, 0, L.alt1 * 25), g1.values)

# Wheels off and wheels on. Most planes are heard right down to the runway, so the last position in the air is the moment
# (2 = heard: within 40 seconds of a position on the ground, or within 5 km of the airport's middle at about field height).
# After a quiet spell it's that position plus the time to cover the rest (1 = estimated).
def wheels(t, tg, la, lo, gla, glo, alt, gs, air, sign):
    ref = np.where(air >= 0, air, 0); kmh = np.where((gs < 65535) & (gs > 900) & (gs < 3500), gs / 10 * 1.852, 260.0)
    away = hav(la, lo, ap.lat.values[ref], ap.lon.values[ref]); up = alt * 25 - ap.elev.values[ref]; there = (away < 5) & (up < 900) & (alt > -2000)
    togo = np.where(np.isfinite(tg), hav(la, lo, gla, glo), away); est = t + sign * np.minimum(togo / kmh * 3600, 900)
    est = np.where(np.isfinite(tg), np.minimum(est, tg) if sign > 0 else np.maximum(est, tg), est); close = np.isfinite(tg) & (np.abs(tg - t) <= 40)
    return np.where(close, tg if sign > 0 else t, np.where(there, t, est)), np.where(air < 0, 0, np.where(close | there, 2, 1))
L["on"], L["onhow"] = wheels(L.t1.values, L.tg1.values, L.lat1.values, L.lon1.values, L.glat1.values, L.glon1.values, L.alt1.values, L.gs1.values, d, 1)
L["off"], L["offhow"] = wheels(L.t0.values, L.tg0.values, L.lat0.values, L.lon0.values, L.glat0.values, L.glon0.values, L.alt0.values, L.gs0.values, o, -1)

# An end nobody heard: first the same plane's flight before or after, then where that flight number usually goes.
how0 = np.where(o >= 0, 1, 0); how1 = np.where(d >= 0, 1, 0); hx = L.hex.values
for i in range(1, len(L)):
    if hx[i] != hx[i - 1]: continue
    fly = lambda a, k, t: a >= 0 and hav(ap.lat.values[a], ap.lon.values[a], *k) / max(t, 1) * 3600 < 1000
    if o[i] < 0 and how1[i - 1] == 1 and fly(d[i - 1], (L.lat0.values[i], L.lon0.values[i]), L.t0.values[i] - L.on.values[i - 1]) and L.t0.values[i] - L.on.values[i - 1] < 30 * 3600: o[i] = d[i - 1]; how0[i] = 2
    if d[i - 1] < 0 and how0[i] == 1 and fly(o[i], (L.lat1.values[i - 1], L.lon1.values[i - 1]), L.off.values[i] - L.t1.values[i - 1]) and L.off.values[i] - L.t1.values[i - 1] < 30 * 3600: d[i - 1] = o[i]; how1[i - 1] = 2
K = pd.DataFrame({"call": L.call, "o": o, "d": d, "ok": (how0 == 1) & (how1 == 1)}); K = K[K.ok & (K.o != K.d)].groupby(["call", "o", "d"]).size().rename("n").reset_index()
for i in np.flatnonzero((o < 0) ^ (d < 0)):
    q = K[(K.call == L.call.values[i]) & ((K.d == d[i]) if o[i] < 0 else (K.o == o[i]))]
    if len(q) and q.n.max() >= max(1, 0.7 * q.n.sum()):
        q = q.sort_values("n").iloc[-1]
        if o[i] < 0: o[i] = q.o; how0[i] = 3
        else: d[i] = q.d; how1[i] = 3
code = np.where(ap.iata != "", ap.iata, ap.icao); L["o"] = np.where(o >= 0, code[o], ""); L["d"] = np.where(d >= 0, code[d], ""); L["how0"] = how0; L["how1"] = how1
ap["code"] = code; ap.to_parquet("Work/Airports.parquet"); L.to_parquet("Work/Matched.parquet", compression="zstd")
print(f"{len(L):,} flights with a flight number | start heard {np.mean(how0 == 1):.0%}, worked out {np.mean(how0 > 1):.0%} | end heard {np.mean(how1 == 1):.0%}, worked out {np.mean(how1 > 1):.0%}")
