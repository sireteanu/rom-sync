"""URL rules for lolroms' plain-path links: canonical form, scope, file detection, naming.

Folders are /Atari/5200, files /Atari/5200/Game%20%28USA%29.7z; query strings (?sort=) are
never part of a link's identity.
"""
from __future__ import annotations

import re
from typing import Optional
from urllib.parse import unquote, urlsplit, urlunsplit

from .config import Config
from .constants import SKIP_EXTENSIONS
from .util import extension, safe_segment


class UrlRules:
    """Canonical URLs, scope, file detection and naming."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        raw = urlsplit(cfg.start_url)
        self.host = (raw.hostname or "").lower()
        start = self.canonical(cfg.start_url)
        if not start:
            raise ValueError(f"Invalid start URL: {cfg.start_url}")
        self.start = start
        path = urlsplit(start).path or "/"
        self.scope_path = path if path.endswith("/") else path.rsplit("/", 1)[0] + "/"

    def canonical(self, url: str) -> Optional[str]:
        """scheme://host[:port]/path, without query or fragment; None if it isn't a web link."""
        try:
            p = urlsplit(url)
            port = p.port
        except ValueError:
            return None
        if p.scheme not in ("http", "https"):
            return None
        host = (p.hostname or "").lower()
        if not host:
            return None
        default = 443 if p.scheme == "https" else 80
        netloc = host if port in (None, default) else f"{host}:{port}"
        path = re.sub(r"/{2,}", "/", p.path or "/")
        return urlunsplit((p.scheme, netloc, path, "", ""))

    def same_site(self, url: str) -> bool:
        strip = lambda h: h[4:] if h.startswith("www.") else h   # noqa: E731
        return strip((urlsplit(url).hostname or "").lower()) == strip(self.host)

    def in_scope(self, url: str) -> bool:
        return self.same_site(url) and (urlsplit(url).path or "/").startswith(self.scope_path)

    def file_ext(self, url: str) -> str:
        """Extension if the URL points at a downloadable file."""
        e = extension(unquote(urlsplit(url).path))
        return e if e in self.cfg.download_exts else ""

    def rel_path(self, url: str, folder_map=None) -> str:
        """Where a file is saved, relative to the download folder: /Atari/5200/Game.7z ->
        Atari/5200/Game.7z, with the folders passed through the user's Saved as settings."""
        source = unquote(urlsplit(url).path)
        parts = [s for s in source.replace("\\", "/").split("/") if s.strip() not in ("", ".", "..")]
        folders = parts[:-1]
        if folder_map is not None and folders:          # Saved as (folder_map.py)
            folders = folder_map.map_parts(folders)
        parts = [safe_segment(s) for s in folders + parts[-1:] if s.strip() not in ("", ".", "..")]
        return "/".join(parts) or "download.bin"

    def crawlable(self, url: str) -> bool:
        return extension(unquote(urlsplit(url).path)) not in SKIP_EXTENSIONS
