#!/bin/bash
#SBATCH --job-name=trace-report
#SBATCH --account=finm32800
#SBATCH --partition=caslake
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=%x_%j.out

# After the six months are cleaned: add bond analytics (stage 1: yields,
# duration, credit spreads, ratings), then build the summary tables, the figure, and
# the notebook on the corporate bond market around March 23, 2020.
#
# Submit it to start only when the array has finished without an error:
#   JOB=$(sbatch --parsable slurm/clean-trace-array.sbatch)
#   sbatch --dependency=afterok:${JOB} slurm/make-report.sbatch
set -euo pipefail
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
export START_DATE=2020-02-01 END_DATE=2020-04-30
export WRDS_USERNAME="${WRDS_USERNAME:-not-needed}"
export N_CORES="${SLURM_CPUS_PER_TASK}"

source /project/finm32800/shared/envs/clean_trace/bin/activate

mkdir -p _data/stage1 _data/logs/stage1 _output/stage1_reports
python ./src/stage1/_run_stage1.py

# Summary tables, the figure, and the notebook that presents them.
python ./src/calc_march_2020.py
python ./src/plot_credit_spreads_march_2020.py
NOTEBOOK=03_corporate_bonds_march_2020_ipynb
jupytext --to notebook --output "_output/${NOTEBOOK}.ipynb" "src/${NOTEBOOK}.py"
jupyter nbconvert --execute --to notebook --inplace "_output/${NOTEBOOK}.ipynb"
jupyter nbconvert --to html "_output/${NOTEBOOK}.ipynb"
echo "Report complete $(date): _output/${NOTEBOOK}.html"
