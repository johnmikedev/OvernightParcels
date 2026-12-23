"""Coastlines, borders and rivers around each hub for docs/Data/Ground*.json, from Natural Earth (public domain)."""
import json, os, sys, requests, numpy as np, pandas as pd
from Pages import flat, thin, pack, KM

SOURCE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
LAYERS = {"coast": ["ne_50m_coastline", "ne_50m_lakes"], "border": ["ne_50m_admin_0_boundary_lines_land"], "state": ["ne_10m_admin_1_states_provinces_lines"], "river": ["ne_50m_rivers_lake_centerlines"]}
REACH = {"coast": 2600, "border": 2600, "state": 1500, "river": 1000}
TOWNS = {"MEM": ["Little Rock", "Nashville", "St. Louis", "Jackson", "Birmingham"], "SDF": ["Cincinnati", "Nashville", "St. Louis", "Indianapolis", "Columbus", "Knoxville"], "LEJ": ["Berlin", "Prague", "Nürnberg", "Hannover", "Frankfurt"]}
COUNTRIES = {"MEM": ("USA",), "SDF": ("USA",), "LEJ": ("DEU",)}

def lines(g):
    kind, c = g["type"], g["coordinates"]
    if kind == "LineString": yield c
    elif kind in ("MultiLineString", "Polygon"): yield from c
    elif kind == "MultiPolygon":
        for p in c: yield from p

def joined(parts):
    """Borders come in short pieces. Put pieces that touch end to end back together."""
    parts = [[tuple(q[:2]) for q in p] for p in parts]; done = []
    while parts:
        a = parts.pop(); found = True
        while found:
            found = False
            for i, b in enumerate(parts):
                if b[0] == a[-1]: a = a + b[1:]
                elif b[-1] == a[0]: a = b + a[1:]
                elif b[0] == a[0]: a = b[::-1] + a[1:]
                elif b[-1] == a[-1]: a = a + b[::-1][1:]
                else: continue
                parts.pop(i); found = True; break
        done.append(a)
    return done

if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "Work"; air = pd.read_csv("Data/Airports.csv", keep_default_na=False).drop_duplicates("Code").set_index("Code")
    for hub in COUNTRIES:
        h = air.loc[hub]; out = {}
        for layer, names in LAYERS.items():
            kept = []
            for name in names:
                path = f"{folder}/{name}.geojson"
                if not os.path.exists(path): open(path, "wb").write(requests.get(SOURCE + name + ".geojson", timeout=300).content)
                for f in json.load(open(path))["features"]:
                    p = f["properties"]
                    if layer == "state" and p.get("ADM0_A3", p.get("adm0_a3")) not in COUNTRIES[hub]: continue
                    if name.endswith("lakes") and p.get("scalerank", 0) > 1: continue
                    if layer == "river" and p.get("scalerank", 0) > 5: continue
                    if not f["geometry"]: continue
                    for line in joined(lines(f["geometry"])):
                        a = np.array([q[:2] for q in line], "f8"); x, y = flat(a[:, 1], a[:, 0], h.Lat, h.Lon); r = np.hypot(x, y); inside = r < REACH[layer]
                        if inside.sum() < 2: continue
                        edges = np.flatnonzero(np.diff(np.r_[0, inside.astype(int), 0]))
                        for i, j in zip(edges[::2], edges[1::2]):
                            if j - i < 2: continue
                            u, v = x[i:j], y[i:j]; t = np.r_[0, np.cumsum(np.hypot(np.diff(u), np.diff(v)))]
                            k = thin(t, u, v, np.interp(np.hypot(u, v), [0, 500, 1500, 2600], [0.6, 1.0, 5.0, 10.0]), np.zeros(len(u), bool))
                            if t[-1] < (25 if layer in ("coast", "river") else 1): continue
                            kept.append(pack([(round(a), round(b)) for a, b in zip(u[k], v[k])]))
            out[layer] = kept; print(hub, layer, len(kept), "lines", sum(map(len, kept)) // 1000, "KB")
        out["towns"] = []; path = f"{folder}/ne_10m_populated_places_simple.geojson"
        if not os.path.exists(path): open(path, "wb").write(requests.get(SOURCE + os.path.basename(path), timeout=300).content)
        for f in json.load(open(path))["features"]:
            p = f["properties"]; x, y = (float(v) for v in flat(p["latitude"], p["longitude"], h.Lat, h.Lon))
            if p["name"] in TOWNS[hub] and 130 < np.hypot(x, y) < 460: out["towns"].append([{"St. Louis": "St Louis", "Nürnberg": "Nuremberg", "Hannover": "Hanover"}.get(p["name"], p["name"]), round(x, 1), round(y, 1)])
        print(hub, out["towns"]); json.dump(out, open(f"docs/Data/Ground{hub.title()}.json", "w"), separators=(",", ":"))
