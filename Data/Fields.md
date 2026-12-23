# What the columns mean

Times called Local are on the hub's own clock (Memphis UTC-6, Louisville UTC-5, Leipzig UTC+1), also for the far end of a flight. A night carries the date of its evening: the night of 3 December ends on the morning of the 4th.

## Flights.csv and Flights.parquet, one row per flight into or out of a hub

| Column | Meaning |
|---|---|
| Flight | Row number, the key to the two track files |
| Company, Hub | FedEx at MEM (Memphis), UPS at SDF (Louisville), DHL at LEJ (Leipzig) |
| Night, Weekday | Date and day of the evening |
| Kind | Nights that share a timetable: Weeknight (Monday to Thursday), Friday, Saturday, Sunday, Thanksgiving (America only) |
| Way | In or Out, seen from the hub |
| Wave | Night if it usually lands from 20:00 to 05:00, or leaves from 23:00 to 08:00. Otherwise Day |
| Airline | Who flew it, from the flight number |
| Own | True for the company's own airlines (for DHL that includes AeroLogic, half owned by DHL). False for airlines like Atlas or Solinair whose jets come and go with the wave every night. The data can't say who pays them |
| Number | Flight number as the plane sends it |
| Plane | A number for the aircraft, so a landing can be tied to the next take-off |
| Aircraft | Type code. Empty if the source doesn't know it. Two new FedEx 767s are listed as B762 there |
| From, To | Airport codes, see Airports.csv |
| Km | Straight distance between the two |
| OffUtc, OnUtc | Wheels off and wheels on, UTC. Empty if that end wasn't heard |
| OffLocal, OnLocal | The same on the hub's clock |
| OffHow, OnHow | heard: tracked down to the runway. estimated: last position plus the time to cover the rest |
| UsualLocal | When this flight number usually lands at (or leaves) the hub: the middle one of its other nights of the same kind |
| UsualNights | How many other nights that is. Under 3 there's no usual time |
| MinutesLate | Minutes after the usual time at the hub, minus means early. Empty without a usual time, or if it's over 5 hours off |
| LateOtherEnd | The same at the other end: leaving late for a plane coming in, landing late for one going out |
| LateOnTheWay | Minutes lost in between (coming in: before the last 185 km) |
| LateNearHub | Coming in: minutes lost in the last 185 km |
| Circled | Coming in: flew at least one full circle in the last 600 km |
| WentRound | Coming in: was low near the runway and climbed over 1,000 ft again |

## Nights.csv, one row per hub and night, night wave only

| Column | Meaning |
|---|---|
| Complete | False for the nights cut by the hole in the 18 December archive. Leave those out of comparisons |
| PlanesIn, PlanesOut, OwnIn, OwnOut | Planes in each wave, and how many were the company's own |
| InStart, InHalf, InEnd | Local time when 5%, 50% and 95% of the planes had landed. The Out columns are the same for take-offs |
| InMiddle80 | Minutes between 10% and 90% of the landings. Small means tight |
| InPeakFrom, InPeakPlanes | Start of the busiest 60 minutes, and the planes in it |
| LateIn, LateOut | Minutes late of the middle plane |
| InOver15, OutOver15, InOver30, OutOver30, AllOver15 | Share of planes over 15 or 30 minutes late |
| MinutesOff | Middle distance from the usual time, early or late |
| LateLanding | Minutes late of the middle outbound plane when it lands at the other end |
| MeanLateIn | Average minutes late coming in, which is the sum of MeanLeaving, MeanOnTheWay and MeanNearHub |
| Circled, WentRound | Planes that did |
| LongestPause | Longest gap between two landings during the wave, minutes |
| LowestMiles, LowestBaseFt | Worst visibility (miles) and lowest cloud base (feet) from 21:00 to 03:00 |
| VeryLowShare | Share of reports with visibility under 1 mile or cloud under 500 ft |
| Thunder, HeavyRain, Snow, Fog, FreezingFog, MaxGustKnots | Seen in the reports during the wave |
| LeavingTempC | Middle temperature from 01:00 to 06:30 |
| LastTenth | How many minutes later than usual 90% of the planes were in |
| Pick | Worst: most planes over 15 minutes late. Typical: planes closest to their usual times. DayBefore: Memphis the night before the storm |

## Quarters.csv, every quarter of an hour at each hub, all day

Local is the start of the quarter. Landings and TakeOffs are counts, ComingIn and GoingOut are planes in the air at that moment to and from the hub. Miles, BaseFt, Thunder, Rain, Snow, Fog and TempF come from the latest weather report.

## Tracks.parquet and TracksAllNights.parquet

Tracks has the picked nights in detail (at most 300 points a flight), TracksAllNights every night in less (at most 45).

| Column | Meaning |
|---|---|
| Flight | Row in Flights |
| Second | Seconds after 12:00 noon Local on the evening's date, so midnight is 43200 |
| Lat, Lon | Degrees. A few flights cross 180 degrees |
| Ft | Height in feet above sea level, from air pressure |
| Quiet | True if nobody heard the plane for over 10 minutes after this point, so the next line is a guess |

## The small ones

- Airports.csv: Code, Name, City, Country, Lat, Lon
- Runways.csv: both ends of each runway at the hubs, and LengthFt
- WeatherMEM.csv, WeatherSDF.csv, WeatherEDDP.csv (Leipzig): airport reports from Iowa State, UTC, from 28 November
- WeatherLejNovember.csv: 36 hourly Leipzig reports for the four nights before that, copied from the same archive's web page
