"""Evaluation questions. Every expected value is read from the timing database when the set is
built, so the checks cannot drift away from the data they test."""

from __future__ import annotations

from dataclasses import dataclass

from src.indexing.tabular_store import TimingStore

# Each expectation is a group of alternatives; the answer must contain one alternative per group.
Expectation = tuple[str, ...]


@dataclass(frozen=True)
class EvalCase:
    question: str
    expect: tuple[Expectation, ...]
    car_number: int | None = None


def _num(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


def build_eval_set(store: TimingStore) -> list[EvalCase]:
    cars = store.cars()
    by_no = {int(c["car_number"]): c for c in cars}
    classified = sorted((c for c in cars if c["status"] == "classified"),
                        key=lambda c: c["position"])
    winner = classified[0]
    cases = [
        EvalCase("Who won the 2026 24 Hours of Nürburgring?",
                 ((str(winner["car_number"]),), (winner["team"].split()[0],))),
        EvalCase(f"How many laps did car {winner['car_number']} complete?",
                 ((str(winner["laps"]),),), car_number=int(winner["car_number"])),
        EvalCase(f"Which car finished in position {classified[16]['position']}?",
                 ((str(classified[16]["car_number"]),),)),
        EvalCase("How many cars were classified at the finish?",
                 ((str(len(classified)),),)),
        EvalCase("How many penalties are on the official list?",
                 ((str(len(store.penalties())),),)),
    ]

    if 84 in by_no and by_no[84]["status"] == "DSQ":
        penalty_84 = sum(p["penalty_seconds"] for p in store.penalties(84))
        cases.append(EvalCase("What happened to car 84?",
                              (("84",), ("disqualif", "DSQ"))))
        cases.append(EvalCase("How much penalty time did car 84 receive?",
                              ((_num(penalty_84),),)))

    if 35 in by_no and by_no[35]["status"] == "DNF":
        cases.append(EvalCase("Did car 35 finish the race?",
                              (("35",), ("DNF", "did not finish", "retired", "not classified"))))

    penalties_63 = store.penalties(63)
    if penalties_63:
        total = sum(p["penalty_seconds"] for p in penalties_63)
        cases.append(EvalCase("How much penalty time did car 63 receive?",
                              ((_num(total),),), car_number=63))

    verstappen = [n for n, c in by_no.items() if c.get("drivers") and "Verstappen" in c["drivers"]]
    if verstappen:
        cases.append(EvalCase("Did Verstappen finish the race?",
                              ((str(verstappen[0]),),)))

    hours = store.hours()  # the split table records odd hours only
    if hours:
        hour = hours[len(hours) // 2]
        leader = store.standings(hour)[0]
        cases.append(EvalCase(f"Who was leading the race in hour {hour}?",
                              ((str(leader["car_number"]),),)))
    return cases
