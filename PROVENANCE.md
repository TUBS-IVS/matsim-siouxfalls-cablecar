# Provenance

`scripts/figures/*.py` and `scenarios/cablecar/*.xml` are copied from matsim-cablecar at commit `dec4cb5`
(`external/matsim-cablecar`, directories `scripts/figures/` and `scenarios/siouxfalls/`).

Changed against the originals:

- `scripts/figures/make_figures.py`: the docstring and the `--scenario` and `--spec` help name the base scenario
  (`scenarios/siouxfalls-2026/scenarios/siouxfalls-2026`, constant `SCENARIO`) and `scenarios/cablecar` (constant `CABLECAR`)
  instead of `scenarios/siouxfalls`; the default of `--scenario` is `SCENARIO`; the fallback `cablecar.xml` is in `scenarios/cablecar`.
- `scripts/figures/v2runs.py`: docstring and help text of the base run describe `--no-cablecar` of `RunSiouxFallsCablecar`.
- `scripts/figures/test_v2runs.py`: the cable car file paths in the tests are `scenarios/cablecar/...` instead of `scenarios/siouxfalls/...`.
- All other figure scripts and tests, and `scenarios/cablecar/cablecar*.xml`, are unchanged (byte for byte, apart from line endings).
- `scenarios/cablecar/config-cablecar.xml` is new in this repository.
