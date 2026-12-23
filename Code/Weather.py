"""Airport weather reports, tidied: visibility, cloud base, wind and what was falling. Times are UTC in the files."""
import re, numpy as np, pandas as pd
ZERO = pd.Timestamp("2026-11-24", tz="UTC"); num = lambda s: pd.to_numeric(s, errors="coerce")
FILES = {"MEM": "MEM", "SDF": "SDF", "LEJ": "EDDP"}

def base(m):
    """Cloud base in feet: the lowest layer that covers more than half the sky, or how far up you can see in fog."""
    v = [int(x) * 100 for x in re.findall(r"\b(?:BKN|OVC|VV)(\d{3})", m.split(" RMK")[0].split(" TEMPO")[0].split(" BECMG")[0])]; return min(v) if v else np.nan

def table():
    out = []
    for hub, f in FILES.items():
        W = pd.read_csv(f"Data/Weather{f}.csv", dtype=str); at = pd.to_datetime(W.valid, utc=True); wx = W.wxcodes.fillna("").replace("M", "")
        has = lambda p: wx.str.contains(p, regex=True)
        out.append(pd.DataFrame({"Hub": hub, "At": at, "t": (at - ZERO).dt.total_seconds(), "Miles": num(W.vsby), "Base": W.metar.fillna("").map(base), "Wind": num(W.sknt), "Gust": num(W.gust), "From": num(W.drct), "TempF": num(W.tmpf),
            "Snow": has("SN"), "FreezingFog": has("FZFG"), "Fog": has(r"(?<!BC)(?<!MI)(?<!VC)FG"), "Thunder": has("TS"), "Rain": has("RA"), "HeavyRain": has(r"\+(?:TS)?RA"), "FreezingRain": has("FZRA|FZDZ|PL"), "Text": W.metar}))
    X = pd.concat(out, ignore_index=True).drop_duplicates(["Hub", "At"]).sort_values(["Hub", "At"])
    b, m = X.Base.fillna(99999), X.Miles.fillna(99)
    # The usual four steps pilots use: 0 clear, 1 so-so, 2 instruments only, 3 very low
    X["Step"] = np.select([(b < 500) | (m < 1), (b < 1000) | (m < 3), (b <= 3000) | (m <= 5)], [3, 2, 1], 0); return X.reset_index(drop=True)

if __name__ == "__main__":
    X = table(); X.to_parquet("Work/Weather.parquet"); print(X.groupby("Hub").agg(reports=("t", "size"), first=("At", "min"), last=("At", "max"), snow=("Snow", "sum"), fog=("Fog", "sum"), freezingfog=("FreezingFog", "sum"), thunder=("Thunder", "sum"), verylow=("Step", lambda x: (x == 3).sum())).to_string())
