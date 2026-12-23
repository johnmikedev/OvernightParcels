# Overnight parcels

![Planes coming into Memphis on an ordinary night and on the night of the storm](Outputs/Cover.png)

FedEx, UPS and DHL sort their parcels at night. Planes from everywhere land at one airport, the parcels change planes, and they all leave again before dawn. In this project I followed those planes for 28 nights before Christmas 2026 to see what happens when they come in late.

The airports are Memphis (FedEx), Louisville (UPS) and Leipzig (DHL).

## Data

- Plane positions: [adsb.lol](https://github.com/adsblol/globe_history_2026), 24 November to 21 December 2026
- Weather reports: [Iowa State University](https://mesonet.agron.iastate.edu/request/download.phtml)
- Airports and runways: [OurAirports](https://github.com/davidmegginson/ourairports-data)

## Method

There is no timetable in the data. So a plane is late here if it lands after the usual time of its flight number, which is the middle one of its other nights. Planes leaving are judged the same way. Monday to Thursday nights share a timetable, so I compare those with each other.

I tried eight other versions of the rule and the main finding stayed the same (`Outputs/11RuleTest.csv`).

## Findings

On an ordinary night 150 planes land at Memphis, 62 of them in the busiest hour.

On Thursday 3 December a thunderstorm came over the airport in the middle of it. Between 1:23 and 2:00 in the morning only one plane landed. 22 planes flew circles before they could land. Then the parcels were sorted and the planes left again. All 135 that I can judge left more than 15 minutes late, and the middle one was 51 minutes late. It was still 51 minutes late when it landed.

Planes don't catch up in the air. Over all the weeknights, 421 planes left more than half an hour late, and they landed just as late.

One late plane is no problem. On ordinary nights 58 FedEx planes landed over an hour late and still left with the others.

Fog did very little. Leipzig had three weeknights with fog or very low cloud, and DHL's wave was at most 4 minutes late.

When a plane lands late, about 9 out of 10 of the minutes were lost before it took off.

## Comparing the companies

FedEx and UPS land about the same number of planes, but FedEx lands most of them (80%) in 135 minutes and UPS takes 193. DHL has about half as many. So the same storm would hurt FedEx more, and I wouldn't rank them on it. Louisville ran on time that night. On UPS's worst weeknight the middle plane came in 9 minutes late. On DHL's it left 16 minutes late, in light snow, so I guess they had to de-ice.

## Limits

I can see planes, not parcels. Each flight is only compared with itself, so a company that is late every night would look fine. It was one storm. The archive for 18 December has planes missing, so the night of 17 December isn't in the comparisons.

## The Power BI report

![The storm map in Power BI](PowerBI/Screens/TheMap.png)

Open `PowerBI/OvernightParcels.pbix`, the data is inside. Press play on the first page and both nights run at the same minute. The other three pages show a night you pick plane by plane, all 28 nights at the three airports, and whether late planes won time back.

The same report is there as text files too, `OvernightParcels.pbip`. For that one you have to change one line, `DataFolder` in `OvernightParcels.SemanticModel/definition/expressions.tmdl`, to the folder where you keep `PowerBI/Data`.

## Files

- `Data/` has the tables, explained in `Data/Fields.md`
- `Outputs/` has the answers
- `PowerBI/` has the report
- `docs/` is the live page, where you can run both nights minute by minute and open any of the others
- `Code/` has the scripts, and `Code/Check.py` counts every number on this page again

## Running it

```
pip install duckdb numpy pandas pyarrow numba scipy orjson requests
python3 Code/Check.py     # check the numbers
sh Run.sh                 # everything from the start, it streams about 95 GB
```

The code is under the MIT license. The flight data comes from adsb.lol, so `Data/` is under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).
