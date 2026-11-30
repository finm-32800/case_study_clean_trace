#!/bin/bash
#SBATCH --job-name=trace-parallel
#SBATCH --account=finm32800
#SBATCH --partition=caslake
#SBATCH --nodes=1
#SBATCH --ntasks=6
#SBATCH --cpus-per-task=2
#SBATCH --mem-per-cpu=4G
#SBATCH --time=00:30:00
#SBATCH --output=%x_%j.out

# The same six tasks as clean-trace-array.sbatch, run the other way: ONE job
# that asks for six slots, and GNU Parallel hands the six lines of
# slurm/tasks.txt out to them.
#
# Submit from the root of the repository:
#   sbatch slurm/clean-trace-parallel.sbatch
#
# If some tasks fail, submit it again: --resume-failed reads the job log,
# skips every task that succeeded, and reruns the ones that failed.
set -euo pipefail
# Compute nodes lack the C.UTF-8 locale that a Mac often sends over SSH.
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
module load parallel

# -j            how many to run at once: one per slot this job was given
# --colsep ' '  split each line of tasks.txt into {1} {2} {3}
# --joblog      one line per finished task: start, run time, exit code
# srun          places each task on its own slot of the allocation
parallel -j "${SLURM_NTASKS}" --colsep ' ' \
    --joblog trace-parallel_joblog.txt --resume-failed \
    srun --exclusive -N1 -n1 bash slurm/clean-one-month.sh {1} {2} {3} \
    :::: slurm/tasks.txt

echo "All tasks finished. The job log:"
cat trace-parallel_joblog.txt
