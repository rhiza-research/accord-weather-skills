---
name: accord-fetch
description: "Fetch one ACCORD seasonal product from acmadDL's catalog as a weather-skills Zarr: a forecast model's multi-year hindcast (one init_time per year, members kept), its real-time forecast for an issuance month. Use when a seasonal chain needs NMME or C3S model data for a target season and box. For seasonal observations, see seasonal-outlook's \"Observations from other skills\"."
license: MIT
compatibility: Requires Python 3.12 and uv. nmme/* needs no credentials; c3s/* needs a Copernicus CDS key (CDSAPI_URL/CDSAPI_KEY or ~/.cdsapirc). The first run on a machine installs the ACCORD libraries (about a minute). Downloads are cached under ACMADDL_CACHE_DIR (default ~/.nuthatch/caches).
allowed-tools: Bash(uv run ${CLAUDE_SKILL_DIR}/scripts/accord_fetch.py *)
metadata:
  catalog-group: fetchers
  version: "0.2.0"
  variables:
    - precip
    - temp
    - sst
  availability:
    shape: month
    policy: none
    lag_days: 0
    note: Seasonal models are issued monthly. --probe-latest prints none in this version, so pass --init explicitly.
---

# accord-fetch

Fetches one product from acmadDL's seasonal catalog and writes it in the weather-skills standard shape. Each call takes one of the following forms.

## Usage

```bash
# A model hindcast: one init_time per year, members kept.
uv run ${CLAUDE_SKILL_DIR}/scripts/accord_fetch.py --product nmme/ccsm4 -v precip --init YYYY-MM --target MAM --hindcast FIRST LAST [--bbox N/W/S/E] [--grid-res DEG] -o hindcast.zarr
# The same model's real-time forecast for the issuance month.
uv run ${CLAUDE_SKILL_DIR}/scripts/accord_fetch.py --product nmme/ccsm4 -v precip --init YYYY-MM --target MAM [--bbox N/W/S/E] -o forecast.zarr
# The latest-issuance probe.
uv run ${CLAUDE_SKILL_DIR}/scripts/accord_fetch.py --product nmme/ccsm4 -v precip --target MAM --probe-latest
```

### Arguments

- `--product`: acmadDL product ID. Required. Forecast models are `nmme/*` (for example, `nmme/ccsm4`, `nmme/cfsv2`, `nmme/geoss2s`, `nmme/cansipsic4`, `nmme/spear`, and `nmme/cesm1`) and `c3s/*`. Observation products (`obs/*`) are refused.
- `--variable`, `-v`: `precip`, `temp`, or `sst`. Required.
- `--init`: issuance month as `YYYY-MM`. Required.
- `--target`: target season as month initials, such as `MAM`, `JJAS`, `OND`, or `DJF`. Required.
- `--bbox`: bounding box as `N/W/S/E` in decimal degrees. Default: the product's full domain.
- `--hindcast`: `FIRST LAST`, inclusive years. With a model, fetches the hindcast; without it, the real-time forecast.
- `--grid-res`: interpolates onto a regular latitude-longitude grid with this spacing in degrees over `--bbox`. Requires `--bbox`. `seasonal-calibrate` doesn't regrid, so put its observations on the same grid.
- `--probe-latest`: prints `none` and exits, because acmadDL has no issuance probe yet. Takes no `-o`.
- `--output`, `-o`: output Zarr store.

### Output

- Hindcast: dimensions `(init_time, lead_time, member, lat, lon)`. `init_time` is the first of the `--init` month in each hindcast year, and the single `lead_time` holds the nominal offset to the season's first day. Variable attributes: `target_season`, `init_month`, `aggregation_period` (`3 month` for a three-month season), pint-parseable `units`, and `cell_methods`. NMME rainfall arrives as the seasonal total in `mm` with `cell_methods: time: sum`; a rate or a temperature carries `time: mean`.
- Real-time forecast: the same, with a scalar `time` (the issuance) and a one-step `step` axis instead of `init_time`. This is the layout that Rhiza's own fetchers write.
- Dataset attributes: `weather_skills_source = acmaddl:<product>`, `acmaddl_version`, and `africas2s_version`.

### Notes

- This fetcher is seasonal-shaped: it collapses the target season. For sub-seasonal and daily products, use Rhiza's own fetchers.
- The first fetch of a new box and season downloads from the source, which takes minutes. Later fetches use the cache.

### Example

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/accord_fetch.py --product nmme/ccsm4 -v precip --init 2025-02 --target MAM --hindcast 1993 2016 --bbox 5/34/-5/42 -o ccsm4_mam_hindcast.zarr
```

Writes CCSM4's February-issued MAM hindcast over Kenya, 1993 to 2016, with members kept.
