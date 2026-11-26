"""Lap-time forecasting and anomaly flags from the official sector records.

A racing lap is one that is none of the following:
- a stoppage: over STOP_LAP_S seconds (pit stops, red flags, cars held in the garage);
- a pit-lane lap: any sector below PIT_SPEED_KMH, far below racing speed;
- a stop in the pit box: any sector more than STOP_SECTOR_S seconds over the car's usual time
  for that sector (speed traps miss a car standing still, so the sector times are used);
- impossible: under MIN_LAP_S seconds (two records on this circuit are about 36 s and 203 s).

Excluded laps are counted and kept out of training, features and scores. A forecast for lap n
uses only laps n-1 to n-3 and the car's earlier racing laps, so it never sees its own answer.
numpy only: ridge regression written out, so the model needs no extra package.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

import duckdb
import numpy as np

from src.indexing.tabular_store import DEFAULT_DB

STOP_LAP_S = 900.0
MIN_LAP_S = 300.0
PIT_SPEED_KMH = 80.0
STOP_SECTOR_S = 60.0
SECTORS = [f"s{k}_s" for k in range(1, 10)]
SPEEDS = [f"v{k}_kmh" for k in range(1, 9)]
HOLDOUT_EVERY = 5  # every fifth car is held out of training


@dataclass
class Lap:
    lap: int
    t: float
    sectors: list[float | None]
    kind: str  # "racing", "pit", "stoppage" or "impossible"


@dataclass
class Record:
    car: int
    lap: int
    y: float
    features: list[float]
    sectors: list[float | None]


def lap_kind(t: float, speeds: list[float | None]) -> str:
    if t < MIN_LAP_S:
        return "impossible"
    if t >= STOP_LAP_S:
        return "stoppage"
    known = [v for v in speeds if v is not None]
    if known and min(known) < PIT_SPEED_KMH:
        return "pit"
    return "racing"


def mark_pit_stops(by_car: dict[int, list[Lap]]) -> None:
    """Mark laps with a stop in a sector. A sector is compared with the car's median over its
    other racing laps, so a single slow lap cannot set its own baseline."""
    for laps in by_car.values():
        racing = [lap for lap in laps if lap.kind == "racing"]
        for lap in racing:
            others = [o for o in racing if o is not lap]
            for k in range(9):
                usual = [o.sectors[k] for o in others if o.sectors[k] is not None]
                if lap.sectors[k] is not None and usual and lap.sectors[k] - median(usual) > STOP_SECTOR_S:
                    lap.kind = "pit"
                    break


def load_laps(path=DEFAULT_DB) -> dict[int, list[Lap]]:
    con = duckdb.connect(str(path), read_only=True)
    rows = con.execute(
        f"SELECT car_number, lap, lap_time_s, {', '.join(SECTORS)}, {', '.join(SPEEDS)} "
        "FROM sectors WHERE lap_time_s IS NOT NULL ORDER BY car_number, lap").fetchall()
    con.close()
    by_car: dict[int, list[Lap]] = {}
    for row in rows:
        car, lap, t = int(row[0]), int(row[1]), float(row[2])
        sectors, speeds = list(row[3:12]), list(row[12:20])
        by_car.setdefault(car, []).append(Lap(lap, t, sectors, lap_kind(t, speeds)))
    mark_pit_stops(by_car)
    return by_car


def build_records(by_car: dict[int, list[Lap]]) -> tuple[list[Record], dict[str, int]]:
    """Feature rows for each racing lap whose three previous laps were also racing laps."""
    field: dict[int, list[float]] = {}
    for laps in by_car.values():
        for lap in laps:
            if lap.kind == "racing":
                field.setdefault(lap.lap, []).append(lap.t)
    field_median = {lap: median(v) for lap, v in field.items()}

    records: list[Record] = []
    excluded = {"pit": 0, "stoppage": 0, "impossible": 0}  # "pit" also covers stops in the box
    for car, laps in by_car.items():
        for lap in laps:
            if lap.kind in excluded:
                excluded[lap.kind] += 1
        history: list[float] = []  # this car's racing lap times so far
        for i, lap in enumerate(laps):
            if lap.kind == "racing" and i >= 3 and len(history) >= 3:
                prior = [laps[i - k] for k in (1, 2, 3)]
                if all(p.kind == "racing" for p in prior):
                    records.append(Record(
                        car=car, lap=lap.lap, y=lap.t,
                        features=[prior[0].t, prior[1].t, prior[2].t, median(history),
                                  field_median.get(lap.lap - 1, prior[0].t), float(lap.lap)],
                        sectors=lap.sectors,
                    ))
            if lap.kind == "racing":
                history.append(lap.t)
    return records, excluded


def fit_ridge(X: np.ndarray, y: np.ndarray, lam: float = 1.0):
    mu, sd = X.mean(axis=0), X.std(axis=0) + 1e-9
    Z = (X - mu) / sd
    ym = y.mean()
    w = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - ym))
    return lambda Xn: ((Xn - mu) / sd) @ w + ym


def run(path=DEFAULT_DB) -> dict:
    by_car = load_laps(path)
    records, excluded = build_records(by_car)
    cars = sorted({r.car for r in records})
    test_cars = {c for i, c in enumerate(cars) if i % HOLDOUT_EVERY == 0}
    train = [r for r in records if r.car not in test_cars]
    test = [r for r in records if r.car in test_cars]

    model = fit_ridge(np.array([r.features for r in train]), np.array([r.y for r in train]))

    X_test = np.array([r.features for r in test])
    y_test = np.array([r.y for r in test])
    scores = {
        "previous lap": float(np.mean(np.abs(y_test - X_test[:, 0]))),
        "average of last three laps": float(np.mean(np.abs(y_test - X_test[:, 0:3].mean(axis=1)))),
        "car's median so far": float(np.mean(np.abs(y_test - X_test[:, 3]))),
        "ridge model": float(np.mean(np.abs(y_test - model(X_test)))),
    }

    # Residuals on every racing lap, from the model trained without each held-out car.
    X_all = np.array([r.features for r in records])
    y_all = np.array([r.y for r in records])
    resid = y_all - model(X_all)
    sigma = 1.4826 * float(np.median(np.abs(resid - np.median(resid))))
    flagged = np.where(np.abs(resid) > 4 * sigma)[0]

    sector_medians: dict[int, list[float | None]] = {}
    for car, laps in by_car.items():
        racing = [lap.sectors for lap in laps if lap.kind == "racing"]
        sector_medians[car] = [
            median([s[k] for s in racing if s[k] is not None])
            if any(s[k] is not None for s in racing) else None
            for k in range(9)]

    flags = []
    for idx in flagged:
        r = records[idx]
        deltas = [None if (r.sectors[k] is None or sector_medians[r.car][k] is None)
                  else r.sectors[k] - sector_medians[r.car][k] for k in range(9)]
        known = [(d, k) for k, d in enumerate(deltas) if d is not None]
        worst_d, worst_k = max(known) if known else (None, None)
        flags.append({
            "car": r.car, "lap": r.lap, "lap_time_s": round(r.y, 1),
            "expected_s": round(float(model(np.array([r.features]))[0]), 1),
            "residual_s": round(float(resid[idx]), 1),
            "slowest_sector": None if worst_k is None else worst_k + 1,
            "sector_over_car_median_s": None if worst_d is None else round(worst_d, 2),
        })
    flags.sort(key=lambda f: -abs(f["residual_s"]))

    return {
        "thresholds": {"stoppage_s": STOP_LAP_S, "impossible_below_s": MIN_LAP_S,
                       "pit_lane_below_kmh": PIT_SPEED_KMH},
        "excluded_laps": excluded,
        "racing_laps_scored": len(records),
        "train_cars": len(cars) - len(test_cars),
        "test_cars": sorted(test_cars),
        "mae_on_held_out_cars_s": {k: round(v, 2) for k, v in scores.items()},
        "residual_sigma_s": round(sigma, 2),
        "anomaly_count": len(flags),
        "anomalies": flags,
    }
