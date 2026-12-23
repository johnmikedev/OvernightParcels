"""Put every plane's 28 days end to end, drop positions it couldn't have been at, and cut the record into flights.

Writes Work/Legs.parquet, one row per flight. Times are seconds since 24 November 00:00 UTC.
"""
import glob, sys, time
import numpy as np, pandas as pd, pyarrow.parquet as pq
from numba import njit

R = 6371.0088; GROUND, NONE = -9999, -32768

@njit(cache=True)
def km(a, b, c, d):
    p = np.pi / 180; x = np.sin((c - a) * p / 2) ** 2 + np.cos(a * p) * np.cos(c * p) * np.sin((d - b) * p / 2) ** 2
    return 2 * R * np.arcsin(min(1.0, np.sqrt(x)))

@njit(cache=True)
def clean(t, la, lo, alt):
    """False for a point the plane couldn't have reached from the last good one. Six in a row that agree with each other win."""
    n = len(t); keep = np.ones(n, np.bool_); g = 0; bad = 0; first = -1
    for i in range(1, n):
        dt = max(t[i] - t[g], 1.0); d = km(la[g], lo[g], la[i], lo[i]); top = 1400.0 if alt[i] > 400 else 1000.0
        if d > 3.0 and d / dt * 3600 > top:
            keep[i] = False
            if bad == 0: first = i; bad = 1
            else:
                q = i - 1; dq = km(la[q], lo[q], la[i], lo[i]); tq = max(t[i] - t[q], 1.0)
                if dq < 3.0 or dq / tq * 3600 <= top: bad += 1
                else: first = i; bad = 1
            if bad >= 6 and t[i] - t[first] > 60:
                for k in range(first, i + 1): keep[k] = True
                g = i; bad = 0
        else: g = i; bad = 0
    return keep

@njit(cache=True)
def cut(t, la, lo, alt, num):
    """Marks the first point of every flight. num is the number of the flight number in use, -1 if none was heard yet."""
    n = len(t); s = np.zeros(n, np.bool_); s[0] = alt[0] != GROUND
    for i in range(1, n):
        g0 = alt[i - 1] == GROUND; g1 = alt[i] == GROUND
        if g1: continue
        if g0: s[i] = True; continue
        dt = t[i] - t[i - 1]
        if dt <= 900: continue
        # Both sides in the air with a quiet stretch between: did it land where nobody was listening?
        v = km(la[i - 1], lo[i - 1], la[i], lo[i]) / dt * 3600; low0 = -300 < alt[i - 1] < 400; low1 = -300 < alt[i] < 400
        same = num[i] == num[i - 1] or num[i - 1] < 0
        if not same: s[i] = True
        elif low0 and low1 and dt > 1500: s[i] = True
        elif v < 330 and not (same and v > 150 and dt < 21600 and not (low0 and low1)): s[i] = True
        elif dt > 16.5 * 3600: s[i] = True
    return s

RING = 185.0        # km, about 100 nautical miles

@njit(cache=True)
def ending(t, la, lo, alt):
    """The way in: seconds from the last time it came within 185 km of where it landed, km flown in there, 360 if it
    flew a full circle (turned right round one way in there, or came over the same spot again heading the same way in the last 600 km), and how far it climbed again after being low near the runway."""
    n = len(t); e = n - 1; k = e
    while k > 0 and km(la[k - 1], lo[k - 1], la[e], lo[e]) <= RING: k -= 1
    if k == 0: start = t[0]; whole = False                      # the whole flight, or all we heard of it, was inside
    else:
        d1 = km(la[k], lo[k], la[e], lo[e]); d0 = km(la[k - 1], lo[k - 1], la[e], lo[e]); f = (d0 - RING) / max(d0 - d1, 1e-6)
        start = t[k - 1] + (t[k] - t[k - 1]) * min(max(f, 0.0), 1.0); whole = t[k] - t[k - 1] < 600
    path = 0.0; floor = 1e9; climb = 0.0; a = k; have = False; last = 0.0; sum_ = 0.0; lo_ = 0.0; hi_ = 0.0; near = 0.0
    for i in range(k + 1, n):
        path += km(la[i - 1], lo[i - 1], la[i], lo[i]); dy = (la[i] - la[a]) * 111.13; dx = (lo[i] - lo[a]) * 111.32 * np.cos(np.radians(la[a]))
        if dx * dx + dy * dy > 0.09:                             # a new heading every 300 m, and the biggest turn in one direction so far
            h = np.degrees(np.arctan2(dx, dy)); a = i
            if have: sum_ += (h - last + 540.0) % 360.0 - 180.0; lo_ = min(lo_, sum_); hi_ = max(hi_, sum_); near = max(near, max(sum_ - lo_, hi_ - sum_))
            have = True; last = h
        if alt[i] > -300 and km(la[i], lo[i], la[e], lo[e]) < 15:
            if alt[i] * 25.0 < floor: floor = alt[i] * 25.0
            elif floor < alt[e] * 25.0 + 2000 or alt[e] < -300: climb = max(climb, alt[i] * 25.0 - floor)
    w = k
    while w > 0 and km(la[w - 1], lo[w - 1], la[e], lo[e]) <= 600.0: w -= 1
    # the path at every 10 seconds, because up high there may be a minute between two positions
    m = int((t[e] - t[w]) / 10) + 1; y = np.zeros(m); x = np.zeros(m); hd = np.zeros(m); j = w; turn = 360.0 if near >= 353 else 0.0
    for q in range(m):
        s = t[w] + q * 10.0
        while j < e - 1 and t[j + 1] < s: j += 1
        f = min(max((s - t[j]) / max(t[j + 1] - t[j], 0.1), 0.0), 1.0); y[q] = (la[j] + (la[j + 1] - la[j]) * f) * 111.13; x[q] = (lo[j] + (lo[j + 1] - lo[j]) * f) * 111.32 * np.cos(np.radians(la[e]))
        if q: hd[q] = np.arctan2(x[q] - x[q - 1], y[q] - y[q - 1]) if abs(x[q] - x[q - 1]) + abs(y[q] - y[q - 1]) > 0.05 else hd[q - 1]
    for q in range(16, m if turn == 0 else 0):                                       # over the same spot again, heading the same way, 2.5 to 20 minutes later
        far = 0.0
        for r in range(q - 1, max(0, q - 121), -1):
            d = np.hypot(x[q] - x[r], y[q] - y[r]); far = max(far, d)
            if q - r >= 15 and d < 3.0 and far > 4.0 and np.cos(hd[q] - hd[r]) > 0.7: turn = 360.0; break
        if turn > 0: break
    return t[e] - start, path, turn, climb, whole

def load(block, days):
    """All positions of the planes in this block, in order of plane and time."""
    out = []; ids = {h: i for i, h in enumerate(block)}; calls = []
    for d in days:
        A = pq.read_table(f"Work/A{d}.parquet", columns=["ac", "hex"]).to_pandas(); m = np.full(A.ac.max() + 1, -1, "i4")
        for a, h in zip(A.ac, A.hex): m[a] = ids.get(h, -1)
        if (m < 0).all(): continue
        T = pq.read_table(f"Work/P{d}.parquet", columns=["ac", "t", "lat", "lon", "alt", "gs", "nic"]); g = m[T["ac"].to_numpy()]; ok = g >= 0
        out.append([g[ok]] + [T[c].to_numpy()[ok] for c in ("t", "lat", "lon", "alt", "gs", "nic")])
        C = pq.read_table(f"Work/C{d}.parquet").to_pandas(); C["p"] = m[C.ac.values]; calls.append(C[(C.p >= 0) & ~C.call.str.startswith("@")][["p", "t", "call"]])
    P = [np.concatenate([o[i] for o in out]) for i in range(7)]; o = np.lexsort((P[1], P[0])); P = [x[o] for x in P]
    dup = np.r_[False, (P[0][1:] == P[0][:-1]) & (P[1][1:] == P[1][:-1])]; return [x[~dup] for x in P], pd.concat(calls).sort_values(["p", "t"])

def flights(block, days):
    (p, t, la, lo, alt, gs, nic), C = load(block, days); t = t / 10.0; la = la / 1e5; lo = lo / 1e5; rows = []
    edge = np.r_[0, np.flatnonzero(p[1:] != p[:-1]) + 1, len(p)]; byplane = dict(tuple(C.groupby("p")))
    for a, z in zip(edge[:-1], edge[1:]):
        q = byplane.get(p[a]); 
        if q is None or z - a < 20: continue
        k = clean(t[a:z], la[a:z], lo[a:z], alt[a:z].astype("i4")); T, A, O, H, G, N = (x[a:z][k] for x in (t, la, lo, alt, gs, nic)); H = H.astype("i4")
        H[(H == GROUND) & (G < 65535) & (G > 1700)] = NONE                          # 'on the ground' at 170 knots is a mistake
        H[(G < 450) & (H > GROUND) & (H < 600)] = GROUND                            # and so is 'in the air' at 45 knots, which some keep up after parking
        ct = q.t.values; names, num = np.unique(q.call.values, return_inverse=True); at = np.searchsorted(ct, T + 0.05, "right") - 1; cn = np.where(at >= 0, num[np.maximum(at, 0)], -1)
        s = np.flatnonzero(cut(T, A, O, H, cn)); air = H != GROUND
        for i0, i1 in zip(s, np.r_[s[1:], len(T)]):
            j = i0 + np.flatnonzero(air[i0:i1])[-1]                                 # last point in the air
            if j - i0 < 6 or T[j] - T[i0] < 300: continue
            up = i0 > 0 and not air[i0 - 1] and T[i0] - T[i0 - 1] < 900; dn = j + 1 < len(T) and not air[j + 1] and T[j + 1] - T[j] < 900
            w = cn[i0:j + 1]; w = w[w >= 0]; dt = np.diff(T[i0:j + 1]); d = np.array([km(*x) for x in zip(A[i0:j], O[i0:j], A[i0 + 1:j + 1], O[i0 + 1:j + 1])]); quiet = dt > 600
            high = H[i0:j + 1]; rows.append((block[p[a]], names[np.bincount(w).argmax()] if len(w) else "", T[i0], T[j], A[i0], O[i0], H[i0], G[i0], A[j], O[j], H[j], G[j], up, dn, T[i0 - 1] if up else np.nan, T[j + 1] if dn else np.nan,
                A[i0 - 1] if up else np.nan, O[i0 - 1] if up else np.nan, A[j + 1] if dn else np.nan, O[j + 1] if dn else np.nan, G[j + 1] if dn else 65535, d[~quiet].sum(), d[quiet].sum(), dt.max(), high.max() * 25, j + 1 - i0, (N[i0:j + 1] == 0).mean(), *ending(T[i0:j + 1], A[i0:j + 1], O[i0:j + 1], H[i0:j + 1])))
    return rows

COLS = ["hex", "call", "t0", "t1", "lat0", "lon0", "alt0", "gs0", "lat1", "lon1", "alt1", "gs1", "up", "down", "tg0", "tg1", "glat0", "glon0", "glat1", "glon1", "ggs1", "kmheard", "kmquiet", "longquiet", "top", "points", "badnic", "ringsec", "ringkm", "turn", "climb", "ringheard"]

if __name__ == "__main__":
    t0 = time.time(); days = sorted(f[-16:-8] for f in glob.glob("Work/P2026*.parquet")); A = pd.concat([pq.read_table(f"Work/A{d}.parquet").to_pandas().assign(day=d) for d in days])
    A["own"] = A.why.eq("house"); info = A.sort_values(["hex", "day"]).groupby("hex").agg(reg=("reg", "last"), type=("type", lambda x: next((v for v in reversed(list(x)) if v), "")), descr=("descr", "last"), owner=("owner", "last"), cat=("cat", "last"), flags=("flags", "max"), house=("own", "max"), days=("day", "nunique"))
    info = info[~info.cat.str.startswith("C") & ((info["flags"].astype(int) & 1) == 0)]        # no airport vehicles, no military planes
    hx = list(info.index); n = 8; rows = []
    for b in range(n): rows += flights(hx[b::n], days); print(f"block {b + 1} of {n}: {len(rows):,} flights so far, {time.time() - t0:.0f} s", flush=True)
    L = pd.DataFrame(rows, columns=COLS).merge(info.reset_index(), on="hex").sort_values(["hex", "t0"]).reset_index(drop=True); L["leg"] = np.arange(len(L)); L.to_parquet("Work/Legs.parquet", compression="zstd")
    print(f"{len(days)} days, {len(hx):,} planes, {len(L):,} flights")
