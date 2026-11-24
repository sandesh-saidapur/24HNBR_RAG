"""Score the question answering against the timing database.

Needs a text model key (GROQ_API_KEY in .env). Writes docs/EVAL_REPORT.md.
Run:  python scripts/eval_answers.py
"""

from __future__ import annotations

import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.api.main import load_text_index  # noqa: E402
from src.indexing.tabular_store import TimingStore  # noqa: E402
from src.rag.eval_set import build_eval_set  # noqa: E402
from src.rag.llm import get_text_llm, model_for  # noqa: E402
from src.rag.pipeline import ask  # noqa: E402


def grade(answer: str, expect: tuple[tuple[str, ...], ...]) -> bool:
    text = answer.lower()
    return all(any(alt.lower() in text for alt in group) for group in expect)


def main() -> int:
    llm = get_text_llm()
    if llm is None:
        print("No text model key found. Add GROQ_API_KEY to .env and run again.")
        return 1
    store = TimingStore()
    index = load_text_index()
    cases = build_eval_set(store)
    rows: list[tuple[str, str, str, str]] = []
    passed = answered = verified = 0
    for case in cases:
        result = ask(store, case.question, llm, car_number=case.car_number, index=index)
        answer = result.answer.text if result.answer else None
        ok_verified = bool(result.answer and result.answer.verdict.ok)
        correct = bool(answer) and grade(answer or "", case.expect)
        answered += answer is not None
        verified += ok_verified
        passed += correct and ok_verified
        verdict = "pass" if correct and ok_verified else ("wrong" if answer else result.intent.kind)
        rows.append((case.question, verdict, "yes" if ok_verified else "no", (answer or "")[:160]))
        time.sleep(2)  # stay under the free-tier rate limit

    total = len(cases)
    model = model_for("text")
    report = ROOT / "docs" / "EVAL_REPORT.md"
    lines = [
        "# Answer evaluation",
        "",
        f"Run on {date.today().isoformat()} with `{model}`. "
        f"Expected values come from `timing.duckdb` when the question set is built.",
        "",
        f"- Passed (correct and verified): **{passed}/{total}**",
        f"- Answered: {answered}/{total}",
        f"- Passed the citation check: {verified}/{total}",
        "",
        "| Question | Result | Citations checked | Answer (first 160 characters) |",
        "| --- | --- | --- | --- |",
    ]
    lines += [f"| {q} | {v} | {c} | {a.replace('|', '/')} |" for q, v, c, a in rows]
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"passed {passed}/{total}; answered {answered}; verified {verified}; report: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
