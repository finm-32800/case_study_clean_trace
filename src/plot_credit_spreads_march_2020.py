"""Figures of the corporate bond market around March 23, 2020.

Each function takes one of the small tables written by calc_march_2020.py and
returns a matplotlib figure. The notebook
03_corporate_bonds_march_2020_ipynb.py calls them; run as a script, this
module writes the first one to OUTPUT_DIR/credit_spreads_march_2020.png.

    START_DATE=2020-02-01 END_DATE=2020-04-30 python src/plot_credit_spreads_march_2020.py
"""

from datetime import date
from pathlib import Path

import matplotlib

if __name__ == "__main__":
    matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import polars as pl

from settings import config

DATA_DIR = Path(config("DATA_DIR"))
OUTPUT_DIR = Path(config("OUTPUT_DIR"))
TABLE_DIR = DATA_DIR / "march_2020"

FED_ANNOUNCES = date(2020, 3, 23)
FED_EXPANDS = date(2020, 4, 9)

HIGH_YIELD = "#b5462f"
INVESTMENT_GRADE = "#1f4e79"
GRAY = "#7a7a7a"


def load_table(name, table_dir=TABLE_DIR):
    """Load one of the tables written by calc_march_2020.py."""
    return pl.read_parquet(Path(table_dir) / f"{name}.parquet")


def _mark_fed_dates(ax, label=False, in_legend=False):
    """Draw the two announcement dates on an axis.

    `label` writes what each date is beside its line. `in_legend` names the
    lines in the legend instead, for a figure with no room at the top.
    """
    ax.axvline(
        FED_ANNOUNCES,
        color="black",
        linestyle="--",
        linewidth=1,
        label="March 23: Fed announcement" if in_legend else None,
    )
    ax.axvline(
        FED_EXPANDS,
        color="black",
        linestyle=":",
        linewidth=1,
        label="April 9: program widened" if in_legend else None,
    )
    ax.spines[["top", "right"]].set_visible(False)
    if label:
        top = ax.get_ylim()[1]
        ax.annotate(
            "March 23: Fed announces\ncorporate bond purchases",
            xy=(FED_ANNOUNCES, top),
            xytext=(-8, -4),
            textcoords="offset points",
            ha="right",
            va="top",
            fontsize=9,
        )
        ax.annotate(
            "April 9: program\nwidened",
            xy=(FED_EXPANDS, top),
            xytext=(6, -4),
            textcoords="offset points",
            ha="left",
            va="top",
            fontsize=9,
        )


def _format_dates(ax):
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d"))


def plot_spreads_and_trades(daily):
    """Median IG and HY spreads on top, trades per day below."""
    dates = daily["date"].to_list()
    fig, (ax_spread, ax_trades) = plt.subplots(
        2, 1, figsize=(7.5, 6.5), sharex=True, height_ratios=[3, 2]
    )
    ax_spread.plot(dates, daily["hy_spread_bp"], color=HIGH_YIELD, label="High yield")
    ax_spread.plot(
        dates, daily["ig_spread_bp"], color=INVESTMENT_GRADE, label="Investment grade"
    )
    ax_spread.set_ylabel("Median credit spread (basis points)")
    ax_spread.set_title("U.S. corporate bonds, February to April 2020")
    ax_spread.legend(frameon=False, loc="upper left")
    # Room above the peak for the two date labels.
    ax_spread.set_ylim(top=ax_spread.get_ylim()[1] * 1.15)

    total_trades = (daily["ig_trades"] + daily["hy_trades"]) / 1000
    ax_trades.bar(dates, total_trades, color=GRAY, width=0.8)
    ax_trades.set_ylabel("Trades per day (thousands)")

    _mark_fed_dates(ax_spread, label=True)
    _mark_fed_dates(ax_trades)
    _format_dates(ax_trades)
    fig.tight_layout()
    return fig


def plot_spreads_by_maturity(by_maturity):
    """Median investment-grade spread, one line per maturity bucket."""
    dates = by_maturity["date"].to_list()
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    styles = {
        "Under 3 years": dict(color=HIGH_YIELD, linewidth=2),
        "3 to 10 years": dict(color=GRAY, linewidth=1.5),
        "Over 10 years": dict(color=INVESTMENT_GRADE, linewidth=2),
    }
    for label, style in styles.items():
        ax.plot(dates, by_maturity[label], label=label, **style)
    ax.set_ylabel("Median credit spread (basis points)")
    ax.set_title("Investment-grade bonds, by years left to maturity")
    _mark_fed_dates(ax, in_legend=True)
    ax.legend(frameon=False, loc="upper left")
    _format_dates(ax)
    fig.tight_layout()
    return fig


def plot_trading_cost(cost):
    """Median round-trip trading cost, investment grade and high yield."""
    dates = cost["date"].to_list()
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.plot(dates, cost["hy_cost_bp"], color=HIGH_YIELD, label="High yield")
    ax.plot(dates, cost["ig_cost_bp"], color=INVESTMENT_GRADE, label="Investment grade")
    ax.set_ylabel("Median round-trip cost (basis points of price)")
    ax.set_title("Cost of buying a bond and selling it back the same day")
    _mark_fed_dates(ax, in_legend=True)
    ax.legend(frameon=False, loc="upper left")
    _format_dates(ax)
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    daily = load_table("daily_by_class")
    daily.write_csv(OUTPUT_DIR / "credit_spreads_march_2020.csv")
    fig = plot_spreads_and_trades(daily)
    fig.savefig(OUTPUT_DIR / "credit_spreads_march_2020.png", dpi=200)
    print(f"Wrote {OUTPUT_DIR / 'credit_spreads_march_2020.png'}")
