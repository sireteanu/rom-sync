"""The sync engine through the web app: what gets downloaded, resumed, updated, skipped, dated,
and how many downloads run at once."""
import os
import shutil
import threading
import time
import urllib.parse

from conftest import file_status, on_disk, scan, select, sync, wait
from mock_site import content

from lolroms_sync.core.sync import Manifest

ADV = "Atari/2600/Adventure (USA).7z"
BIG = "Atari/5200/Big.7z"
EXPECTED = {
    "Atari/2600/Adventure (USA).7z",
    "Atari/2600/Pitfall! (USA).7z",
    "Atari/2600/Combat_ Tank _Plus_.7z",      # ':' '<' '>' made Windows-safe
    "Atari/5200/Galaxian (USA).7z",
    "Atari/5200/Big.7z",
    "Atari/800/Flux/Flux A.zip",
    "Atari/800/Flux/_CON.7z",                 # reserved Windows name
}


def source_name(rel):
    return {"Atari/2600/Combat_ Tank _Plus_.7z": "Atari/2600/Combat: Tank <Plus>.7z",
            "Atari/800/Flux/_CON.7z": "Atari/800/Flux/CON.7z"}.get(rel, rel)


def atari(c):
    """Scan the site, tick Atari, sync it."""
    scan(c)
    select(c, "Atari")
    return sync(c)


def first(site, c):
    atari(c)
    site.reset_log()


def fetched(site):
    return sorted({urllib.parse.unquote(p).lstrip("/") for p, _ in site.file_requests()})


def local_day(path):
    return time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(path)))


def all_status(c):
    out = {}
    for folder in ("Atari/2600", "Atari/5200", "Atari/800/Flux", "Atari/Bulk"):
        for name, word in file_status(c, folder).items():
            if not name.endswith((".txt", ".iso")):          # not synced with the default types
                out[f"{folder}/{name}"] = word
    return out


# ------------------------------------------------------------------ downloading
def test_downloads_archives_into_mirrored_folders(site, app_factory):
    c = app_factory(site)
    st = atari(c)
    assert on_disk(c.data) == EXPECTED
    for rel in EXPECTED:
        assert (c.data / rel).read_bytes() == content(source_name(rel)), rel
    assert st["sync"]["new"] == 7
    big = next(f for f in c.get("/api/files", params={"path": "Atari/5200"}).json()["files"]
               if f["name"] == "Big.7z")
    assert big["date"] == "2025-11-17" and big["local"] == "new"
    assert not any(p.startswith(("/Acorn/", "/Arcade/")) for p, _ in site.file_requests())


def test_rejects_web_page_served_instead_of_file(site_factory, app_factory):
    site = site_factory("limitfile")
    c = app_factory(site)
    atari(c)
    assert not (c.data / "Atari/5200/Limited.7z").exists()
    assert not (c.data / "Atari/5200/Limited.7z.part").exists()
    lim = next(f for f in c.get("/api/files", params={"path": "Atari/5200"}).json()["files"]
               if f["name"] == "Limited.7z")
    assert "limit" in (lim["error"] or "").lower()
    assert on_disk(c.data) == EXPECTED, "other files still download"


def test_resumes_dropped_transfer_with_range(site_factory, app_factory):
    site = site_factory("drop")
    c = app_factory(site)
    atari(c)
    assert (c.data / BIG).read_bytes() == content(BIG)
    ranges = [r for p, r in site.file_requests() if "Big.7z" in p]
    assert ranges[0] is None and all(r and r.startswith("bytes=") for r in ranges[1:]), ranges
    assert len(ranges) == 3


def test_a_new_catalog_skips_files_already_in_the_folder(site_factory, app_factory):
    a = site_factory()
    atari(app_factory(a))
    b = site_factory()
    c2 = app_factory(b, name="config2")                 # e.g. the catalog was reset
    atari(c2)
    assert b.file_requests() == [], "nothing changed, so nothing is downloaded"
    assert set(all_status(c2).values()) == {"up to date"}


def test_stop_keeps_part_file_and_next_sync_finishes_it(site_factory, app_factory):
    site = site_factory("slowfile")
    c = app_factory(site)
    scan(c)
    select(c, "Atari/5200")
    assert c.post("/api/sync").status_code == 200
    part = c.data / (BIG + ".part")
    deadline = time.time() + 20
    while time.time() < deadline and not (part.exists() and part.stat().st_size > 500_000):
        time.sleep(0.1)
    assert part.exists(), "download never started"
    c.post("/api/stop")
    wait(c)
    partial = part.stat().st_size
    assert 0 < partial < len(content(BIG))
    sync(c)
    assert (c.data / BIG).read_bytes() == content(BIG)
    resumed = [rng for path, rng in site.file_requests() if "Big.7z" in path][-1]
    assert resumed == f"bytes={partial}-"


# ------------------------------------------------------------------ deciding what to fetch
def test_changed_file_on_site_is_updated(site, app_factory):
    c = app_factory(site)
    first(site, c)
    site.modify(ADV, "2026-01-05")                       # new date, same size
    sync(c)                                              # re-reads the ticked listings first
    assert fetched(site) == ["Atari/2600/Adventure (USA).7z"]
    assert (c.data / ADV).read_bytes() == site.content(ADV)
    st = all_status(c)
    assert st[ADV] == "updated"
    assert sum(1 for v in st.values() if v == "up to date") == 6


def test_size_change_with_same_date_is_updated(site_factory, app_factory):
    site = site_factory()
    c = app_factory(site)
    first(site, c)
    site.modify(ADV, "2025-11-17", grow=5000)            # same day, different size
    sync(c)
    assert (c.data / ADV).read_bytes() == site.content(ADV)
    assert all_status(c)[ADV] == "updated"


def test_truncated_file_is_resumed_not_restarted(site, app_factory):
    c = app_factory(site)
    first(site, c)
    with open(c.data / BIG, "r+b") as f:
        f.truncate(1_000_000)
    sync(c)
    assert (c.data / BIG).read_bytes() == site.content(BIG)
    assert [r for p, r in site.file_requests()] == ["bytes=1000000-"]
    assert all_status(c)[BIG] == "resumed"


def test_deleted_file_is_downloaded_again(site, app_factory):
    c = app_factory(site)
    first(site, c)
    os.remove(c.data / ADV)
    sync(c)
    assert (c.data / ADV).exists() and len(site.file_requests()) == 1
    assert all_status(c)[ADV] == "new"


def test_existing_files_from_elsewhere_are_adopted(site, app_factory):
    c = app_factory(site)
    first(site, c)
    for extra in ("", "-wal", "-shm"):                    # e.g. copied from another PC
        p = str(c.data / ".dir_crawler.db") + extra
        if os.path.exists(p):
            os.remove(p)
    with open(c.data / BIG, "r+b") as f:                   # one of them is incomplete
        f.truncate(2_000_000)
    sync(c)
    st = all_status(c)
    assert st[BIG] == "resumed"
    assert sum(1 for v in st.values() if v == "already in folder") == 6
    assert [r for p, r in site.file_requests()] == ["bytes=2000000-"]
    site.reset_log()
    sync(c)
    assert site.file_requests() == []
    assert set(all_status(c).values()) == {"up to date"}


def test_part_file_restarts_if_file_changed_meanwhile(site, app_factory):
    c = app_factory(site)
    first(site, c)
    old_etag = site.etag(BIG)
    shutil.move(c.data / BIG, str(c.data / BIG) + ".part")      # pretend it was interrupted...
    with open(str(c.data / BIG) + ".part", "r+b") as f:
        f.truncate(1_000_000)
    m = Manifest(str(c.data))
    m.part_started(BIG, "", old_etag)
    m.close()
    site.modify(BIG, "2026-02-01")                               # ...and the site changed it since
    sync(c)
    hdrs = [h for p, h in site.file_headers() if "Big.7z" in p]
    assert hdrs[0].get("If-Range") == old_etag
    assert (c.data / BIG).read_bytes() == site.content(BIG), "must restart, not append to the old version"


def test_file_date_is_the_websites_date_at_noon(site, app_factory):
    site.lm_shift_days = 40                     # server says a different day than the listing
    c = app_factory(site)
    atari(c)
    assert local_day(c.data / ADV) == "2025-11-17"
    assert time.localtime(os.path.getmtime(c.data / ADV)).tm_hour == 12


def test_updated_file_gets_the_new_website_date(site, app_factory):
    c = app_factory(site)
    first(site, c)
    site.modify(ADV, "2026-03-14")
    sync(c)
    assert local_day(c.data / ADV) == "2026-03-14"
    assert local_day(c.data / BIG) == "2025-11-17"   # untouched files keep theirs


def test_dates_of_files_already_in_folder_are_corrected_without_downloading(site, app_factory):
    c = app_factory(site)
    first(site, c)
    for rel in (ADV, BIG):
        os.utime(c.data / rel, (1_000_000_000, 1_000_000_000))   # 2001 - e.g. copied from elsewhere
    sync(c)
    assert site.file_requests() == []
    assert local_day(c.data / ADV) == "2025-11-17" and local_day(c.data / BIG) == "2025-11-17"


def test_finds_and_remembers_the_servers_limit(site_factory, app_factory):
    site = site_factory("bulk")
    site.max_conc = 4
    c = app_factory(site, settings={"parallel": "auto"})
    atari(c)
    assert set(all_status(c).values()) == {"new"}
    assert site.peak_active == 4, "should run as many downloads as the server allows"
    m = Manifest(str(c.data))
    assert m.get_meta("max_parallel:127.0.0.1") == "4"
    m.close()

    # a later sync starts straight at the remembered limit and never exceeds it
    again = site_factory("bulk")
    again.max_conc = 4
    shutil.rmtree(c.data / "Atari" / "Bulk")
    c2 = app_factory(again, name="config2", settings={"parallel": "auto"})
    atari(c2)
    assert again.rejected == 0 and again.peak_active == 4


def test_rechecks_and_rises_when_the_server_allows_more(site_factory, app_factory):
    site = site_factory("bulk")
    site.max_conc = 2
    # parallel_max above the default 4, so the gate has room to rise
    c = app_factory(site, tuning={"ramp": 0.2, "confirm": 0.5, "probe": 1},
                    settings={"parallel": "auto", "parallel_max": 16})
    scan(c)
    select(c, "Atari")
    timer = threading.Timer(2.0, lambda: setattr(site, "max_conc", 6))
    timer.start()
    try:
        sync(c)
    finally:
        timer.cancel()
    assert site.peak_active >= 5, f"peak {site.peak_active}: should have re-probed after the limit went up"
    assert set(all_status(c).values()) == {"new"}


def test_fixed_number_of_parallel_downloads(site_factory, app_factory):
    site = site_factory("bulk")
    c = app_factory(site, settings={"parallel": "3"})
    atari(c)
    assert site.peak_active == 3



def test_downloads_get_their_own_connections_listings_share_http2(tmp_path):
    """Over HTTP/2 all parallel downloads would be streams in one connection, and a server that
    limits speed per connection would cap them together - so downloads use HTTP/1.1."""
    import asyncio
    from lolroms_sync.engine import Engine

    def http2(client):
        return client._transport._pool._http2

    async def check():
        e = Engine(str(tmp_path / "c"), str(tmp_path / "d"), "http://127.0.0.1:1/")
        async with e._client() as listings, e._client(downloads=True) as downloads:
            assert http2(listings) is True
            assert http2(downloads) is False
            # room for every parallel download the "auto" limit allows (parallel_max, default 4)
            assert downloads._transport._pool._max_connections >= 4 + 2
            # lolroms builds a big listing (PS2: 2.6 MB) before sending a byte: listings may take
            # up to 2 minutes; a download that stops sending for 15 s is retried as before
            assert listings.timeout.read == 120.0 and downloads.timeout.read == 15.0
    asyncio.run(check())

def test_daily_limit_pauses_and_the_next_sync_finishes(site, app_factory):
    site.daily_limit = 3
    c = app_factory(site)
    st = atari(c)
    assert st["sync"]["new"] >= 3 and len(on_disk(c.data)) < 7
    site.daily_limit = None                                  # "next day"
    sync(c)
    assert on_disk(c.data) == EXPECTED


# ------------------------------------------------------------------ reading listings
def listed(c, folder="Atari/5200"):
    return {f["name"]: f for f in c.get("/api/files", params={"path": folder}).json()["files"]}


def test_reads_dates_and_sizes_from_lolroms_rows(site, app_factory):
    c = app_factory(site)
    scan(c, "Atari")
    big = listed(c)["Big.7z"]
    assert big["date"] == "2025-11-17" and big["size"] == "2.86 MB"
    assert all(f["date"] and f["size"] for f in listed(c, "Atari/2600").values())


def test_folder_scan_stays_in_scope_and_never_fetches_files(site, app_factory):
    c = app_factory(site)
    scan(c, "Atari")
    paths = site.paths()
    assert not site.file_requests(), "file links are never requested while reading listings"
    pages = site.listing_reads()
    assert pages and not [p for p in pages if not p.startswith("Atari")], "must not leave Atari"
    assert len(pages) == len(set(pages)) and not [p for p in paths if "sort=" in p]


def test_scan_survives_rate_limiting(site_factory, app_factory):
    site = site_factory("throttle")
    c = app_factory(site)
    scan(c, "Atari")
    assert set(listed(c, "Atari/2600")) == {"Adventure (USA).7z", "Pitfall! (USA).7z", "Combat_ Tank _Plus_.7z"}
    assert listed(c, "Atari/800/Flux")


def test_a_sync_with_nothing_to_do_writes_nothing_to_the_disk(site, app_factory, monkeypatch):
    """Files that are up to date, correctly dated and already have the permissions setting are
    only looked at (one lookup each) - no permission or date changes, which are slow on shares."""
    c = app_factory(site, settings={"file_mode": "777"})
    atari(c)
    writes = []
    real_chmod, real_utime = os.chmod, os.utime
    monkeypatch.setattr(os, "chmod", lambda *a, **k: (writes.append(("chmod", a[0])), real_chmod(*a, **k))[1])
    monkeypatch.setattr(os, "utime", lambda *a, **k: (writes.append(("utime", a[0])), real_utime(*a, **k))[1])
    st = sync(c)
    assert st["sync"]["up to date"] == 7
    assert [w for w in writes if str(w[1]).endswith((".7z", ".zip"))] == []



def test_saved_as_moves_a_folder_elsewhere(site_factory, app_factory):
    """Saved as with a full path: the folder (and everything in it) goes there; Clean up agrees;
    clearing it puts the files back where the site has them, old copies are leftovers."""
    from conftest import kids, on_disk, scan, select, sync
    site = site_factory()
    c = app_factory(site)
    scan(c)
    select(c, "Atari/2600")
    select(c, "Acorn")
    r = c.post("/api/folder-place", json={"path": "Acorn", "place": "/Computers/Acorn"})
    assert r.status_code == 200, r.text
    assert c.post("/api/folder-place", json={"path": "Atari/2600", "place": "/2600"}).status_code == 200
    node = kids(c)["Acorn"]
    assert (node["custom"], node["disk_path"], node["moved"]) == (True, "Computers/Acorn", True)
    assert "kids_to" not in node
    sync(c)
    assert on_disk(c.data) == {"Computers/Acorn/Elite.7z", "2600/Adventure (USA).7z",
                               "2600/Pitfall! (USA).7z", "2600/Combat_ Tank _Plus_.7z"}
    assert c.get("/api/cleanup").json()["files"] == []
    n = len(site.file_requests())
    sync(c)
    assert len(site.file_requests()) == n
    assert c.post("/api/folder-place", json={"path": "Atari/2600", "place": ""}).status_code == 200
    assert kids(c, "Atari")["2600"]["disk_path"] == "Atari/2600"
    sync(c)
    left = {f["path"]: f["reason"] for f in c.get("/api/cleanup").json()["files"]}
    assert set(left) == {"2600/Adventure (USA).7z", "2600/Pitfall! (USA).7z", "2600/Combat_ Tank _Plus_.7z"}


def test_quick_ticks_all_count(site, app_factory):
    """Several ticks in a row all land (the page sends them one after another), and ticking keeps
    the cached folder tree (rebuilding it for every click made quick clicking slow)."""
    from conftest import kids, scan
    c = app_factory(site)
    scan(c)
    kids(c)
    for path, on in (("Atari/2600", True), ("Atari/5200", True), ("Atari/800", True),
                     ("Atari/2600", False), ("Atari/2600", True)):
        assert c.post("/api/select", json={"path": path, "include": on}).status_code == 200
    k = kids(c, "Atari")
    assert (k["2600"]["state"], k["5200"]["state"], k["800"]["state"], k["Lynx"]["state"]) == ("on", "on", "on", "off")
    assert c.post("/api/select", json={"path": "Nope/Missing", "include": True}).status_code == 404


def test_saved_as_refuses_bad_places(site, app_factory):
    from conftest import kids, scan
    c = app_factory(site)
    scan(c)
    r = c.post("/api/folder-place", json={"path": "Atari", "place": "../x"})
    assert r.status_code == 400 and "can't be" in r.json()["error"]
    assert c.post("/api/folder-place", json={"path": "Atari", "place": "/"}).status_code == 400
    # the generic settings endpoint can't change them behind the column's back
    c.post("/api/settings", json={"folder_places": {"Atari": "x"}})
    assert kids(c)["Atari"]["custom"] is False


def test_saved_as_names_a_folder_on_disk(site, app_factory):
    """A plain name renames the folder where it is; empty = the site's name again."""
    from conftest import kids, on_disk, scan, select, sync
    c = app_factory(site)
    scan(c)
    select(c, "Atari/2600")
    node = kids(c, "Atari")["2600"]
    assert (node["place"], node["custom"], node["disk_path"]) == ("2600", False, "Atari/2600")
    assert c.post("/api/folder-place", json={"path": "Atari/2600", "place": " VCS "}).status_code == 200
    node = kids(c, "Atari")["2600"]
    assert (node["place"], node["custom"], node["disk_path"], node["moved"]) == \
        ("VCS", True, "Atari/VCS", False)
    sync(c)
    assert on_disk(c.data) == {"Atari/VCS/Adventure (USA).7z", "Atari/VCS/Pitfall! (USA).7z",
                               "Atari/VCS/Combat_ Tank _Plus_.7z"}
    n = len(site.file_requests())
    sync(c)                                                    # nothing new to fetch
    assert len(site.file_requests()) == n
    assert c.post("/api/folder-place", json={"path": "Atari/2600", "place": ""}).status_code == 200
    assert kids(c, "Atari")["2600"]["disk_path"] == "Atari/2600"


def test_saved_as_takes_full_paths(site, app_factory):
    """The column shows and takes full paths. A path still inside the parent's folder is stored as a
    rename (it moves along with the parent); any other path stays where it was typed; the default
    path (or empty) clears the setting."""
    from conftest import kids, scan
    c = app_factory(site)
    scan(c)

    def place(path, value):
        r = c.post("/api/folder-place", json={"path": path, "place": value})
        assert r.status_code == 200, r.text
        return r.json()["place"]

    assert place("Atari", "/Consoles/Atari") == "Consoles/Atari"   # top-level: same place either way
    assert kids(c, "Atari")["5200"]["disk_path"] == "Consoles/Atari/5200"
    assert place("Atari/2600", "/Consoles/Atari/VCS") == "VCS"           # inside its parent: a rename
    assert place("Atari/5200", "/Atari 5200") == "/Atari 5200"            # elsewhere: as typed
    assert place("Atari", "/Atari") == ""                                  # its default path clears it
    k = kids(c, "Atari")
    assert (k["2600"]["disk_path"], k["5200"]["disk_path"], k["Lynx"]["disk_path"]) == \
        ("Atari/VCS", "Atari 5200", "Atari/Lynx")
    assert place("Atari/Lynx", "/Atari/Lynx") == "" and kids(c, "Atari")["Lynx"]["custom"] is False


def test_a_page_showing_another_folder_counts_as_missing():
    from lolroms_sync.scanner import shown_dir
    # the breadcrumb names the folder shown; the root listing has none
    assert shown_dir(b'<div class="path"><a href="/">Home</a> / <a href="/Acorn">Acorn</a></div>'
                     b'<div class="list"></div>') == "Acorn"
    assert shown_dir(b'<div class="path"><a href="/">Home</a> / <a href="/Acorn">Acorn</a> / '
                     b'<a href="/Acorn/Risc%20PC%20%28Flux%29">Risc PC (Flux)</a></div>') == "Acorn/Risc PC (Flux)"
    assert shown_dir(b'<div class="container"><div class="list"><div class="row">'
                     b'<a href="/Acorn">Acorn</a></div></div></div>') == ""
    assert shown_dir(b"<p>no listing</p>") is None
