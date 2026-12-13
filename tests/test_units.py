"""Unit tests: helpers, URL rules, link extraction."""
import re

import pytest

from lolroms_sync.core.config import Config
from lolroms_sync.core.extract import LinkExtractor
from lolroms_sync.core.urls import UrlRules
from lolroms_sync.core.util import extension, fmt_bytes, parse_size, safe_segment

START = "https://lolroms.com/Atari"


def rules(start=START, **kw):
    return UrlRules(Config(start_url=start, **kw))


# ---------------------------------------------------------------- util
@pytest.mark.parametrize("text, ext", [
    ("Atari/5200/Game (USA).7z", ".7z"),
    ("Game.7z.001", ".7z"),
    ("backup.tar.gz", ".gz"),
    ("Dr. Mario (USA).zip", ".zip"),
    ("Atari/800", ""),
    ("Sony - PlayStation 2.0", ".0"),
    ("Audio [FLAC]", ""),
])
def test_extension(text, ext):
    assert extension(text) == ext


@pytest.mark.parametrize("name, safe", [
    ("Combat: Tank <Plus>.7z", "Combat_ Tank _Plus_.7z"),
    ("CON.7z", "_CON.7z"),
    ("trailing dot. ", "trailing dot"),
    ("", "_"),
])
def test_safe_segment(name, safe):
    assert safe_segment(name) == safe


def test_safe_segment_keeps_extension_when_shortening():
    out = safe_segment("x" * 300 + ".7z")
    assert out.endswith(".7z") and len(out) <= 180


def test_sizes():
    assert parse_size("5M") == 5 * 1024 ** 2
    assert parse_size("800K") == 800 * 1024
    assert parse_size("2G") == 2 * 1024 ** 3
    assert fmt_bytes(1536) == "1.5 KB"


# ---------------------------------------------------------------- URL rules
def test_canonical_drops_query_and_fragment():
    r = rules()
    assert r.canonical("https://lolroms.com/Atari/5200?sort=size") == "https://lolroms.com/Atari/5200"
    assert r.canonical("https://LOLROMS.com:443//Atari#top") == "https://lolroms.com/Atari"
    assert r.canonical("ftp://lolroms.com/Atari") is None


def test_folder_scope():
    from lolroms_sync.scanner import PathRules
    r = PathRules(Config(start_url=START), "Atari")
    assert r.in_scope("https://lolroms.com/Atari")
    assert r.in_scope("https://lolroms.com/Atari/5200")
    assert r.in_scope("https://lolroms.com/atari/800/Flux")
    assert not r.in_scope("https://lolroms.com/Atari%20Extra")       # same prefix, not a subfolder
    assert not r.in_scope("https://lolroms.com/Acorn")
    assert not r.in_scope("https://lolroms.com/")                     # the site root
    assert not r.in_scope("https://other.com/Atari")


def test_file_detection():
    r = rules()
    assert r.file_ext("https://lolroms.com/Atari/5200/Game%20%28USA%29.7z") == ".7z"
    assert r.file_ext("https://lolroms.com/Atari/800") == ""


def test_rel_path_mirrors_site_folders():
    r = rules()
    assert r.rel_path("https://lolroms.com/Atari/5200/Game%20%28USA%29.7z") == "Atari/5200/Game (USA).7z"
    assert r.rel_path("https://lolroms.com/../../etc/x.7z") == "etc/x.7z"             # no escaping the folder
    assert r.rel_path("https://lolroms.com/Atari/A%3AB.zip") == "Atari/A_B.zip"
    url = "https://lolroms.com/Acorn/Risc%20PC%20%28Flux%29/Sub/X.7z"
    assert r.rel_path(url) == "Acorn/Risc PC (Flux)/Sub/X.7z"
    from lolroms_sync.folder_map import FolderMap
    fm = FolderMap({"acorn/risc pc (flux)": "Risc PC: Flux"})
    assert r.rel_path(url, fm) == "Acorn/Risc PC_ Flux/Sub/X.7z"                       # names made safe


# ---------------------------------------------------------------- link extraction
PAGE = b"""<html><body>
<nav><a href="/Atari/Nav">n</a></nav>
<div class="sortbar"><a href="?sort=size">s</a></div>
<div class="back x"><a href="/Atari/Back">b</a></div>
<div class="list">
  <div class="row"><a href="/Atari/5200">5200</a></div>
  <div class="row"><a href="/Acorn">out of scope</a></div>
  <div class="row"><a href="/Atari/Game.7z#x">Game</a><span class="file-meta">2026-09-09 \xe2\x80\xa2 16 KB</span></div>
  <div class="row"><a href="/get?id=5" download>attr download</a></div>
  <div class="row"><a href="/logo.png">image</a></div>
</div></body></html>"""


def test_extract_skips_chrome_and_finds_files():
    from lolroms_sync.scanner import PathRules
    r = PathRules(Config(start_url=START), "Atari")         # what the scanner uses
    links, files, skipped = LinkExtractor(r.cfg, r).extract(PAGE, START)
    assert set(links) == {"https://lolroms.com/Atari/5200"}
    assert {u: (f.ext, f.date, f.size) for u, f in files.items()} == {
        "https://lolroms.com/Atari/Game.7z": (".7z", "2026-09-09", "16 KB"),
        "https://lolroms.com/get?id=5": ("(none)", None, None)}
    assert skipped == 3


def test_saved_as_places():
    """A folder's own place (a name, a path below its parent's place, or /path from the download
    folder); everything below follows; keys ignore case."""
    from lolroms_sync.folder_map import FolderMap
    fm = FolderMap({"Acorn/Archimedes": "Archimedes A", "SEGA/32X/Sub B": "/Sega/B only",
                    "Atari/2600": "Extras/2600"})
    assert fm.disk_folder("Acorn/Archimedes/Demos") == "Acorn/Archimedes A/Demos"
    assert fm.disk_folder("SEGA/32X") == "SEGA/32X"
    assert fm.disk_folder("SEGA/32X/Sub B") == "Sega/B only"
    assert fm.disk_folder("Atari/2600/x") == "Atari/Extras/2600/x"    # a path below the parent's place
    assert fm.disk_folder("Atari/5200") == "Atari/5200"
    assert fm.place_of("acorn/archimedes") == "Archimedes A"


@pytest.mark.parametrize("value, out", [
    ("  Archimedes ", "Archimedes"),
    ("/Sega//32X Extras/", "/Sega/32X Extras"),
    ("a\\b", "a/b"),
    ("", ""),
])
def test_clean_place(value, out):
    from lolroms_sync.folder_map import clean_place
    assert clean_place(value) == out


@pytest.mark.parametrize("value, error", [
    ("../x", "can't be . or .."),
    ("a*", "can't contain *"),
    ("/", "enter a folder name"),
])
def test_clean_place_rejects(value, error):
    from lolroms_sync.folder_map import clean_place
    with pytest.raises(ValueError, match=re.escape(error)):
        clean_place(value)


def test_ticking_keeps_the_cached_tree(tmp_path):
    from lolroms_sync.catalog import Catalog
    cat = Catalog(str(tmp_path / "catalog.db"))
    cat.add_dirs({"Atari", "Atari/2600", "Atari/5200"}, 1)
    cat.commit()
    t = cat.tree(None)
    cat.select("Atari/2600", True)
    cat.select("Atari/2600/.", True)
    cat.clear_selection()
    assert cat.tree(None, max_age=0) is t
    assert cat.has_dir("Atari/5200") and cat.has_dir("") and not cat.has_dir("Nope")


def test_reading_one_page_never_forgets_its_subfolders_contents(tmp_path):
    """Reading only a parent's listing links its subfolders without reading them: their files and
    subfolders must stay in the catalog (this once dropped nearly everything when the site root was
    re-read to find a renamed top-level folder)."""
    from lolroms_sync.catalog import Catalog
    from lolroms_sync.core.sync import FileInfo
    cat = Catalog(str(tmp_path / "catalog.db"))
    s1 = cat.start_scan("full", "")
    cat.add_dirs({"Acorn", "Atari", "Atari/2600"}, s1)
    cat.page_scanned("", "u", s1, [])
    cat.page_scanned("Atari", "u", s1, [])
    cat.page_scanned("Atari/2600", "u", s1, [("https://x/?file=a.7z", "a.7z", "Atari/2600/a.7z", FileInfo(".7z"))])
    cat.prune(s1, "")
    s2 = cat.start_scan("folder", "")                     # the root page alone, as for a rename check
    cat.add_dirs({"Acorn", "Atari"}, s2)
    cat.page_scanned("", "u", s2, [])
    assert cat.prune(s2, "") == (0, 0)
    assert cat.has_dir("Atari/2600")
    assert cat.files_by_rel({"Atari/2600"}) != {}


def test_last_scan_can_ask_for_the_last_finished_one(tmp_path):
    from lolroms_sync.catalog import Catalog
    cat = Catalog(str(tmp_path / "catalog.db"))
    a = cat.start_scan("full", "")
    cat.finish_scan(a, 1, 1, "done")
    b = cat.start_scan("full", "")
    cat.finish_scan(b, 0, 0, "site down")
    assert cat.last_scan("full")["status"] == "site down"
    assert cat.last_scan("full", status="done")["id"] == a
