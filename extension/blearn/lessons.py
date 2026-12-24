"""The lessons bundled with the add-on, and the address of the site."""

import json
from functools import cache
from pathlib import Path

import bpy

# Everything here is copied in by `npm run sync`.
ROOT = Path(__file__).resolve().parent
LESSONS = ROOT / "lessons"


@cache
def all_lessons() -> list[dict]:
    """Return the bundled lessons, sorted by level and then order."""
    found = [_read_json(path) for path in LESSONS.glob("*.json")]
    return sorted(found, key=lambda lesson: (lesson["level"], lesson["order"]))


def get_lesson(lesson_id: str) -> dict | None:
    return next((item for item in all_lessons() if item["id"] == lesson_id), None)


def starter_path(lesson: dict) -> Path | None:
    """Return the lesson's starter file, or None when it has none."""
    if not lesson.get("starter"):
        return None
    path = LESSONS / "assets" / lesson["id"] / lesson["starter"]
    return path if path.is_file() else None


def site_url() -> str:
    """Return the address from the add-on preferences, else the built-in one."""
    addon = bpy.context.preferences.addons.get(__package__)
    chosen = addon.preferences.site_url.strip() if addon else ""
    if chosen and "://" not in chosen:
        # A browser needs the scheme. Only a site on this PC works without https.
        local = chosen.startswith(("localhost", "127."))
        chosen = f"{'http' if local else 'https'}://{chosen}"
    return (chosen or _read_json(ROOT / "config.json")["siteUrl"]).rstrip("/")


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
