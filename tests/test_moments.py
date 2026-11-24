"""Moment and running-order tests against the real timing database. Each one guards a bug that
was found while building the Moments page."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.indexing.tabular_store import DEFAULT_DB, TimingStore
from src.rag.eval_set import build_eval_set

pytestmark = pytest.mark.skipif(not Path(DEFAULT_DB).exists(), reason="timing.duckdb not built")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(llm=None))


@pytest.fixture(scope="module")
def store() -> TimingStore:
    return TimingStore()


def test_every_media_item_has_a_moment(client: TestClient, store: TimingStore) -> None:
    # Regression: the endpoint once rejected race times after 11 hours, so most items failed.
    media = store.media(None, None)
    assert len(media) == 99
    for item in media:
        response = client.get("/api/moment", params={"t": round(item["race_elapsed_s"])})
        assert response.status_code == 200, item["file"]


def test_cars_with_conflicting_records_are_left_out(store: TimingStore) -> None:
    assert store.excluded_cars() == [35, 84]
    order = store.running_order(120000, limit=500)
    assert not {35, 84} & {r["car_number"] for r in order}
    assert len(order) == 157


def test_final_order_is_the_official_result(store: TimingStore) -> None:
    top = store.running_order(120000, limit=3)
    assert top[0]["car_number"] == 80
    assert top[0]["laps"] == 156


def test_no_car_is_ahead_of_its_official_laps(store: TimingStore) -> None:
    official = {c["car_number"]: c["laps"] for c in store.cars()}
    for t in range(0, 90000, 1800):
        for row in store.running_order(t, limit=500):
            assert row["laps"] <= official[row["car_number"]], (t, row["car_number"])


def test_order_never_moves_backwards_in_laps(store: TimingStore) -> None:
    previous: dict[int, int] = {}
    for t in range(0, 90000, 1800):
        current = {r["car_number"]: r["laps"] for r in store.running_order(t, limit=500)}
        for car, laps in previous.items():
            assert current.get(car, 0) >= laps, (t, car)
        previous = current


def test_eval_set_is_built_from_the_database(store: TimingStore) -> None:
    cases = build_eval_set(store)
    assert len(cases) >= 9
    assert cases[0].expect[0] == (str(store.cars()[0]["car_number"]),)
