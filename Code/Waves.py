"""Sort the hub flights into nights and waves, work out when each flight number usually lands or leaves, and how late it was.

The rule: a plane is late by the minutes between its touchdown and the time its flight number usually touches down, which is
the middle one of its other nights of the same kind. With fewer than three other nights there is no usual time and it's left out.
Planes leaving are timed the same way at take-off.

Reads Work/Matched.parquet, writes Work/Hub.parquet.
"""
import numpy as np, pandas as pd

ZERO = pd.Timestamp("2026-11-24", tz="UTC"); NEED = 3; LATE = 15; OTHER = 300        # five hours off is another trip, not a late one
HUBS = {"MEM": ("FedEx", "America/Chicago"), "SDF": ("UPS", "America/New_York"), "LEJ": ("DHL", "Europe/Berlin")}
OWN = {"MEM": {"FDX": "FedEx Express"}, "SDF": {"UPS": "UPS Airlines"}, "LEJ": {"BCS": "European Air Transport", "DHK": "DHL Air UK", "DHX": "DHL International", "DHA": "DHL Air Austria", "BOX": "AeroLogic"}}
# Other airlines whose jets land and leave with the wave, night after night. The data can't say who pays them.
WITH = {"MEM": {}, "SDF": {"ATN": "Air Transport International", "ABX": "ABX Air", "GTI": "Atlas Air", "CJT": "Cargojet", "AJT": "Amerijet"}, "LEJ": {"MNB": "MNG Airlines", "SRR": "Maersk Air Cargo", "WCG": "Warsaw Cargo", "SOP": "Solinair", "SWT": "Swiftair"}}
IN, OUT = (8, 17), (11, 20)                 # the night waves in hours after noon, local time: landing 8 pm to 5 am, leaving 11 pm to 8 am
HOLE = pd.Timestamp("2026-12-17")           # the archive for 18 December is missing planes, see Holes.py

def kind(night, hub, way):
    """Nights that fly the same timetable. Thanksgiving stands alone in America: planes came in on the Wednesday and stayed."""
    k = np.array(["Weeknight"] * 4 + ["Friday", "Saturday", "Sunday"])[night.dt.weekday]; us = hub != "LEJ"; d = night.dt.strftime("%m%d")
    return np.where(us & ((d == "1126") | ((d == "1125") & (way == "Out"))), "Thanksgiving", k)

def usual(H, value, by=("Hub", "Way", "call", "Far", "Kind"), need=NEED, how=np.median):
    """The middle value for the same flight number on its other nights of the same kind, and how many nights that is."""
    out = np.full(len(H), np.nan); n = np.zeros(len(H), int); v = H[value].values.astype(float)
    for i in H.groupby(list(by)).indices.values():
        i = i[np.isfinite(v[i])]
        for k, j in enumerate(i):
            o = np.delete(v[i], k); n[j] = len(o)
            if len(o) >= need: out[j] = how(o)
    return out, n

def hubflights():
    L = pd.read_parquet("Work/Matched.parquet"); out = []
    for hub, (co, tz) in HUBS.items():
        who = {**OWN[hub], **WITH[hub]}; q = L[L.call.str[:3].isin(who) & L.call.str.match(r"^[A-Z]{3}\d") & (L.o.eq(hub) ^ L.d.eq(hub))].copy(); way = q.d.eq(hub)
        q["Hub"] = hub; q["Company"] = co; q["Airline"] = q.call.str[:3].map(who); q["Own"] = q.call.str[:3].isin(OWN[hub]); q["Way"] = np.where(way, "In", "Out"); q["Far"] = np.where(way, q.o, q.d)
        q["at"] = np.where(way, q.on, q.off); q["farat"] = np.where(way, np.where(q.offhow > 0, q.off, np.nan), np.where(q.onhow > 0, q.on, np.nan))
        q["Local"] = (ZERO + pd.to_timedelta(q["at"], unit="s")).dt.tz_convert(tz).dt.tz_localize(None); q["Night"] = (q.Local - pd.Timedelta(hours=12)).dt.normalize()
        q["rough"] = (q.Local - q.Night).dt.total_seconds() / 60 - 720                          # minutes after noon, so a night doesn't break at midnight
        q["clock"] = q.rough.where(np.where(way, q.onhow > 0, q.offhow > 0))                    # a few came or left without being heard near the hub: counted, but not timed
        q["farclock"] = q.clock + (q.farat - q["at"]) / 60; q["ring"] = np.where(way & q.ringheard, q.ringsec / 60, np.nan); out.append(q)
    H = pd.concat(out, ignore_index=True); H["Kind"] = kind(H.Night, H.Hub, H.Way)
    H = H.sort_values(["Hub", "Way", "Night", "call", "points"], ascending=[True, True, True, True, False]); g = H.groupby(["Hub", "Way", "Night", "call", "hex"])      # one flight counted twice
    return H[~((g.cumcount() > 0) & ((H["at"] - g["at"].transform("first")).abs() < 7200))].reset_index(drop=True)

def late(H, need=NEED, how=np.median):
    H["Usual"], H["UsualNights"] = usual(H, "clock", need=need, how=how); H["Late"] = H.clock - H.Usual; far = H.Late.abs() > OTHER; H.loc[far, ["Usual", "Late"]] = np.nan
    u, _ = usual(H, "farclock", need=need, how=how); H["LateFar"] = np.where((H.farclock - u).abs() > OTHER, np.nan, H.farclock - u)         # leaving late for a plane coming in, landing late for one going out
    u, _ = usual(H, "ring", need=need, how=how); H["LateNear"] = H.ring - u; H["LateTrip"] = np.where(H.Way == "In", H.Late - H.LateFar - H.LateNear, H.LateFar - H.Late)
    h = H.Usual.fillna(H.rough) / 60; a, b = np.where(H.Way == "In", IN[0], OUT[0]), np.where(H.Way == "In", IN[1], OUT[1]); H["Wave"] = np.where((h >= a) & (h < b), "Night", "Day")
    H["Circled"] = (H.Way == "In") & (H.turn >= 353); H["WentRound"] = (H.Way == "In") & (H.climb > 1000); return H

if __name__ == "__main__":
    H = late(hubflights()); H.to_parquet("Work/Hub.parquet", compression="zstd"); W = H[(H.Wave == "Night") & (H.Kind == "Weeknight")]
    print(W.groupby(["Hub", "Way"]).agg(flights=("Late", "size"), own=("Own", "mean"), usualknown=("Late", lambda x: x.notna().mean()), within15=("Late", lambda x: (x.dropna().abs() <= 15).mean())).round(2).to_string())
