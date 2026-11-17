#!/bin/bash
# Clean one month of one TRACE feed: keep the bonds in the FISD universe, then
# run the stage 0 (Dick-Nielsen) cleaning on that month.
#
# Usage, from the root of the repository:
#   bash slurm/clean-one-month.sh <feed> <year> <month>
#   bash slurm/clean-one-month.sh enhanced 2020 3
#
# Each (feed, month) reads its own raw file and writes its own output file, so
# any number of these can run at the same time. A month whose output already
# exists is skipped, so running the same command twice is harmless.
set -euo pipefail

FEED="$1"; YEAR="$2"; MONTH="$3"

# Compute nodes have en_US.UTF-8 but not C.UTF-8, which a Mac often sends.
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8

# The raw data and the Python environment were prepared once for the class.
# Both are read-only. Nothing here touches WRDS, but the settings module
# expects a username to be defined.
SHARED=/project/finm32800/shared
source "${SHARED}/envs/clean_trace/bin/activate"
export WRDS_USERNAME="${WRDS_USERNAME:-not-needed}"

# Link the shared inputs into this clone. Several tasks may get here at the
# same moment; whichever is second finds the link already made.
mkdir -p _data
for f in pulled fisd_universe.parquet fisd_universe_offamt.parquet; do
    [ -e "_data/$f" ] || ln -s "${SHARED}/case_study_clean_trace/_data/$f" "_data/$f" 2>/dev/null || true
done

echo "[$(date)] $(hostname): cleaning ${FEED} ${YEAR}-${MONTH}"
bash process-month.sh filter "trace_${FEED}" "${YEAR}" "${MONTH}"
bash process-month.sh stage0 "${FEED}" "${YEAR}" "${MONTH}"
echo "[$(date)] done: ${FEED} ${YEAR}-${MONTH}"
