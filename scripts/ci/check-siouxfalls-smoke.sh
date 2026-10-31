#!/usr/bin/env bash
# Checks the output directory of the Sioux Falls smoke run (CI job siouxfalls-smoke).
# Usage: scripts/ci/check-siouxfalls-smoke.sh <output-directory>
# Fails unless cablecar_stats.csv and ITERS/it.1/1.cablecar_stations.csv exist and the "rides" column
# of the last row of cablecar_stats.csv is above 0.
set -euo pipefail

out="${1:?usage: $0 <output-directory>}"
stats="$out/cablecar_stats.csv"
stations="$out/ITERS/it.1/1.cablecar_stations.csv"

for f in "$stats" "$stations"; do
	[ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
done

rides=$(awk -F';' '
	NR == 1 { for (i = 1; i <= NF; i++) { gsub(/"|\r/, "", $i); if ($i == "rides") col = i } next }
	NF > 0 { last = $col }
	END { gsub(/"|\r/, "", last); print last }' "$stats")

[ -n "$rides" ] || { echo "no rides column or no data row in $stats" >&2; exit 1; }
awk -v r="$rides" 'BEGIN { exit !(r + 0 > 0) }' || { echo "rides in the last row of $stats is $rides, expected > 0" >&2; exit 1; }
echo "smoke run ok: rides=$rides"
