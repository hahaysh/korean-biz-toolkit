"""Bundled data files (non-derivable holidays)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from importlib import resources
from typing import Literal

__all__ = ["OverlayEntry", "load_overlay", "overlay_metadata"]


@dataclass(frozen=True)
class OverlayEntry:
    date: date
    name: str
    kind: Literal["election", "temporary"]
    article: str
    source: str


@lru_cache(maxsize=1)
def _raw() -> dict:
    text = resources.files(__package__).joinpath("temporary_holidays.json").read_text("utf-8")
    return json.loads(text)


@lru_cache(maxsize=1)
def load_overlay() -> tuple[OverlayEntry, ...]:
    """Election days and temporary public holidays, sorted by date."""
    entries = [
        OverlayEntry(
            date=date.fromisoformat(item["date"]),
            name=item["name"],
            kind=item["kind"],
            article=item["article"],
            source=item["source"],
        )
        for item in _raw()["entries"]
    ]
    entries.sort(key=lambda e: e.date)
    return tuple(entries)


def overlay_metadata() -> dict:
    raw = _raw()
    return {"updated": raw["updated"], "count": len(raw["entries"])}
