#!/usr/bin/env python3
"""Regenerate the temporal sampling-geometry figure from potential-cache rows."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from paper_plot_style import COLORMAPS, COLORS, apply_style, panel_label, save_figure


@dataclass(frozen=True)
class DaySummary:
    day: np.datetime64
    n_rows: int
    n_spectra: int
    band_center_deg: float
    band_width_deg: float
    lon_deg: np.ndarray
    folded_lon_deg: np.ndarray
    lat_deg: np.ndarray
    occupied_bins: np.ndarray


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _default_cache_root() -> Path:
    return (
        _repo_root()
        / "data-package"
        / "extracted"
        / "results_supplement_20260313"
        / "potential_cache"
    )


def _discover_npz(cache_root: Path) -> list[Path]:
    paths = sorted(cache_root.glob("*_u0_lillis/potential_batch_*.npz"))
    if not paths:
        raise FileNotFoundError(f"No monthly potential cache files found under {cache_root}")
    return paths


def _circ_mean_period(x: np.ndarray, period: float) -> float:
    ang = 2.0 * np.pi * (x / period)
    c = np.mean(np.exp(1j * ang))
    return float((np.angle(c) % (2.0 * np.pi)) * period / (2.0 * np.pi))


def _robust_band_center_and_width(lon_folded: np.ndarray) -> tuple[float, float]:
    period = 180.0
    mu = _circ_mean_period(lon_folded, period)
    d = ((lon_folded - mu + period / 2.0) % period) - (period / 2.0)
    lo, hi = np.percentile(d, [5.0, 95.0])
    return float(mu), float(hi - lo)


def _one_per_spectrum(
    days: np.ndarray,
    spec_no: np.ndarray,
    lon: np.ndarray,
    lat: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    order = np.lexsort((spec_no, days.astype("datetime64[D]").astype(np.int64)))
    days_s = days[order]
    spec_s = spec_no[order]
    keep = np.ones(days_s.size, dtype=bool)
    keep[1:] = (days_s[1:] != days_s[:-1]) | (spec_s[1:] != spec_s[:-1])
    idx = order[keep]
    return days[idx], spec_no[idx], lon[idx], lat[idx]


def _load_daily_summaries(
    cache_root: Path,
    *,
    start: np.datetime64,
    end: np.datetime64,
    lat_cut: float,
    min_samples: int,
    lon_bin_width: float,
    occupied_min_count: int,
) -> list[DaySummary]:
    by_day: dict[np.datetime64, list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]] = {}
    end_exclusive = end + np.timedelta64(1, "D")
    bin_edges = np.arange(0.0, 180.0 + lon_bin_width, lon_bin_width)

    for path in _discover_npz(cache_root):
        with np.load(path, allow_pickle=False) as data:
            utc = data["rows_utc"].astype("U32")
            valid_time = np.char.strip(utc) != ""
            if not np.any(valid_time):
                continue

            days = np.full(utc.shape, np.datetime64("NaT", "D"), dtype="datetime64[D]")
            days[valid_time] = utc[valid_time].astype("datetime64[s]").astype("datetime64[D]")
            lat = data["rows_projection_latitude"].astype(np.float64)
            lon = data["rows_projection_longitude"].astype(np.float64)
            potential = data["rows_projected_potential"].astype(np.float64)
            spec_no = data["rows_spec_no"].astype(np.int64)

            mask = valid_time & (days >= start) & (days < end_exclusive)
            mask &= np.isfinite(lat) & np.isfinite(lon) & np.isfinite(potential)
            mask &= np.abs(lat) <= lat_cut
            if not np.any(mask):
                continue

            masked_days = days[mask]
            masked_lon = lon[mask]
            masked_lat = lat[mask]
            d_unique, _, lon_unique, lat_unique = _one_per_spectrum(
                masked_days, spec_no[mask], masked_lon, masked_lat
            )
            for day in np.unique(masked_days):
                row_m = masked_days == day
                unique_m = d_unique == day
                by_day.setdefault(day, []).append(
                    (
                        masked_lon[row_m],
                        masked_lat[row_m],
                        lon_unique[unique_m],
                        lat_unique[unique_m],
                    )
                )

    summaries: list[DaySummary] = []
    for day in sorted(by_day):
        lon_rows = np.concatenate([part[0] for part in by_day[day]])
        lon_day = np.concatenate([part[2] for part in by_day[day]])
        lat_day = np.concatenate([part[3] for part in by_day[day]])
        if lon_rows.size < min_samples:
            continue

        folded_rows = (lon_rows % 180.0 + 180.0) % 180.0
        folded = (lon_day % 180.0 + 180.0) % 180.0
        center, width = _robust_band_center_and_width(folded_rows)
        counts, _ = np.histogram(folded, bins=bin_edges)
        occupied = counts >= occupied_min_count
        summaries.append(
            DaySummary(
                day=day,
                n_rows=int(lon_rows.size),
                n_spectra=int(lon_day.size),
                band_center_deg=center,
                band_width_deg=width,
                lon_deg=lon_day,
                folded_lon_deg=folded,
                lat_deg=lat_day,
                occupied_bins=occupied,
            )
        )
    return summaries


def _select_representative_day(summaries: list[DaySummary]) -> DaySummary:
    widths = np.array([s.band_width_deg for s in summaries], dtype=np.float64)
    median_width = float(np.median(widths))
    best_idx = int(np.argmin(np.abs(widths - median_width)))
    return summaries[best_idx]


def _trailing_window_occupied_fraction(
    days: np.ndarray, occupied: np.ndarray, window_days: int
) -> np.ndarray:
    out = np.empty(days.size, dtype=np.float64)
    for i, day in enumerate(days):
        start = day - np.timedelta64(window_days - 1, "D")
        mask = (days >= start) & (days <= day)
        out[i] = np.any(occupied[:, mask], axis=1).mean() * 100.0
    return out


def create_figure(
    *,
    cache_root: Path,
    start: str,
    end: str,
    lat_cut: float,
    min_samples: int,
    output: Path,
    dpi: int,
) -> None:
    apply_style(dpi)
    lon_bin_width = 5.0
    summaries = _load_daily_summaries(
        cache_root,
        start=np.datetime64(start, "D"),
        end=np.datetime64(end, "D"),
        lat_cut=lat_cut,
        min_samples=min_samples,
        lon_bin_width=lon_bin_width,
        occupied_min_count=5,
    )
    if not summaries:
        raise ValueError("No sampling summaries generated")

    days = np.array([s.day for s in summaries], dtype="datetime64[D]")
    widths = np.array([s.band_width_deg for s in summaries], dtype=np.float64)
    occupied = np.stack([s.occupied_bins for s in summaries], axis=1)
    occupied_fraction = occupied.mean(axis=0) * 100.0
    occupied_3day = _trailing_window_occupied_fraction(days, occupied, 3)
    occupied_7day = _trailing_window_occupied_fraction(days, occupied, 7)
    representative = _select_representative_day(summaries)
    median_width = float(np.median(widths))

    fig = plt.figure(figsize=(7.2, 6.2), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.18])
    ax_footprint = fig.add_subplot(grid[0, 0])
    ax_hist = fig.add_subplot(grid[0, 1])
    ax_occ = fig.add_subplot(grid[1, :])

    scatter = ax_footprint.scatter(
        representative.lon_deg,
        representative.lat_deg,
        c=representative.folded_lon_deg,
        s=6,
        cmap=COLORMAPS["sequential"],
        alpha=0.72,
        linewidths=0.0,
        rasterized=True,
    )
    ax_footprint.set_xlim(-180, 180)
    ax_footprint.set_ylim(-lat_cut, lat_cut)
    ax_footprint.set_xlabel("Moon-fixed longitude (deg)")
    ax_footprint.set_ylabel("Latitude (deg)")
    ax_footprint.set_title(
        f"{np.datetime_as_string(representative.day, unit='D')} footprint"
    )
    ax_footprint.grid(True)
    panel_label(ax_footprint, "(a)")
    cbar = fig.colorbar(scatter, ax=ax_footprint, pad=0.015)
    cbar.set_label("folded longitude (deg)")

    bins = np.arange(0.0, 37.5, 2.5)
    ax_hist.hist(widths, bins=bins, color=COLORS["width"], edgecolor="white", linewidth=0.6)
    ax_hist.axvline(median_width, color=COLORS["geometry"], lw=1.2, ls="--")
    ax_hist.set_xlabel("Daily folded-longitude width (deg)")
    ax_hist.set_ylabel("Days")
    ax_hist.set_title("Archive-wide band width")
    ax_hist.grid(True, axis="y")
    ax_hist.text(
        0.96,
        0.94,
        (
            f"n = {len(summaries)} days\n"
            f"median = {median_width:.1f} deg\n"
            f"range = {np.nanmin(widths):.1f}-{np.nanmax(widths):.1f} deg"
        ),
        transform=ax_hist.transAxes,
        ha="right",
        va="top",
        fontsize=7.2,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.82, "pad": 2.0},
    )
    panel_label(ax_hist, "(c)")

    x = days.astype("datetime64[s]").astype(object)
    median_occ = float(np.median(occupied_fraction))
    median_3day = float(np.median(occupied_3day))
    median_7day = float(np.median(occupied_7day))
    ax_occ.scatter(
        x,
        occupied_fraction,
        s=10,
        color=COLORS["geometry"],
        alpha=0.72,
        linewidths=0.0,
        label="daily",
        rasterized=True,
    )
    ax_occ.plot(x, occupied_3day, color=COLORS["coverage"], lw=1.05, alpha=0.9, label="trailing 3 days")
    ax_occ.plot(x, occupied_7day, color=COLORS["width"], lw=1.25, alpha=0.95, label="trailing 7 days")
    ax_occ.axhline(median_occ, color=COLORS["geometry"], lw=0.8, ls=":", alpha=0.8)
    ax_occ.set_ylim(0, 100)
    ax_occ.set_ylabel("Occupied longitude bins (%)")
    ax_occ.set_xlabel("UTC date")
    ax_occ.set_title("Occupied folded-longitude fraction by window length")
    ax_occ.text(
        0.985,
        0.92,
        (
            f"5 deg bins, >=5 spectra per bin\n"
            f"median daily = {median_occ:.1f}%\n"
            f"median 3-day = {median_3day:.1f}%; 7-day = {median_7day:.1f}%"
        ),
        transform=ax_occ.transAxes,
        ha="right",
        va="top",
        fontsize=7.2,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.82, "pad": 2.0},
    )
    ax_occ.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax_occ.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax_occ.tick_params(axis="x", rotation=35)
    ax_occ.grid(True)
    ax_occ.legend(loc="upper left")
    panel_label(ax_occ, "(b)")

    save_figure(fig, output, dpi=dpi)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-root", type=Path, default=_default_cache_root())
    parser.add_argument("--start", type=str, default="1998-01-01")
    parser.add_argument("--end", type=str, default="1999-08-01")
    parser.add_argument("--lat-cut", type=float, default=60.0)
    parser.add_argument("--min-samples", type=int, default=500)
    parser.add_argument(
        "--output",
        type=Path,
        default=_repo_root()
        / "manuscript"
        / "figures"
        / "recovered"
        / "temporal_sampling_geometry_bandwidth_timeseries.png",
    )
    parser.add_argument("--dpi", type=int, default=300)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    create_figure(
        cache_root=args.cache_root,
        start=args.start,
        end=args.end,
        lat_cut=args.lat_cut,
        min_samples=args.min_samples,
        output=args.output,
        dpi=args.dpi,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
