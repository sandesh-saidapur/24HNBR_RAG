"""Read-only access to the timing database (data/processed/timing.duckdb).

Every query here is parameterised. Numbers are returned exactly as stored, so the API
never rounds or recomputes official figures.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data/processed/timing.duckdb"


class TimingStore:
    def __init__(self, path: Path | str = DEFAULT_DB) -> None:
        self.path = Path(path)
        self._scaled: list[dict[str, Any]] | None = None

    @property
    def available(self) -> bool:
        return self.path.exists()

    def _rows(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        with duckdb.connect(str(self.path), read_only=True) as con:
            cur = con.execute(sql, params or [])
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]

    def tables(self) -> list[str]:
        return [r["table_name"] for r in self._rows(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'")]

    def cars(self) -> list[dict[str, Any]]:
        return self._rows("SELECT * FROM car_summary ORDER BY position NULLS LAST, car_number")

    def car(self, car_number: int) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM car_summary WHERE car_number = ?", [car_number])
        return rows[0] if rows else None

    def car_laps(self, car_number: int, limit: int) -> list[dict[str, Any]]:
        return self._rows(
            """SELECT lap, lap_time_s, s1_s, s2_s, s3_s, s4_s, s5_s, s6_s, s7_s, s8_s, s9_s
               FROM sectors WHERE car_number = ? ORDER BY lap LIMIT ?""",
            [car_number, limit],
        )

    def penalties(self, car_number: int | None = None) -> list[dict[str, Any]]:
        if car_number is None:
            return self._rows("SELECT * FROM penalties ORDER BY car_number, steward_decision_no")
        return self._rows(
            "SELECT * FROM penalties WHERE car_number = ? ORDER BY steward_decision_no",
            [car_number],
        )

    def hours(self) -> list[int]:
        return [r["hour"] for r in self._rows(
            "SELECT DISTINCT hour FROM hourly_standings ORDER BY hour")]

    def standings(self, hour: int) -> list[dict[str, Any]]:
        return self._rows(
            "SELECT * FROM hourly_standings WHERE hour = ? ORDER BY overall_rank",
            [hour],
        )

    def media(self, on_course: bool | None, phase: str | None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if on_course is not None:
            clauses.append("on_course = ?")
            params.append(on_course)
        if phase is not None:
            clauses.append("phase = ?")
            params.append(phase)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return self._rows(f"SELECT * FROM media_timeline {where} ORDER BY race_elapsed_s", params)

    def _scaled_laps(self) -> list[dict[str, Any]]:
        """Lap end times scaled to each car's official total, for cars whose records agree
        with the official result (laps and total within 1 %). Loaded once per store."""
        if self._scaled is None:
            self._scaled = self._rows(
                """WITH cum AS (
                     SELECT s.car_number, s.lap,
                            SUM(s.lap_time_s) OVER (PARTITION BY s.car_number ORDER BY s.lap) AS end_s
                     FROM sectors s WHERE s.lap_time_s IS NOT NULL),
                   sums AS (SELECT car_number, max(end_s) AS lap_sum, max(lap) AS laps
                            FROM cum GROUP BY car_number),
                   ok AS (
                     SELECT sm.car_number, sm.lap_sum, cs.total_time_s
                     FROM sums sm JOIN car_summary cs USING (car_number)
                     WHERE sm.lap_sum > 0 AND sm.laps = cs.laps
                       AND abs(sm.lap_sum - cs.total_time_s) <= 0.01 * cs.total_time_s)
                   SELECT c.car_number, c.lap, c.end_s * ok.total_time_s / ok.lap_sum AS end_adj,
                          cs.team, cs.drivers
                   FROM cum c
                   JOIN ok USING (car_number)
                   JOIN car_summary cs USING (car_number)
                   ORDER BY c.car_number, c.lap""")
        return self._scaled

    def running_order(self, race_elapsed_s: float, limit: int = 15) -> list[dict[str, Any]]:
        """Cars ranked at a race time: most laps completed first, then who completed them first.

        Lap times are scaled to each car's official total, so penalties are included where they
        fell. Cars whose lap records do not match their official result are left out (see
        _scaled_laps).
        """
        done: dict[int, dict[str, Any]] = {}
        for r in self._scaled_laps():
            if r["end_adj"] > race_elapsed_s:
                continue
            car = done.get(r["car_number"])
            if car is None or r["lap"] > car["laps"]:
                done[r["car_number"]] = {
                    "car_number": r["car_number"], "laps": r["lap"],
                    "last_end_s": r["end_adj"], "team": r["team"], "drivers": r["drivers"],
                }
        ranked = sorted(done.values(), key=lambda c: (-c["laps"], c["last_end_s"]))
        return ranked[:limit]

    def excluded_cars(self) -> list[int]:
        """Cars left out of the running order because their lap records disagree with the result."""
        included = {r["car_number"] for r in self._scaled_laps()}
        return [r["car_number"] for r in self._rows(
            "SELECT car_number FROM car_summary ORDER BY car_number")
            if r["car_number"] not in included]

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for table in ("classification", "penalties", "sectors", "media_timeline"):
            out[table] = self._rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]
        return out
