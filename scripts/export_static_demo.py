"""Export the API responses as static JSON, so the dashboard can run without the server.

Writes frontend/public/demo/. Coordinates and capture timestamps are never written: the
owner allowed GPS to be used, and the public copy keeps only the track section name and
distances rounded to 50 m. A check at the end fails if any coordinate key slips through.

Run:  python scripts/export_static_demo.py            (timing data and moments)
      python scripts/export_static_demo.py --answers  (also answers the evaluation questions;
                                                       needs GROQ_API_KEY)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.api.main import create_app  # noqa: E402
from src.indexing.tabular_store import TimingStore  # noqa: E402
from src.rag.eval_set import build_eval_set  # noqa: E402

OUT = ROOT / "frontend" / "public" / "demo"
PRIVATE_KEYS = {"latitude", "longitude", "capture_utc"}
FORBIDDEN = ("latitude", "longitude", "capture_utc")


def demo_name(path: str) -> str:
    """File name for an API path. The dashboard builds the same name in api.ts."""
    for ch in "/?&=":
        path = path.replace(ch, "_")
    return path.removeprefix("_api_").strip("_") + ".json"


def scrub(value):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k in PRIVATE_KEYS:
                continue
            if k == "distance_m" and isinstance(v, (int, float)):
                v = round(v / 50) * 50
            out[k] = scrub(v)
        return out
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def write(name: str, body) -> None:
    (OUT / name).write_text(json.dumps(scrub(body), ensure_ascii=False, separators=(",", ":")),
                            encoding="utf-8")


def export(out_dir: Path = OUT, answers: bool = False) -> None:
    global OUT
    OUT = out_dir
    OUT.mkdir(parents=True, exist_ok=True)
    store = TimingStore()
    client = TestClient(create_app(llm=None))

    def get(path: str):
        response = client.get(path)
        response.raise_for_status()
        return response.json()

    write("cars.json", get("/api/cars"))
    for car in store.cars():
        n = int(car["car_number"])
        write(demo_name(f"/api/cars/{n}"), get(f"/api/cars/{n}"))
        write(demo_name(f"/api/cars/{n}/laps?limit=2000"), get(f"/api/cars/{n}/laps?limit=2000"))
    write("penalties.json", get("/api/penalties"))
    media = get("/api/media")
    write("media.json", media)
    write("track.json", get("/api/track"))
    write("track_circuit.json", get("/api/track/circuit"))
    hours = get("/api/standings/hours")
    write("standings_hours.json", hours)
    for h in hours:
        write(demo_name(f"/api/standings/{h}"), get(f"/api/standings/{h}"))
    for item in store.media(None, None):
        t = round(item["race_elapsed_s"])
        write(demo_name(f"/api/moment?t={t}"), get(f"/api/moment?t={t}"))

    if answers:
        live = TestClient(create_app())  # uses the configured text model
        table = {}
        for case in build_eval_set(store):
            body = {"question": case.question}
            if case.car_number is not None:
                body["car_number"] = case.car_number
            response = live.post("/api/ask", json=body)
            response.raise_for_status()
            table[case.question] = response.json()
        write("answers.json", table)  # api.ts reads it as /api/answers

    for path in OUT.glob("*.json"):
        text = path.read_text(encoding="utf-8")
        for word in FORBIDDEN:
            assert f'"{word}"' not in text, f"{word} found in {path.name}"


if __name__ == "__main__":
    export(answers="--answers" in sys.argv)
    print(f"exported to {OUT}")
