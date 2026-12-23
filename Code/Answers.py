"""The tidy tables in Data/ and the answers in Outputs/, all from Work/Hub.parquet."""
import re, numpy as np, pandas as pd
import Waves as V

H = pd.read_parquet("Work/Hub.parquet"); X = pd.read_parquet("Work/Weather.parquet"); A = pd.read_parquet("Work/Airports.parquet").drop_duplicates("code").set_index("code"); Z = V.ZERO
HOUR = lambda m: "" if not np.isfinite(m) else f"{int(round(m) // 60 + 12) % 24:02d}:{int(round(m)) % 60:02d}"; med = lambda v: np.nan if len(v.dropna()) < 20 else v.median()
utc = lambda s: (Z + pd.to_timedelta(s.round(), unit="s")).dt.tz_localize(None); share = lambda v, k: np.nan if len(v.dropna()) < 20 else (v.dropna() > k).mean()

# one row per flight
H = H.sort_values(["Hub", "Night", "at"]).reset_index(drop=True); H["Flight"] = np.arange(1, len(H) + 1); H["Plane"] = np.unique(H.hex, return_inverse=True)[1] + 1; way = H.Way == "In"; how = np.array(["", "estimated", "heard"])
km = lambda a, b, c, d: 12742 * np.arcsin(np.sqrt(np.sin(np.radians(c - a) / 2) ** 2 + np.cos(np.radians(a)) * np.cos(np.radians(c)) * np.sin(np.radians(d - b) / 2) ** 2)); hub, far = H.Hub, H.Far.replace("", np.nan)
loc = lambda s: pd.concat([(Z + pd.to_timedelta(s[H.Hub == h].round(), unit="s")).dt.tz_convert(V.HUBS[h][1]).dt.tz_localize(None) for h in V.HUBS]).reindex(H.index)
off, on = H.off.where(H.offhow > 0), H.on.where(H.onhow > 0)
F = pd.DataFrame({"Flight": H.Flight, "Company": H.Company, "Hub": H.Hub, "Night": H.Night.dt.strftime("%Y-%m-%d"), "Weekday": H.Night.dt.day_name(), "Kind": H.Kind, "Way": H.Way, "Wave": H.Wave, "Airline": H.Airline, "Own": H.Own, "Number": H.call, "Plane": H.Plane, "Aircraft": H.type,
    "From": np.where(way, H.Far, H.Hub), "To": np.where(way, H.Hub, H.Far), "Km": km(hub.map(A.lat).values, hub.map(A.lon).values, far.map(A.lat).values, far.map(A.lon).values).round(), "OffUtc": utc(off), "OnUtc": utc(on), "OffLocal": loc(off), "OnLocal": loc(on), "OffHow": how[H.offhow], "OnHow": how[H.onhow],
    "UsualLocal": H.Usual.map(HOUR), "UsualNights": H.UsualNights, "MinutesLate": H.Late.round(1), "LateOtherEnd": H.LateFar.round(1), "LateOnTheWay": H.LateTrip.round(1), "LateNearHub": H.LateNear.round(1), "Circled": H.Circled, "WentRound": H.WentRound})
F["Km"] = F.Km.astype("Int32"); F.to_csv("Data/Flights.csv", index=False); P = F.copy(); P["Night"] = pd.to_datetime(P.Night).dt.date
for k in ("Company", "Hub", "Weekday", "Kind", "Way", "Wave", "Airline", "Number", "Aircraft", "From", "To", "OffHow", "OnHow"): P[k] = P[k].astype("category")
for k in ("MinutesLate", "LateOtherEnd", "LateOnTheWay", "LateNearHub"): P[k] = P[k].astype("float32")
P.to_parquet("Data/Flights.parquet", compression="zstd", index=False)
used = sorted(set(F.From) | set(F.To) - {""}); u = A.loc[[c for c in used if c in A.index]]; pd.DataFrame({"Code": u.index, "Name": u["name"].values, "City": u.city.values, "Country": u.country.values, "Lat": u.lat.round(4).values, "Lon": u.lon.round(4).values}).to_csv("Data/Airports.csv", index=False)
r = pd.read_csv("Work/runways.csv"); ids = {A.loc[h, "ident"]: h for h in V.HUBS}; r = r[r.airport_ident.isin(ids) & (r.closed == 0)]; pd.DataFrame({"Hub": r.airport_ident.map(ids), "Runway": r.le_ident + "/" + r.he_ident, "LatA": r.le_latitude_deg, "LonA": r.le_longitude_deg, "LatB": r.he_latitude_deg, "LonB": r.he_longitude_deg, "LengthFt": r.length_ft}).to_csv("Data/Runways.csv", index=False)

# weather on the hub's own clock
X["Local"] = pd.concat([X[X.Hub == h].At.dt.tz_convert(V.HUBS[h][1]).dt.tz_localize(None) for h in V.HUBS]).reindex(X.index); X["Night"] = (X.Local - pd.Timedelta(hours=12)).dt.normalize(); X["c"] = (X.Local - X.Night).dt.total_seconds() / 60 - 720

# one row per hub and night
W = H[H.Wave == "Night"]; W = W[~((W.Hub == "LEJ") & (W.Night == "2026-11-23"))]; W = W[W.Night <= "2026-12-20"]; rows = []       # both ends of the archive cut a night in half
def wave(c, p):
    c = np.sort(c[np.isfinite(c)]); n = [((c >= x) & (c < x + 60)).sum() for x in c]; q = np.percentile(c, [5, 10, 50, 90, 95])
    return {p + "Start": HOUR(q[0]), p + "Half": HOUR(q[2]), p + "End": HOUR(q[4]), p + "Middle80": round(q[3] - q[1]), p + "PeakFrom": HOUR(c[int(np.argmax(n))]), p + "PeakPlanes": int(max(n)), "_" + p + "90": q[3]}
for (h, n), g in W.groupby(["Hub", "Night"]):
    i, o = g[g.Way == "In"], g[g.Way == "Out"]; k = (i if len(i) else o).Kind.iloc[0]; r = {"Company": V.HUBS[h][0], "Hub": h, "Night": n.strftime("%Y-%m-%d"), "Weekday": n.day_name(), "Kind": k, "Complete": n != V.HOLE and not (h == "LEJ" and n == pd.Timestamp("2026-12-18")), "PlanesIn": len(i), "PlanesOut": len(o), "OwnIn": int(i.Own.sum()), "OwnOut": int(o.Own.sum())}
    if len(i) > 9: r |= wave(i.clock.values, "In")
    if len(o) > 9: r |= wave(o.clock.values, "Out")
    s = i.dropna(subset=["Late", "LateFar", "LateNear"]); en = len(s) >= 20
    r |= {"LateIn": med(i.Late), "LateOut": med(o.Late), "InOver15": share(i.Late, 15), "OutOver15": share(o.Late, 15), "InOver30": share(i.Late, 30), "OutOver30": share(o.Late, 30), "AllOver15": share(pd.concat([i.Late, o.Late]), 15), "MinutesOff": med(pd.concat([i.Late, o.Late]).abs()), "LateLanding": med(o.LateFar),
          "MeanLateIn": s.Late.mean() if en else np.nan, "MeanLeaving": s.LateFar.mean() if en else np.nan, "MeanOnTheWay": s.LateTrip.mean() if en else np.nan, "MeanNearHub": s.LateNear.mean() if en else np.nan, "Circled": int(i.Circled.sum()), "WentRound": int(i.WentRound.sum())}
    c = np.sort(i.clock.dropna().values); q = c[(c >= np.percentile(c, 5)) & (c <= np.percentile(c, 90))] if len(c) > 30 else np.array([]); r["LongestPause"] = np.diff(q).max() if len(q) > 5 else np.nan
    x = X[(X.Hub == h) & (X.Night == n)]; a, b = x[(x.c >= 540) & (x.c <= 900)], x[(x.c >= 780) & (x.c <= 1110)]
    if len(a): r |= {"LowestMiles": a.Miles.min(), "LowestBaseFt": a.Base.min(), "VeryLowShare": round((a.Step == 3).mean(), 2), "Thunder": bool(a.Thunder.any()), "HeavyRain": bool(a.HeavyRain.any()), "Snow": bool(a.Snow.any() or b.Snow.any()), "Fog": bool(a.Fog.any()), "FreezingFog": bool(a.FreezingFog.any()), "MaxGustKnots": a.Gust.max(), "LeavingTempC": round((b.TempF.median() - 32) / 1.8, 1)}
    rows.append(r)
N = pd.DataFrame(rows); wk = (N.Kind == "Weeknight") & N.Complete
N["LastTenth"] = np.nan                                                                       # how much later than usual 90% of the planes were in
for h in V.HUBS:
    i = N.index[wk & (N.Hub == h)]; N.loc[i, "LastTenth"] = [N.loc[j, "_In90"] - np.median(N.loc[i.drop(j), "_In90"]) for j in i]
full = wk & N.LateOut.notna(); N["Pick"] = ""
for h in V.HUBS:                                                                              # worst: most planes over 15 minutes late. Typical: planes closest to their usual minute, from the weeks with weather
    q = N[full & (N.Hub == h)]; N.loc[q.AllOver15.idxmax(), "Pick"] = "Worst"; q = q[(q.Night >= "2026-11-30") & (q.Pick == "")]; N.loc[q.MinutesOff.idxmin(), "Pick"] = "Typical"
N.loc[(N.Hub == "MEM") & (N.Night == "2026-12-02") & (N.Pick == ""), "Pick"] = "DayBefore"            # Memphis 24 hours before the storm, to draw beside it
dec = {c: 1 for c in N.columns if N[c].dtype == float}; dec |= {c: 3 for c in N.columns if "Over" in c}; N = N.round(dec); N.drop(columns=["_In90", "_Out90"]).to_csv("Data/Nights.csv", index=False)

# a count for every quarter of an hour, with the weather beside it
q = []
for (h, n), g in H[H.Night.between("2026-11-23", "2026-12-21")].groupby(["Hub", "Night"]):
    e = np.arange(0, 1441, 15); i, o = g[g.Way == "In"], g[g.Way == "Out"]; i, o = i[i.clock.notna()], o[o.clock.notna()]; fi, fo = i.farclock.values, o.farclock.values; x = X[(X.Hub == h) & (X.Night >= n - pd.Timedelta(days=1)) & (X.Night <= n)]; w = {}
    if len(x):
        y = x.assign(m=(x.Local - n).dt.total_seconds() / 60 - 720).sort_values("m"); j = np.searchsorted(y.m.values, e[:-1] + 7.5, "right") - 1; ok = (j >= 0) & (e[:-1] + 7.5 - y.m.values[np.maximum(j, 0)] < 120)
        w = {c: np.where(ok, y[s].values[np.maximum(j, 0)].astype(float), np.nan) for c, s in (("Miles", "Miles"), ("BaseFt", "Base"), ("Thunder", "Thunder"), ("Rain", "Rain"), ("Snow", "Snow"), ("Fog", "Fog"), ("TempF", "TempF"))}
    q.append(pd.DataFrame({"Company": V.HUBS[h][0], "Hub": h, "Night": n.strftime("%Y-%m-%d"), "Local": [n + pd.Timedelta(hours=12, minutes=int(m)) for m in e[:-1]], "Landings": np.histogram(i.clock, e)[0], "TakeOffs": np.histogram(o.clock, e)[0], "ComingIn": [int(((fi <= m) & (i.clock.values > m)).sum()) for m in e[:-1]], "GoingOut": [int(((o.clock.values <= m) & (fo > m)).sum()) for m in e[:-1]], **w}))
Q = pd.concat(q); Q = Q[(Q.Landings + Q.TakeOffs + Q.ComingIn + Q.GoingOut) > 0]
for c in ("Thunder", "Rain", "Snow", "Fog"): Q[c] = Q[c].astype("Int8")
Q.to_csv("Data/Quarters.csv", index=False)

# the answers
O = N[wk & ~((N.Hub != "LEJ") & (N.Night == "2026-11-25"))]; O = O[O.Pick != "Worst"]; row = []
for h in V.HUBS:
    g = O[O.Hub == h]; cl = lambda c: HOUR(np.median([(int(s[:2]) * 60 + int(s[3:]) - 720) % 1440 for s in g[c]])); w = N[(N.Hub == h) & (N.Pick == "Worst")].iloc[0]; f = W[(W.Hub == h) & W.Night.isin(pd.to_datetime(g.Night))]; hit = lambda s: (f[f.Way == s].Late.dropna().abs() <= 15).mean()
    row.append({"Company": V.HUBS[h][0], "Hub": h, "OrdinaryNights": len(g), "PlanesIn": g.PlanesIn.median(), "OfThoseOwn": g.OwnIn.median(), "InStart": cl("InStart"), "InHalf": cl("InHalf"), "InEnd": cl("InEnd"), "InMiddle80": g.InMiddle80.median(), "InPeakFrom": cl("InPeakFrom"), "InPeakPlanes": g.InPeakPlanes.median(), "PlanesOut": g.PlanesOut.median(), "OutStart": cl("OutStart"), "OutHalf": cl("OutHalf"), "OutEnd": cl("OutEnd"), "OutMiddle80": g.OutMiddle80.median(), "OutPeakFrom": cl("OutPeakFrom"), "OutPeakPlanes": g.OutPeakPlanes.median(),
        "LandWithin15": round(hit("In"), 3), "LeaveWithin15": round(hit("Out"), 3), "InOver15": g.InOver15.median(), "OutOver15": g.OutOver15.median(), "LateInFrom": g.LateIn.min(), "LateInTo": g.LateIn.max(), "LateOutFrom": g.LateOut.min(), "LateOutTo": g.LateOut.max(), "WorstNight": w.Night, "WorstLateIn": w.LateIn, "WorstLateOut": w.LateOut, "WorstInOver15": w.InOver15, "WorstOutOver15": w.OutOver15, "TypicalNight": N[(N.Hub == h) & (N.Pick == "Typical")].Night.iloc[0]})
C = pd.DataFrame(row); C.to_csv("Outputs/1Companies.csv", index=False)
N[wk][["Company", "Hub", "Night", "Weekday", "PlanesIn", "PlanesOut", "LateIn", "InOver15", "InOver30", "LateOut", "OutOver15", "OutOver30", "AllOver15", "MeanLateIn", "MeanLeaving", "MeanOnTheWay", "MeanNearHub", "Circled", "LongestPause", "LowestMiles", "LowestBaseFt", "VeryLowShare", "Thunder", "Snow", "Fog", "LeavingTempC", "Pick"]].to_csv("Outputs/2LateByNight.csv", index=False)
p = N[wk & N.LateOut.notna()][["Company", "Hub", "Night", "LateIn", "LastTenth", "LateOut", "LateLanding"]].copy(); p["WonBackInSort"] = (p.LastTenth - p.LateOut).where(p.LateIn > 10).round(1); p["WonBackInAir"] = (p.LateOut - p.LateLanding).round(1); p.to_csv("Outputs/3PassedOn.csv", index=False)

# why planes that landed 15 minutes late or more were late, and what becomes of one late plane
S = W[(W.Kind == "Weeknight") & (W.Way == "In")].dropna(subset=["Late", "LateFar", "LateNear"]); S = S[S.Night != V.HOLE]; S = S[S.Late > 15]; r = []
for h in V.HUBS:
    worst = pd.Timestamp(C[C.Hub == h].WorstNight.iloc[0])
    for name, g in (("Ordinary nights", S[(S.Hub == h) & (S.Night != worst)]), ("Worst night", S[(S.Hub == h) & (S.Night == worst)])): t = g.Late.sum(); r.append({"Company": V.HUBS[h][0], "Hub": h, "Nights": name, "LatePlanes": len(g), "LeftLate": round(g.LateFar.sum() / t, 3), "OnTheWay": round(g.LateTrip.sum() / t, 3), "NearHub": round(g.LateNear.sum() / t, 3)})
pd.DataFrame(r).to_csv("Outputs/4WhyLate.csv", index=False)
I = W[(W.Way == "In")].sort_values("at"); B = W[(W.Way == "Out") & (W.Kind == "Weeknight")].sort_values("at"); B = B.join(B.groupby(["Hub", "Night"]).Late.median().rename("Mid"), on=["Hub", "Night"])
J = pd.merge_asof(B[["Hub", "hex", "at", "Night", "Late", "Mid"]], I[["Hub", "hex", "at", "Late"]].rename(columns={"at": "inat", "Late": "Landed"}), left_on="at", right_on="inat", by=["Hub", "hex"], direction="backward", tolerance=43200).dropna(subset=["Landed", "Late"]); J["Than"] = J.Late - J.Mid
J = J.merge(C[["Hub", "WorstNight"]]); J = J[(J.Night != pd.to_datetime(J.WorstNight)) & (J.Night != V.HOLE)]; r = []
for h in V.HUBS:
    for lab, a, b in (("on time or early", -300, 15), ("15 to 30", 15, 30), ("30 to 60", 30, 60), ("over 60", 60, 300)):
        g = J[(J.Hub == h) & (J.Landed >= a) & (J.Landed < b)]; r.append({"Company": V.HUBS[h][0], "Hub": h, "LandedMinutesLate": lab, "Planes": len(g), "OwnDepartureLate": round(g.Late.median(), 1), "AgainstTheOthersThatNight": round(g.Than.median(), 1), "HoursOnTheGround": round((g["at"] - g.inat).median() / 3600, 1)})
pd.DataFrame(r).to_csv("Outputs/5OneLatePlane.csv", index=False)

# the storm, every landing and take-off in order
s = W[(W.Hub == "MEM") & (W.Night == "2026-12-03")].sort_values("at"); s = s[s.clock.notna()]; pd.DataFrame({"Local": s.Local.dt.strftime("%Y-%m-%d %H:%M:%S"), "Way": s.Way, "Number": s.call, "Other": s.Far, "MinutesLate": s.Late.round(1), "LeftLate": s.LateFar.where(s.Way == "In").round(1), "Circled": s.Circled}).to_csv("Outputs/6TheStorm.csv", index=False)
g = N[(N.Hub == "LEJ") & N.Kind.isin(["Weeknight"]) & N.Complete & N.LowestBaseFt.notna() | (N.Hub == "LEJ") & N.Kind.eq("Weeknight") & N.VeryLowShare.eq(0)]; g[["Night", "Weekday", "VeryLowShare", "LowestMiles", "LowestBaseFt", "Fog", "PlanesIn", "LateIn", "InOver15", "MeanNearHub"]].sort_values("VeryLowShare", ascending=False).to_csv("Outputs/7LowCloudLeipzig.csv", index=False)
# time won back in the air: how much later than usual planes land, less how much later than usual they left
o = W[(W.Way == "Out") & (W.Kind == "Weeknight") & (W.Night != V.HOLE)].dropna(subset=["Late", "LateFar"]); r = []
for h, g in [(h, o[o.Hub == h]) for h in V.HUBS] + [("All", o)]:
    d = g.LateFar - g.Late; z = g.Late > 30; r.append({"Hub": h, "Flights": len(g), "Change": round(d.median(), 1), "ChangeLowQuarter": round(d.quantile(.25), 1), "ChangeHighQuarter": round(d.quantile(.75), 1), "Left30Late": int(z.sum()), "TheirChange": round(d[z].median(), 1)})
pd.DataFrame(r).to_csv("Outputs/8InTheAir.csv", index=False)

# holidays: planes that came in the night before Thanksgiving and stayed, and Leipzig's regulars that didn't come on 8 December
r = []
for h in V.HUBS:
    i = H[(H.Hub == h) & (H.Way == "In") & (H.Wave == "Night") & (H.Night == "2026-11-25")].drop_duplicates("hex"); t = H[(H.Hub == h) & (H.Way == "Out")]; a = set(t[t.Local.between("2026-11-25 20:00", "2026-11-26 20:00")].hex); b = set(t[t.Local.between("2026-11-26 20:00", "2026-11-27 12:00")].hex)
    r.append({"Company": V.HUBS[h][0], "Hub": h, "PlanesInWednesdayNight": len(i), "LeftByThursdayEvening": int(i.hex.isin(a).sum()), "StayedUntilThursdayNight": int((~i.hex.isin(a) & i.hex.isin(b)).sum())})
pd.DataFrame(r).to_csv("Outputs/9Thanksgiving.csv", index=False)
g = W[(W.Hub == "LEJ") & (W.Way == "In") & (W.Kind == "Weeknight") & (W.Night != V.HOLE)]; c = g.groupby("call").agg(Nights=("Night", "nunique"), From=("Far", lambda x: x.mode()[0])); c = c[c.Nights >= 0.75 * g.Night.nunique()]; m = c[~c.index.isin(g[g.Night == "2026-12-08"].call)].reset_index(names="Number"); m["Country"] = m.From.map(A.country); m.to_csv("Outputs/10MissingOn8December.csv", index=False)
print(C.T.to_string(header=False)); print(p[p.LateIn > 10].to_string(index=False)); print(pd.read_csv("Outputs/4WhyLate.csv").to_string(index=False)); print(pd.read_csv("Outputs/5OneLatePlane.csv").to_string(index=False)); print(pd.read_csv("Outputs/7LowCloudLeipzig.csv").head(6).to_string(index=False))
