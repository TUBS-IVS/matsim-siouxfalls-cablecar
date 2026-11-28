# First cable car line on Sioux Falls

[← README](../README.md)

One example run of the cable car contrib on the Sioux Falls 2026 scenario (the base in `scenarios/siouxfalls-2026`, EPSG:26914). This
page describes the line and one run of it, the reference variant `cablecar` of the v2 runs (v2 run, iteration 500). It
makes no claim about the effect of the line: the example shows that the extension runs on a realistic scenario, and how
a line behaves that is placed to complement the buses. The comparison with the base without the cable car, the other
cabin technologies, the costs and the sources of the numbers are in
[Sioux Falls cable car: results of the v2 runs](siouxfalls-v2-runs.md).

## The line: a west tangent

Line `L1` runs almost straight from south to north, about 2 km west of downtown: three stations over 3.8 km (the route
points are in `scenarios/cablecar/cablecar.xml`). Every station lies at a stop of a different bus line.

![Line L1 with stations S, M and N on the Sioux Falls network](img/siouxfalls-line.png)

*Line L1 on the Sioux Falls network; the markers grow with the boardings of the run.*

| Station | x | y | Bus stops (distance) | Bus line |
|---|---|---|---|---|
| S | 681360 | 4822060 | 41_1 (5 m), 44_5 (4 m) | 5 |
| M | 681220 | 4823660 | 27_5 (3 m), 32_1 (3 m) | 3 |
| N | 681150 | 4825900 | 11_5 (16 m), 9_1 (6 m) | 2 |

Sections: S-M 1,606 m (268 s), M-N 2,241 m (374 s), which is about 6 m/s.

## Why here

**It links bus lines that otherwise meet only in the centre.** Bus lines 2, 3 and 5 run from the centre to the
north-west, west and south-west. Line 5 meets line 2 south of downtown, line 3 meets line 2 downtown, and lines 5 and
3 never meet. The cable car crosses all three away from the centre, so every station is a transfer point, and no bus
runs along the line: 1 % of it lies within 200 m of a bus route.

![The west tangent links bus lines 2, 3 and 5, which today touch only in the centre](img/siouxfalls-why-here.png)

**It turns a detour through the centre into a direct ride.** Between the three station areas the bus goes via the
centre, with one or two transfers and 20 to 25 minutes. The cable car takes 5 to 12 minutes. The street network has no
direct connection either: by road, the trips between neighbouring stations are 31 to 36 % longer than the beeline.

![Travel times between the station areas, by bus without the cable car and by cable car](img/siouxfalls-travel-times.png)

**Its riders come from the bus.** In the last iteration of the run (v2 run, iteration 500), 86 % of the cable car
rides come from a bus or go on to one. At S, more than three quarters of the riders change to or from bus line 5 (77 %
boarding, 82 % alighting); at M it is more than half (57 % and 55 %, line 3), at N about half (49 % and 48 %, line 2).

![How riders reach and leave each station: on foot or from and to which bus line](img/siouxfalls-transfers.png)

## Operation

Both routes (`SN`, `NS`) run 06:00-20:00 with a 12 s headway: 3,000 persons per hour and direction. The cabin (10
seats) and the service time profiles are the synthetic placeholders of the grid example, and there is no sharing rule.
The boarding windows last 24 s, so a full cabin can board (10 seats at up to 2.0 s each), and two cabins board at once.
The buses run until 23:00; the cable car stops at 20:00 on purpose, so that the trips after 20:00 show how the network
works without it.

## Variants

The line comes in five files of `scenarios/cablecar/`, all with the same stations, sections and routes. Every station
has an access and an egress time of 60 s (`accessSeconds="60"`). Run one with `--cablecar <file>`; the default is
`cablecar.xml`.

| File | Technology | Cabin | Headway | Travel times S-M, M-N | Windows (s after the cabin's arrival) |
|---|---|---|---|---|---|
| `cablecar.xml` | none, explicit values | 10 seats | 12 s | 268, 374 | first stop boards 0 to 24, rope at 28; middle stop alights 0 to 12, boards 12 to 36, rope at 40 |
| `cablecar-mdg.xml` | `MDG` | 8 seats | 8 s | 268, 374 | first stop boards 0 to 16, rope at 20; middle stop alights 0 to 10, boards 10 to 26, rope at 30 |
| `cablecar-bdg.xml` | `BDG` | 15 seats | 12 s | 230, 321 | first stop boards 0 to 30, rope at 34; middle stop alights 0 to 18, boards 18 to 48, rope at 52 |
| `cablecar-tdg.xml` | `TDG` | 35 seats | 21 s | 215, 299 | first stop boards 0 to 70, rope at 74; middle stop alights 0 to 42, boards 42 to 112, rope at 116 |
| `cablecar-6seat.xml` | none, explicit values | 6 seats | 12 s | 268, 374 | first stop boards 0 to 12, rope at 16; middle stop alights 0 to 8, boards 8 to 20, rope at 24; last stop alights 0 to 8 |

The three technology files name only the technology and the distances (`distanceMeters` 1,606 m and 2,241 m). The
preset gives the cabin, the headway, the travel times (`ceil(distance / rope speed)`), the windows and the profiles, see
[Technologies](https://github.com/TUBS-IVS/matsim-cablecar/blob/main/docs/configuration.md#technologies) (matsim-cablecar). The MDG travel times equal the v1 values of `cablecar.xml`.

The 6-seat file keeps the 12 s headway of the reference, so only the cabin size differs: 1,800 persons per hour and
direction instead of 3,000. Its windows follow the full-cabin rule (boarding 12 s, alighting 8 s). The reference keeps
its 24 s windows (wider than the 20 s a full 10-seat cabin needs), and only the 6-seat file uses the full-cabin
rule. The waiting areas are 60 m2 in every file.

## Setup and command

`RunSiouxFallsCablecar` loads the base config `scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/config.xml`,
removes its pt fare module `ptFare`, reads the cable car part `scenarios/cablecar/config-cablecar.xml` on top, adds the
SBB and cable car groups (`SBBPt.deterministicServiceModes = cablecar`, SwissRailRaptor routing), calls
`CablecarSupplyBuilder.addCablecars` and calls `Cablecar.install(controler)`, which installs `SBBTransitModule`, the SBB
QSim components, `CablecarModule` and the contrib's pt fare. No capacity learning
(`swissRailRaptor.useCapacityConstraints` stays off). Events and plans every 50 iterations, analysis files every 10
iterations and in the first and last iteration. MATSim 2026.0, JDK 25, full 100 % population (84,110 persons).
The v2 runs differ in two points from this description, see the [v2 runs](siouxfalls-v2-runs.md): they have 500
iterations, started from the equilibrium plans of the calibrated base, and they switch the SwissRailRaptor capacity
learning on (`swissRailRaptor.useCapacityConstraints=true`).

```
java -Xmx8g -jar target/matsim-siouxfalls-cablecar-*-runner.jar run --output output/siouxfalls-example --iterations 500
```

The command line (a `MATSimApplication`: the options, which of them wins, and the checks) is described in the
[README](../README.md#run-it).

The prices are those of the base: car `monetaryDistanceRate` -0.00015 and a pt fare of 1.50 per trip, here charged by
the cable car contrib (`cablecar` module, parameter set `fare`) in place of the base's `ptFare` module. The mode
constants are those of the base config. Where the base inputs come from:
[`PROVENANCE.md`](../scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/PROVENANCE.md).

The numbers and figures below come from the `cablecar` run of the [v2 runs](siouxfalls-v2-runs.md) (v2 run, iteration
500; the command, the seed and the other runs are described there), with the prices above. The figure scripts read
that run with `python -I scripts/figures/make_figures.py --run <run directory>` (the iteration defaults to the last
one); the lines of the figures come from the `output_cablecar.xml` of the run.

500 iterations (0 to 500) took 7.7 to 7.9 hours for the variants of the v2 runs (`output/run_queue.log` of the runs
directory), with exit code 0.

![Cable car boardings per station over the iterations](img/ridership-iterations.png)

*Cable car boardings over the iterations (v2 run): 0 in iteration 0, because the plans of the base know no cable car,
1,425 in iteration 10, a maximum of 2,504 in iteration 120, and 2,288 in iteration 500.*

## Results of the last iteration (v2 run, iteration 500)

Mode shares: car 64.0 %, pt 26.5 %, walk 9.5 % (all pt, bus and cable car together). 2,288 cable car rides
(`cablecar.500.cablecar_passengers.csv.gz`); no person is censored, so nobody is left waiting at the end.

- **Relations.** Most rides are short hops between neighbouring stations: 1,633 between S and M (793 toward M, 840
  toward S), 612 between M and N (308 and 304). Only 43 ride the whole line (20 toward N, 23 toward S)
  (`cablecar.500.cablecar_od.csv`).
- **Day profile.** Two peaks: 307 boardings between 08:00 and 09:00 and 349 between 17:00 and 18:00 (324 in the hour
  after), between 95 and 207 an hour from 09:00 to 17:00 (`cablecar.500.cablecar_boardings.csv`, summed per hour).
- **Load.** The line is far from its capacity. At the busiest minute, 14 people join the queue at S toward N (07:49;
  the same at M toward S at 17:58), against 50 the cabins could take. A cabin leaves with 0.08 to 0.21 people on average.

Station results (`cablecar.500.cablecar_stations.csv`). Waits in seconds, peak hour start as time of day:

| Station | Route | Boardings | Alightings | Mean / max wait | Max queue | Peak hour start | Mean occupancy at departure |
|---|---|---|---|---|---|---|---|
| S | SN | 813 | 0 | 0.0 / 1.6 | 3 | 17:30 | 0.19 |
| M | SN | 308 | 793 | 0.0 / 0.0 | 0 | 17:15 | 0.08 |
| N | NS | 327 | 0 | 0.0 / 0.3 | 1 | 17:38 | 0.08 |
| M | NS | 840 | 304 | 0.0 / 0.9 | 2 | 07:37 | 0.21 |
| N | SN | 0 | 328 | | | | |
| S | NS | 0 | 863 | | | | |

![LOS shares per station and direction, whole day and peak hour, Sioux Falls example](img/los-overview.png)

*Waiting-time LOS at every boarding station and direction, whole day and peak hour, and the area LOS (v2 run, iteration 500).*

Every wait is in grade A, at every station, over the whole day and in the peak hour, and the waiting area stays in
grade A (waiting areas are the placeholders of 60 m2). The stations keep up: people start boarding in the minute they
arrive, as the arrivals at S in the morning peak show.

![Queue entries per minute against the boardings started and the nominal service rate at station S](img/arrivals-capacity.png)

*Queue entries per minute (λ) against the boardings started (achieved μ) and the nominal μ at S, direction S → N (v2
run, iteration 500, 07:00 to 08:30).*

![Space-time diagram of all cabins in the morning peak, brightness by occupancy](img/space-time.png)

*Every cabin from 07:39 to 07:59 (v2 run, iteration 500): brighter and thicker the fuller it is, with the people waiting
at S below.*

## Not claimed

No comparison on this page (the comparison with the base is in the [v2 runs](siouxfalls-v2-runs.md)), no equilibrium
claim (500 iterations, one seed, innovation switched off after iteration 450), no calibration of cabin, headway or
profiles (synthetic placeholders). The reasons for the placement are a
screening of travel times and transfers; the run shows what MATSim makes of the line, not a forecast.

Earlier illustrations, including the two-seat stress run, are in the [historical figures from the contrib](historical-contrib-figures/README.md).
