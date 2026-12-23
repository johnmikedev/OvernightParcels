"""Stream the adsb.lol archives, one UTC day at a time, and keep only the cargo planes this project needs.

python3 Code/Extract.py                 every day of the project that hasn't been read yet
python3 Code/Extract.py 2026.12.21      one day

A day is a 3.5 GB tar in two parts with one small gzipped file per aircraft. Nothing is saved but the planes we keep:
Work/P20261221.parquet has the positions, Work/A20261221.parquet one row per aircraft, Work/C20261221.parquet its flight numbers.
"""
import os, re, sys, time, zlib, datetime as dt, collections
from concurrent.futures import ThreadPoolExecutor
import numpy as np, orjson, requests, pyarrow as pa, pyarrow.parquet as pq

FIRST, LAST = dt.date(2026, 11, 24), dt.date(2026, 12, 21)
ZERO = dt.datetime(2026, 11, 24, tzinfo=dt.timezone.utc).timestamp()      # every time in Work/ counts from here
URL = "https://github.com/adsblol/globe_history_2026/releases/download/v{0}-planes-readsb-prod-0/v{0}-planes-readsb-prod-0.tar.{1}"
CHUNK = 24 << 20

# Flight numbers that belong to the three companies, wherever in the world they fly.
HOUSE = [b"FDX", b"UPS", b"BCS", b"DHK", b"DHA", b"DHX", b"BOX"]; OWN = re.compile(r"^(FDX|UPS|BCS|DHK|DHA|DHX|BOX)\d")
# Types that carry freight. Anything else is only opened if its type is unknown.
TYPES = set("""A124 A306 A30B A310 A319 A320 A321 A21N A332 A333 A338 A339 A342 A343 A346 A359 A35K AN12 AN24 AN26 AN30 AN72 AT43 AT44 AT45 AT46 AT72 AT73 AT75 AT76 ATP
B190 B350 B703 B722 B732 B733 B734 B735 B737 B738 B739 B741 B742 B744 B748 B74S B752 B753 B762 B763 B764 B772 B773 B77L B77W C208 C408 CRJ2 CVLT DC10 DC91 DC93 DH8A DH8C DH8D E120 E190 E195 F27 F50 IL62 IL76 JS41 L188 MD11 MD82 MD83 MD88 SF34 SH36 SW4""".split())
# Everybody else is kept only if they were low over one of the three hubs.
HUBS = {"MEM": (35.0424, -89.9767, 335), "SDF": (38.1744, -85.7360, 501), "LEJ": (51.4239, 12.2364, 470)}
NEAR = {k: re.compile(p) for k, p in {"MEM": rb",35\.0\d*,-(?:89\.9|90\.0)\d*,", "SDF": rb",38\.1\d*,-85\.7\d*,", "LEJ": rb",51\.4\d*,12\.[123]\d*,"}.items()}
# ... and not one of the passenger airlines or private planes that use the same airports.
SKIP = re.compile(r"^(SWA|RPA|DAL|JIA|AAL|EDV|SKW|ENY|EJA|AAY|UAL|ASH|GJS|MXY|FFT|JBU|NKS|PDT|SCX|VTM|LXJ|DLH|EWG|AUA|SXS|TVS|CAI|MSC|QTR|SWR|RYR|EZY|EJU|WZZ|WMT|CLH|DLA|THY|PGT|KNE|MBU|LEJ|N\d|DHL\d{1,2}$|@|D[A-Z]{3,4}$)")
SRC = {"adsb_icao": 1, "adsb_icao_nt": 2, "adsr_icao": 3, "mlat": 4, "tisb_icao": 5, "adsc": 6}
POINT = np.dtype([("t", "i4"), ("lat", "i4"), ("lon", "i4"), ("alt", "i2"), ("gs", "u2"), ("trk", "u2"), ("vr", "i2"), ("fl", "u1"), ("src", "u1"), ("ws", "i2"), ("wd", "i2"), ("nic", "u1")])

def chunks(day):
    """The two parts as one stream of blocks, three fetched ahead. A block that fails is asked for again."""
    s = requests.Session(); where = {}
    def size(part):
        for k in range(8):
            try:
                r = s.head(URL.format(day, part), allow_redirects=True, timeout=60)
                if r.status_code == 200: return int(r.headers["content-length"])
            except requests.RequestException: pass
            time.sleep(2 * k + 1)
        raise SystemExit(f"{day}.{part} isn't there")
    def get(job):
        part, a, b = job
        for k in range(12):
            try:
                r = s.get(where.get(part) or URL.format(day, part), headers={"Range": f"bytes={a}-{b}"}, timeout=90)
                if r.status_code == 206 and len(r.content) == b - a + 1: where[part] = r.url; return r.content
            except requests.RequestException: pass
            where.pop(part, None); time.sleep(k + 1)
        raise SystemExit(f"gave up on {day}.{part} at byte {a}")
    jobs = [(p, a, min(a + CHUNK, n) - 1) for p, n in ((p, size(p)) for p in ("aa", "ab")) for a in range(0, n, CHUNK)]
    with ThreadPoolExecutor(3) as pool:
        q = collections.deque(); it = iter(jobs)
        for j in it:
            q.append(pool.submit(get, j))
            if len(q) >= 4: yield q.popleft().result()
        while q: yield q.popleft().result()

def files(stream):
    """Name and content of every aircraft file in the tar."""
    buf = b""; pos = 0
    for c in stream:
        buf = buf[pos:] + c; pos = 0
        while len(buf) - pos >= 512:
            h = buf[pos:pos + 512]
            if h[:1] == b"\0": return
            n = int(h[124:136].strip(b"\0 ") or b"0", 8); step = 512 + (n + 511) // 512 * 512
            if len(buf) - pos < step: break
            name = h[:100].rstrip(b"\0").decode("latin1")
            if "/trace_full_" in name and "~" not in name: yield name[-11:-5], buf[pos + 512:pos + 512 + n]
            pos += step

def field(head, key):
    m = re.search(rb'"' + key + rb'":"([^"]*)"', head); return m.group(1).decode("utf8", "replace") if m else ""

def wanted(raw):
    """Worth reading in full: one of the companies' flight numbers, or a position over one of the hubs."""
    return any(b'"flight":"' + c in raw for c in HOUSE) or any(r.search(raw) for r in NEAR.values())

def points(d, base):
    tr = d["trace"]; a = np.zeros(len(tr), POINT); calls = []; cat = ""; last = None
    for i, p in enumerate(tr):
        h = p[3]; o = p[8]; ws = wd = -1; nic = 255
        if o:
            f = (o.get("flight") or "").strip(); cat = o.get("category") or cat; ws = o.get("ws", -1); wd = o.get("wd", -1); nic = o.get("nic", 255)
            if f and f != last: calls.append((base + p[0], f)); last = f
        a[i] = (round((base + p[0]) * 10), round(p[1] * 1e5), round(p[2] * 1e5), -9999 if h == "ground" else (-32768 if h is None else round(h / 25)), 65535 if p[4] is None else min(round(p[4] * 10), 65000),
                65535 if p[5] is None else round(p[5] * 10), -32768 if p[7] is None else max(-30000, min(30000, int(p[7]))), p[6], SRC.get(p[9], 0), int(ws or 0), int(wd or 0), nic)
    return a, calls, cat

def low(a):
    """The hubs this plane was on the ground at, or under 2,500 ft over."""
    out = []; ft = a["alt"].astype("i4") * 25           # heights are in steps of 25 ft in two bytes, so widen them first
    for k, (la, lo, el) in HUBS.items():
        q = (abs(a["lat"] / 1e5 - la) < 0.09) & (abs(a["lon"] / 1e5 - lo) < 0.12)
        if (q & ((a["alt"] == -9999) | ((ft > -1000) & (ft < el + 2500)))).any(): out.append(k)
    return out

def read(day):
    t0 = time.time(); tag = day.replace(".", ""); planes, P, C = [], [], []; seen = opened = 0
    for hexid, blob in files(chunks(day)):
        seen += 1; gz = blob[:2] == b"\x1f\x8b"; head = zlib.decompressobj(31).decompress(blob[:900], 700) if gz else blob[:700]
        kind = field(head, b"t")
        if kind and kind not in TYPES: continue
        opened += 1; raw = zlib.decompress(blob, 31) if gz else blob
        if not wanted(raw): continue
        d = orjson.loads(raw); a, calls, cat = points(d, d["timestamp"] - ZERO)
        if any(OWN.match(c) for _, c in calls): why = "house"
        else:
            why = " ".join(low(a))                      # somebody else's plane, kept if it used a hub and isn't a passenger flight
            if not why or cat[:1] == "C" or not calls or all(SKIP.match(c) for _, c in calls): continue
        k = len(planes); planes.append((k, hexid, field(head, b"r"), kind, field(head, b"desc"), field(head, b"ownOp"), int(d.get("dbFlags") or 0), cat, why, len(a))); P.append(a); C += [(k, t, c) for t, c in calls]
    pts = np.concatenate(P); ac = np.repeat(np.arange(len(P), dtype="i2"), [len(a) for a in P])
    enc = {c: "DELTA_BINARY_PACKED" for c in ("t", "lat", "lon")}
    pq.write_table(pa.table({"ac": ac, **{c: pts[c] for c in POINT.names}}), f"Work/P{tag}.tmp", compression="zstd", compression_level=6, use_dictionary=False, column_encoding=enc, row_group_size=1 << 18)
    pq.write_table(pa.table(dict(zip(["ac", "t", "call"], map(list, zip(*C))))), f"Work/C{tag}.parquet", compression="zstd")
    pq.write_table(pa.table(dict(zip(["ac", "hex", "reg", "type", "descr", "owner", "flags", "cat", "why", "points"], map(list, zip(*planes))))), f"Work/A{tag}.parquet", compression="zstd")
    os.replace(f"Work/P{tag}.tmp", f"Work/P{tag}.parquet")       # written last, so a day that broke off is read again
    print(f"{day}: {seen:,} aircraft in the archive, {opened:,} opened, {len(planes):,} kept, {len(pts):,} positions, {os.path.getsize(f'Work/P{tag}.parquet') / 1e6:.0f} MB, {time.time() - t0:.0f} s", flush=True)

if __name__ == "__main__":
    os.makedirs("Work", exist_ok=True)
    days = sys.argv[1:] or [(FIRST + dt.timedelta(k)).strftime("%Y.%m.%d") for k in range((LAST - FIRST).days + 1)]
    for day in days:
        if len(sys.argv) > 1 or not os.path.exists(f"Work/P{day.replace('.', '')}.parquet"): read(day)
