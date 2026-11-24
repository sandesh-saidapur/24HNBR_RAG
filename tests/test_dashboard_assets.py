"""The dashboard's slideshow must point at files that exist in the build. Skipped until the
assets have been generated (scripts/build_dashboard_assets.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "frontend" / "public"
SLIDES = PUBLIC / "data" / "slideshow.json"

pytestmark = pytest.mark.skipif(not SLIDES.exists(), reason="slideshow not generated")


def test_every_slideshow_photo_exists() -> None:
    slides = json.loads(SLIDES.read_text(encoding="utf-8"))
    missing = [s["src"] for s in slides if not (PUBLIC / s["src"].lstrip("/")).exists()]
    assert not missing, f"{len(missing)} slideshow photos are missing, e.g. {missing[:3]}"
