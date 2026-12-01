# Sioux Falls cable car: results of the v2 runs

[← README](../README.md)

## In plain words

We added one cable car line (3 stations, 3.8 km, on the west side of the city) to the Sioux Falls model and simulated a
whole day, once without the cable car (the base) and five times with it, each time with a different cabin technology.
About 2,300 to 2,500 people ride it per day, which is 5.1 to 5.5 % of all public transport trips. Between 0.38 and 0.47
percentage points of all trips move to public transport, mostly from the car. Nobody has to wait noticeably for a cabin in any
variant (mean waits 0.0 to 0.8 seconds), so for the riders the technology hardly matters; for the operator it matters a
lot: the cost of the line is USD 38,776 to 50,459 per day against a fare revenue of USD 1,790 to 1,909. The numbers
are from one simulation seed per variant; differences of a few tenths of a percentage point are within the noise
of such a run and should not be read as a ranking.

For experts: all runs are MATSim with SwissRailRaptor, 500 iterations started from the equilibrium plans of the base
scenario (seed 4711, 100 % of the persons), cost parameters from the contrib defaults at the US price level. Every
number in the tables is quoted from the output of `scripts/figures/v2runs.py` (task 36) at iteration 500; the
ratios marked "(computed here)" are computed from those numbers.

## What was run and why

The README comparison uses the archived `output/v2/base` and `output/v2/cablecar` runs. The archive checkout
(`2457be5`) pinned the base scenario at `d5e5c90731909f645371203f25558cde36ca5254` and the cable car
contrib at `36d7058f544564ab997c6714afe1f39b9dd213ee`. Both commands used the same runner JAR and the
`base-case1-stationarity/runs/000/000.output_plans.xml.gz` warm start. The README map uses the shared `v2026.4`
network and schedule. New runs default to the population shipped with `v2026.4`.

| Run | Cable car file | Cabin | Headway | Why |
|---|---|---|---|---|
| `base` | none (`--no-cablecar`) | n/a | n/a | Comparison base. Same contrib fare and cost analysis as the variants, so revenues and bus costs are comparable. |
| `cablecar` | `cablecar.xml` | 10 seats | 12 s | The reference variant. Cabin, headway, windows and profiles are the synthetic placeholders of the contrib's grid example. |
| `6seat` | `cablecar-6seat.xml` | 6 seats | 12 s | Same line, smaller cabin: tests the capacity limit and the waiting area (capacity "auto": 200 persons at each boarding stop, design section 10.1). |
| `mdg` | `cablecar-mdg.xml` | 8 seats | 8 s | Preset of the monocable detachable gondola, 6.0 m/s rope speed. |
| `bdg` | `cablecar-bdg.xml` | 15 seats | 12 s | Preset of the bicable detachable gondola, 7.0 m/s. |
| `tdg` | `cablecar-tdg.xml` | 35 seats | 21 s | Preset of the tricable detachable gondola, 7.5 m/s. |

Presets (cabin, headway, rope speed): `external/matsim-cablecar/docs/configuration.md`, section Technologies. The preset
`TDG_TRI` (20 seats, 9 s) was not run. Station access and egress is 60 s in all variants; stations and section
distances are the same (268 s and 374 s of travel time at 6 m/s for the placeholder variants; the faster presets run
shorter).

All six runs: 500 iterations, seed 4711, started from the equilibrium plans of the base calibration run, SwissRailRaptor
capacity learning on (`useCapacityConstraints=true`). Two further runs serve the [sample fidelity page](sample-fidelity.md):
`6seat-100` (learning off) and `6seat-10` (`--sample 0.1`, learning off). All eight finished with exit 0; the base took
7.28 h, the variants 7.68 to 7.89 h (`output/run_queue.log` of the runs directory).

The command of a run (shortened paths):

    java -Xmx8g -jar runner.jar run --output <out>/<name> --runId <name> --iterations 500 \
        --plans <base calibration run>/000.output_plans.xml.gz \
        --config:global.numberOfThreads=8 --config:qsim.numberOfThreads=1 \
        <variant option> --config:swissRailRaptor.useCapacityConstraints=true

`<variant option>` is `--no-cablecar` for `base` and `--cablecar scenarios/cablecar/<file>` for the variants, with the
file of the table above. The tables:

    python -I scripts/figures/v2runs.py --base <base> <cablecar> <6seat> <mdg> <bdg> <tdg>

The script checked that all runs have the same iteration (500), sample size (1) and seed (4711), that the cost
parameters of the five variants equal those of the base (247 entries), and that every run has the same 10 other pt lines.

## Reading the results

Key numbers (from the tables below):

| | cablecar (10 seats) | 6seat | mdg (8) | bdg (15) | tdg (35) |
|---|---:|---:|---:|---:|---:|
| rides per day | 2,288 | 2,277 | 2,291 | 2,461 | 2,464 |
| pt share change (pp) | +0.38 | +0.40 | +0.39 | +0.46 | +0.47 |
| car share change (pp) | -0.18 | -0.22 | -0.21 | -0.25 | -0.28 |
| cable car cost (USD/day) | 38,805 | 38,776 | 39,094 | 44,636 | 50,459 |
| fare revenue of the line (USD/day) | 1,793 | 1,790 | 1,794 | 1,904 | 1,909 |

**Mode shift.** In the base, car has 64.19 %, pt 26.10 %, walk 9.70 % of the trips. With the cable car pt gains 0.38 to
0.47 pp, car loses 0.18 to 0.28 pp and walk 0.17 to 0.21 pp. The cable car carries 5.1 % (10-seat, 6-seat, MDG) or 5.5 %
(BDG, TDG) of the pt trips.

**Rides and transfers.** 2,277 to 2,291 rides for the three small-cabin variants and 2,461 and 2,464 for BDG and TDG,
about 8 % more. A likely reason is the faster rope (7.0 and 7.5 m/s against 6.0 m/s) and so shorter travel times; the
runs do not test this. 85.5 to 86.4 % of the rides have another transit line directly before or after: the line is used
as a link between bus lines, as designed, not as a stand-alone line.

**Mode before.** Of the cable car trips, 68.5 to 70.5 % were already pt trips in the first iteration (the cable car
changes their route), 15.8 to 18.4 % car trips and 13.0 to 13.7 % walk trips. BDG and TDG draw more from the car (444 and
453 trips, against 362 to 370 in the other three variants).

**Waits and level of service.** Every boarding is in grade A (100.0 %) at every station in every variant. The mean wait
rounds to 0.0 s in the 10-seat, MDG, BDG and TDG runs and is 0.1 to 0.8 s in the 6-seat run; the 95th percentile is at
most 3.1 s. The demand is far below the capacity: the busiest station and direction has 883 boardings in a day, one
person every 57 s on average over 14 hours of service (computed here), while a cabin leaves every 12 s or more often
(21 s for the 35-seat TDG). A person almost never meets a full cabin, so the technology hardly matters for the riders at
this demand. Only the 6-seat variant shows a wait above zero, because a small cabin can be full when a group arrives.
The wait in the analysis is the service start minus the queue entry (`docs/analysis.md` of the contrib); it is
the wait for a free place at the station, not the wait for the next scheduled cabin.

**Outside the waiting area (design section 10.3).** Only the 6-seat variant has a waiting-area capacity set (200
persons at each boarding stop). Its table says 0 for the most people outside, at all four boarding stops: at a
capacity of 200 nobody waits outside. The other variants have no capacity set; their column is n/a, which means
"not limited" and not "nobody outside".

**Costs, energy, revenue.** The cable car costs USD 38,776 (6-seat) to 50,459 (TDG) per day. The fare revenue of the
line is USD 1,790 to 1,909 per day, which covers 3.8 % (TDG) to 4.6 % (10-seat, MDG) of the cost (computed here). Fare
revenue of the other pt lines falls by USD 735 to 835 per day, so all pt lines together gain USD 958 to 1,174 per day
(+1.5 to +1.8 %): 39 to 47 % of the cable car fare (computed here) is revenue that moved from the buses. Energy per day
is 6,735 kWh (TDG), 8,406 (BDG), 9,740 (6-seat), 9,902 (10-seat) and 11,754 (MDG); per passenger-km 1.495, 1.866, 2.351,
2.380 and 2.820 kWh. The energy model is calibrated on one anchor line per technology
(`external/matsim-cablecar/docs/costs.md`, Energy calibration), so the order of the technologies follows the contrib's
parameters, not a finding of the simulation. Costs of the other bus lines change by 0.0 to 0.7 % per line, in both
directions and without a pattern across the variants (Line2_r for example: -34, +111, -42, -44, +109 USD): this is
run-to-run noise, not an effect of the cable car. Bus costs hardly move, because the bus service is fixed.

**The unsourced share.** 67.4 to 69.5 % of the cable car cost (87.3 % for the BDG) rests on parameters without a
source. In the contrib's cost model (`costs.md`, "Unsourced share") a cost component counts as unsourced if any of its
parameters is unsourced, and the share is the unsourced components over the line's total.

How the numbers below were read: the cost file of iteration 500 of each run
(`ITERS/it.500/<id>.500.cablecar_costs.csv`, row `mode = cablecar`) has one column per component (capital, staff,
maintenance, insurance, energy, overhead), the total and `unsourcedShare`. The file does not say which components are
unsourced, so that was found from the numbers: for each variant exactly one set of components adds up to
`unsourcedShare` times the total (all 64 sets were tried), and it is the set in the tables. The reason for each
component comes from `costs.md` and from `output_cablecarCosts.xml` of the run (status of each parameter), and was not
computed.

Reasons, for the 10-seat run (capital 21,966 + energy 1,287 + overhead 2,922 = 26,175 of 38,805 = 67.5 %):

- capital: the split of the all-in capex into structures 60 %, electromechanics 25 % and vehicles and ropes 15 % is
  unsourced, and so is the lifetime of vehicles and ropes (15 years); the lifetimes of structures (50 years) and of
  electromechanics (25 years) are not unsourced. The capex per km itself (USD 50 M for MDG, 70 M for TDG) is derived;
- energy: the auxiliary power of a station, `stationAuxKw` (unsourced, the German tables have no such term);
- overhead: 21 % of the direct costs, and the direct costs include the energy and the capital, so overhead inherits
  their status;
- staff (`stationStaffOnDuty`, `staffCostPerHour`), maintenance and insurance (shares of the capex per year, both
  derived) are not unsourced.

The 10-seat and the 6-seat file name no technology, so the cost model costs them as its default technology, MDG
(`defaultTechnology`): they have MDG's capex, 15 kW of station auxiliaries and the same capital (USD 21,966 per day) as
the `mdg` run. BDG and TDG use their own blocks with 20 kW.

The BDG is higher (87.3 %) because its capex per km (USD 60 M) is itself unsourced ("interpolation, no US bicable
data"). Maintenance and insurance are shares of that capex, so they become unsourced too, and only the staff
(12.7 % of the total) stays sourced. The other four variants have a derived capex per km, which leaves maintenance and
insurance sourced. The TDG's 69.5 % is the same set as in the 10-seat run, with a larger share of capital.

Components per day and what counts as unsourced (USD per simulated day, iteration 500):

**cablecar (10 seats)** (`cablecar.500.cablecar_costs.csv`, line L1)

| Component | USD per day | Share of the total | Unsourced |
|---|---:|---:|:---:|
| capital | 21,966 | 56.6 % | yes |
| staff | 5,673 | 14.6 % | no |
| maintenance | 6,324 | 16.3 % | no |
| insurance | 632 | 1.6 % | no |
| energy | 1,287 | 3.3 % | yes |
| overhead | 2,922 | 7.5 % | yes |
| total | 38,805 | 100.0 % | |
| unsourced | 26,175 | 67.5 % | file: 67.5 % |

**6seat** (`6seat.500.cablecar_costs.csv`, line L1)

| Component | USD per day | Share of the total | Unsourced |
|---|---:|---:|:---:|
| capital | 21,966 | 56.6 % | yes |
| staff | 5,670 | 14.6 % | no |
| maintenance | 6,324 | 16.3 % | no |
| insurance | 632 | 1.6 % | no |
| energy | 1,266 | 3.3 % | yes |
| overhead | 2,917 | 7.5 % | yes |
| total | 38,776 | 100.0 % | |
| unsourced | 26,149 | 67.4 % | file: 67.4 % |

**mdg (8 seats)** (`mdg.500.cablecar_costs.csv`, line L1)

| Component | USD per day | Share of the total | Unsourced |
|---|---:|---:|:---:|
| capital | 21,966 | 56.2 % | yes |
| staff | 5,671 | 14.5 % | no |
| maintenance | 6,324 | 16.2 % | no |
| insurance | 632 | 1.6 % | no |
| energy | 1,528 | 3.9 % | yes |
| overhead | 2,973 | 7.6 % | yes |
| total | 39,094 | 100.0 % | |
| unsourced | 26,466 | 67.7 % | file: 67.7 % |

**bdg (15 seats)** (`bdg.500.cablecar_costs.csv`, line L1)

| Component | USD per day | Share of the total | Unsourced |
|---|---:|---:|:---:|
| capital | 26,359 | 59.1 % | yes |
| staff | 5,665 | 12.7 % | no |
| maintenance | 7,589 | 17.0 % | yes |
| insurance | 759 | 1.7 % | yes |
| energy | 1,093 | 2.4 % | yes |
| overhead | 3,172 | 7.1 % | yes |
| total | 44,636 | 100.0 % | |
| unsourced | 38,971 | 87.3 % | file: 87.3 % |

**tdg (35 seats)** (`tdg.500.cablecar_costs.csv`, line L1)

| Component | USD per day | Share of the total | Unsourced |
|---|---:|---:|:---:|
| capital | 30,752 | 60.9 % | yes |
| staff | 5,673 | 11.2 % | no |
| maintenance | 8,853 | 17.5 % | no |
| insurance | 885 | 1.8 % | no |
| energy | 876 | 1.7 % | yes |
| overhead | 3,420 | 6.8 % | yes |
| total | 50,459 | 100.0 % | |
| unsourced | 35,048 | 69.5 % | file: 69.5 % |


## Limits

- One seed (4711) per variant. Differences of a few tenths of a pp in the mode share, a few tens of rides and the
  per-line bus costs are within the noise of one run. Among the small cabins, and between BDG and TDG, the
  differences are not meaningful. The difference in rides between the small cabins and BDG/TDG (+8 %) is the only
  one that looks systematic, but a second seed would be needed to say so.
- The cabin sizes, headways and profiles of the 10-seat and 6-seat variants are placeholders; the presets are those of
  `configuration.md`. The demand is that of the base scenario.
- `TDG_TRI` was not run.
- One door per cabin: the model boards and alights a cabin through one door, so a big cabin needs a long dwell at a
  station. This makes the large technologies pessimistic at the stations (a real cabin has several doors). At this
  low demand it does not show in the waits.
- The unsourced costs (above) and the US capex level (50 to 70 M USD per km, pre-construction estimates) make the
  absolute costs uncertain.
- SwissRailRaptor capacity learning is on in all six runs, so pt routes can differ for reasons other than the line.

## Tables

The output of the script, unchanged from here on.

### cablecar

**Mode shares** (share of the trips by main mode; a trip with a cable car ride is a pt trip; the difference is in percentage points)

| mode | base | cablecar | difference |
|---|---:|---:|---:|
| car | 64.19 % | 64.01 % | -0.18 pp |
| pt | 26.10 % | 26.48 % | +0.38 pp |
| walk | 9.70 % | 9.51 % | -0.20 pp |

**Cable car line** (the day; rides are persons, companions included; transfer share: rides with another transit line directly before or after; share of pt trips: cable car trips over all pt trips; max outside: most people waiting outside a full waiting area, n/a for a line none of whose stops has a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit)

| line | rides | passenger-km | transfer share | share of pt trips | max outside |
|---|---:|---:|---:|---:|---:|
| L1 | 2,288 | 4,160 | 85.6 % | 5.1 % | n/a |

**Mode before** (cable car trips of the day by the mode of the same trip in the first iteration of the run; an agent's trip counts with the companions of its first cable car leg)

| line | mode before | cable car trips | share |
|---|---|---:|---:|
| L1 | pt | 1,605 | 70.1 % |
| L1 | car | 370 | 16.2 % |
| L1 | walk | 313 | 13.7 % |

**Waits and level of service per station and direction** (boarded persons, companions included; LOS shares of the waits of trips under 60 min and of the censored people; max outside: most people waiting outside a full waiting area, n/a at a stop without a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit, not for nobody outside; other n/a: no value in the file, because nobody boarded or no wait counts in a share)

| station / route | boardings | mean wait (s) | 95th-percentile wait (s) | LOS A | LOS B | LOS C | LOS D | LOS E | LOS F | max outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S / SN | 813 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / SN | 308 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| N / SN | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| N / NS | 327 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / NS | 840 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| S / NS | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

**Cable car costs and energy** (per simulated day; USD of the price base of the cost file; unsourced share: the share of the cost that rests on parameters without a source, see docs/costs.md)

| line | cost per day (USD) | unsourced share | energy (kWh) | energy per passenger-km (kWh) |
|---|---:|---:|---:|---:|
| L1 | 38,805 | 67.5 % | 9,902 | 2.380 |

**Costs of the other pt lines** (USD per simulated day; the cable car is not one of them; n/a: the line did not run, and counts as 0 in the sum)

| line | base | cablecar | difference |
|---|---:|---:|---:|
| Line1 | 10,136 | 10,134 | -2 (0.0 %) |
| Line1_r | 10,126 | 10,124 | -2 (0.0 %) |
| Line2 | 16,807 | 16,780 | -26 (-0.2 %) |
| Line2_r | 16,459 | 16,425 | -34 (-0.2 %) |
| Line3 | 12,192 | 12,195 | +3 (0.0 %) |
| Line3_r | 11,926 | 11,934 | +7 (+0.1 %) |
| Line4 | 5,814 | 5,811 | -3 (0.0 %) |
| Line4_r | 5,379 | 5,378 | -1 (0.0 %) |
| Line5 | 7,065 | 7,088 | +22 (+0.3 %) |
| Line5_r | 7,126 | 7,147 | +21 (+0.3 %) |
| all other pt lines | 103,029 | 103,015 | -14 (0.0 %) |

**Fare revenue** (USD per simulated day; the fare of a trip is shared among its rides by passenger-km)

| lines | base | cablecar | difference |
|---|---:|---:|---:|
| cable car | 0 | 1,793 | +1,793 (n/a) |
| other pt lines | 65,868 | 65,033 | -835 (-1.3 %) |
| all pt lines | 65,868 | 66,826 | +958 (+1.5 %) |

### 6seat

**Mode shares** (share of the trips by main mode; a trip with a cable car ride is a pt trip; the difference is in percentage points)

| mode | base | 6seat | difference |
|---|---:|---:|---:|
| car | 64.19 % | 63.97 % | -0.22 pp |
| pt | 26.10 % | 26.50 % | +0.40 pp |
| walk | 9.70 % | 9.53 % | -0.17 pp |

**Cable car line** (the day; rides are persons, companions included; transfer share: rides with another transit line directly before or after; share of pt trips: cable car trips over all pt trips; max outside: most people waiting outside a full waiting area, n/a for a line none of whose stops has a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit)

| line | rides | passenger-km | transfer share | share of pt trips | max outside |
|---|---:|---:|---:|---:|---:|
| L1 | 2,277 | 4,142 | 85.5 % | 5.1 % | 0 |

**Mode before** (cable car trips of the day by the mode of the same trip in the first iteration of the run; an agent's trip counts with the companions of its first cable car leg)

| line | mode before | cable car trips | share |
|---|---|---:|---:|
| L1 | pt | 1,600 | 70.3 % |
| L1 | car | 368 | 16.2 % |
| L1 | walk | 309 | 13.6 % |

**Waits and level of service per station and direction** (boarded persons, companions included; LOS shares of the waits of trips under 60 min and of the censored people; max outside: most people waiting outside a full waiting area, n/a at a stop without a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit, not for nobody outside; other n/a: no value in the file, because nobody boarded or no wait counts in a share)

| station / route | boardings | mean wait (s) | 95th-percentile wait (s) | LOS A | LOS B | LOS C | LOS D | LOS E | LOS F | max outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S / SN | 811 | 0.8 | 3.1 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0 |
| M / SN | 298 | 0.1 | 1.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0 |
| N / SN | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| N / NS | 327 | 0.2 | 1.1 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0 |
| M / NS | 841 | 0.4 | 1.9 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0 |
| S / NS | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

**Cable car costs and energy** (per simulated day; USD of the price base of the cost file; unsourced share: the share of the cost that rests on parameters without a source, see docs/costs.md)

| line | cost per day (USD) | unsourced share | energy (kWh) | energy per passenger-km (kWh) |
|---|---:|---:|---:|---:|
| L1 | 38,776 | 67.4 % | 9,740 | 2.351 |

**Costs of the other pt lines** (USD per simulated day; the cable car is not one of them; n/a: the line did not run, and counts as 0 in the sum)

| line | base | 6seat | difference |
|---|---:|---:|---:|
| Line1 | 10,136 | 10,128 | -8 (-0.1 %) |
| Line1_r | 10,126 | 10,123 | -3 (0.0 %) |
| Line2 | 16,807 | 16,781 | -26 (-0.2 %) |
| Line2_r | 16,459 | 16,569 | +111 (+0.7 %) |
| Line3 | 12,192 | 12,202 | +10 (+0.1 %) |
| Line3_r | 11,926 | 11,920 | -6 (-0.1 %) |
| Line4 | 5,814 | 5,816 | +2 (0.0 %) |
| Line4_r | 5,379 | 5,373 | -6 (-0.1 %) |
| Line5 | 7,065 | 7,090 | +25 (+0.4 %) |
| Line5_r | 7,126 | 7,122 | -4 (-0.1 %) |
| all other pt lines | 103,029 | 103,124 | +95 (+0.1 %) |

**Fare revenue** (USD per simulated day; the fare of a trip is shared among its rides by passenger-km)

| lines | base | 6seat | difference |
|---|---:|---:|---:|
| cable car | 0 | 1,790 | +1,790 (n/a) |
| other pt lines | 65,868 | 65,079 | -789 (-1.2 %) |
| all pt lines | 65,868 | 66,868 | +1,000 (+1.5 %) |

### mdg

**Mode shares** (share of the trips by main mode; a trip with a cable car ride is a pt trip; the difference is in percentage points)

| mode | base | mdg | difference |
|---|---:|---:|---:|
| car | 64.19 % | 63.98 % | -0.21 pp |
| pt | 26.10 % | 26.49 % | +0.39 pp |
| walk | 9.70 % | 9.53 % | -0.17 pp |

**Cable car line** (the day; rides are persons, companions included; transfer share: rides with another transit line directly before or after; share of pt trips: cable car trips over all pt trips; max outside: most people waiting outside a full waiting area, n/a for a line none of whose stops has a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit)

| line | rides | passenger-km | transfer share | share of pt trips | max outside |
|---|---:|---:|---:|---:|---:|
| L1 | 2,291 | 4,168 | 85.8 % | 5.1 % | n/a |

**Mode before** (cable car trips of the day by the mode of the same trip in the first iteration of the run; an agent's trip counts with the companions of its first cable car leg)

| line | mode before | cable car trips | share |
|---|---|---:|---:|
| L1 | pt | 1,616 | 70.5 % |
| L1 | car | 362 | 15.8 % |
| L1 | walk | 313 | 13.7 % |

**Waits and level of service per station and direction** (boarded persons, companions included; LOS shares of the waits of trips under 60 min and of the censored people; max outside: most people waiting outside a full waiting area, n/a at a stop without a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit, not for nobody outside; other n/a: no value in the file, because nobody boarded or no wait counts in a share)

| station / route | boardings | mean wait (s) | 95th-percentile wait (s) | LOS A | LOS B | LOS C | LOS D | LOS E | LOS F | max outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S / SN | 811 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / SN | 302 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| N / SN | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| N / NS | 338 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / NS | 840 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| S / NS | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

**Cable car costs and energy** (per simulated day; USD of the price base of the cost file; unsourced share: the share of the cost that rests on parameters without a source, see docs/costs.md)

| line | cost per day (USD) | unsourced share | energy (kWh) | energy per passenger-km (kWh) |
|---|---:|---:|---:|---:|
| L1 | 39,094 | 67.7 % | 11,754 | 2.820 |

**Costs of the other pt lines** (USD per simulated day; the cable car is not one of them; n/a: the line did not run, and counts as 0 in the sum)

| line | base | mdg | difference |
|---|---:|---:|---:|
| Line1 | 10,136 | 10,137 | +1 (0.0 %) |
| Line1_r | 10,126 | 10,126 | +1 (0.0 %) |
| Line2 | 16,807 | 16,779 | -27 (-0.2 %) |
| Line2_r | 16,459 | 16,416 | -42 (-0.3 %) |
| Line3 | 12,192 | 12,194 | +2 (0.0 %) |
| Line3_r | 11,926 | 11,923 | -3 (0.0 %) |
| Line4 | 5,814 | 5,815 | +1 (0.0 %) |
| Line4_r | 5,379 | 5,362 | -16 (-0.3 %) |
| Line5 | 7,065 | 7,086 | +21 (+0.3 %) |
| Line5_r | 7,126 | 7,127 | +1 (0.0 %) |
| all other pt lines | 103,029 | 102,967 | -63 (-0.1 %) |

**Fare revenue** (USD per simulated day; the fare of a trip is shared among its rides by passenger-km)

| lines | base | mdg | difference |
|---|---:|---:|---:|
| cable car | 0 | 1,794 | +1,794 (n/a) |
| other pt lines | 65,868 | 65,052 | -816 (-1.2 %) |
| all pt lines | 65,868 | 66,846 | +978 (+1.5 %) |

### bdg

**Mode shares** (share of the trips by main mode; a trip with a cable car ride is a pt trip; the difference is in percentage points)

| mode | base | bdg | difference |
|---|---:|---:|---:|
| car | 64.19 % | 63.94 % | -0.25 pp |
| pt | 26.10 % | 26.56 % | +0.46 pp |
| walk | 9.70 % | 9.50 % | -0.21 pp |

**Cable car line** (the day; rides are persons, companions included; transfer share: rides with another transit line directly before or after; share of pt trips: cable car trips over all pt trips; max outside: most people waiting outside a full waiting area, n/a for a line none of whose stops has a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit)

| line | rides | passenger-km | transfer share | share of pt trips | max outside |
|---|---:|---:|---:|---:|---:|
| L1 | 2,461 | 4,504 | 86.4 % | 5.5 % | n/a |

**Mode before** (cable car trips of the day by the mode of the same trip in the first iteration of the run; an agent's trip counts with the companions of its first cable car leg)

| line | mode before | cable car trips | share |
|---|---|---:|---:|
| L1 | pt | 1,698 | 69.0 % |
| L1 | car | 444 | 18.0 % |
| L1 | walk | 319 | 13.0 % |

**Waits and level of service per station and direction** (boarded persons, companions included; LOS shares of the waits of trips under 60 min and of the censored people; max outside: most people waiting outside a full waiting area, n/a at a stop without a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit, not for nobody outside; other n/a: no value in the file, because nobody boarded or no wait counts in a share)

| station / route | boardings | mean wait (s) | 95th-percentile wait (s) | LOS A | LOS B | LOS C | LOS D | LOS E | LOS F | max outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S / SN | 857 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / SN | 347 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| N / SN | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| N / NS | 374 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / NS | 883 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| S / NS | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

**Cable car costs and energy** (per simulated day; USD of the price base of the cost file; unsourced share: the share of the cost that rests on parameters without a source, see docs/costs.md)

| line | cost per day (USD) | unsourced share | energy (kWh) | energy per passenger-km (kWh) |
|---|---:|---:|---:|---:|
| L1 | 44,636 | 87.3 % | 8,406 | 1.866 |

**Costs of the other pt lines** (USD per simulated day; the cable car is not one of them; n/a: the line did not run, and counts as 0 in the sum)

| line | base | bdg | difference |
|---|---:|---:|---:|
| Line1 | 10,136 | 10,138 | +1 (0.0 %) |
| Line1_r | 10,126 | 10,123 | -2 (0.0 %) |
| Line2 | 16,807 | 16,781 | -26 (-0.2 %) |
| Line2_r | 16,459 | 16,414 | -44 (-0.3 %) |
| Line3 | 12,192 | 12,199 | +7 (+0.1 %) |
| Line3_r | 11,926 | 11,921 | -5 (0.0 %) |
| Line4 | 5,814 | 5,815 | +1 (0.0 %) |
| Line4_r | 5,379 | 5,359 | -20 (-0.4 %) |
| Line5 | 7,065 | 7,091 | +25 (+0.4 %) |
| Line5_r | 7,126 | 7,130 | +3 (0.0 %) |
| all other pt lines | 103,029 | 102,970 | -60 (-0.1 %) |

**Fare revenue** (USD per simulated day; the fare of a trip is shared among its rides by passenger-km)

| lines | base | bdg | difference |
|---|---:|---:|---:|
| cable car | 0 | 1,904 | +1,904 (n/a) |
| other pt lines | 65,868 | 65,121 | -747 (-1.1 %) |
| all pt lines | 65,868 | 67,024 | +1,156 (+1.8 %) |

### tdg

**Mode shares** (share of the trips by main mode; a trip with a cable car ride is a pt trip; the difference is in percentage points)

| mode | base | tdg | difference |
|---|---:|---:|---:|
| car | 64.19 % | 63.91 % | -0.28 pp |
| pt | 26.10 % | 26.57 % | +0.47 pp |
| walk | 9.70 % | 9.52 % | -0.18 pp |

**Cable car line** (the day; rides are persons, companions included; transfer share: rides with another transit line directly before or after; share of pt trips: cable car trips over all pt trips; max outside: most people waiting outside a full waiting area, n/a for a line none of whose stops has a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit)

| line | rides | passenger-km | transfer share | share of pt trips | max outside |
|---|---:|---:|---:|---:|---:|
| L1 | 2,464 | 4,505 | 86.2 % | 5.5 % | n/a |

**Mode before** (cable car trips of the day by the mode of the same trip in the first iteration of the run; an agent's trip counts with the companions of its first cable car leg)

| line | mode before | cable car trips | share |
|---|---|---:|---:|
| L1 | pt | 1,689 | 68.5 % |
| L1 | car | 453 | 18.4 % |
| L1 | walk | 322 | 13.1 % |

**Waits and level of service per station and direction** (boarded persons, companions included; LOS shares of the waits of trips under 60 min and of the censored people; max outside: most people waiting outside a full waiting area, n/a at a stop without a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for no limit, not for nobody outside; other n/a: no value in the file, because nobody boarded or no wait counts in a share)

| station / route | boardings | mean wait (s) | 95th-percentile wait (s) | LOS A | LOS B | LOS C | LOS D | LOS E | LOS F | max outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S / SN | 856 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / SN | 352 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| N / SN | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| N / NS | 380 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| M / NS | 876 | 0.0 | 0.0 | 100.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | 0.0 % | n/a |
| S / NS | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

**Cable car costs and energy** (per simulated day; USD of the price base of the cost file; unsourced share: the share of the cost that rests on parameters without a source, see docs/costs.md)

| line | cost per day (USD) | unsourced share | energy (kWh) | energy per passenger-km (kWh) |
|---|---:|---:|---:|---:|
| L1 | 50,459 | 69.5 % | 6,735 | 1.495 |

**Costs of the other pt lines** (USD per simulated day; the cable car is not one of them; n/a: the line did not run, and counts as 0 in the sum)

| line | base | tdg | difference |
|---|---:|---:|---:|
| Line1 | 10,136 | 10,147 | +11 (+0.1 %) |
| Line1_r | 10,126 | 10,122 | -3 (0.0 %) |
| Line2 | 16,807 | 16,780 | -27 (-0.2 %) |
| Line2_r | 16,459 | 16,567 | +109 (+0.7 %) |
| Line3 | 12,192 | 12,200 | +9 (+0.1 %) |
| Line3_r | 11,926 | 11,922 | -4 (0.0 %) |
| Line4 | 5,814 | 5,809 | -5 (-0.1 %) |
| Line4_r | 5,379 | 5,363 | -16 (-0.3 %) |
| Line5 | 7,065 | 7,091 | +26 (+0.4 %) |
| Line5_r | 7,126 | 7,134 | +8 (+0.1 %) |
| all other pt lines | 103,029 | 103,137 | +107 (+0.1 %) |

**Fare revenue** (USD per simulated day; the fare of a trip is shared among its rides by passenger-km)

| lines | base | tdg | difference |
|---|---:|---:|---:|
| cable car | 0 | 1,909 | +1,909 (n/a) |
| other pt lines | 65,868 | 65,133 | -735 (-1.1 %) |
| all pt lines | 65,868 | 67,042 | +1,174 (+1.8 %) |
