"""Packs a check result into the link the site reads.

The format is shared with the site: see contract/result-link.vector.json.
"""

import base64
import json

from .checker import summarize


def make_payload(
    lesson: dict, results: list[dict], ext_version: str, blender_version: str, at: int
) -> dict:
    """`at` is in Unix seconds. The key order is part of the format."""
    passed, total = summarize(results)
    return {
        "v": 1,
        "lesson": lesson["id"],
        "passed": passed,
        "total": total,
        "checks": [int(result["ok"]) for result in results],
        "ext": ext_version,
        "blender": blender_version,
        "at": at,
    }


def encode_result(payload: dict) -> str:
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    encoded = base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii")
    return "v1." + encoded.rstrip("=")


def result_url(site: str, payload: dict) -> str:
    return f"{site.rstrip('/')}/r#{encode_result(payload)}"
