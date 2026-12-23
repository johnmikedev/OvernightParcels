"""Is a day's archive complete? A plane that wasn't heard all day but turns up afterwards at another airport must have flown unheard.

On a complete day that's none or one plane out of about 750. Writes Outputs/ArchiveHoles.csv.
"""
import numpy as np, pandas as pd
ZERO = pd.Timestamp("2026-11-24", tz="UTC"); L = pd.read_parquet("Work/Matched.parquet").sort_values(["hex", "t0"])
CO = {"FDX": "FedEx", "UPS": "UPS", "BCS": "DHL", "DHK": "DHL", "DHX": "DHL", "BOX": "DHL"}; L = L[L.house & L.call.str.match(r"^(FDX|UPS|BCS|DHK|DHX|BOX)\d")]; L["co"] = L.call.str[:3].map(CO); rows = []
for k in range(1, 27):
    a, b = k * 86400, (k + 1) * 86400; before = L[(L.t1 > a - 2 * 86400) & (L.t1 < a)].groupby("hex").last(); that = set(L[(L.t1 > a) & (L.t0 < b)].hex); after = L[L.t0 >= b].groupby("hex").first()
    gone = [h for h in before.index if h not in that and h in after.index]; moved = [h for h in gone if before.d[h] and after.o[h] and before.d[h] != after.o[h]]
    r = {"Day": (ZERO + pd.Timedelta(days=k)).strftime("%Y-%m-%d"), "PlanesActiveBefore": len(before), "NotHeardThatDay": len(gone), "MovedUnheard": len(moved)}
    for co in ("FedEx", "UPS", "DHL"): r["Moved" + co] = sum(before.co[h] == co for h in moved)
    rows.append(r)
R = pd.DataFrame(rows); R.to_csv("Outputs/ArchiveHoles.csv", index=False); print("days with more than 3 planes that moved unheard:"); print(R[R.MovedUnheard > 3].to_string(index=False)); print("all days:", R.MovedUnheard.tolist())
