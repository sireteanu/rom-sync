"""Where each site folder is saved on disk - set in the folder tree's "Saved as" column.

One setting in the catalog, keyed by site folder path ("SEGA/32X"):
`folder_places` {folder: place}: where that folder goes.
    "Archimedes"             a plain name: renamed, in its parent's folder on disk
    "Extras/Sub A"           a path: under its parent's folder on disk
    "/Sega/32X Extras/Sub A" starts with /: counted from the download folder itself

Everything below a folder follows it. File names never change. Keys match ignoring case.
"""
from __future__ import annotations

from typing import Optional

from .core.util import safe_segment


def _segments(path: str) -> list:
    return [s.strip() for s in path.replace("\\", "/").split("/") if s.strip()]


def clean_place(value) -> str:
    """A place typed in the page -> tidy text ("" = the default). ValueError says what to fix."""
    raw = str(value or "").strip().replace("\\", "/")
    if not raw:
        return ""
    absolute = raw.startswith("/")
    segs = _segments(raw)
    if any(s in (".", "..") for s in segs):
        raise ValueError("folder names can't be . or ..")
    if any("*" in s for s in segs):
        raise ValueError("folder names can't contain *")
    if not segs:
        raise ValueError("enter a folder name")
    return ("/" if absolute else "") + "/".join(segs)


class FolderMap:
    def __init__(self, places: Optional[dict] = None):
        self.places = dict(places or {})
        self._places = {k.casefold(): v for k, v in self.places.items()}

    def __bool__(self) -> bool:
        return bool(self.places)

    @staticmethod
    def _apply(base: list, place: str) -> list:
        return _segments(place) if place.startswith("/") else base + _segments(place)

    def map_parts(self, parts: list) -> list:
        """Folder segments as on the site -> folder segments on disk (not yet made safe)."""
        out: list = []
        for i, seg in enumerate(parts):
            place = self._places.get("/".join(parts[:i + 1]).casefold())
            out = self._apply(out, place) if place else out + [seg]
        return out

    def base_of(self, site_path: str) -> str:
        """The folder on disk this site folder sits in when it has no place of its own (its
        parent's place), names made safe."""
        parts = site_path.split("/") if site_path else []
        if not parts:
            return ""
        out = self.map_parts(parts[:-1])
        return "/".join(safe_segment(s) for s in out)

    def as_typed(self, site_path: str, full: str) -> str:
        """A full path typed in the Saved as column ("/Apple II") -> the place to store: "" when it
        is where the folder goes anyway, a name or path below its base (so it moves along when its
        parent does), else the /path as typed."""
        segs = [safe_segment(s) for s in _segments(full)]
        typed = "/".join(segs)
        base = self.base_of(site_path)
        default = (base + "/" if base else "") + safe_segment(site_path.rsplit("/", 1)[-1])
        if typed == default:
            return ""
        if not base:
            return typed
        if typed.startswith(base + "/"):
            return typed[len(base) + 1:]
        return "/" + typed

    def disk_folder(self, site_path: str) -> str:
        """Catalog folder ("Nintendo/Virtual Boy") -> its folder in the download folder, with
        names made safe like file paths are."""
        if not site_path:
            return ""
        return "/".join(safe_segment(s) for s in self.map_parts(site_path.split("/")))

    def place_of(self, site_path: str) -> str:
        return self._places.get(site_path.casefold(), "")
