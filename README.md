# Sioux Falls 2026 with an urban cable car

L1 is a proposed 3.8 km urban gondola in Sioux Falls, South Dakota. It links bus line 5 at South, line 3 at
Middle and line 2 at North. This repository adds the line, its MATSim runner and the study analysis to the
[matsim-siouxfalls-2026](https://github.com/TUBS-IVS/matsim-siouxfalls-2026) base scenario using
[matsim-cablecar](https://github.com/TUBS-IVS/matsim-cablecar).

[Explore the map locally](#explore-the-map-locally) · [First-line study](docs/siouxfalls-cablecar-first-line.md) ·
[All five variants](docs/siouxfalls-v2-runs.md) · [Sample fidelity](docs/sample-fidelity.md) · [Run it](#run-it)

## The route and its bus connections

![Map of L1 on the west side of Sioux Falls. North connects to bus 2, Middle to bus 3 and South to bus 5.](docs/img/readme-l1-map.png)

The map follows the MATSim road links used by buses in both directions in the pinned v2026.2 schedule.
The L1 station coordinates and alignment come from [the cable car input](scenarios/cablecar/cablecar.xml).
The road network and timetable come from the [shared base revision](#the-base-scenario).
Road network data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## Comparing Sioux Falls with and without L1

![Historical comparison. Public transport gained 0.38 percentage points, car lost 0.18 and walk lost 0.20. L1 recorded 2,288 rides per simulated day, 85.6% with a public transport transfer.](docs/img/readme-l1-comparison.png)

In the archived study, PT rose from 26.10% to 26.48% of trips when the 10-seat L1 variant was added.
Both runs used full demand, seed 4711 and the same warm-start plans. The figures are from iteration 500
on the earlier study inputs. Changes in percentage points are calculated before rounding.
See [the v2 results and run provenance](docs/siouxfalls-v2-runs.md#what-was-run-and-why)
for the scenario revision and the other four cabin variants.

### Explore the map locally

From the root of a [clone with submodules](#get-it), generate and open the standalone map:

```sh
python -m pip install -r scripts/figures/requirements.txt
python scripts/figures/readme_figures.py --viewer output/l1-map.html
```

Open `output/l1-map.html` in your browser. Switch bus lines 2, 3 and 5 on or off and look up the stop IDs and
straight-line distances from each station. The generated page can be moved or opened offline.

## Four projects

| Repository | Content |
|---|---|
| `matsim-siouxfalls-2026` | The base scenario: inputs, config, runner, calibration. No extensions. |
| `matsim-cablecar` | The MATSim cable car contrib, its SimWrapper dashboard and a grid example. |
| `matsim-siouxfalls-cablecar` (this one) | A cable car in Sioux Falls: the base plus `matsim-cablecar`. |
| `matsim-siouxfalls-ptopt` | Optimisation of the Sioux Falls pt network with feeders. |

## What is where

| Path | Content |
|---|---|
| `scenarios/siouxfalls-2026/` | The base, a git submodule of `matsim-siouxfalls-2026`. Its inputs and config are in `scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/`. |
| `scenarios/cablecar/` | The cable car files of the first line (`cablecar.xml` and four variants) and `config-cablecar.xml`, the cable car part of the config. |
| `external/matsim-cablecar/` | The cable car contrib, a git submodule, until its 2.0.0 is released. |
| `src/main/java/org/matsim/run/RunSiouxFallsCablecar.java` | The runner. |
| `scripts/figures/` | Figures and tables from runs (`make_figures.py`, `v2runs.py`, `samples.py`). |
| `scripts/ci/` | The checks of the CI smoke run. |
| `docs/` | The documentation of the runs. |

## Get it

    git clone --recurse-submodules https://github.com/TUBS-IVS/matsim-siouxfalls-cablecar.git

In a clone without the submodules: `git submodule update --init`. Both submodules are private repositories of TUBS-IVS;
you need read access to them.

## Run it

You need JDK 25 (on Windows, `. .\scripts\env.ps1` selects it for the current PowerShell session). First build the
contrib from its submodule, then this project:

    (cd external/matsim-cablecar && ./mvnw -B install -DskipTests)
    ./mvnw -B -Prunner -DskipTests package
    java -Xmx8g -jar target/matsim-siouxfalls-cablecar-*-runner.jar run --output output/run1 --iterations 500

A quick test run (5 % of the persons, 2 iterations, a few minutes):

    java -Xmx6g -jar target/matsim-siouxfalls-cablecar-*-runner.jar run --output output/test --iterations 1 --sample 0.05

From an IDE, run the main class `org.matsim.run.RunSiouxFallsCablecar` with the same arguments, from the repository root.

### Options

| Option | Meaning |
|---|---|
| `run` | Run the scenario (the other commands: `help`, `gui`). May be left out. |
| `--output <dir>` | Output directory, required. An existing one is replaced (`controller.overwriteFiles` of the base config). |
| `--iterations <n>` | Last iteration, required. |
| `--cablecar <file>` | Cable car file. Default `scenarios/cablecar/cablecar.xml`; the variants are `cablecar-mdg.xml`, `cablecar-bdg.xml`, `cablecar-tdg.xml` and `cablecar-6seat.xml` in the same directory. |
| `--no-cablecar` | Run without a cable car: the comparison base of the variants. Same fare and same cost analysis as a variant run (`cablecar_costs.csv` of the bus lines), but no cable car supply. Excludes `--cablecar`. |
| `--config <file>` | The base config. Default `scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/config.xml`. |
| `--runId <id>` | Run id, the prefix of the output files. |
| `--yaml <file>` | Config values in yaml, applied after the config files, e.g. mode constants or a cable car surcharge (`cablecar: fare: - cablecarSurcharge: 0.5`). |
| `--config:<module>.<param>=<value>` | Set one config value, applied after `--yaml`. Example: `--config:global.numberOfThreads=8`. |
| `--sample <f>` | Run a sample f in [0.001, 1] of the persons, with the keyed draw of the base runner (the same persons as a base run with the same f and seed). Sets the flow and storage capacity factors and `cablecar.sampleSize` to f, scales seats and standing room of the buses by f (the cabins keep theirs: the missing persons ride as companions) and, below 1, switches SwissRailRaptor's capacity learning off. |
| `--plans <file>` | Input plans, e.g. the plans of an earlier run. A `--config:plans.inputPlansFile=` wins over it. |
| `--help` | Print all options. |

The runner reads the base config and `scenarios/cablecar/config-cablecar.xml`, then transfers the flat fare from
`ptFare` to the cable car contrib. It sets the cable car file, SwissRailRaptor routing, `--plans` and `--sample`.
MATSim applies `--yaml`, then `--config:`, and finally `--iterations`, `--output` and `--runId`. Everything except the cable car part comes from the base,
so a new base version (for example with calibrated mode constants) needs no change here. Paths in options are relative
to the working directory, paths in `--config:` values to the base config.

Nothing is silently ignored: the run stops with an error and a non-zero exit code on an unknown argument, on a
`--yaml` key the config does not know (also `ptFare`, which the runner removes), on a `--yaml` file without a value,
on a `--config:` override or `--yaml` value that an option sets afterwards (`controller.lastIteration`,
`controller.outputDirectory`, `controller.runId` with `--runId`, `cablecar.cablecarFile`), and on a config file that
sets `cablecar.cablecarFile`. The log lists the mode constants and the fare of the run (`Mode constants of the run`).

### The comparison base

The results compare each cable car variant with the same scenario without a cable car. That base is made with
`--no-cablecar`, not with the base repository's own runner: it has the fare of the cable car contrib (1.50 USD per pt
trip, no `ptFare`) and the contrib's cost and energy analysis, as the variant runs have, so fare revenue and bus costs
are comparable. Only the cable car supply is missing (the contrib's way of a run with the fare and without a cable car
file). Use the same `--sample`, `--plans`, `--yaml` and seed as the variants:

    java -Xmx8g -jar target/matsim-siouxfalls-cablecar-*-runner.jar run --no-cablecar --output output/base --runId base --iterations 500

### The pt fare

The runner imports the base's flat fare (1.50 USD per pt trip in v2026.2) and transaction partner from `ptFare`.
It supports one distance class covering all trips, with zero slope and no daily cap. The fare is the higher of
`minFare` and `fareIntercept`. An incompatible fare stops the run during configuration.
Only the cable car contrib bills passengers and splits revenue by line in `cablecar_costs.csv`.
The local overlay sets `cablecarSurcharge`. A study can override the inherited fare and surcharge in the
`cablecar.fare` parameter set via `--yaml`.

The contrib charges at the first boarding of a trip, as a `PersonMoneyEvent` with the purpose `pt fare` (the purpose
of the base) and the reference `trip <n>`. A trip that is still running at the end of the simulation has therefore
paid, but has no row in `output_trips.csv.gz`. To check a run (the events of its last iteration must be written,
e.g. `--config:controller.writeEventsInterval=1` for a short run):

    python scripts/ci/check_fares.py output/test

## The base scenario

`scenarios/siouxfalls-2026` is a git submodule of `matsim-siouxfalls-2026`, pinned to the shared `v2026.2` revision
(`0badf159c7f749d7cb7e4c8c930585dc52abc50c`). To move to another version:

    cd scenarios/siouxfalls-2026 && git fetch --tags && git checkout <tag or commit> && cd ../..
    git add scenarios/siouxfalls-2026 && git commit -m "Base scenario <tag>"

## The cable car contrib

The pom depends on `org.matsim.contrib:cablecar:2.0.0-SNAPSHOT`. As long as 2.0.0 is not released, it is built from
the git submodule `external/matsim-cablecar`, pinned to a commit of its branch `feat/v2-phase5`: `./mvnw -B install
-DskipTests` in that directory puts it into the local Maven repository (CI does the same before each build). Note that
a SNAPSHOT in the local repository is shared by every project on the machine; build the submodule again before you
build here if another checkout of the contrib may have installed its own 2.0.0-SNAPSHOT.

After the release of 2.0.0 (GitHub Packages of TUBS-IVS/matsim-cablecar):

1. In `pom.xml`, set `cablecar.version` to `2.0.0` and add the repository that is commented out there
   (`https://maven.pkg.github.com/TUBS-IVS/matsim-cablecar`, id `github`).
2. GitHub Packages needs a login even for reading: put a `<server>` with the id `github`, your GitHub user name and a
   token with `read:packages` into `~/.m2/settings.xml`. In CI, use `actions/setup-java` with `server-id: github` and
   a token that can read the packages of TUBS-IVS/matsim-cablecar.
3. Remove the submodule (`git rm external/matsim-cablecar`) and the contrib install steps from `.github/workflows/ci.yml`.

## Figures and tables

    pip install -r scripts/figures/requirements.txt
    python scripts/figures/make_figures.py --run output/run1 --iteration 100     # the PNGs of docs/img
    python -I scripts/figures/v2runs.py --base <base run> <variant run> ...      # tables of the variant runs; the base: a --no-cablecar run
    python -I scripts/figures/samples.py <100 % run> <10 % run> docs/img/        # sample fidelity

To rebuild the README figures, point the generator at the archived v2 run directories:

```sh
python scripts/figures/readme_figures.py --out docs/img --base "path/to/output/v2/base" --l1 "path/to/output/v2/cablecar"
```

Use the local paths to the two archived study runs. The map can also be rebuilt with
`--out docs/img` alone. The comparison reads the same run files as `v2runs.py`.

Each script describes its inputs at the top.

## Tests

    ./mvnw -B verify             # Java tests, among them one iteration of a 1 % sample that checks the fare
    python -m pytest scripts -q  # figure scripts and CI checks

## CI

CI runs the Java tests, the Python tests and a 2-iteration run of a 5 % sample with `cablecar.xml` that must have cable
car rides (`scripts/ci/check-siouxfalls-smoke.sh`) and exactly one fare per pt trip (`scripts/ci/check_fares.py`).

The submodules are private repositories of TUBS-IVS, and the `GITHUB_TOKEN` of a workflow can read only its own
repository. **TODO (owner):** create the repository secret `SUBMODULES_TOKEN` (Settings → Secrets and variables →
Actions): a fine-grained personal access token, resource owner TUBS-IVS, with read access ("Contents: read") to
`matsim-siouxfalls-2026` and `matsim-cablecar`. Until it exists, the Java jobs stop at their first step with a message
that names it.

## License

GPL-2.0-or-later, see [`LICENSE`](LICENSE).
