"""
Who pays for jet fuel? US air fares against the price of jet fuel, 2019 to November 2026.

Inputs : three BLS series saved as JSON from the BLS public API v2
         (data/raw/bls_<series id>_<label>.json), retrieved 27 December 2026.
Outputs: us_airfares_vs_jet_fuel_2019_2026.csv
         chart_1_index.png, chart_2_yoy.png, chart_3_lag.png, chart_4_coverage.png
"""

import json
import os
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "raw")

SERIES = {
    "Jet fuel (PPI)": ("bls_WPU0561_jet_fuel.json", "WPU0561", "#c00000"),
    "Air fares (CPI)": ("bls_CUSR0000SETG01_air_fares.json", "CUSR0000SETG01", "#1f4e79"),
    "All items (CPI)": ("bls_CUUR0000SA0_all_items.json", "CUUR0000SA0", "#b0b0b0"),
}

BASE_YEAR = 2019
MAX_LAG = 12


def load_series(filename):
    """Monthly values from a BLS API v2 response, as {date: value}. '-' means no value."""
    with open(os.path.join(RAW, filename)) as fh:
        payload = json.load(fh)
    rows = payload["Results"]["series"][0]["data"]
    out = {}
    for row in rows:
        period = row["period"]
        if not period.startswith("M") or period == "M13":
            continue
        try:
            value = float(row["value"])
        except ValueError:
            continue
        out[date(int(row["year"]), int(period[1:]), 1)] = value
    return dict(sorted(out.items()))


def lag_table(fares_yoy, fuel_yoy, max_lag=MAX_LAG):
    """Correlation between fuel inflation and fare inflation at each lag, in months."""
    rows = []
    for lag in range(max_lag + 1):
        a = fuel_yoy[: len(fuel_yoy) - lag] if lag else fuel_yoy
        b = fares_yoy[lag:]
        n = min(len(a), len(b))
        rows.append((lag, float(np.corrcoef(a[:n], b[:n])[0, 1]), n))
    return pd.DataFrame(rows, columns=["lag_months", "correlation", "n"])


def passthrough(fares_yoy, fuel_yoy, lags=6):
    """OLS of fare inflation on fuel inflation at lags 0..lags. Returns the coefficients."""
    rows, target = [], []
    for t in range(lags, len(fares_yoy)):
        rows.append([1.0] + [fuel_yoy[t - k] for k in range(lags + 1)])
        target.append(fares_yoy[t])
    X = np.array(rows)
    y = np.array(target)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    fitted = X @ beta
    r2 = 1 - ((y - fitted) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return beta, r2, len(y)


def main():
    frames = []
    for label, (filename, series_id, colour) in SERIES.items():
        series = load_series(filename)
        df = pd.DataFrame({"date": list(series.keys()), "value": list(series.values())})
        df["series"] = label
        df["series_id"] = series_id
        frames.append(df)
    monthly = pd.concat(frames, ignore_index=True)
    monthly["date"] = pd.to_datetime(monthly["date"])

    base = (
        monthly[monthly["date"].dt.year == BASE_YEAR]
        .groupby("series")["value"]
        .mean()
        .rename("base_2019")
    )
    monthly = monthly.merge(base, on="series")
    monthly["index_2019"] = monthly["value"] / monthly["base_2019"] * 100

    # Trailing 12-month mean: removes the seasonal shape of air fares and lets
    # the two series be compared on the same footing month by month.
    monthly = monthly.sort_values(["series", "date"])
    monthly["rolling12_index"] = (
        monthly.groupby("series")["index_2019"]
        .transform(lambda s: s.rolling(12, min_periods=9).mean())
    )

    wide = monthly.pivot_table(index="date", columns="series", values="rolling12_index")

    out_csv = os.path.join(HERE, "us_airfares_vs_jet_fuel_2019_2026.csv")
    monthly[["date", "series", "series_id", "value", "index_2019", "rolling12_index"]].to_csv(
        out_csv, index=False, float_format="%.3f"
    )

    # Year-on-year change of the monthly index, seasonality cancels out.
    yoy = (
        monthly.pivot_table(index="date", columns="series", values="index_2019")
        .pct_change(12, fill_method=None) * 100
    )
    yoy.to_csv(os.path.join(HERE, "yoy_change.csv"), float_format="%.3f")

    # Keep only months where both series have a year-on-year change, so the
    # two arrays line up month for month before any lag is applied.
    pair = yoy[["Air fares (CPI)", "Jet fuel (PPI)"]].dropna()
    fares_yoy = pair["Air fares (CPI)"].to_numpy() / 100
    fuel_yoy = pair["Jet fuel (PPI)"].to_numpy() / 100
    lags = lag_table(fares_yoy, fuel_yoy)
    beta, r2, n_obs = passthrough(fares_yoy, fuel_yoy)

    plt.rcParams.update({
        "font.size": 12,
        "axes.titlesize": 15,
        "axes.titleweight": "bold",
        "axes.labelsize": 12,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
    })

    # Chart 1: the three indices.
    fig, ax = plt.subplots(figsize=(8, 5))
    for label, (_, _, colour) in SERIES.items():
        ax.plot(wide.index, wide[label], color=colour, linewidth=2.4, label=label)
        last = wide[label].dropna()
        if len(last) and label != "All items (CPI)":
            ax.annotate(f"{last.iloc[-1]:.0f}", (last.index[-1], last.iloc[-1]),
                        xytext=(6, 0), textcoords="offset points",
                        color=colour, fontsize=12, fontweight="bold", va="center")
    ax.axhline(100, color="#999999", linewidth=1, linestyle=":")
    ax.set_title("Jet fuel ran away; air fares did not follow all the way")
    ax.set_ylabel("12-month trailing mean, 2019 average = 100")
    ax.legend(frameon=False, loc="upper left", fontsize=10)
    ax.set_xlim(wide.index.min(), pd.Timestamp("2027-06-01"))
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "chart_1_index.png"))
    plt.close(fig)

    # Chart 2: year-on-year change, the two series that matter.
    fig, ax = plt.subplots(figsize=(8, 5))
    for label, colour in (("Jet fuel (PPI)", "#c00000"), ("Air fares (CPI)", "#1f4e79")):
        ax.plot(yoy.index, yoy[label], color=colour, linewidth=2.2, label=label)
    ax.axhline(0, color="#333333", linewidth=1)
    ax.set_ylim(-80, 132)
    peak_val = yoy["Jet fuel (PPI)"].max()
    ax.text(0.02, 0.90, f"jet fuel peaked at +{peak_val:.0f}%,\noff this scale",
            transform=ax.transAxes, ha="left", va="top", fontsize=10, color="#c00000")
    ax.set_title("Fuel moves first, fares move after")
    ax.set_ylabel("Change on the same month a year earlier, %")
    ax.legend(frameon=False, loc="upper right", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "chart_2_yoy.png"))
    plt.close(fig)

    # Chart 3: correlation at each lag.
    fig, ax = plt.subplots(figsize=(8, 4.6))
    bars = ax.bar(lags["lag_months"], lags["correlation"], color="#1f4e79", width=0.7)
    peak = lags.loc[lags["correlation"].idxmax()]
    bars[int(peak["lag_months"])].set_color("#c00000")
    ax.annotate(f"peak at {int(peak['lag_months'])} months: {peak['correlation']:.2f}",
                (peak["lag_months"], peak["correlation"]), xytext=(0, 14),
                textcoords="offset points", ha="center", fontsize=11,
                color="#c00000", fontweight="bold")
    ax.set_title("How closely fares track fuel, by lag")
    ax.set_xlabel("Months between the fuel move and the fare move")
    ax.set_ylabel("Correlation of year-on-year changes")
    ax.set_xticks(range(0, MAX_LAG + 1))
    ax.set_ylim(0, 0.8)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "chart_3_lag.png"))
    plt.close(fig)

    # Chart 4: what a unit of fuel buys in fare revenue.
    coverage = (wide["Air fares (CPI)"] / wide["Jet fuel (PPI)"]).dropna()
    coverage = coverage / coverage.iloc[0] * 100
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(coverage.index, coverage, color="#1f4e79", linewidth=2.6)
    ax.fill_between(coverage.index, coverage, 100, where=(coverage >= 100), color="#1f4e79", alpha=0.12)
    ax.fill_between(coverage.index, coverage, 100, where=(coverage < 100), color="#c00000", alpha=0.12)
    ax.axhline(100, color="#999999", linewidth=1, linestyle=":")
    ax.annotate(f"{coverage.iloc[-1]:.0f}", (coverage.index[-1], coverage.iloc[-1]),
                xytext=(6, 0), textcoords="offset points", color="#1f4e79",
                fontsize=13, fontweight="bold", va="center")
    ax.set_title("Fare revenue per unit of fuel cost")
    ax.set_ylabel("Fares index ÷ jet fuel index, 2019 = 100")
    ax.set_xlim(coverage.index.min(), pd.Timestamp("2027-06-01"))
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "chart_4_coverage.png"))
    plt.close(fig)

    # Summary for checking the README.
    latest = monthly.sort_values("date").groupby("series").tail(1).set_index("series")
    print(f"data through {monthly['date'].max():%B %Y}")
    for label in SERIES:
        row = latest.loc[label]
        print(f"{label:20s} {row['value']:8.2f}  index {row['index_2019']:6.1f}  change {row['index_2019']-100:+6.1f}%")
    print("\nlag correlations:")
    print(lags.round(2).to_string(index=False))
    print(f"\npassthrough lags 0-6: sum {beta[1:].sum():.3f}  intercept {beta[0]:.3f}  R2 {r2:.2f}  n {n_obs}")
    print("coefficients:", [round(b, 3) for b in beta[1:]])
    print(f"\ncoverage ratio: {coverage.iloc[0]:.1f} -> {coverage.iloc[-1]:.1f}")
    print("fuel max:", wide["Jet fuel (PPI)"].idxmax().date(), round(wide["Jet fuel (PPI)"].max(), 1))
    print("fares max:", wide["Air fares (CPI)"].idxmax().date(), round(wide["Air fares (CPI)"].max(), 1))


if __name__ == "__main__":
    main()
