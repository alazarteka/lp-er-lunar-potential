#!/usr/bin/env python3
"""Regenerate the all-fit versus identifiable along-track comparison figure."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec

from paper_plot_style import COLORS, apply_style, panel_label, save_figure


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _default_cache() -> Path:
    return (
        _repo_root()
        / "data-package"
        / "extracted"
        / "results_supplement_20260313"
        / "potential_cache"
        / "1998_08_u0_lillis"
        / "potential_batch_1998_08.npz"
    )


def _default_summary_csv() -> Path:
    return (
        _repo_root()
        / "data-package"
        / "extracted"
        / "results_supplement_20260313"
        / "derived"
        / "along_track_daily_cache_summary_all_vs_identifiable.csv"
    )


def _hours_since_day_start(times: np.ndarray, date: str) -> np.ndarray:
    seconds = np.char.strip(times.astype("U64")).astype(np.float64)
    day_start = np.datetime64(date, "s").astype("datetime64[s]").astype(np.int64)
    return (seconds - day_start) / 3600.0


def _load_daily_summary(path: Path) -> dict[str, np.ndarray]:
    rows: list[dict[str, float | str]] = []
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            rows.append(
                {
                    "date": row["date"],
                    "identifiable_fraction_pct": 100.0
                    * float(row["identifiable_fraction_of_fit"]),
                    "median_shift_v": float(row["median_shift_all_minus_ident_v"]),
                    "rate_all_lt_1000_pct": 100.0 * float(row["rate_all_fit_lt_1000v"]),
                    "rate_ident_lt_1000_pct": 100.0
                    * float(row["rate_identifiable_lt_1000v"]),
                }
            )
    return {
        "date": np.array([str(row["date"]) for row in rows]),
        "identifiable_fraction_pct": np.array(
            [float(row["identifiable_fraction_pct"]) for row in rows]
        ),
        "median_shift_v": np.array([float(row["median_shift_v"]) for row in rows]),
        "rate_all_lt_1000_pct": np.array(
            [float(row["rate_all_lt_1000_pct"]) for row in rows]
        ),
        "rate_ident_lt_1000_pct": np.array(
            [float(row["rate_ident_lt_1000_pct"]) for row in rows]
        ),
    }


def _binned_percentiles(
    x: np.ndarray, y: np.ndarray, *, edges: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    centers: list[float] = []
    q25: list[float] = []
    med: list[float] = []
    q75: list[float] = []
    for left, right in zip(edges[:-1], edges[1:]):
        if right == edges[-1]:
            mask = (x >= left) & (x <= right)
        else:
            mask = (x >= left) & (x < right)
        values = y[mask & np.isfinite(y)]
        if values.size < 4:
            continue
        centers.append(float(0.5 * (left + right)))
        q25.append(float(np.percentile(values, 25)))
        med.append(float(np.percentile(values, 50)))
        q75.append(float(np.percentile(values, 75)))
    return np.array(centers), np.array(q25), np.array(med), np.array(q75)


def create_figure(
    *, cache_file: Path, summary_csv: Path, date: str, output: Path, dpi: int
) -> None:
    apply_style(dpi)
    with np.load(cache_file, allow_pickle=False) as data:
        times = data["spec_time_start"]
        # Time values are seconds since Unix epoch, so compare via datetime64.
        seconds = np.char.strip(times.astype("U64")).astype(np.float64).astype(np.int64)
        dates = seconds.astype("datetime64[s]").astype("datetime64[D]").astype("U10")
        mask_day = dates == date
        has_fit = data["spec_has_fit"].astype(bool)
        u_surface = data["spec_u_surface"].astype(np.float64)
        identifiable = data["spec_u_is_identifiable_lhs_dchi2red_0p001"].astype(bool)

    fit_mask = mask_day & has_fit & np.isfinite(u_surface)
    ident_mask = fit_mask & identifiable
    hours_all = _hours_since_day_start(times[fit_mask], date)
    hours_ident = _hours_since_day_start(times[ident_mask], date)
    u_all = u_surface[fit_mask]
    u_ident = u_surface[ident_mask]

    if u_all.size == 0 or u_ident.size == 0:
        raise ValueError(f"No all-fit/identifiable data found for {date}")

    median_all = float(np.median(u_all))
    median_ident = float(np.median(u_ident))
    daily = _load_daily_summary(summary_csv)
    date_idx = np.flatnonzero(daily["date"] == date)
    if date_idx.size != 1:
        raise ValueError(f"Expected one daily summary row for {date}")
    i_date = int(date_idx[0])

    fig = plt.figure(figsize=(7.25, 3.55), constrained_layout=True)
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.5, 1.0], wspace=0.12)
    ax = fig.add_subplot(gs[0, 0])
    ax_summary = fig.add_subplot(gs[0, 1])
    ax.scatter(
        hours_all,
        u_all,
        s=10,
        alpha=0.22,
        color=COLORS["all"],
        rasterized=True,
    )
    ax.scatter(
        hours_ident,
        u_ident,
        s=12,
        alpha=0.78,
        color=COLORS["identifiable"],
        rasterized=True,
    )
    ax.axhline(median_all, color=COLORS["guide"], lw=0.9, ls="--")
    ax.axhline(median_ident, color=COLORS["identifiable"], lw=0.9, ls="--")
    ax.text(
        0.025,
        0.07,
        (
            f"{date}\n"
            f"all finite fits: n={u_all.size}, median={median_all:.1f} V\n"
            f"identifiable: n={u_ident.size}, median={median_ident:.1f} V"
        ),
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=7.2,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.82, "pad": 2.0},
    )
    ax.set_xlim(0, 24)
    ax.set_ylim(-2050, 100)
    ax.set_xlabel("UTC hour")
    ax.set_ylabel(r"Spacecraft-relative potential, $U_{\mathrm{rel}}$ (V)")
    ax.grid(True)
    panel_label(ax, "(a)")

    shift = daily["median_shift_v"]
    retained = daily["identifiable_fraction_pct"]
    valid_summary = np.isfinite(retained) & np.isfinite(shift)
    retained_valid = retained[valid_summary]
    shift_valid = shift[valid_summary]
    bin_edges = np.arange(35.0, 90.1, 5.0)
    bin_centers, q25, bin_median, q75 = _binned_percentiles(
        retained_valid, shift_valid, edges=bin_edges
    )
    ax_summary.scatter(
        retained,
        shift,
        s=9,
        color=COLORS["identifiable"],
        alpha=0.20,
        linewidths=0.0,
        zorder=2,
        rasterized=True,
    )
    ax_summary.fill_between(
        bin_centers,
        q25,
        q75,
        color=COLORS["highlight"],
        alpha=0.20,
        linewidth=0.0,
        zorder=3,
    )
    ax_summary.plot(
        bin_centers,
        bin_median,
        color=COLORS["highlight"],
        lw=1.35,
        zorder=4,
    )
    ax_summary.scatter(
        [retained[i_date]],
        [shift[i_date]],
        s=46,
        facecolor="none",
        edgecolor=COLORS["highlight"],
        linewidth=1.4,
        zorder=5,
    )
    ax_summary.text(
        min(retained[i_date] + 1.5, 82.0),
        shift[i_date] + 45,
        date,
        color=COLORS["highlight"],
        fontsize=7.2,
        ha="left",
        va="center",
    )
    ax_summary.axhline(0.0, color=COLORS["zero"], lw=0.7, alpha=0.55)
    ax_summary.set_xlim(30, 90)
    ax_summary.set_ylim(-1150, 700)
    ax_summary.set_xlabel("Identifiable fits retained (%)")
    ax_summary.set_ylabel("Median shift, all - identifiable (V)")
    ax_summary.set_title("Daily gate effect")
    ax_summary.grid(True)
    panel_label(ax_summary, "(b)")

    median_retained = float(np.median(retained))
    median_shift = float(np.median(shift))
    ax_summary.axvline(median_retained, color=COLORS["guide"], lw=0.8, ls="--", alpha=0.72)
    ax_summary.axhline(median_shift, color=COLORS["guide"], lw=0.8, ls="--", alpha=0.72)
    ax_summary.text(
        0.96,
        0.95,
        f"median retained = {median_retained:.1f}%\nmedian shift = {median_shift:.1f} V",
        transform=ax_summary.transAxes,
        ha="right",
        va="top",
        fontsize=7.2,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.82, "pad": 2.0},
    )
    save_figure(fig, output, dpi=dpi)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-file", type=Path, default=_default_cache())
    parser.add_argument("--summary-csv", type=Path, default=_default_summary_csv())
    parser.add_argument("--date", type=str, default="1998-08-11")
    parser.add_argument(
        "--output",
        type=Path,
        default=_repo_root()
        / "manuscript"
        / "figures"
        / "recovered"
        / "alongtrack_all_vs_identifiable_1998_08_11.png",
    )
    parser.add_argument("--dpi", type=int, default=300)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    create_figure(
        cache_file=args.cache_file,
        summary_csv=args.summary_csv,
        date=args.date,
        output=args.output,
        dpi=args.dpi,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
