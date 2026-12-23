"""The path of every plane in the night waves, thinned to the points that hold its shape.

Data/Tracks.parquet            typical and worst night of each company, up to 300 points a flight, fine enough for close-ups
Data/TracksAllNights.parquet   every night, up to 45 points a flight, for maps of the whole network
"""
import glob, numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq
from numba import njit
import Flights as S, Waves as V

@njit(cache=True)
def thin(t, la, lo, h, tol, tolh, hole):
    """Keep a point if the plane would otherwise be drawn too far from where it was at that second."""
    n = len(t); keep = np.zeros(n, np.bool_); keep[0] = keep[-1] = True; st = [(0, 0)]; st.pop(); a = 0
    for i in range(n - 1):
        if hole[i]: keep[i] = keep[i + 1] = True; st.append((a, i)); a = i + 1
    st.append((a, n - 1))
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        T = max(t[b] - t[a], 1e-3); m = -1.0; mi = -1; dl = (lo[b] - lo[a] + 540.0) % 360.0 - 180.0
        for i in range(a + 1, b):
            f = (t[i] - t[a]) / T; y = la[a] + (la[b] - la[a]) * f; x = lo[a] + dl * f; ex = ((lo[i] - x + 540.0) % 360.0 - 180.0) * 111.32 * np.cos(np.radians(la[i])); ey = (la[i] - y) * 111.13
            d = max(np.sqrt(ex * ex + ey * ey) / tol[i], abs(h[i] - (h[a] + (h[b] - h[a]) * f)) / tolh[i])
            if d > m: m = d; mi = i
        if m > 1.0: keep[mi] = True; st.append((a, mi)); st.append((mi, b))
    return keep

def few(t, la, lo, h, far, hole, near, wide, most):
    tol = near + np.clip(far - 120, 0, 1500) / 1500 * (wide - near); s = 1.0
    while True:
        k = thin(t, la, lo, h, tol * s, (300 + np.clip(far - 120, 0, 1500)) * s * near / 0.2, hole)
        if k.sum() <= most or s > 1e4: return k
        s *= 1.35

def table(rows, path):
    F, T, A, O, H, Q = (np.concatenate(c) for c in zip(*rows)); o = np.lexsort((T, F))
    t = pa.table({"Flight": F[o].astype("i4"), "Second": T[o].astype("i4"), "Lat": np.round(A[o], 4).astype("f4"), "Lon": np.round(O[o], 4).astype("f4"), "Ft": H[o].astype("i4"), "Quiet": Q[o]})
    pq.write_table(t, path, compression="zstd", compression_level=19, use_dictionary=False, column_encoding={"Flight": "DELTA_BINARY_PACKED", "Second": "DELTA_BINARY_PACKED", "Ft": "DELTA_BINARY_PACKED", "Lat": "BYTE_STREAM_SPLIT", "Lon": "BYTE_STREAM_SPLIT", "Quiet": "PLAIN"}); return t.num_rows

if __name__ == "__main__":
    H = pd.read_parquet("Work/Hub.parquet").sort_values(["Hub", "Night", "at"]).reset_index(drop=True); H["Flight"] = np.arange(1, len(H) + 1); N = pd.read_csv("Data/Nights.csv", keep_default_na=False); pick = set(zip(N.Hub[N.Pick != ""], pd.to_datetime(N.Night[N.Pick != ""])))
    W = H[H.Wave == "Night"]; air = pd.read_parquet("Work/Airports.parquet").drop_duplicates("code").set_index("code"); days = sorted(f[-16:-8] for f in glob.glob("Work/P2026*.parquet")); hx = sorted(W.hex.unique()); fine, rough = [], []
    for b in range(10):
        block = hx[b::10]; (p, t, la, lo, alt, gs, nic), _ = S.load(block, days); t = t / 10.0; la = la / 1e5; lo = lo / 1e5; at = {block[k]: (np.searchsorted(p, k), np.searchsorted(p, k, "right")) for k in range(len(block))}
        for r in W[W.hex.isin(block)].itertuples():
            a, z = at[r.hex]; i, j = a + np.searchsorted(t[a:z], [r.t0 - 0.05, r.t1 + 0.05]); T, A, O, h = t[i:j], la[i:j], lo[i:j], alt[i:j].astype("f8")
            k = S.clean(T, A, O, alt[i:j].astype("i4")); T, A, O, h = T[k], A[k], O[k], h[k]
            if len(T) < 8: continue
            ok = (h > -9000) & (h * 25 < 46000)                        # some heights are plain wrong: too high, or one jump up and back
            for _ in range(3):
                g = np.flatnonzero(ok)
                if len(g) > 2: v = h[g] * 25; a_, b_ = v[1:-1] - v[:-2], v[1:-1] - v[2:]; ok[g[1:-1][(np.abs(a_) > 1500) & (np.abs(b_) > 1500) & (a_ * b_ > 0)]] = False
            h = np.maximum(np.interp(np.arange(len(h)), np.flatnonzero(ok), h[ok]) * 25, 0) if ok.any() else np.zeros(len(h)); hole = np.r_[np.diff(T) > 600, False]
            noon = (pd.Timestamp(r.Night + pd.Timedelta(hours=12)).tz_localize(V.HUBS[r.Hub][1]) - V.ZERO).total_seconds(); s = np.round(T - noon); far = np.hypot((A - air.lat[r.Hub]) * 111.13, ((O - air.lon[r.Hub] + 540) % 360 - 180) * 111.32 * np.cos(np.radians(air.lat[r.Hub])))
            for want, out, near, wide, most in (((r.Hub, r.Night) in pick, fine, 0.05, 0.8, 300), (True, rough, 0.7, 8.0, 45)):
                if want: q = few(T, A, O, h, far, hole, near, wide, most); out.append((np.full(q.sum(), r.Flight), s[q], A[q], O[q], np.round(h[q] / 25) * 25, hole[q]))
    print("typical and worst nights:", len(fine), "flights,", table(fine, "Data/Tracks.parquet"), "points | all nights:", len(rough), "flights,", table(rough, "Data/TracksAllNights.parquet"), "points")
