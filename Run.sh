#!/bin/sh
# Everything, in order. About 40 minutes, most of it streaming the archives (3.5 GB a day, nothing kept but the cargo planes, 370 MB in Work/).
set -e
mkdir -p Work Outputs
[ -f Work/airports.csv ] || curl -L -o Work/airports.csv https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/airports.csv
[ -f Work/runways.csv ] || curl -L -o Work/runways.csv https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/runways.csv
python3 Code/Extract.py      # read 28 days of positions, keep the cargo planes
python3 Code/Flights.py      # cut each plane's record into flights
python3 Code/Airports.py     # where each flight started and ended, and when
python3 Code/Holes.py        # is any day's archive incomplete?
python3 Code/Weather.py      # tidy the airport weather reports
python3 Code/Waves.py        # nights, usual times, minutes late
python3 Code/Answers.py      # the tables in Data/ and Outputs/
python3 Code/RuleTest.py     # do the answers change if "late" means something else?
python3 Code/Tracks.py       # the path of every plane, thinned
python3 Code/Ground.py       # coastlines, borders and towns for the live page
python3 Code/Pages.py        # the small files the live page reads
python3 Code/Check.py        # count the numbers in the README again
