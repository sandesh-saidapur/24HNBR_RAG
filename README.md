# Trackside 24: Multimodal Race Companion for the 2026 24h Nürburgring

*A retrieval-augmented system that matches personal trackside photos and videos to the official race clock, track sections and timing data, then answers questions with cited evidence.*

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/SQL-DuckDB-yellow.svg)](https://duckdb.org/)
[![React](https://img.shields.io/badge/UI-React_19_%2B_TypeScript-61DAFB.svg)](https://react.dev/)
[![Groq](https://img.shields.io/badge/LLM-Groq-F55036.svg)](https://groq.com/)

**Live site:** https://sandesh-saidapur.github.io/24HNBR_RAG/ (static: race timeline, Moments and slideshow; live questions and photo search run locally)

---

The idea

I visited the 54th ADAC RAVENOL 24h Nürburgring, which ran from 14 to 17 May 2026. The race started on Saturday 16 May at 15:00 CEST and finished on Sunday 17 May at 15:00 CEST. The official classification lists 159 entries, and the circuit is 25.378 km long. I wanted the project built around the media I captured there, not a generic dataset.

Trackside 24 starts from one of my photos or videos. It reads the capture time and GPS position from the file, converts the time to the race clock, works out which section of the track I was on, and looks up the official timing for that moment. Then it answers questions about what was happening, and each answer cites its sources.

Two rules shape the design:
- **Every figure comes from the database.** The language model explains and cites. It never calculates or invents a lap time, position or penalty.
- **Every source is checked.** Official timing is verified against the organiser's own final result, and unverified material is marked as such.

---

## Architecture

```
  Personal photos & videos ─┐
                            ├─► Pipeline (scripts/) ─► timing.duckdb ─► FastAPI ─► React app
  Organiser CSVs & penalties┘   time alignment,          verified         /api/*     (Vite, TS)
                                track matching,         tables and
                                reconciliation          views
                                                                │
                                                 RAG engine
                                                 Rules route the question
                                                 Groq writes the answer, checked against the evidence
                                                 Moments: race state at any photo's time
```

## Known data issues

- **Cars 35 and 84 are left out of the live running order.** Their lap records do not match their official results: car 84 was disqualified and its lap records are about 205 seconds short of its official total (it also has an extra lap); car 35 retired and its record includes about 527 seconds that no lap accounts for. The rest of the field is scaled to official totals, so penalties count where they fell.
- **161 entries versus 159 classified.** The organiser's entry list has 161 cars; the classification has 159. The two extra entries are not yet explained.
- **Photos and videos are placed on the race clock, not the lap.** Race position at a moment is approximate between laps.

## Public demo without a server

`scripts/export_static_demo.py` writes every API response to `frontend/public/demo/`, and the dashboard reads those files when built with `VITE_STATIC_DEMO=true`. The owner has confirmed that GPS data may be used in this project. The public copy still leaves out coordinates and capture timestamps, and rounds distances to 50 m. A photo's place is shown only as its nearest track section and that distance, so the public data cannot be used to find where the owner is now. The export fails if a coordinate key appears in its output. Answers to the prepared questions come from `--answers`, which needs a Groq key. Photo search needs the live API.

```bash
python scripts/export_static_demo.py --answers   # needs GROQ_API_KEY
cd frontend && VITE_STATIC_DEMO=true npm run build
```

## Measuring answer quality

`scripts/eval_answers.py` asks the 10 evaluation questions and checks each answer against values read from `timing.duckdb` when the question set is built. It counts answers that are correct, answered and past the citation check, and writes the result to `docs/EVAL_REPORT.md`. It needs a Groq key.

```bash
python scripts/eval_answers.py
```

## Verified so far

- Classification: all 159 official total times match the organiser's final result.
- Lap and sector times: every car's sector sums match its lap times, and lap counts match the official counts.
- Penalties: the official list (19 entries, with car numbers) explains the gap between lap sums and official totals for 14 cars, to the second.
- Media: 99 items placed on the race clock, 23 of them on the circuit, each assigned to a named section.
- Moments: every one of the 99 items returns its race state, and no car is ever shown ahead of its official lap count (tests in `tests/test_moments.py`).

Open items are listed in [PROJECT_SPEC_AND_GUIDE.md](PROJECT_SPEC_AND_GUIDE.md#4-data-sources-and-verification).

---

## Quickstart

```bash
git clone https://github.com/<your-username>/24HNBR_RAG.git
cd 24HNBR_RAG
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Place your photos and videos in `data/raw/personal_media/`, and the organiser files in `data/raw/official_timing/`. Then build the database:

```bash
python scripts/build_media_catalog.py
python scripts/align_media_to_race_clock.py
python scripts/build_official_timing.py
python scripts/match_media_to_track.py
python scripts/parse_hourly_splits.py
python scripts/build_media_context.py
python scripts/parse_official_sources.py
python scripts/build_timing_database.py
```

Run the API and the tests:

```bash
uvicorn src.api.main:app --reload    # docs at http://127.0.0.1:8000/docs
pytest
```

The frontend (React, TypeScript, Vite) is in progress.

---

## Tech stack

| Layer | Tools |
|---|---|
| Data pipeline | Python, PyArrow, Pillow and pillow-heif (EXIF), pdftotext |
| Storage | DuckDB (verified timing), LanceDB and BM25 (planned) |
| API | FastAPI, Pydantic v2, Uvicorn |
| Frontend | React 19, TypeScript, Vite |
| LLM | Groq for text answers (`openai/gpt-oss-120b`, free tier). Claude is optional and not needed to run the project |
| Testing | pytest, httpx |

---

## Documentation

- [PROJECT_SPEC_AND_GUIDE.md](PROJECT_SPEC_AND_GUIDE.md): scope, decisions, architecture and roadmap.
- [docs/data-sources.md](docs/data-sources.md): where each file came from and how it was checked.
- [docs/PROGRESS_FOR_SANDESH.md](docs/PROGRESS_FOR_SANDESH.md): running log of what has been done.
