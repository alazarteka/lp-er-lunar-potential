# lp-er-lunar-potential

Manuscript source, figure-regeneration scripts, and supporting summary tables for:

**Identifiability and Sampling Limits on Spacecraft-Relative Lunar Surface Potential from Lunar Prospector Electron Reflectometer Observations**

This repository supports the JGR: Space Physics manuscript by Gemechu and Kim (2026). It contains the LaTeX manuscript source, final manuscript PDF, publication figures, and focused scripts used to regenerate the manuscript figures from the derived data package.

## Contents

- `manuscript/main.tex`: main manuscript source.
- `manuscript/main.pdf`: compiled manuscript PDF.
- `manuscript/figures/recovered/`: final figures included in the manuscript.
- `manuscript/scripts/`: figure-regeneration scripts.
- `manuscript/tables/recovered/`: summary tables used by the manuscript and figures.
- `data/README.md`: pointer to the separate derived data archive.

## Build

Build the manuscript with:

```bash
cd manuscript
latexmk -pdf main.tex
```

Figure scripts use Python with NumPy and Matplotlib. Outside a project environment, run them with `uv`, for example:

```bash
uv run --no-project --with numpy --with matplotlib --python 3.12 python manuscript/scripts/regenerate_alongtrack_identifiability_figure.py
```

Some scripts require the separate derived data package to be unpacked at `data-package/extracted/results_supplement_20260313/`.

## Data

The calibrated Lunar Prospector Electron Reflectometer archive is available from the NASA Planetary Data System. Derived manuscript products and potential-cache files are archived separately as a Zenodo dataset and are not stored in this software repository.

## License

Code is released under the MIT License. Manuscript text, figures, and derived documentation are intended for reuse under CC BY 4.0 unless otherwise noted by the final Zenodo record.
