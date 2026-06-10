"""Shared plotting defaults for AGU-oriented manuscript figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt

COLORS = {
    "observed": "#222222",
    "all": "#9aa0a6",
    "identifiable": "#1f77b4",
    "highlight": "#cc6b2c",
    "shadow": "#244653",
    "sunlit": "#cc6b2c",
    "width": "#d9a441",
    "geometry": "#244653",
    "coverage": "#4f8f76",
    "guide": "#777777",
    "bar": "#7f7f7f",
    "zero": "#333333",
}

COLORMAPS = {
    "sequential": "viridis",
    "residual": "coolwarm",
}

# Backward-compatible aliases for older scripts while figure generators migrate.
COLORS["accepted"] = COLORS["identifiable"]
COLORS["model"] = COLORS["highlight"]
COLORS["center"] = COLORS["geometry"]


def apply_style(dpi: int = 300) -> None:
    """Apply compact, colorblind-aware defaults for publication figures."""
    mpl.rcParams.update(
        {
            "figure.dpi": dpi,
            "savefig.dpi": dpi,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.035,
            "font.family": "serif",
            "font.serif": ["Computer Modern Roman", "CMU Serif", "DejaVu Serif"],
            "mathtext.fontset": "cm",
            "font.size": 8,
            "axes.titlesize": 8.5,
            "axes.labelsize": 8,
            "axes.linewidth": 0.7,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "legend.fontsize": 7,
            "legend.frameon": False,
            "grid.color": "#d0d0d0",
            "grid.linewidth": 0.45,
            "grid.alpha": 0.55,
            "lines.linewidth": 1.15,
            "patch.linewidth": 0.7,
            "axes.spines.top": True,
            "axes.spines.right": True,
        }
    )


def panel_label(ax: plt.Axes, label: str) -> None:
    """Place a consistent panel label inside the upper-left of an axis."""
    ax.text(
        0.012,
        0.97,
        label,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=8,
        fontweight="bold",
        bbox={
            "facecolor": "white",
            "edgecolor": "none",
            "alpha": 0.82,
            "pad": 1.5,
        },
        zorder=10,
    )


def save_figure(fig: plt.Figure, output: Path, *, dpi: int = 300) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi)
    plt.close(fig)
