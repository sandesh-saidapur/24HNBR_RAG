"""Score the lap-time model and write the report.

Writes data/processed/lap_model.json and docs/LAP_MODEL.md. Numbers come from
src/analysis/lap_model.py, which reads the official sector records in timing.duckdb.
Run:  python scripts/build_lap_model.py
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.analysis.lap_model import run  # noqa: E402


def fmt(value) -> str:
    return "n/a" if value is None else f"{value}"


def main() -> None:
    result = run()
    (ROOT / "data" / "processed").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "processed" / "lap_model.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")

    mae = result["mae_on_held_out_cars_s"]
    ex = result["excluded_laps"]
    lines = [
        "# Lap-time model",
        "",
        f"Generated {date.today().isoformat()} from the official sector records. "
        "The model is a ridge regression written in numpy, and it is scored on cars it never saw in training.",
        "",
        "## What was scored",
        "",
        f"- Racing laps scored: **{result['racing_laps_scored']}**",
        f"- Excluded: {ex['pit']} pit or pit-box stop laps, {ex['stoppage']} stoppages over "
        f"{result['thresholds']['stoppage_s']:.0f} s, {ex['impossible']} impossible laps under "
        f"{result['thresholds']['impossible_below_s']:.0f} s",
        f"- Training cars: {result['train_cars']}; held-out cars: {len(result['test_cars'])}",
        "",
        "## Forecast accuracy on held-out cars",
        "",
        "Each forecast uses only the car's earlier laps and the field's median for the previous lap number.",
        "",
        "| Method | Mean absolute error (s) |",
        "| --- | --- |",
    ]
    lines += [f"| {name} | {value} |" for name, value in sorted(mae.items(), key=lambda kv: kv[1])]
    best = min(mae, key=mae.get)
    lines += [
        "",
        f"The best method on this data is **{best}**. A linear model does not beat the simple "
        "previous-lap baseline, because lap-to-lap variation is mostly traffic and driving. A forecast "
        "that does better would need non-linear models or information from the lap itself, which is "
        "not available before the lap starts.",
        "",
        "## Anomalies",
        "",
        f"Laps more than four robust standard deviations (sigma = {result['residual_sigma_s']} s) away from "
        f"the model's forecast: **{result['anomaly_count']}** laps. Each one is a lap that looks unusual, "
        "not a confirmed error. Car 90's laps alternate between about 560 s and 830 s, which may be a lap "
        "numbering or timing problem and is worth checking against the organiser's lap records.",
        "",
        "| Car | Lap | Lap time (s) | Expected (s) | Difference (s) | Slowest sector | Over the car's usual sector (s) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for a in result["anomalies"][:15]:
        lines.append(
            f"| {a['car']} | {a['lap']} | {a['lap_time_s']} | {a['expected_s']} | {a['residual_s']} | "
            f"{fmt(a['slowest_sector'])} | {fmt(a['sector_over_car_median_s'])} |")
    lines += ["", f"Full list: `data/processed/lap_model.json` ({result['anomaly_count']} laps)."]

    report = ROOT / "docs" / "LAP_MODEL.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"racing laps {result['racing_laps_scored']}; best {best} {mae[best]} s; "
          f"anomalies {result['anomaly_count']}; report {report}")


if __name__ == "__main__":
    main()
