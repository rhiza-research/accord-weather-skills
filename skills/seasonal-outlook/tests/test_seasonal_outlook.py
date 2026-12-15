"""seasonal-outlook: the one-call recipe (fetch models + obs, seasonal_mme, map), acmadDL stubbed."""

import numpy as np
import pytest
import xarray as xr
from helpers import load_skill, run_expecting_usage_error, run_skill
from weather_skills_core.provenance import load_history

import accord_contract as C


@pytest.fixture(scope="module")
def skill():
    return load_skill("seasonal-outlook", "seasonal_outlook").seasonal_outlook


def test_outlook_writes_forecast_cv_hindcast_and_map(tmp_path, skill, fake_acmaddl):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_skill(skill, "--init", "2025-02", "--target", "MAM", "--bbox", "5/34/-5/42", "--models", "nmme/ccsm4",
              "--models", "nmme/cfsv2", "--hindcast", "2001", "2012", "--method", "bcsd", "--cv-window", "1",
              "-o", fc, "-o", cv, "-o", png)
    f = xr.open_zarr(fc, consolidated=True)
    assert list(f.data_vars) == ["probability"] and C.is_tercile_file(f) and f.attrs["cross_validated"] is False
    assert "init_time" not in f.dims and str(f["time"].values)[:10] == "2025-02-01"
    assert np.isfinite(f.attrs["score_rpss"]) and f.attrs["models"] == ["nmme/ccsm4", "nmme/cfsv2"]
    assert f.attrs["method"] == "bcsd" and list(f.attrs["hindcast_years"]) == [2001, 2012]
    c = xr.open_zarr(cv, consolidated=True)
    assert c.attrs["cross_validated"] is True and c.sizes["init_time"] == 12 and c.attrs["cv_window"] == 1
    assert open(png, "rb").read(4) == b"\x89PNG"
    assert load_history(fc)[-1]["skill"] == "seasonal-outlook"
    roster = fake_acmaddl["assemble"][-1]["roster"]
    assert [row[1] for row in roster] == ["nmme/ccsm4", "nmme/cfsv2"] and roster[0][2] == (2001, 2012)
    assert fake_acmaddl["assemble"][-1]["region"] == [-5.0, 5.0, 34.0, 42.0]
    obs_call = fake_acmaddl["fetch"][-1]
    assert obs_call["product"] == "obs/chirps-v3-monthly" and obs_call["seasonal"] == "mean"


def test_outlook_defaults_to_six_nmme_models(tmp_path, skill, fake_acmaddl):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_skill(skill, "--init", "2025-02", "--target", "MAM", "--bbox", "5/34/-5/42", "--hindcast", "2001", "2012",
              "--method", "bcsd", "--cv-window", "1", "-o", fc, "-o", cv, "-o", png)
    assert len(fake_acmaddl["assemble"][-1]["roster"]) == 6


def test_outlook_needs_three_outputs(tmp_path, skill, fake_acmaddl, capsys):
    with pytest.raises(SystemExit):
        run_skill(skill, "--init", "2025-02", "--target", "MAM", "--bbox", "5/34/-5/42", "--hindcast", "2001", "2012",
                  "--method", "bcsd", "-o", str(tmp_path / "only.zarr"))
    assert "3" in capsys.readouterr().err


def test_outlook_names_the_model_without_data(tmp_path, skill, fake_acmaddl, monkeypatch, capsys):
    # acmadDL's assemble is all-or-nothing and reports "no data for 2026-2026" without
    # saying which model; the skill must name it and suggest --models for the others.
    import acmaddl

    honest = acmaddl.assemble

    def missing_spear(roster, variable, **kwargs):
        if any(product == "nmme/spear" for _, product, _ in roster):
            raise ValueError("single_year_fetch: no data for 2026-2026")
        return honest(roster, variable, **kwargs)

    monkeypatch.setattr(acmaddl, "assemble", missing_spear)
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_expecting_usage_error(
        capsys, skill, "--init", "2026-09", "--target", "OND", "--bbox", "5/34/-5/42", "--hindcast", "2001", "2012",
        "--method", "bcsd", "--cv-window", "1", "-o", fc, "-o", cv, "-o", png,
        match=r"nmme/spear.*no data for 2026-2026.*--models nmme/ccsm4 --models nmme/cfsv2 --models nmme/geoss2s "
              r"--models nmme/cansipsic4 --models nmme/cesm1")


@pytest.mark.integration
def test_outlook_live_kenya_ond(tmp_path, skill):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_skill(skill, "--init", "2025-09", "--target", "OND", "--bbox", "5/34/-5/42", "--models", "nmme/ccsm4",
              "--hindcast", "1993", "2016", "--method", "bcsd", "-o", fc, "-o", cv, "-o", png)
    assert open(png, "rb").read(4) == b"\x89PNG"


def _year_obs_zarr(tmp_path, year_obs, years=None):
    """Observations shaped like summarize-dim --by year output: (year, lat, lon), any variable name."""
    da = year_obs if years is None else year_obs.sel(year=years)
    path = str(tmp_path / "obs_by_year.zarr")
    ds = da.rename("precipitation_surface").assign_attrs(units="mm day-1").to_dataset()
    ds.attrs.update(dataset_id="some-observation-analysis", license="CC-BY-4.0")
    ds.to_zarr(path, mode="w", consolidated=True)
    return path


def test_outlook_uses_obs_zarr_instead_of_fetching(tmp_path, skill, fake_acmaddl, year_obs):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_skill(skill, "--init", "2025-02", "--target", "MAM", "--bbox", "5/34/-5/42", "--models", "nmme/ccsm4",
              "--models", "nmme/cfsv2", "--hindcast", "2001", "2012", "--method", "bcsd", "--cv-window", "1",
              "--obs", _year_obs_zarr(tmp_path, year_obs), "-o", fc, "-o", cv, "-o", png)
    assert not any(call["product"].startswith("obs/") for call in fake_acmaddl["fetch"])
    f = xr.open_zarr(fc, consolidated=True)
    assert C.is_tercile_file(f) and f.attrs["predictand"] == "input:precipitation_surface"
    c = xr.open_zarr(cv, consolidated=True)
    assert c.sizes["init_time"] == 12
    for ds in (f, c):                                   # the observations' own description does not carry over
        assert ds.attrs.get("dataset_id") is None and ds.attrs.get("license") is None


def test_outlook_obs_must_cover_the_hindcast_years(tmp_path, skill, fake_acmaddl, year_obs, capsys):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_expecting_usage_error(
        capsys, skill, "--init", "2025-02", "--target", "MAM", "--bbox", "5/34/-5/42", "--models", "nmme/ccsm4",
        "--hindcast", "2001", "2012", "--method", "bcsd", "--obs",
        _year_obs_zarr(tmp_path, year_obs, years=list(range(2001, 2011))), "-o", fc, "-o", cv, "-o", png,
        match=r"lack 2 of the years 2001-2012: \[2011, 2012\]")


def test_outlook_runs_cca_on_model_files_without_fetching(tmp_path, skill, inputs, fake_acmaddl):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    calls_before = len(fake_acmaddl["assemble"]) + len(fake_acmaddl["fetch"])
    run_skill(skill, "--init", "2025-02", "--target", "MAM", "--model-hindcast", inputs["hind"],
              "--model-forecast", inputs["fc"], "--obs", inputs["obs"], "--hindcast", "2001", "2012",
              "--method", "cca", "--cv-window", "1", "-o", fc, "-o", cv, "-o", png)
    assert len(fake_acmaddl["assemble"]) + len(fake_acmaddl["fetch"]) == calls_before
    f = xr.open_zarr(fc, consolidated=True)
    assert C.is_tercile_file(f) and f.attrs["method"] == "cca" and f.attrs["models"] == ["ccsm4"]
    assert f.attrs["bbox"] is None and np.isfinite(f.attrs["score_rpss"])
    assert xr.open_zarr(cv, consolidated=True).sizes["init_time"] == 12


def test_outlook_takes_models_or_model_files_not_both(tmp_path, skill, inputs, fake_acmaddl, capsys):
    fc, cv, png = (str(tmp_path / n) for n in ("fc.zarr", "cv.zarr", "map.png"))
    run_expecting_usage_error(
        capsys, skill, "--init", "2025-02", "--target", "MAM", "--models", "nmme/ccsm4",
        "--model-hindcast", inputs["hind"], "--model-forecast", inputs["fc"], "--obs", inputs["obs"],
        "-o", fc, "-o", cv, "-o", png, match="not both")
