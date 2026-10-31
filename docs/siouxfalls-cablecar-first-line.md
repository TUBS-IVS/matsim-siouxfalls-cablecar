# First cable car line on Sioux Falls

[← README](../README.md)

One example run of the cable car contrib on the Sioux Falls 2026 scenario (the base in `scenarios/siouxfalls-2026`, EPSG:26914). There
is no comparison run and no claim about the effect of the line: the example shows that the extension runs on a
realistic scenario, and how a line behaves that is placed to complement the buses.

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

**Its riders come from the bus.** In the last iteration of the run, 83 % of the cable car rides come from a bus or go
on to one. At S, three quarters of the riders change to or from bus line 5; at M and N it is more than half, with
lines 3 and 2.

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

```
java -Xmx8g -jar target/matsim-siouxfalls-cablecar-*-runner.jar run --output output/siouxfalls-example --iterations 100
```

The command line (a `MATSimApplication`: the options, which of them wins, and the checks) is described in the
[README](../README.md#run-it).

The prices are those of the base: car `monetaryDistanceRate` -0.00015 and a pt fare of 1.50 per trip, here charged by
the cable car contrib (`cablecar` module, parameter set `fare`) in place of the base's `ptFare` module. The mode
constants are those of the base config. Where the base inputs come from:
[`PROVENANCE.md`](../scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/PROVENANCE.md).

The results below come from an earlier run in matsim-cablecar, with the old prices (car `monetaryDistanceRate` -0.0004, no fare, the constants calibrated for them); the config now carries the prices above. The runs with the current prices will follow in `docs/siouxfalls-v2-runs.md`.

100 iterations (0 to 100) took about an hour (08:10-09:07) on the development machine, with no exception. The log has
one harmless Guice warning (ASM cannot read the class file version of JDK 25) and the usual flow capacity warnings.

![Cable car boardings per station over the iterations](img/ridership-iterations.png)

*Cable car boardings over the iterations: from 2,328 in iteration 0 to about 4,000 from iteration 40 on.*

## Results of the last iteration (100)

Mode shares: car 56.5 %, pt 26.8 %, walk 16.8 % (all pt, bus and cable car together). 3,997 cable car rides
(`100.cablecar_passengers.csv.gz`); no person is censored, so nobody is left waiting at the end.

- **Relations.** Most rides are short hops between neighbouring stations: 2,741 between S and M, 1,167 between M and N.
  Only 89 ride the whole line.
- **Day profile.** Two peaks: 789 boardings between 07:00 and 08:00 and 978 between 17:00 and 18:00, between 115 and
  200 an hour in between.
- **Load.** The line is far from its capacity. At the busiest minute, 34 people join the queue at S toward N (07:44),
  against 50 the cabins could take. A cabin leaves with 0.1 to 0.4 people on average.

Station results (`100.cablecar_stations.csv`). Waits in seconds, peak hour start as time of day:

| Station | Route | Boardings | Alightings | Mean / max wait | Max queue | Peak hour start | Mean occupancy at departure |
|---|---|---|---|---|---|---|---|
| S | SN | 1,487 | 0 | 0.0 / 1.6 | 3 | 17:14 | 0.35 |
| M | SN | 625 | 1,426 | 0.0 / 0.3 | 1 | 07:22 | 0.16 |
| N | NS | 570 | 0 | 0.0 / 0.6 | 1 | 17:11 | 0.14 |
| M | NS | 1,315 | 542 | 0.0 / 1.5 | 2 | 07:22 | 0.32 |
| N | SN | 0 | 686 | | | | |
| S | NS | 0 | 1,343 | | | | |

![LOS shares per station and direction, whole day and peak hour, Sioux Falls example](img/los-overview.png)

*Waiting-time LOS at every boarding station and direction, whole day and peak hour, and the area LOS (iteration 100).*

Every wait is in grade A, at every station, over the whole day and in the peak hour, and the waiting area stays in
grade A (waiting areas are the placeholders of 60 m2). The stations keep up: people start boarding in the minute they
arrive, as the arrivals at S in the evening show.

![Queue entries per minute against the boardings started and the nominal service rate at station S](img/arrivals-capacity.png)

*Queue entries per minute (λ) against the boardings started (achieved μ) and the nominal μ at S, direction S → N.*

![Space-time diagram of all cabins in the evening peak, brightness by occupancy](img/space-time.png)

*Every cabin in the evening peak: brighter and thicker the fuller it is, with the people waiting at S below.*

## Not claimed

No comparison run, no equilibrium (100 iterations, innovation switched off after iteration 90), no calibration of
cabin, headway or profiles (synthetic placeholders), no capacity learning. The reasons for the placement are a
screening of travel times and transfers; the run shows what MATSim makes of the line, not a forecast.
