"""lolroms' plain folder and file links, and real pages from the site."""
from __future__ import annotations

import urllib.parse as up

from conftest import file_status, scan, select

from lolroms_sync.core.config import Config
from lolroms_sync.scanner import PathRules, dir_of, header_dirs, shown_dir


def _log(c):
    return " ".join(l["msg"] for l in c.get("/api/status", params={"log_since": 0}).json()["log"])


def test_folder_and_file_links_are_plain_paths():
    assert dir_of("https://lolroms.com/Nintendo/Virtual%20Boy") == "Nintendo/Virtual Boy"
    assert dir_of("https://lolroms.com/") == ""
    r = PathRules(Config(start_url="https://lolroms.com/Nintendo/Virtual%20Boy"),
                  "Nintendo/Virtual Boy")
    # one spelling for every link: ?sort= dropped, segments percent-encoded the way the site does
    assert r.canonical("https://lolroms.com/Nintendo/Virtual%20Boy?sort=date") == \
        "https://lolroms.com/Nintendo/Virtual%20Boy"
    assert r.canonical("https://lolroms.com/Pokéhacks") == "https://lolroms.com/Pok%C3%A9hacks"
    assert r.canonical("https://lolroms.com/A/Zero (Japan, USA).7z") == \
        "https://lolroms.com/A/Zero%20%28Japan%2C%20USA%29.7z"
    # a folder scan stays in its folder: not the parent, not a sibling that starts the same
    assert r.in_scope("https://lolroms.com/Nintendo/Virtual%20Boy/T-En")
    assert not r.in_scope("https://lolroms.com/Nintendo")
    assert not r.in_scope("https://lolroms.com/Nintendo/Virtual%20Boy%20Extra")


def test_header_sections_are_found_but_not_its_files():
    body = ('<nav><a href="/" class="nav-item">Home</a><a href="/Arcade" class="nav-item">Arcade</a>'
            '<a href="/Pokéhacks" class="nav-item">PokéHacks</a><a href="/DATs" class="nav-item">DATs</a>'
            '<a href="/bulk_download.py" download="" class="nav-item">Bulk</a>'
            '<a href="/rss.xml" class="nav-item">RSS</a></nav>'
            '<div class="list"><div class="row"><a href="/Acorn">Acorn</a></div></div>').encode()
    r = PathRules(Config(start_url="https://lolroms.com/"), "")
    found = {dir_of(u) for u in header_dirs(body, "https://lolroms.com/", r)}
    assert found == {"Arcade", "Pokéhacks", "DATs", "Acorn"}
    assert shown_dir(body) == ""                                  # the root listing: no breadcrumb


def test_a_folder_the_site_no_longer_has_is_not_trusted(site, app_factory):
    """The site answers a folder it doesn't have with its root listing."""
    c = app_factory(site)
    scan(c)
    site.rename_dir("Atari/2600", "Atari/VCS")
    scan(c, "Atari/2600")
    assert "isn't on the site any more" in _log(c)
    assert "Adventure (USA).7z" in file_status(c, "Atari/2600")   # nothing dropped because of it


def test_ticked_folders_the_site_renamed_are_named(site, app_factory):
    c = app_factory(site)
    scan(c)
    select(c, "Atari/2600")
    site.rename_dir("Atari/2600", "Atari/VCS")                       # e.g. Super Famicom -> SNES
    scan(c)
    log = _log(c)
    assert "Ticked folders that aren't on the site any more" in log and "Atari/2600" in log


def test_real_lolroms_pages_november_2026():
    """Trimmed copies of the live site's pages (scripts and styles removed), November 2026."""
    import os
    from lolroms_sync.core.extract import LinkExtractor
    from lolroms_sync.core.constants import DEFAULT_IGNORE_CLASSES, DOWNLOAD_EXTENSIONS
    here = os.path.join(os.path.dirname(__file__), "fixtures")
    root = open(os.path.join(here, "lolroms-root-2026-11.html"), "rb").read()
    folder = open(os.path.join(here, "lolroms-folder-2026-11.html"), "rb").read()

    def rules(path):
        cfg = Config(start_url="https://lolroms.com/" + path,
                     ignore_classes=DEFAULT_IGNORE_CLASSES | {"path"}, download_exts=DOWNLOAD_EXTENSIONS)
        return cfg, PathRules(cfg, path)

    cfg, r = rules("")
    links, files, _ = LinkExtractor(cfg, r).extract(root, "https://lolroms.com/")
    assert {dir_of(u) for u in links} == {"Acorn", "ACT - Apricot PC Xi", "IBM - PC & Compatibles",
                                          "Nintendo", "Sinclair - ZX Spectrum +3", "Zeebo"}
    assert not files                                         # the header's bulk_download.py isn't one
    assert {dir_of(u) for u in header_dirs(root, "https://lolroms.com/", r)} >= \
        {"Arcade", "Pokéhacks", "FLAC", "DATs"}
    assert shown_dir(root) == ""

    cfg, r = rules("DATs/fixdats")
    assert shown_dir(folder) == "DATs/fixdats"
    links, files, _ = LinkExtractor(cfg, r).extract(folder, "https://lolroms.com/DATs/fixdats")
    assert links == []                                       # breadcrumb and ?sort= links skipped
    got = {r.rel_path(u): (i.date, i.size) for u, i in files.items()}
    assert got == {
        "DATs/fixdats/Arcade - Sega - Chihiro - Datfile (19) (2026-10-23 10-16-41).dat": ("2026-11-02", None),
        "DATs/fixdats/Atari - 8-bit Family (20260918-122830).dat": ("2026-09-18", None),
        "DATs/fixdats/Sinclair - ZX Spectrum +3 (20260516-213859).dat": ("2026-07-26", None),
    }


def test_real_lolroms_folder_december_2026_shows_sizes_again():
    """Trimmed copy of the live Atari/Lynx listing, December 2026: the file rows show
    "date • size" again (only the date in November 2026)."""
    import os
    from lolroms_sync.core.extract import LinkExtractor
    from lolroms_sync.core.constants import DEFAULT_IGNORE_CLASSES, DOWNLOAD_EXTENSIONS
    page = open(os.path.join(os.path.dirname(__file__), "fixtures", "lolroms-folder-2026-12.html"), "rb").read()
    cfg = Config(start_url="https://lolroms.com/Atari/Lynx",
                 ignore_classes=DEFAULT_IGNORE_CLASSES | {"path"}, download_exts=DOWNLOAD_EXTENSIONS)
    r = PathRules(cfg, "Atari/Lynx")
    assert shown_dir(page) == "Atari/Lynx"
    links, files, _ = LinkExtractor(cfg, r).extract(page, "https://lolroms.com/Atari/Lynx")
    assert links == []
    got = {r.rel_path(u): (i.date, i.size) for u, i in files.items()}
    assert got == {
        "Atari/Lynx/2048 (World) (Aftermarket) (Unl).7z": ("2026-09-09", "16 KB"),
        "Atari/Lynx/3D Barrage (World) (Beta).7z": ("2026-09-09", "26 KB"),
        "Atari/Lynx/4Ttude (World) (v1.0) (Atari Lynx 30th Birthday) (Aftermarket) (Unl).7z":
            ("2026-09-09", "45 KB"),
    }


def test_files_still_being_uploaded_are_skipped_not_read_as_folders(site_factory, app_factory):
    """lolroms lists files it is still receiving ("Game (USA).zip.!qB", thousands of them in its
    PS2 folder in December 2026) like any file. They are neither files to download nor folders
    to read: reading each as a page flooded the site with requests and slowed every scan."""
    from conftest import kids, sync, on_disk
    site = site_factory("uploading")
    c = app_factory(site)
    scan(c)
    assert not any("!qB" in up.unquote(p) for p, _ in site.requests)   # never requested
    assert "Uploading (USA).zip.!qB" not in kids(c, "Atari/5200")      # not a folder
    assert "Uploading (USA).zip.!qB" not in file_status(c, "Atari/5200")   # not a file either
    assert "still uploading" in _log(c)
    select(c, "Atari/5200")
    sync(c)
    assert not any("!qB" in f for f in on_disk(c.data))
    site.files["Atari/5200"][-1] = "Uploading (USA).zip"                 # the upload finished
    sync(c)
    assert "Atari/5200/Uploading (USA).zip" in on_disk(c.data)
