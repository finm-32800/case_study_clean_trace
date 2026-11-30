# Clean TRACE: Corporate Bond Transaction Data Pipeline

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

This repository is a restructured fork of the [TRACE Data Pipeline](https://github.com/Alexander-M-Dickerson/trace-data-pipeline) by Alexander Dickerson, Cesare Robotti, and Giulio Rossetti, part of the [Open Bond Asset Pricing](https://openbondassetpricing.com/) project. It has been reorganized by **Jeremiah Bejarano** to use [PyDoit](https://pydoit.org/) for task orchestration, Polars-based hive partitioning for incremental data processing, and a clean `_data/` + `_output/` directory layout.

All of the core cleaning logic, filters, and bond analytics originate from Dickerson et al. This fork restructures the execution framework while preserving the underlying methodology.

---

## Why This Pipeline Matters

TRACE (Trade Reporting and Compliance Engine) is the primary source of U.S. corporate bond transaction data, but the raw data contains numerous errors: decimal-shifted prices, duplicate reports, cancelled and corrected trades, and erroneous spikes. Producing research-quality bond panels requires systematic cleaning.

This pipeline implements the Dick-Nielsen (2009, 2014) cancellation, correction, and reversal filters, the van Binsbergen, Nozawa & Schwert (2025) filters, a decimal-shift corrector, a bounce-back filter, and agency trade de-duplication, among other steps. It then enriches the cleaned data with bond analytics (duration, convexity, yields, credit spreads) via QuantLib, credit ratings, FISD bond characteristics, and Fama-French industry classifications. The result is a clean daily corporate bond panel ready for asset pricing research.

For full details on the methodology, see Dickerson, Robotti & Rossetti (2025), "[Common Pitfalls in the Evaluation of Corporate Bond Strategies](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4575879)."

---

## Quick Start

### 1. Clone the repository

```bash
git clone <this-repo-url>
cd case_study_clean_trace
```

### 2. Set up your environment file

```bash
cp .env.example .env
```

Edit `.env` and fill in your WRDS credentials:

```
WRDS_USERNAME="your_wrds_username"
```

**Important:** By default, the pipeline processes only a small 2-month sample (January--February 2024) so you can run end-to-end quickly without pulling 20+ years of data. To process the full TRACE history, uncomment and set explicit dates:

```
START_DATE=2002-07-01
END_DATE=2025-12-31
```

If `START_DATE` is earlier than a dataset's earliest available date, it is automatically clamped (e.g. TRACE Enhanced starts 2002-07-01, Standard starts 2024-10-01).

### 3. Create a conda environment and install dependencies

```bash
conda create -n clean_trace python=3.11 -y
conda activate clean_trace
pip install -r requirements.txt
```

### 4. Ensure WRDS `.pgpass` is configured

If you haven't already set up passwordless WRDS authentication:

```bash
python -c "import wrds; db = wrds.Connection(); db.close()"
```

This will prompt for your WRDS username and password and create the `.pgpass` file.

### 5. Run the pipeline

```bash
doit                    # Run the full pipeline
doit list               # See all available tasks
doit run_stage0         # Run only Stage 0 (data pulls + cleaning)
doit run_stage1         # Run only Stage 1 (bond analytics)
```

PyDoit handles all task dependencies, runs stages in the correct order, and skips tasks whose outputs are already up to date.

---

## Running on RCC Midway3 (UChicago)

Worker nodes on Midway3 do not have internet access, so data pulls (WRDS, Fama-French, etc.) cannot run inside a batch job. Instead, the instructor pulls data once on the head node, and students rsync it into their own project space before running the pipeline.

### Instructor workflow (one-time setup)

The instructor runs the data pull interactively on the Midway3 head node (which has internet access):

```bash
cd /project/finm32900/case_study_clean_trace
module load python/anaconda-2024.10
source activate /project/finm32900/envs/clean_trace
doit pull
```

This downloads all raw data to `_data/pulled/`. Students will rsync from this location.

### Student workflow

#### 1. Clone the repository into project space

```bash
cd /project/finm32900/${USER}
git clone <this-repo-url> case_study_clean_trace
cd case_study_clean_trace
```

Use `/project/` space (not `/home/`) to take advantage of the larger storage allocation for data files.

#### 2. Set up your environment file

```bash
cp .env.example .env
```

Edit `.env` and set your WRDS username and the desired date range:

```
WRDS_USERNAME="your_wrds_username"
START_DATE=2002-07-01
END_DATE=2025-12-31
```

#### 3. Create conda environment

Do **not** pip install into the base Anaconda module -- the system-managed packages (pandas, numpy, etc.) will conflict with the versions this pipeline requires. Create an isolated conda environment in your home directory:

```bash
# Load conda (never run `conda init` on RCC -- use `source activate`)
module load python/anaconda-2024.10

# Create environment in home directory (keeps /project inode usage low)
conda create --prefix=$HOME/envs/clean_trace python=3.11 -y

# Activate and install
source activate $HOME/envs/clean_trace
pip install -r requirements.txt
```

To reactivate in future sessions:

```bash
module load python/anaconda-2024.10
source activate $HOME/envs/clean_trace
```

> **Note:** This personal environment is for interactive work on the head node (e.g., setting up `.pgpass`, testing small runs). Batch jobs submitted via `sbatch` use a shared centralized environment managed by the instructor -- you do not need to configure anything for batch execution.

#### 4. Configure WRDS `.pgpass`

If you haven't already set up passwordless WRDS authentication:

```bash
python -c "import wrds; db = wrds.Connection(); db.close()"
```

This will prompt for your WRDS username and password and create the `~/.pgpass` file. (This step requires the head node, which has network access to WRDS.)

#### 5. Submit the batch job

```bash
sbatch run-pipeline.sbatch
```

The sbatch script automatically:
1. Syncs pre-pulled data from the instructor's project directory to your `_data/pulled/`
2. Marks all `pull` tasks as ignored (so doit does not attempt network downloads)
3. Runs the full pipeline (build FISD universe, filter TRACE, Stage 0 cleaning, Stage 1 analytics)

#### Monitoring your job

```bash
squeue -u ${USER}                                # Check job status
tail -f <jobid>_clean-trace-pipeline.out         # Follow stdout
tail -f <jobid>_clean-trace-pipeline.err         # Follow stderr
```

The job requests 16 CPUs with 128 GB total memory and an 8-hour time limit. Polars and Stage 1 automatically use all available cores.

---

## Running in Parallel on RCC Midway3

Cleaning is independent by month: each (feed, month) reads one raw partition
and writes one output partition. The `slurm/` folder runs three months,
February through April 2020, for the Enhanced and Rule 144A feeds, as six
tasks at the same time, in two ways. The window covers the corporate bond
market's dislocation in March 2020 and the Federal Reserve's announcement of
March 23.

```
slurm/
├── tasks.txt                     # the six tasks, one "<feed> <year> <month>" per line
├── clean-one-month.sh            # cleans one (feed, month); skips it if the output exists
├── clean-trace-array.sbatch      # way 1: a SLURM job array, one job per task
├── clean-trace-parallel.sbatch   # way 2: one job; GNU Parallel + srun hand out the tasks
└── make-report.sbatch            # stage 1 analytics, then the figure of credit spreads
```

The raw data for those months and a Python environment were prepared once
for the class, in `/project/finm32800/shared`, and are read-only. You do not
install anything or pull any data. From the root of a fresh clone on Midway3:

```bash
sbatch slurm/clean-trace-array.sbatch
squeue --me
sacct -X -j <job id> --format=User,JobID%16,JobName,State,Elapsed,NodeList
```

To rerun one task of the array, say the third: `sbatch --array=3 slurm/clean-trace-array.sbatch`.

The GNU Parallel version does the same work as one job:

```bash
sbatch slurm/clean-trace-parallel.sbatch
```

It writes `trace-parallel_joblog.txt`, one line per task. Submitted again, it
skips the tasks the log shows succeeded and reruns the ones that failed
(`--resume-failed`).

To add the bond analytics and draw the figure once the months are clean:

```bash
JOB=$(sbatch --parsable slurm/clean-trace-array.sbatch)
sbatch --dependency=afterok:${JOB} slurm/make-report.sbatch
```

The figure is written to `_output/credit_spreads_march_2020.png`, and the
daily numbers behind it to `_output/credit_spreads_march_2020.csv`.

To clean a longer window, add lines to `slurm/tasks.txt` (the raw months must
have been pulled first) and, for the array, raise `--array=1-6` to match,
with a limit on how many run at once: `--array=1-240%20`.

The course textbook walks through both versions in
[Parallel Jobs on a Cluster](https://finm-32800.github.io/Week8/parallel_jobs_on_a_cluster.html).

---

## Pipeline Overview

The pipeline is orchestrated by `dodo.py` and proceeds in stages:

**Data Pulls** — Downloads raw data from WRDS (TRACE Enhanced, Standard, 144A, FISD, credit ratings, Liu-Wu yields, Fama-French industries, OSBAP linker). Data is stored in hive-partitioned Parquet files under `_data/pulled/`.

**FISD Universe** — Builds a reference universe of bonds from FISD and filters TRACE transactions to bonds in that universe.

**Stage 0: Cleaning** — Applies the full suite of Dick-Nielsen and related filters to produce clean daily bond panels. Each month is processed independently to manage memory. Output goes to `_data/stage0/`.

**Stage 1: Analytics** — Enriches the cleaned data with QuantLib bond analytics (duration, convexity, YTM, credit spreads), credit ratings, FISD characteristics, and Fama-French industry classifications. Output goes to `_data/stage1/`.

All intermediate and derived data lives under `_data/` (reconstructible, not version-controlled). Reports and notebooks go to `_output/`.

---

## Repository Structure

```
case_study_clean_trace/
├── dodo.py                       # PyDoit task definitions (the build system)
├── run-pipeline.sbatch           # Slurm batch script (sequential) for RCC Midway3
├── slurm/                        # Parallel versions: a job array and GNU Parallel
├── process-month.sh              # Worker script: filter or clean one month
├── chartbook.toml                # Documentation site configuration
├── requirements.txt         # Python dependencies
├── .env.example             # Example environment variables
├── LICENSE                  # MIT License (Alexander Dickerson)
│
├── src/                     # All source code
│   ├── config.py            # Shared pipeline configuration
│   ├── settings.py          # Environment/CLI config loader
│   ├── pull_*.py            # Data pull scripts (7 sources)
│   ├── build_fisd_universe.py
│   ├── filter_trace_fisd.py
│   ├── stage0/              # Stage 0: Dick-Nielsen cleaning
│   └── stage1/              # Stage 1: Bond analytics
│
├── docs_src/                # Documentation source (markdown)
│
├── _data/                   # All data (generated, not version-controlled)
│   ├── pulled/              # Raw data from WRDS
│   ├── stage0/              # Cleaned daily panels
│   └── stage1/              # Enriched analytics
│
└── _output/                 # Reports, notebooks, test results
```

---

## Configuration

| File | Purpose |
|------|---------|
| `.env` | WRDS username, `START_DATE`/`END_DATE` (defaults to 2-month sample), `N_CORES` |
| `src/config.py` | Output format, TRACE dataset members, figure toggles |
| `src/settings.py` | Reads `.env` via `python-decouple`, resolves directory paths |
| `src/stage0/_trace_settings.py` | Stage 0 filter switches and parameters |
| `src/stage1/_stage1_settings.py` | Stage 1 analytics configuration |

---

## Citation & Credits

### Original Authors

This pipeline is built on the work of **Alexander Dickerson**, **Cesare Robotti**, and **Giulio Rossetti**. If you use this pipeline in your research, please cite:

```bibtex
@unpublished{dickerson2025pitfalls,
  author = {Dickerson, Alexander and Robotti, Cesare and Rossetti, Giulio},
  title  = {Common pitfalls in the evaluation of corporate bond strategies},
  year   = {2025},
  note   = {Working Paper}
}

@unpublished{dickerson2025constructing,
  author = {Dickerson, Alexander and Rossetti, Giulio},
  title  = {Constructing TRACE Corporate Bond Datasets},
  year   = {2025},
  note   = {Working Paper}
}
```

### Links

- **Original repository**: [Alexander-M-Dickerson/trace-data-pipeline](https://github.com/Alexander-M-Dickerson/trace-data-pipeline)
- **Open Bond Asset Pricing**: [openbondassetpricing.com](https://openbondassetpricing.com/)
- **PyBondLab** (companion for factor construction): [GiulioRossetti94/PyBondLab](https://github.com/GiulioRossetti94/PyBondLab)

### This Fork

Restructured by **Jeremiah Bejarano**. The reorganization introduces PyDoit orchestration, hive-partitioned data storage, incremental processing, and a simplified execution workflow, while preserving the original cleaning methodology and analytics.

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details. Original copyright (c) 2025 Alexander Dickerson.
