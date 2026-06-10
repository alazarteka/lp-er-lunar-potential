#!/usr/bin/env python3
"""Regenerate the manuscript loss-cone method figure from one LP ER spectrum.

This script refits the selected spectrum through the same Lillis, ratio-normalized
path used by the reported production run, while retaining the production cache as
a provenance sanity check.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from paper_plot_style import COLORMAPS, apply_style, panel_label


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _default_code_root() -> Path:
    return (
        _repo_root()
        / "data-package"
        / "extracted"
        / "results_supplement_20260313"
        / "code"
    )


def _default_er_file() -> Path:
    return _default_code_root() / "data" / "1999" / "091_120APR" / "3D990429.TAB"


def _default_cache_file() -> Path:
    return (
        _repo_root()
        / "data-package"
        / "extracted"
        / "results_supplement_20260313"
        / "potential_cache"
        / "1999_04_u0_lillis"
        / "potential_batch_1999_04.npz"
    )


def _add_code_path(code_root: Path) -> None:
    code_root = code_root.resolve()
    if str(code_root) not in sys.path:
        sys.path.insert(0, str(code_root))


def _regularize_by_pitch(
    energies: np.ndarray,
    pitches: np.ndarray,
    values: np.ndarray,
    *,
    n_pitch_bins: int = 120,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pitch_grid = np.linspace(0.0, 180.0, n_pitch_bins)
    out = np.full((energies.size, pitch_grid.size), np.nan, dtype=np.float64)
    for i in range(energies.size):
        valid = np.isfinite(pitches[i]) & np.isfinite(values[i])
        if np.count_nonzero(valid) < 2:
            continue
        order = np.argsort(pitches[i, valid])
        p = pitches[i, valid][order]
        v = values[i, valid][order]
        out[i] = np.interp(pitch_grid, p, v, left=np.nan, right=np.nan)
    return energies, pitch_grid, out


def _loss_cone_boundary(
    energies: np.ndarray,
    *,
    u_surface: float,
    u_spacecraft: float,
    bs_over_bm: float,
) -> np.ndarray:
    boundary = np.full(energies.size, np.nan, dtype=np.float64)
    e_corrected = energies - u_spacecraft
    valid = e_corrected > 0.0
    x = bs_over_bm * (1.0 + u_surface / np.maximum(e_corrected, 1e-12))
    x = np.clip(x, 0.0, 1.0)
    alpha_c = np.degrees(np.arcsin(np.sqrt(x)))
    boundary[valid] = 180.0 - alpha_c[valid]
    return boundary


def _load_cache_fit(
    cache_file: Path, *, cache_spec_no: int | None, cache_time: str
) -> dict[str, float | bool | str | int]:
    with np.load(cache_file, allow_pickle=False) as cache:
        spec_nos = cache["spec_spec_no"].astype(np.int64)
        if cache_spec_no is not None:
            matches = np.flatnonzero(spec_nos == cache_spec_no)
        else:
            times = np.char.strip(cache["spec_time_start"].astype("U64"))
            matches = np.flatnonzero(times == cache_time)
        if matches.size != 1:
            raise ValueError("Expected exactly one production-cache match")
        i = int(matches[0])

        matched_spec_no = int(spec_nos[i])
        row_matches = np.flatnonzero(
            cache["rows_spec_no"].astype(np.int64) == matched_spec_no
        )
        if row_matches.size == 0:
            raise ValueError(f"No row-level cache match for spec {matched_spec_no}")
        r = int(row_matches[0])

        return {
            "cache_spec_no": matched_spec_no,
            "time_start": str(cache["spec_time_start"][i]),
            "u_surface": float(cache["spec_u_surface"][i]),
            "bs_over_bm": float(cache["spec_bs_over_bm"][i]),
            "beam_amp": float(cache["rows_beam_amp"][r]),
            "chi2_red": float(cache["spec_fit_chi2"][i]),
            "u_width": float(cache["spec_u_width_lhs_dchi2red_0p001"][i]),
            "identifiable": bool(cache["spec_u_is_identifiable_lhs_dchi2red_0p001"][i]),
        }


def create_figure(
    *,
    code_root: Path,
    er_file: Path,
    cache_file: Path,
    spec_no: int,
    cache_spec_no: int | None,
    cache_time: str,
    output: Path,
    dpi: int,
) -> None:
    _add_code_path(code_root)

    from src import config
    from src.flux import ERData, LossConeFitter, PitchAngle
    from src.losscone.model import synth_losscone

    er = ERData(str(er_file))
    pitch = PitchAngle(er)
    cache_fit = _load_cache_fit(
        cache_file, cache_spec_no=cache_spec_no, cache_time=cache_time
    )

    chunk_mask = er.data[config.SPEC_NO_COLUMN] == spec_no
    if not chunk_mask.any():
        raise ValueError(f"Spectrum {spec_no} not found in {er_file}")
    chunk = er.data[chunk_mask]
    if len(chunk) != config.SWEEP_ROWS:
        raise ValueError(f"Expected {config.SWEEP_ROWS} rows, found {len(chunk)}")

    chunk_idx = int(np.flatnonzero(er.data[config.SPEC_NO_COLUMN].unique() == spec_no)[0])
    fitter = LossConeFitter(
        er,
        pitch_angle=pitch,
        spacecraft_potential=np.zeros(len(er.data), dtype=np.float64),
        normalization_mode="ratio",
        fit_method="lillis",
        incident_flux_stat="mean",
    )
    fit_result, u_width = fitter._fit_surface_potential_lillis_with_u_width_qc(
        chunk_idx, delta_reduced=0.001
    )
    fit = {
        "u_surface": float(fit_result.u_surface),
        "bs_over_bm": float(fit_result.bs_over_bm),
        "beam_amp": float(fit_result.beam_amp),
        "chi2_red": float(fit_result.chi2),
        "u_width": float(u_width),
        "identifiable": bool(np.isfinite(u_width) and u_width <= 200.0),
    }
    norm = fitter.build_norm2d(chunk_idx)

    row_idx = chunk.index.to_numpy()
    energies = chunk[config.ENERGY_COLUMN].to_numpy(dtype=np.float64)
    pitches = pitch.pitch_angles[row_idx]
    raw_flux = chunk[config.FLUX_COLS].to_numpy(dtype=np.float64)

    model = synth_losscone(
        energies,
        pitches,
        float(fit["u_surface"]),
        U_spacecraft=0.0,
        bs_over_bm=float(fit["bs_over_bm"]),
        beam_width_eV=config.LOSS_CONE_BEAM_WIDTH_EV,
        beam_amp=float(fit["beam_amp"]),
        beam_pitch_sigma_deg=config.LOSS_CONE_BEAM_PITCH_SIGMA_DEG,
        background=config.LOSS_CONE_BACKGROUND,
    )
    residual = norm - model
    boundary = _loss_cone_boundary(
        energies,
        u_surface=float(fit["u_surface"]),
        u_spacecraft=0.0,
        bs_over_bm=float(fit["bs_over_bm"]),
    )

    _, pitch_grid, log_flux_grid = _regularize_by_pitch(
        energies, pitches, np.log10(np.where(raw_flux > 0.0, raw_flux, np.nan))
    )
    _, _, norm_grid = _regularize_by_pitch(energies, pitches, norm)
    _, _, model_grid = _regularize_by_pitch(energies, pitches, model)
    _, _, resid_grid = _regularize_by_pitch(energies, pitches, residual)

    apply_style(dpi)

    fig, axes = plt.subplots(
        2,
        2,
        figsize=(7.2, 5.6),
        sharex=True,
        sharey=True,
        constrained_layout=False,
    )
    ax_raw, ax_norm, ax_model, ax_resid = axes.ravel()

    panels = [
        (
            ax_raw,
            log_flux_grid,
            "(a)",
            "Raw flux",
            r"$\log_{10}$ flux",
            COLORMAPS["sequential"],
            None,
            None,
        ),
        (
            ax_norm,
            norm_grid,
            "(b)",
            "Normalized",
            "normalized flux",
            COLORMAPS["sequential"],
            0.0,
            1.2,
        ),
        (
            ax_model,
            model_grid,
            "(c)",
            "Model",
            "model flux",
            COLORMAPS["sequential"],
            0.0,
            1.2,
        ),
        (
            ax_resid,
            resid_grid,
            "(d)",
            "Residual",
            "residual",
            COLORMAPS["residual"],
            -0.6,
            0.6,
        ),
    ]

    for ax, grid, label, title, cbar_label, cmap, vmin, vmax in panels:
        mesh = ax.pcolormesh(
            energies,
            pitch_grid,
            grid.T,
            shading="auto",
            cmap=cmap,
            vmin=vmin,
            vmax=vmax,
        )
        ax.plot(energies, boundary, color="white", lw=1.7)
        ax.set_xscale("log")
        ax.set_ylim(0.0, 180.0)
        ax.set_title(title)
        ax.grid(True, alpha=0.18, linewidth=0.4)
        panel_label(ax, label)
        cbar = fig.colorbar(mesh, ax=ax, pad=0.01)
        cbar.set_label(cbar_label)

    for ax in axes[:, 0]:
        ax.set_ylabel("Pitch angle (deg)")
    for ax in axes[-1, :]:
        ax.set_xlabel("Energy (eV)")

    fig.text(
        0.5,
        0.012,
        (
            f"1999-04-29 14:44:08 UTC; "
            f"$U_{{rel}}={float(fit['u_surface']):.1f}$ V; "
            f"$\\Delta U_{{width}}={float(fit['u_width']):.1f}$ V"
        ),
        ha="center",
        va="bottom",
        fontsize=7.0,
    )
    fig.tight_layout(rect=(0.0, 0.035, 1.0, 1.0), pad=0.4, w_pad=0.8, h_pad=0.8)

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--code-root", type=Path, default=_default_code_root())
    parser.add_argument("--er-file", type=Path, default=_default_er_file())
    parser.add_argument("--cache-file", type=Path, default=_default_cache_file())
    parser.add_argument("--spec-no", type=int, default=653)
    parser.add_argument("--cache-spec-no", type=int, default=21857)
    parser.add_argument("--cache-time", type=str, default="925397048.0")
    parser.add_argument(
        "--output",
        type=Path,
        default=_repo_root()
        / "manuscript"
        / "figures"
        / "recovered"
        / "measurement_losscone_fit.png",
    )
    parser.add_argument("--dpi", type=int, default=300)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    create_figure(
        code_root=args.code_root,
        er_file=args.er_file,
        cache_file=args.cache_file,
        spec_no=args.spec_no,
        cache_spec_no=args.cache_spec_no,
        cache_time=args.cache_time,
        output=args.output,
        dpi=args.dpi,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
