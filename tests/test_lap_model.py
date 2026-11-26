"""Lap-time model tests against the official sector records. Skipped if the database is missing."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.analysis.lap_model import run
from src.indexing.tabular_store import DEFAULT_DB

pytestmark = pytest.mark.skipif(not Path(DEFAULT_DB).exists(), reason="timing.duckdb not built")


@pytest.fixture(scope="module")
def result() -> dict:
    return run()


def test_excluded_laps_are_counted_by_kind(result: dict) -> None:
    excluded = result["excluded_laps"]
    assert excluded["stoppage"] > 0
    assert excluded["pit"] > 0
    assert excluded["impossible"] == 2  # the 36 s and 203 s records


def test_forecast_beats_the_car_median_baseline(result: dict) -> None:
    mae = result["mae_on_held_out_cars_s"]
    assert mae["ridge model"] < mae["car's median so far"]


def test_forecast_is_close_to_the_previous_lap_baseline(result: dict) -> None:
    # Documented in docs/LAP_MODEL.md: the linear model does not beat this baseline.
    mae = result["mae_on_held_out_cars_s"]
    assert mae["ridge model"] <= 1.02 * mae["previous lap"]


def test_anomalies_are_rare_and_really_unusual(result: dict) -> None:
    assert result["anomaly_count"] < 0.05 * result["racing_laps_scored"]
    threshold = 4 * result["residual_sigma_s"]
    assert all(abs(a["residual_s"]) > threshold for a in result["anomalies"])
