"""How much the answers move if "late" is defined another way. Writes Outputs/11RuleTest.csv."""
import numpy as np, pandas as pd, Waves as V

B = V.hubflights(); rows = []
def run(name, need=3, how=np.median, own=False, other=300, fridays=False, without=()):
    Q = B[~B.Night.isin(pd.to_datetime(list(without))) & (B.Own | (not own))].reset_index(drop=True)
    if fridays: Q["Kind"] = np.where(Q.Kind == "Friday", "Weeknight", Q.Kind)
    V.OTHER = other; Q = V.late(Q, need=need, how=how); W = Q[(Q.Wave == "Night") & (Q.Night.dt.weekday < 4) & (Q.Night != V.HOLE) & Q.Late.notna()]; s = W[(W.Hub == "MEM") & (W.Night == "2026-12-03")]; i, o = s[s.Way == "In"], s[s.Way == "Out"]
    g = W[W.Night >= "2026-11-24"].groupby(["Hub", "Way", "Night"]).Late; m = g.median()[g.size() >= 30]; d = o.dropna(subset=["LateFar"])
    rows.append({"Rule": name, "StormLanded": len(i), "StormLateIn": round(i.Late.median(), 1), "StormLeft": len(o), "StormLateOut": round(o.Late.median(), 1), "StormOutOver15": round((o.Late > 15).mean(), 3), "StormLandedLate": round(d.LateFar.median(), 1), **{f"{h}Worst{w}": round(m[h][w].max(), 1) for h in ("SDF", "LEJ") for w in ("In", "Out")}})
run("the rule: middle of 3 or more other nights"); run("5 or more other nights", need=5); run("8 or more other nights", need=8); run("average instead of the middle", how=np.mean); run("against its best quarter instead", how=lambda o: np.percentile(o, 25))
run("Fridays counted with Monday to Thursday", fridays=True); run("only the companies' own planes", own=True); run("without Thanksgiving week", without=["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]); run("more than 2 hours off is another trip", other=120)
R = pd.DataFrame(rows); R.to_csv("Outputs/11RuleTest.csv", index=False); print(R[["Rule", "StormLateIn", "StormLateOut", "StormOutOver15"]].to_string(index=False))
