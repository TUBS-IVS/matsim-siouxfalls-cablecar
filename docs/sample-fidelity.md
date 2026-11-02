# Sample fidelity of the cable car: 10 % against 100 %

[← README](../README.md)

## In plain words

To run a day in a few hours, MATSim often simulates only a tenth of the people. The cable car cabins keep their real
size, so the missing nine tenths are added as companions: each simulated person arrives at the station together with
nine others. We checked how much this changes the result by running the 6-seat variant once with all people
(`6seat-100`) and once with 10 % (`6seat-10`), same seed and plans. The counts of riders agree well (within 0.7 to
5.4 % per station and direction). The waits do not: a person waits on average 7.7 to 11.1 s in the 10 % run against
0.1 to 0.8 s in the 100 % run, because a group of ten arrives at once and needs two 6-seat cabins, 12 s apart.
Everyone is still in the best grade (A) in both runs. The peak queue is overstated too (2 to 5 persons at 100 %, 10 to
34 at 10 %). So a 10 % run is good for how many people ride, and not good for waiting times and queues at this load.

For experts: the tables and figures are the output of `scripts/figures/samples.py` (task 37), at iteration 500 of both
runs, quoted unchanged. The script confirmed every metric against `cablecar_stations.csv`.

    python -I scripts/figures/samples.py <6seat-100> <6seat-10> docs/img/

`6seat-100`: 100 % of the persons, SwissRailRaptor capacity learning off. `6seat-10`: `--sample 0.1` (learning off, as
the runner sets for a sample below 1). Both: 500 iterations from the same equilibrium plans, seed 4711, 6-seat cabins at
a 12 s headway (`cablecar-6seat.xml`). Learning is off in both so that the sample is the only difference. The 100 % run
is therefore not the `6seat` run of the [results page](siouxfalls-v2-runs.md) (learning on there): it has 2,285
boardings, that one 2,277 rides.

## Reading

- **Boardings** (persons, companions included): +2.6, +5.4, +3.7 and -0.7 % of the 10 % run against the 100 % run at
  the four facilities. The 10 % run has 2,330 boardings, 2,097 of them companions (90.0 %); the 100 % run has 2,285.
- **Waits**: mean wait 0.8, 0.2, 0.1 and 0.4 s at 100 %, and 11.1, 8.1, 7.7 and 11.1 s at 10 %: an overstatement of
  7.6 to 10.7 s in the mean and of 15.4 to 30.4 s in the 95th percentile. This is the effect named in the
  specification (grouped companion arrivals overstate waits). It is about one headway (12 s) at the two busiest
  facilities (S to N and M to N) and 8 s at the others. The load is low here (0.08 to 0.20 persons on board on average,
  of 6 seats); at a higher load the groups queue behind each other and the overstatement would be a different size, this
  was not run.
- **Level of service**: 100.0 % grade A in both runs at all four facilities. The overstated waits do not change the grade.
- **Peak queue**: 5, 2, 2 and 4 persons at 100 %; 34, 19, 10 and 28 at 10 %, 5 to 10 times higher, because every
  sampled arrival is ten persons. The waiting-area capacity of 200 is far from both.
- **Occupancy at departure**: the mean on board agrees (+2.6, +13.8, +3.7 and -1.6 %, all at most 0.21 persons).
  The distribution does not: at 100 % 87.0 to 93.4 % of the departures are empty and 5.5 to 9.4 % have one person on
  board; at 10 % 95.4 to 98.2 % are empty, 0.1 to 0.3 % have one person and 0.7 to 2.0 % are full. Groups fill a cabin
  completely, single riders never occur.
- The number of departures is the same (4,201 per facility).

Conclusion: use a 10 % run for ridership, mode shift and the mean cabin load, and a 100 % run for waits, queues and the
question of the waiting area.

## Tables

**Boardings** (persons, companions included)

| facility | 100 % | 10 % | difference |
|---|---:|---:|---:|
| S / S -> N | 838 | 860 | +22 (+2.6 %) |
| M / S -> N | 313 | 330 | +17 (+5.4 %) |
| N / N -> S | 328 | 340 | +12 (+3.7 %) |
| M / N -> S | 806 | 800 | -6 (-0.7 %) |

Companions are 0 of the 2,285 boardings of the 100 % run and 2,097 of the 2,330 of the 10 % run (90.0 %).

**Peak queue** (most persons waiting at once, and its minute)

| facility | 100 % | 10 % | difference |
|---|---:|---:|---:|
| S / S -> N | 5 at 16:42 | 34 at 08:14 | +29 (+580 %) |
| M / S -> N | 2 at 07:44 | 19 at 17:59 | +17 (+850 %) |
| N / N -> S | 2 at 16:20 | 10 at 09:05 | +8 (+400 %) |
| M / N -> S | 4 at 07:50 | 28 at 17:56 | +24 (+600 %) |

**Waits** (boarded persons, companions included; 95th percentile by the nearest rank)

| facility | statistic | 100 % | 10 % | difference |
|---|---|---:|---:|---:|
| S / S -> N | mean wait (s) | 0.8 | 11.1 | +10.3 (+1264 %) |
| S / S -> N | 95th-percentile wait (s) | 3.0 | 32.2 | +29.2 (+971 %) |
| M / S -> N | mean wait (s) | 0.2 | 8.1 | +8.0 (+4685 %) |
| M / S -> N | 95th-percentile wait (s) | 1.0 | 17.0 | +16.0 (+1600 %) |
| N / N -> S | mean wait (s) | 0.1 | 7.7 | +7.6 (+5493 %) |
| N / N -> S | 95th-percentile wait (s) | 1.0 | 16.4 | +15.4 (+1544 %) |
| M / N -> S | mean wait (s) | 0.4 | 11.1 | +10.7 (+3050 %) |
| M / N -> S | 95th-percentile wait (s) | 1.9 | 32.3 | +30.4 (+1599 %) |

**Level of service** (share of the waits of trips under 60 min and of the censored people, per Flesser grade; companions included)

| facility | statistic | 100 % | 10 % | difference |
|---|---|---:|---:|---:|
| S / S -> N | LOS A | 100.0 % | 100.0 % | 0.0 pp |
| S / S -> N | persons in the shares | 750 | 730 | -20 (-2.7 %) |
| S / S -> N | of which censored | 0 | 0 | 0 |
| M / S -> N | LOS A | 100.0 % | 100.0 % | 0.0 pp |
| M / S -> N | persons in the shares | 288 | 330 | +42 (+14.6 %) |
| M / S -> N | of which censored | 0 | 0 | 0 |
| N / N -> S | LOS A | 100.0 % | 100.0 % | 0.0 pp |
| N / N -> S | persons in the shares | 303 | 340 | +37 (+12.2 %) |
| N / N -> S | of which censored | 0 | 0 | 0 |
| M / N -> S | LOS A | 100.0 % | 100.0 % | 0.0 pp |
| M / N -> S | persons in the shares | 710 | 700 | -10 (-1.4 %) |
| M / N -> S | of which censored | 0 | 0 | 0 |

**Occupancy at departure** (share of the departures at the facility by the persons on board, empty departures included)

| facility | statistic | 100 % | 10 % | difference |
|---|---|---:|---:|---:|
| S / S -> N | departures | 4,201 | 4,201 | 0 |
| S / S -> N | 0 on board | 90.0 % | 95.4 % | +5.3 pp |
| S / S -> N | 1 on board | 5.5 % | 0.3 % | -5.1 pp |
| S / S -> N | 2 on board | 2.0 % | 0.7 % | -1.4 pp |
| S / S -> N | 3 on board | 0.9 % | 0.3 % | -0.5 pp |
| S / S -> N | 4 on board | 0.7 % | 0.8 % | +0.1 pp |
| S / S -> N | 5 on board | 0.5 % | 0.5 % | 0.0 pp |
| S / S -> N | 6 on board (full) | 0.5 % | 2.0 % | +1.6 pp |
| S / S -> N | mean on board | 0.199 | 0.205 | +0.005 (+2.6 %) |
| M / S -> N | departures | 4,201 | 4,201 | 0 |
| M / S -> N | 0 on board | 93.4 % | 97.9 % | +4.5 pp |
| M / S -> N | 1 on board | 5.6 % | 0.2 % | -5.4 pp |
| M / S -> N | 2 on board | 0.7 % | 0.3 % | -0.5 pp |
| M / S -> N | 3 on board | 0.1 % | 0.2 % | +0.1 pp |
| M / S -> N | 4 on board | 0.1 % | 0.4 % | +0.4 pp |
| M / S -> N | 5 on board | 0.0 % | 0.2 % | +0.2 pp |
| M / S -> N | 6 on board (full) | 0.0 % | 0.8 % | +0.8 pp |
| M / S -> N | mean on board | 0.080 | 0.090 | +0.011 (+13.8 %) |
| N / N -> S | departures | 4,201 | 4,201 | 0 |
| N / N -> S | 0 on board | 93.3 % | 98.2 % | +4.9 pp |
| N / N -> S | 1 on board | 5.7 % | 0.1 % | -5.6 pp |
| N / N -> S | 2 on board | 0.9 % | 0.2 % | -0.7 pp |
| N / N -> S | 3 on board | 0.1 % | 0.1 % | 0.0 pp |
| N / N -> S | 4 on board | 0.0 % | 0.5 % | +0.5 pp |
| N / N -> S | 5 on board | 0.0 % | 0.1 % | +0.1 pp |
| N / N -> S | 6 on board (full) | 0.0 % | 0.7 % | +0.7 pp |
| N / N -> S | mean on board | 0.078 | 0.081 | +0.003 (+3.7 %) |
| M / N -> S | departures | 4,201 | 4,201 | 0 |
| M / N -> S | 0 on board | 87.0 % | 95.8 % | +8.8 pp |
| M / N -> S | 1 on board | 9.4 % | 0.3 % | -9.1 pp |
| M / N -> S | 2 on board | 2.1 % | 0.5 % | -1.5 pp |
| M / N -> S | 3 on board | 0.8 % | 0.3 % | -0.5 pp |
| M / N -> S | 4 on board | 0.3 % | 0.7 % | +0.5 pp |
| M / N -> S | 5 on board | 0.3 % | 0.5 % | +0.1 pp |
| M / N -> S | 6 on board (full) | 0.1 % | 2.0 % | +1.8 pp |
| M / N -> S | mean on board | 0.194 | 0.190 | -0.003 (-1.6 %) |


## Figures

![boardings](img/samples_boardings.png)

![peak queue](img/samples_queue.png)

![waits](img/samples_waits.png)

![level of service](img/samples_los.png)

![occupancy at departure](img/samples_occupancy.png)
