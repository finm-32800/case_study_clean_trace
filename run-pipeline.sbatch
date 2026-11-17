#!/bin/bash
#SBATCH --job-name=clean-trace
#SBATCH --account=finm32800
#SBATCH --partition=caslake
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.out

# Clean TRACE on Midway3, student version.
# The raw data was pulled once for the class into a shared, read-only folder.
# This job links to it, skips every pull, and runs the rest of the pipeline.
set -euo pipefail

# Compute nodes have en_US.UTF-8 but not C.UTF-8, which a Mac often sends.
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8

SHARED_PULLED=/project/finm32800/shared/case_study_clean_trace/_data/pulled

cd /project/finm32800/${USER}/case_study_clean_trace
source $HOME/envs/clean_trace/bin/activate

mkdir -p _data
[ -e _data/pulled ] || ln -s "${SHARED_PULLED}" _data/pulled

doit ignore pull:fama_french pull:fisd pull:liu_wu pull:osbap \
    pull:trace_144a pull:trace_enhanced pull:trace_standard

doit
echo "Pipeline complete $(date)"
