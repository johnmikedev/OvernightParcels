"""Counts every number in the README again, in a different way from Answers.py, and prints ok or NO for each.

First from the raw positions if they are in Work/ (landings and take-offs found with a much simpler rule than Flights.py),
then from Data/Flights.csv in SQL, working out the usual times from scratch.
"""
import os, re, numpy as np, pandas as pd, duckdb
T = re.sub(r"\s+", " ", open("README.md").read()); bad = []; c = duckdb.connect(); c.execute("SET threads=1"); q = lambda s: c.execute(s).fetchall()
def say(ok, what, found): print("ok " if ok else "NO ", what, "|", found); bad.append(what) if not ok else None
def want(text, found): say(text in T, text, found)

# 1. Raw positions: a plane that was over 15 km away, then under 1,000 ft within 6 km of the airport, has landed. The other way round it has left.
HUB = {"MEM": (35.0424, -89.9767, 341, 6, "^FDX[0-9]"), "SDF": (38.1744, -85.7360, 501, 5, "^UPS[0-9]")}; raw = []
for night in pd.date_range("2026-11-30", "2026-12-16"):
    d = (night + pd.Timedelta(days=1)).strftime("%Y%m%d")
    if night.weekday() > 3 or not os.path.exists(f"Work/P{d}.parquet"): continue
    P = pd.read_parquet(f"Work/P{d}.parquet", columns=["ac", "t", "lat", "lon", "alt", "gs"]); C = pd.read_parquet(f"Work/C{d}.parquet"); zero = (night + pd.Timedelta(days=1) - pd.Timestamp("2026-11-24")).total_seconds(); P["s"] = P.t / 10 - zero; C["s"] = C.t - zero
    for hub, (la, lo, el, back, code) in HUB.items():
        km = np.hypot((P.lat / 1e5 - la) * 111.13, (P.lon / 1e5 - lo) * 111.32 * np.cos(np.radians(la))); near = (km < 6) & (P.alt > -9000) & (P.alt * 25.0 < el + 1000) & (P.gs > 800) & (P.gs < 2500)
        for ac, g in P[near].groupby("ac"):
            if not C[(C.ac == ac) & C.call.str.match(code)].size: continue
            whole = (P.ac == ac).values; s, k = P.s.values[whole], km.values[whole]; v = g.s.sort_values().values
            for w in np.split(v, np.flatnonzero(np.diff(v) > 900) + 1):
                came = (k[(s > w[0] - 720) & (s < w[0])] > 15).any(); went = (k[(s < w[-1] + 720) & (s > w[-1])] > 15).any(); at = lambda x: next(iter(C[(C.ac == ac) & (C.s <= x + 60)].sort_values("s").call.tail(1)), "")
                for yes, x, way, a, b in ((came, w[-1], "In", 20, 29), (went, w[0], "Out", 23, 32)):
                    h = x / 3600 - back + 24
                    if yes and a <= h < b and re.match(code, at(x)): raw.append((hub, night.strftime("%Y-%m-%d"), way, at(x), round((h - 24) * 60, 2)))
F = "read_csv('Data/Flights.csv', nullstr='')"; c.execute(f"CREATE TABLE f AS SELECT *, CASE WHEN Way='In' THEN OnLocal ELSE OffLocal END AS moment FROM {F}"); c.execute("ALTER TABLE f ADD COLUMN m DOUBLE"); c.execute("UPDATE f SET m=epoch(moment - CAST(Night AS TIMESTAMP))/60 - 720")
if raw:
    R = pd.DataFrame(raw, columns=["Hub", "Night", "Way", "Number", "MinutesAfterMidnight"]); R.to_csv("Outputs/12RawRecount.csv", index=False)
R = pd.read_csv("Outputs/12RawRecount.csv"); print(f"raw recount: {len(R):,} landings and take-offs on {R.Night.nunique()} weeknights at Memphis and Louisville", "(counted now)" if raw else "(from the last run, Work/ has no positions)")
J = c.execute("SELECT r.*, f.m - 720 - r.MinutesAfterMidnight AS d FROM R r LEFT JOIN f ON f.Hub=r.Hub AND CAST(f.Night AS VARCHAR)=r.Night AND f.Way=r.Way AND f.Number=r.Number").df(); n = q("SELECT count(*) FROM f WHERE Own AND Wave='Night' AND Hub IN ('MEM','SDF') AND CAST(Night AS VARCHAR) IN (SELECT DISTINCT Night FROM R) AND ((Way='In' AND m BETWEEN 480 AND 1020) OR (Way='Out' AND m BETWEEN 660 AND 1200))")[0][0]
say(abs(len(R) - n) / n < 0.01, "the same number of planes", f"{len(R)} raw, {n} in Flights.csv"); say((J.d.abs() < 1).mean() > 0.98, "times within a minute", f"{(J.d.abs() < 1).mean():.1%}, middle difference {J.d.abs().median() * 60:.0f} s, not matched {J.d.isna().sum()}")
s = R[(R.Hub == "MEM") & (R.Night == "2026-12-03")]; x = np.sort(s[s.Way == "In"].MinutesAfterMidnight); say(((x > 83.99) & (x < 119.5)).sum() == 1, "one landing between 1:23 and 2:00, raw", [f"{int(v // 60)}:{int(v % 60):02d}" for v in x if 80 < v < 124]); say(True, "raw storm night", f"{(s.Way == 'In').sum()} in, {(s.Way == 'Out').sum()} out")

# 2. Usual times from scratch: the middle time of the same number's other nights of the same kind
c.execute("""CREATE TABLE u AS SELECT a.Flight, count(b.m) n, median(b.m) usual FROM f a JOIN f b ON a.Hub=b.Hub AND a.Way=b.Way AND a.Number=b.Number AND a.Kind=b.Kind AND coalesce(a."From",'')=coalesce(b."From",'') AND coalesce(a."To",'')=coalesce(b."To",'') AND a.Flight<>b.Flight GROUP BY 1""")
c.execute("CREATE TABLE g AS SELECT f.*, CASE WHEN n>=3 AND abs(m-usual)<=300 THEN m-usual END late FROM f LEFT JOIN u USING(Flight) WHERE Wave='Night'")
z = q("SELECT max(abs(late-MinutesLate)), count(*) FILTER ((late IS NULL)<>(MinutesLate IS NULL)) FROM g")[0]; say(z[0] < 0.1 and z[1] == 0, "minutes late agree on every flight", z)
WK = "Kind='Weeknight' AND Night BETWEEN '2026-11-23' AND '2026-12-20' AND Night<>'2026-12-17' AND NOT (Hub='LEJ' AND Night='2026-11-23')"; ST = "Hub='MEM' AND Night='2026-12-03'"
want("28 nights", q("SELECT count(DISTINCT Night) FROM g WHERE Hub='MEM' AND Night<='2026-12-20'"))
night = pd.DataFrame(q(f"SELECT Hub, CAST(Night AS VARCHAR), list(m ORDER BY m) FILTER (m IS NOT NULL) FROM g WHERE Way='In' AND {WK} AND NOT (Hub='MEM' AND Night='2026-12-03') AND NOT (Hub='SDF' AND Night='2026-12-14') AND NOT (Hub='LEJ' AND Night='2026-11-26') AND NOT (Hub<>'LEJ' AND Night='2026-11-25') GROUP BY 1,2"), columns=["h", "n", "m"])
k = night.assign(planes=night.m.map(len), span=night.m.map(lambda v: np.percentile(v, 90) - np.percentile(v, 10)), hour=night.m.map(lambda v: max(np.searchsorted(v, x + 60) - i for i, x in enumerate(v)))).groupby("h")[["planes", "span", "hour"]].median()
want(f"{k.planes['MEM']:.0f} planes land at Memphis", k.planes.to_dict()); want(f"{k.hour['MEM']:.0f} of them in the busiest hour", k.hour.to_dict()); want(f"in {k.span['MEM']:.0f} minutes and UPS takes {k.span['SDF']:.0f}", k.span.round(1).to_dict()); say(0.45 < k.planes["LEJ"] / k.planes["MEM"] < 0.6 and abs(k.planes["SDF"] / k.planes["MEM"] - 1) < 0.05, "UPS about the same, DHL about half", k.planes.to_dict())
v = [r[0] for r in q(f"SELECT m FROM g WHERE {ST} AND Way='In' AND m BETWEEN 802 AND 842 ORDER BY m")]; say("Between 1:23 and 2:00 in the morning only one plane landed" in T and len(v) == 3 and int(v[0]) == 803 and int(v[-1]) in (839, 840), "Between 1:23 and 2:00 only one plane landed", [f"{int(x // 60 - 12)}:{int(x % 60):02d}" for x in v])
W = pd.read_csv("Data/WeatherMEM.csv"); w = W[W.valid.between("2026-12-04 07:00", "2026-12-04 08:59") & W.wxcodes.str.contains("TS")]; say(len(w) >= 3, "thunderstorm in the airport's own reports", list(w.valid.str[11:]))
want(f"{q(f'SELECT count(*) FROM g WHERE {ST} AND Circled')[0][0]} planes flew circles", "other Memphis weeknights: " + str(q(f"SELECT max(n) FROM (SELECT count(*) FILTER (Circled) n FROM g WHERE Hub='MEM' AND {WK} AND Night<>'2026-12-03' GROUP BY Night)")[0][0]) + " at most")
o = q(f"SELECT count(late), count(*) FILTER (late>15), median(late), median(LateOtherEnd) FROM g WHERE {ST} AND Way='Out'")[0]; say(o[0] == o[1], "every plane that can be judged", o[:2]); want(f"All {o[1]} that I can judge left more than 15 minutes late", o[1]); want(f"the middle one was {o[2]:.0f} minutes late", o[2]); want(f"still {o[3]:.0f} minutes late when it landed", o[3])
a = q(f"SELECT count(*), median(LateOtherEnd-late) FROM g WHERE Way='Out' AND {WK} AND late>30 AND LateOtherEnd IS NOT NULL")[0]; want(f"{a[0]} planes left more than half an hour late, and they landed just as late", f"change {a[1]:.1f} min"); say(abs(a[1]) < 2, "no time won back in the air", a[1])
i = pd.DataFrame(q("SELECT Plane, epoch(moment), late FROM g WHERE Hub='MEM' AND Way='In' AND m IS NOT NULL ORDER BY 2"), columns=["p", "t", "landed"]); b = pd.DataFrame(q(f"SELECT Plane, epoch(moment), late, median(late) OVER (PARTITION BY Night) FROM g WHERE Hub='MEM' AND Way='Out' AND m IS NOT NULL AND {WK} ORDER BY 2"), columns=["p", "t", "left", "mid"]); b["night"] = pd.to_datetime(b.t, unit="s") - pd.Timedelta(hours=12)
j = pd.merge_asof(b, i.assign(in_=i.t), on="t", by="p", tolerance=43200).dropna(subset=["landed", "left"]); j = j[(j.landed > 60) & (j.night.dt.date != pd.Timestamp("2026-12-03").date())]; want(f"{len(j)} FedEx planes landed over an hour late and still left with the others", f"middle one {(j.left - j.mid).median():+.1f} min against the rest")
S = pd.DataFrame(q(f"SELECT Hub, CAST(Night AS VARCHAR), Way, median(late) FROM g WHERE {WK} GROUP BY 1,2,3 HAVING count(late)>=20"), columns=["h", "n", "w", "late"]); X = pd.read_csv("Data/WeatherEDDP.csv"); X["at"] = pd.to_datetime(X.valid) + pd.Timedelta(hours=1); X["n"] = (X["at"] - pd.Timedelta(hours=12)).dt.strftime("%Y-%m-%d"); X = X[(X["at"].dt.hour >= 21) | (X["at"].dt.hour < 3)]
low = lambda m: min([int(e) for e in re.findall(r"\b(?:BKN|OVC|VV)(\d{3})", m.split(" TEMPO")[0].split(" BECMG")[0])] or [999]) < 5; X["low"] = X.metar.map(low) | (pd.to_numeric(X.vsby, errors="coerce") < 1); f = X.groupby("n").low.mean(); L = S[(S.h == "LEJ") & (S.w == "In")].set_index("n").late; fog = L[[n for n in L.index if f.get(n, 0) > 0.5]]
say(len(fog) == 3, "three weeknights with fog or very low cloud at Leipzig", fog.round(1).to_dict()); want(f"at most {fog.max():.0f} minutes late", fog.max())
lost = pd.DataFrame(q(f"SELECT Hub, sum(LateOtherEnd)/sum(late) FROM g WHERE Way='In' AND {WK} AND late>15 AND LateOtherEnd IS NOT NULL AND LateNearHub IS NOT NULL AND NOT ({ST}) GROUP BY 1")); say(lost[1].between(.84, .96).all() and "about 9 out of 10 of the minutes" in T, "about 9 out of 10 of the minutes were lost before take-off", lost.round(2).values.tolist())
g = lambda h, w, n: S[(S.h == h) & (S.w == w) & (S.n == n)].late.iloc[0]; want(f"worst weeknight the middle plane came in {g('SDF', 'In', '2026-12-14'):.0f} minutes late", g("SDF", "In", "2026-12-14")); want(f"On DHL's it left {g('LEJ', 'Out', '2026-11-26'):.0f} minutes late", g("LEJ", "Out", "2026-11-26")); say(S[(S.h == "SDF") & (S.w == "In")].late.max() == g("SDF", "In", "2026-12-14"), "14 December was UPS's latest wave", "yes")
say("Louisville ran on time that night" in T and abs(g("SDF", "In", "2026-12-03")) < 5 and abs(g("SDF", "Out", "2026-12-03")) < 5, "Louisville ran on time that night", (round(g("SDF", "In", "2026-12-03"), 1), round(g("SDF", "Out", "2026-12-03"), 1)))
t = pd.read_csv("Outputs/11RuleTest.csv"); say(len(t) == 9 and t.StormOutOver15.min() > .95, "eight other versions of the rule", f"{t.StormOutOver15.min():.0%} to {t.StormOutOver15.max():.0%} over 15 minutes late"); h = pd.read_csv("Outputs/ArchiveHoles.csv"); say(h.MovedUnheard.idxmax() == h.index[h.Day == "2026-12-18"][0], "18 December has planes missing", int(h.MovedUnheard.max()))
raise SystemExit(f"{len(bad)} don't match: {bad}" if bad else print("every number matches"))
