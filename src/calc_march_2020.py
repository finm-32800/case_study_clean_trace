"""Summary tables of the corporate bond market, February to April 2020.

Reads the stage 1 daily bond panel (one row per bond per trading day, with a
credit spread, a rating, and that day's customer buy and sell prices) and the
raw TRACE Enhanced files, and writes five small tables to DATA_DIR/march_2020:

    daily_by_class.parquet      median spread, trades, dollar volume: IG and HY
    spreads_by_rating.parquet   median spread by rating bucket on key dates
    daily_by_maturity.parquet   median investment-grade spread by maturity
    daily_trading_cost.parquet  median customer round-trip cost: IG and HY
    monthly_counts.parquet      raw trade reports and what is left after cleaning

The notebook 03_corporate_bonds_march_2020_ipynb.py loads these tables and
draws them. Nothing here holds a price or a trade of a single bond.

Run after stage 1, with the window set to February through April 2020:

    START_DATE=2020-02-01 END_DATE=2020-04-30 python src/calc_march_2020.py
"""

from datetime import date
from pathlib import Path

import polars as pl

from settings import config

DATA_DIR = Path(config("DATA_DIR"))
OUT_DIR = DATA_DIR / "march_2020"

FED_ANNOUNCES = date(2020, 3, 23)
FED_EXPANDS = date(2020, 4, 9)

# The dates the tables report: a calm day, the worst day for investment
# grade, the announcement, and the days around the April 9 expansion.
KEY_DATES = [
    date(2020, 2, 14),
    date(2020, 3, 20),
    date(2020, 3, 23),
    date(2020, 3, 31),
    date(2020, 4, 8),
    date(2020, 4, 9),
    date(2020, 4, 30),
]

# S&P ratings are coded 1 (AAA) to 22 (D). 10 is BBB-, the lowest
# investment-grade rating; 21 is C, the lowest rating short of default.
LOWEST_INVESTMENT_GRADE = 10
LOWEST_BEFORE_DEFAULT = 21

RATING_BUCKETS = [
    # (label, lowest code, highest code)
    ("AAA and AA", 1, 4),
    ("A", 5, 7),
    ("BBB", 8, 10),
    ("BB", 11, 13),
    ("B", 14, 16),
    ("CCC and below", 17, 21),
]

MATURITY_BUCKETS = [
    # (label, at least, less than), in years to maturity
    ("Under 3 years", 0.0, 3.0),
    ("3 to 10 years", 3.0, 10.0),
    ("Over 10 years", 10.0, 1000.0),
]


def _bucket_expr(column, buckets, closed_right):
    """A polars expression that labels `column` with the bucket it falls in."""
    expr = None
    for label, low, high in buckets:
        if closed_right:
            cond = pl.col(column).is_between(low, high)
        else:
            cond = (pl.col(column) >= low) & (pl.col(column) < high)
        expr = pl.when(cond).then(pl.lit(label)) if expr is None else expr.when(cond).then(pl.lit(label))
    return expr.otherwise(None)


def load_rated_panel(data_dir=DATA_DIR):
    """The stage 1 panel, kept to rated bonds with a credit spread.

    Adds the columns the tables group by: date, rating_class ("ig" or "hy"),
    rating_bucket, maturity_bucket, and spread_bp (the credit spread in basis
    points).
    """
    panel = pl.read_parquet(Path(data_dir) / "stage1" / "stage1_latest.parquet")
    return panel.filter(
        pl.col("sp_rating").is_between(1, LOWEST_BEFORE_DEFAULT)
        & pl.col("credit_spread").is_not_null()
    ).with_columns(
        date=pl.col("trd_exctn_dt").cast(pl.Date),
        spread_bp=pl.col("credit_spread") * 10_000,
        rating_class=pl.when(pl.col("sp_rating") <= LOWEST_INVESTMENT_GRADE)
        .then(pl.lit("ig"))
        .otherwise(pl.lit("hy")),
        rating_bucket=_bucket_expr("sp_rating", RATING_BUCKETS, closed_right=True),
        maturity_bucket=_bucket_expr(
            "bond_maturity", MATURITY_BUCKETS, closed_right=False
        ),
    )


def daily_by_class(panel):
    """One row per day: median spread, trades, and dollar volume, IG and HY.

    Dollar volume is in billions of dollars.
    """
    by_day = panel.group_by(["date", "rating_class"]).agg(
        spread_bp=pl.col("spread_bp").median(),
        trades=pl.col("trade_count").cast(pl.Int64).sum(),
        volume_bn=pl.col("dvolume").cast(pl.Float64).sum() / 1000,
        bonds=pl.len(),
    )
    wide = by_day.pivot(
        on="rating_class",
        index="date",
        values=["spread_bp", "trades", "volume_bn", "bonds"],
    ).sort("date")
    renames = {
        f"{value}_{cls}": f"{cls}_{value}"
        for value in ["spread_bp", "trades", "volume_bn", "bonds"]
        for cls in ["ig", "hy"]
    }
    return wide.rename(renames)


def spreads_by_rating(panel, key_dates=KEY_DATES):
    """Median spread (basis points) by rating bucket, one column per key date."""
    order = {label: i for i, (label, _, _) in enumerate(RATING_BUCKETS)}
    table = (
        panel.filter(pl.col("date").is_in(key_dates))
        .group_by(["rating_bucket", "date"])
        .agg(spread_bp=pl.col("spread_bp").median())
        .sort("date")
        .pivot(on="date", index="rating_bucket", values="spread_bp")
        .with_columns(order=pl.col("rating_bucket").replace_strict(order))
        .sort("order")
        .drop("order")
    )
    return table


def daily_by_maturity(panel):
    """Median investment-grade spread by day, one column per maturity bucket."""
    return (
        panel.filter(pl.col("rating_class") == "ig")
        .group_by(["date", "maturity_bucket"])
        .agg(spread_bp=pl.col("spread_bp").median())
        .pivot(on="maturity_bucket", index="date", values="spread_bp")
        .sort("date")
        .select("date", *[label for label, _, _ in MATURITY_BUCKETS])
    )


def daily_trading_cost(panel):
    """Median round-trip cost of trading, in basis points of price, IG and HY.

    For a bond that customers both bought and sold on the same day, the cost
    is the average price customers paid minus the average price customers
    received, as a share of the midpoint. It is what a customer would lose by
    buying a bond from a dealer and selling it back the same day.
    """
    both_sides = panel.filter(
        pl.col("prc_bid").is_not_null() & pl.col("prc_ask").is_not_null()
    ).with_columns(
        cost_bp=(pl.col("prc_ask") - pl.col("prc_bid"))
        / ((pl.col("prc_ask") + pl.col("prc_bid")) / 2)
        * 10_000
    )
    return (
        both_sides.group_by(["date", "rating_class"])
        .agg(cost_bp=pl.col("cost_bp").median(), bonds=pl.len())
        .pivot(on="rating_class", index="date", values=["cost_bp", "bonds"])
        .sort("date")
        .rename(
            {
                "cost_bp_ig": "ig_cost_bp",
                "cost_bp_hy": "hy_cost_bp",
                "bonds_ig": "ig_bonds",
                "bonds_hy": "hy_bonds",
            }
        )
        .select("date", "ig_cost_bp", "hy_cost_bp", "ig_bonds", "hy_bonds")
    )


def monthly_counts(panel, data_dir=DATA_DIR):
    """By month: raw TRACE Enhanced reports, and what the cleaned panel keeps."""
    raw = (
        pl.scan_parquet(
            Path(data_dir) / "pulled" / "trace_enhanced" / "year=2020" / "*" / "data.parquet"
        )
        .with_columns(month=pl.col("trd_exctn_dt").cast(pl.Date).dt.truncate("1mo"))
        .group_by("month")
        .agg(raw_reports=pl.len(), raw_bonds=pl.col("cusip_id").n_unique())
        .collect()
    )
    clean = (
        panel.with_columns(month=pl.col("date").dt.truncate("1mo"))
        .group_by("month")
        .agg(
            clean_trades=pl.col("trade_count").cast(pl.Int64).sum(),
            clean_bonds=pl.col("cusip_id").n_unique(),
        )
    )
    return raw.join(clean, on="month", how="inner").sort("month")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    panel = load_rated_panel()
    tables = {
        "daily_by_class": daily_by_class(panel),
        "spreads_by_rating": spreads_by_rating(panel).rename(
            lambda name: name if name == "rating_bucket" else str(name)
        ),
        "daily_by_maturity": daily_by_maturity(panel),
        "daily_trading_cost": daily_trading_cost(panel),
        "monthly_counts": monthly_counts(panel),
    }
    for name, table in tables.items():
        table.write_parquet(OUT_DIR / f"{name}.parquet")
        print(f"\n{name}: {table.shape}")
        print(table.head(8))
    print(f"\nWrote {len(tables)} tables to {OUT_DIR}")
