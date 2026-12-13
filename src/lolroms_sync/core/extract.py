"""HTML link extraction (selectolax / lexbor)."""
from __future__ import annotations

from urllib.parse import unquote, urljoin

from selectolax.lexbor import LexborHTMLParser

from .config import Config
from .constants import PARTIAL_SUFFIXES, STOP_TAGS
from .sync import FileInfo, find_size, parse_date
from .urls import UrlRules
from .util import extension


class LinkExtractor:
    """Pulls listing links and file links from a lolroms page, skipping <nav>, the sort bar, the
    back link and (for the scanner) the breadcrumb."""

    def __init__(self, cfg: Config, rules: UrlRules):
        self.cfg = cfg
        self.rules = rules
        self.ignore_classes = cfg.ignore_classes
        self.partial = 0            # unfinished uploads skipped (e.g. "Game.zip.!qB"), all pages

    @staticmethod
    def _file_row(a) -> bool:
        """A lolroms file row shows the file's date/size next to the link; folder rows don't."""
        row = a.parent
        return row is not None and row.tag not in STOP_TAGS and row.css_first(".file-meta") is not None

    def _is_region(self, node) -> bool:
        if node.tag == "nav":
            return True
        attrs = node.attributes
        cls, ident = attrs.get("class"), attrs.get("id")
        tokens = set(cls.lower().split()) if cls else set()
        if ident:
            tokens.add(ident.lower())
        return bool(tokens & self.ignore_classes)

    def _ignored(self, node, cache: dict) -> bool:
        path, n, result = [], node, False
        while n is not None and n.tag not in STOP_TAGS:
            hit = cache.get(n.mem_id)
            if hit is not None:
                result = hit
                break
            path.append(n)
            n = n.parent
        for n in reversed(path):            # top-most uncached ancestor first
            if not result:
                result = self._is_region(n)
            cache[n.mem_id] = result
        return result

    @staticmethod
    def _row_info(a, ext: str, rows: dict) -> FileInfo:
        """Date and size shown next to a file link, from lolroms' row that holds it:
        <div class="row"><a ...>name</a><span class="file-meta">2026-09-09 • 16 KB</span></div>.
        The link's own text is never used - names often contain dates like "(1984-01-04)"."""
        row = a.parent
        key = row.mem_id if row is not None else a.mem_id
        if key not in rows:
            text = ""
            if row is not None and row.tag not in STOP_TAGS and len(row.css("a[href]")) == 1:
                meta = row.css_first(".file-meta")
                text = meta.text(strip=True) if meta is not None else ""
            rows[key] = (parse_date(text), find_size(text))
        date, size = rows[key]
        return FileInfo(ext, date, size)

    def extract(self, body: bytes, page_url: str):
        """-> (listing links in scope, {absolute file_url: FileInfo}, number of ignored links)"""
        tree = LexborHTMLParser(body)
        base = page_url
        b = tree.css_first("base[href]")
        if b is not None and b.attributes.get("href"):
            base = urljoin(page_url, b.attributes["href"])
        cache: dict = {}
        rows: dict = {}
        links: dict = {}
        files: dict = {}
        skipped = 0
        rules = self.rules
        exts = self.cfg.download_exts
        for a in tree.css("a[href]"):
            href = (a.attributes.get("href") or "").strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
                continue
            if self._ignored(a, cache):
                skipped += 1
                continue
            href = href.split("#", 1)[0]
            ext = extension(unquote(href.split("?", 1)[0]))   # fast path: /Folder/Game.7z
            if ext in exts:
                files[urljoin(base, href)] = self._row_info(a, ext, rows)
                continue
            absu = urljoin(base, href)
            ext = rules.file_ext(absu)
            if not ext and unquote(href.split("?", 1)[0]).lower().endswith(PARTIAL_SUFFIXES):
                self.partial += 1                    # still being uploaded: neither a file nor a folder
                continue
            if ext or "download" in a.attributes or self._file_row(a):
                files[absu] = self._row_info(a, ext or "(none)", rows)
                continue
            c = rules.canonical(absu)
            if c and c not in links and rules.in_scope(c) and rules.crawlable(c):
                links[c] = None
        return list(links), files, skipped
