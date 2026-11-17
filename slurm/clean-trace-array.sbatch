#!/bin/bash
#SBATCH --job-name=trace-array
#SBATCH --account=finm32800
#SBATCH --partition=caslake
#SBATCH --array=1-6
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=%x_%A_%a.out

# Clean three months of TRACE (February to April 2020), two feeds, as a SLURM
# job array: six tasks, each its own job, each cleaning one (feed, month).
#
# Submit from the root of the repository:
#   sbatch slurm/clean-trace-array.sbatch
#
# Watch it:            squeue --me
# After it finishes:   sacct -j <job id> --format=JobID,JobName,State,Elapsed,NodeList
# Rerun one task:      sbatch --array=3 slurm/clean-trace-array.sbatch
set -euo pipefail

# SLURM runs this script six times and sets SLURM_ARRAY_TASK_ID to 1, 2, ... 6.
# Task N cleans the feed and month on line N of slurm/tasks.txt.
TASK=$(sed -n "${SLURM_ARRAY_TASK_ID}p" slurm/tasks.txt)
echo "Array task ${SLURM_ARRAY_TASK_ID} of job ${SLURM_ARRAY_JOB_ID}: ${TASK}"

bash slurm/clean-one-month.sh ${TASK}
