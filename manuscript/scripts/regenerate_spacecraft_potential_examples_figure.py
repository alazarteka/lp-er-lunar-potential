#!/usr/bin/env python3
"""Regenerate the spacecraft-potential diagnostic examples panel."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec

from paper_plot_style import COLORS, apply_style, panel_label, save_figure


@dataclass(frozen=True)
class Case:
    date: str
    title: str
    ylim: tuple[float, float]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _summary_csv() -> Path:
    return (
        _repo_root()
        / "data-package"
        / "extracted"
        / "results_supplement_20260313"
        / "tables"
        / "spacecraft_archived_daily_daynight_finite_fraction.csv"
    )


def _daily_summary_csv() -> Path:
    return _summary_csv()


def _load_summary_rows(path: Path, date: str) -> dict[str, dict[str, float]]:
    rows: dict[str, dict[str, float]] = {}
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row["day"] != date:
                continue
            side = row["side"]
            rows[side] = {
                "row_count": float(row["row_count"]),
                "finite_fraction": float(row["finite_fraction"]),
                "median": float(row["median_u_sc_v"]),
                "p10": float(row["p10_u_sc_v"]),
                "p90": float(row["p90_u_sc_v"]),
            }
    if set(rows) != {"dayside", "nightside"}:
        raise ValueError(f"Expected dayside and nightside summary rows for {date}")
    return rows


def _load_monthly_daily_finite_fractions(path: Path) -> dict[str, list[float]]:
    full_month_tags = (
        "potential_batch_1998_04.npz",
        "potential_batch_1998_07.npz",
        "potential_batch_1998_12.npz",
    )
    fractions: dict[str, list[float]] = {"dayside": [], "nightside": []}
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if not row["source_npz"].endswith(full_month_tags):
                continue
            side = row["side"]
            if side in fractions:
                fractions[side].append(100.0 * float(row["finite_fraction"]))
    if not fractions["dayside"] or not fractions["nightside"]:
        raise ValueError("No full-month day/night finite-fraction rows found")
    return fractions


def create_figure(*, output: Path, dpi: int) -> None:
    apply_style(dpi)
    cases = [
        Case("1998-04-15", "Dayside success", (-135, 35)),
        Case("1998-04-21", "Nightside collapse", (-82, 25)),
        Case("1998-12-02", "Finite-rate degradation", (-65, 115)),
    ]
    fig = plt.figure(figsize=(7.2, 5.2), constrained_layout=True)
    gs = GridSpec(3, 2, figure=fig, width_ratios=[1.25, 0.9], wspace=0.18)
    axes = [fig.add_subplot(gs[i, 0]) for i in range(3)]
    ax_archive = fig.add_subplot(gs[:, 1])

    for ax, case in zip(axes, cases, strict=True):
        rows = _load_summary_rows(_summary_csv(), case.date)
        sides = ["dayside", "nightside"]
        xpos = np.arange(len(sides), dtype=float)
        med = np.array([rows[side]["median"] for side in sides])
        lo = np.array([rows[side]["p10"] for side in sides])
        hi = np.array([rows[side]["p90"] for side in sides])
        frac = np.array([rows[side]["finite_fraction"] for side in sides])
        colors = [COLORS["sunlit"], COLORS["shadow"]]

        for x, median, p10, p90, color, side in zip(xpos, med, lo, hi, colors, sides, strict=True):
            ax.vlines(x, p10, p90, color=color, lw=2.0, alpha=0.9)
            ax.scatter([x], [median], s=30, color=color, zorder=4, label=side)
        ax_frac = ax.twinx()
        ax_frac.bar(xpos + 0.24, frac, width=0.18, color=COLORS["bar"], alpha=0.28)
        ax_frac.set_ylim(0, 1.05)
        ax_frac.set_ylabel("finite fraction")
        ax_frac.tick_params(axis="y", labelsize=7)
        ax.axhline(0.0, color=COLORS["zero"], lw=0.65, alpha=0.45)
        ax.set_ylim(*case.ylim)
        ax.set_ylabel(r"$U_{\mathrm{sc}}$ (V)")
        ax.set_title(f"{case.date}: {case.title}", pad=4)
        ax.set_xticks(xpos + 0.08, ["dayside", "nightside"])
        ax.grid(True)

    panel_label(axes[0], "(a)")
    axes[0].legend(loc="upper right", ncol=2)
    axes[-1].set_xlabel("Illumination branch")

    fractions = _load_monthly_daily_finite_fractions(_daily_summary_csv())
    rng = np.random.default_rng(42)
    groups = ["dayside", "nightside"]
    positions = np.arange(len(groups), dtype=float)
    data = [fractions[group] for group in groups]
    box = ax_archive.boxplot(
        data,
        positions=positions,
        widths=0.42,
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "white", "linewidth": 1.2},
        boxprops={"linewidth": 0.8},
        whiskerprops={"linewidth": 0.8},
        capprops={"linewidth": 0.8},
    )
    for patch, color in zip(box["boxes"], [COLORS["sunlit"], COLORS["shadow"]], strict=True):
        patch.set_facecolor(color)
        patch.set_alpha(0.78)

    for i, (group, color) in enumerate(zip(groups, [COLORS["sunlit"], COLORS["shadow"]], strict=True)):
        vals = np.array(fractions[group], dtype=np.float64)
        jitter = rng.normal(0.0, 0.035, size=vals.size)
        ax_archive.scatter(
            np.full(vals.size, positions[i]) + jitter,
            vals,
            s=10,
            color=color,
            alpha=0.44,
            linewidths=0.0,
            rasterized=True,
        )

    med_day = np.median(fractions["dayside"])
    med_night = np.median(fractions["nightside"])
    ax_archive.set_xticks(positions, ["dayside", "nightside"])
    ax_archive.set_ylim(0, 105)
    ax_archive.set_ylabel("Daily finite recovery (%)")
    ax_archive.set_title("Archived full-month summaries", pad=4)
    ax_archive.grid(True, axis="y")
    ax_archive.text(
        0.96,
        0.06,
        f"median dayside = {med_day:.1f}%\nmedian nightside = {med_night:.1f}%",
        transform=ax_archive.transAxes,
        ha="right",
        va="bottom",
        fontsize=7.2,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.82, "pad": 2.0},
    )
    panel_label(ax_archive, "(b)")
    save_figure(fig, output, dpi=dpi)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=_repo_root()
        / "manuscript"
        / "figures"
        / "recovered"
        / "spacecraft_u_sc_examples_panel.png",
    )
    parser.add_argument("--dpi", type=int, default=300)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    create_figure(output=args.output, dpi=args.dpi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
