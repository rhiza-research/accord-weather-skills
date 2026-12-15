---
name: seasonal-outlook
description: "ACMAD's standard seasonal rainfall (or temperature) outlook in one call: fetch the NMME/C3S models and the observations for a season and box (or take either from Zarr files), run africas2s's multi-model pipeline with leave-year-out cross-validation, and write the tercile probability forecast (with skill scores), the cross-validated hindcast, and the dominant-tercile map. Use when a task asks for a seasonal outlook for a region."
license: MIT
compatibility: Requires Python 3.12 and uv. Needs network access for the fetches (NMME and CHIRPS need no credentials; c3s/* needs a CDS key). The first run for a new region downloads six models and CHIRPS and runs cross-validation, which takes a few minutes. Repeats on the same machine take about 30 seconds (acmadDL cache under ACMADDL_CACHE_DIR, default ~/.nuthatch/caches). The first run on a machine also installs the ACCORD libraries (about a minute).
allowed-tools: Bash(uv run ${CLAUDE_SKILL_DIR}/scripts/seasonal_outlook.py *)
metadata:
  catalog-group: transforms
  version: "0.4.0"
---

# seasonal-outlook

Runs the same recipe as the hosted ACCORD service: models and observations in, a cross-validated multi-model tercile outlook out.

## Usage

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/seasonal_outlook.py --init YYYY-MM --target MAM [--bbox N/W/S/E] [--models nmme/ccsm4 --models nmme/cfsv2 ... | --model-hindcast HIND.zarr --model-forecast FC.zarr ...] [--predictand obs/chirps-v3-monthly | --obs OBS.zarr] [-v precip|temp] [--hindcast 1993 2016] [--method cca] [--cv-window 5] [--title TEXT] -o FORECAST.zarr -o HINDCAST.zarr -o MAP.png
```

Pass three `-o` flags, in this order: the forecast, the cross-validated hindcast, and the map.

### Arguments

- `--init`: issuance month as `YYYY-MM`. Required.
- `--target`: target season as month initials, such as `MAM`, `JJAS`, or `OND`. Required.
- `--bbox`: bounding box as `N/W/S/E` in decimal degrees. Required when the skill fetches models or observations; not used with `--model-hindcast` and `--obs`.
- `--models`: acmadDL forecast product ID. Repeat for several models. Default: the six NMME precipitation models (`nmme/ccsm4`, `nmme/cfsv2`, `nmme/geoss2s`, `nmme/cansipsic4`, `nmme/spear`, and `nmme/cesm1`). Keep several, because with one model the pooled probabilities collapse to 0 or 1 except under `cca`.
- `--model-hindcast`: a model's seasonal hindcast Zarr store to use instead of fetching `--models`: one value per init year (one lead, the season), members kept, on any grid. Repeat for several models. Hindcast years outside `--hindcast` are dropped.
- `--model-forecast`: that model's forecast for `--init`, one per `--model-hindcast`, in the same order.
- `--predictand`: acmadDL observation product to fetch. Default `obs/chirps-v3-monthly` (rainfall). For temperature, use `obs/era5`. Ignored with `--obs`.
- `--obs`: seasonal observations Zarr store to use instead of fetching `--predictand`: one value per year, on a `time` axis or a `year` dimension, covering every `--hindcast` year. Any gridded observation source works; see "Observations from other skills" below. The forecast is issued on this grid.
- `--variable`, `-v`: `precip` (default) or `temp`.
- `--hindcast`: `FIRST LAST` years. Default `1993 2016`.
- `--method`: `cca` (default, PyCPT-style), `bcsd`, `qm`, `dqm`, `delta`, `climatology` (a no-skill baseline), or `rank-analog`.
- `--cv-window`: years left out per cross-validation fold. Default 5, which matches PyCPT.
- `--title`: map title. Default: built from the request.
- `--output`, `-o`: three outputs: the forecast Zarr store, the hindcast Zarr store, and the map PNG.

### Output

- Forecast Zarr store: `probability` (`units = "1"`) on a `tercile` dimension (upper bounds `1/3`, `2/3`, `1`; `tercile_label` below, normal, above) for the issuance, with `cross_validated: false`. Attributes: `score_rpss` and the other domain-mean skill scores of the cross-validated hindcast, `models`, `predictand`, `method`, `tercile_method`, and `hindcast_years`.
- Hindcast Zarr store: the same variable with one `init_time` per hindcast year, `cross_validated: true`, and `cv_window`. This is the file that `seasonal-skill` scores and `seasonal-ensemble` weights.
- Map PNG: the dominant-tercile map with provenance embedded.

### Notes

- Skill scores are computed on held-out years. Treat a `score_rpss` below 0 as no skill, below 0.05 as marginal, and below 0.15 as modest.
- If a model has no issuance for `--init` at the data source, the error names it and lists `--models` flags for the models that do.
- `--model-hindcast` and `--model-forecast` take model data from any skill, as long as each holds one seasonal value per init: average the season's leads first (`aggregate-temporal` on the lead axis). The pipeline is the same as with `--models`; only the fetch is skipped.
- acmadDL doesn't yet support wrap-around seasons (`DJF`) for the CHIRPS predictand.

### Observations from other skills

Build `--obs` from any gridded observation Zarr, for example CHIRPS or IMERG from `dynamical-fetch`: fetch the season in each hindcast year (one `--start-time`/`--end-time` pair per year), label each day with its year and season, take the seasonal mean per year, then drop the one-entry season dimension.

```bash
dynamical-fetch --dataset ucsb-chc-chirps-analysis-final --start-time 1993-03-01 --end-time 1993-05-31 ... --start-time 2016-03-01 --end-time 2016-05-31 --bbox 5/34/-5/42 -v precip -o chirps_mam.zarr
label-group -i chirps_mam.zarr --time year --time MAM -o chirps_mam_labelled.zarr
summarize-dim -i chirps_mam_labelled.zarr --by year --by month_group --method mean -o chirps_mam_by_year.zarr
select -i chirps_mam_by_year.zarr --dim month_group --value MAM -o chirps_mam_obs.zarr
```

`summarize-dim` leaves a season with missing days as NaN, so a gap never shortens the season silently. For IMERG, use `--dataset nasa-imerg-analysis-late` (from 1998).

### Example

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/seasonal_outlook.py --init 2025-09 --target OND --bbox 5/34/-5/42 -o kenya_ond_2025.zarr -o kenya_ond_cv.zarr -o kenya_ond_2025.png
```

Writes Kenya's OND 2025 rainfall outlook from the six NMME models with CCA, issued in September.
