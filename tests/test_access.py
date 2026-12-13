"""lolroms' firewall and robots.txt (December 2026), and the site's own bulk downloader identity."""
from __future__ import annotations

import pytest

from conftest import EXPECTED_ATARI, on_disk, scan, select, sync, tree

from lolroms_sync import site_access


def _log(c):
    return " ".join(l["msg"] for l in c.get("/api/status", params={"log_since": 0}).json()["log"])


@pytest.fixture
def lolroms_host(monkeypatch):
    """Treat the mock site's address as lolroms.com."""
    monkeypatch.setattr(site_access, "SITE_HOSTS", ("lolroms.com", "127.0.0.1", "localhost"))


def test_the_sites_downloader_identity_gets_past_the_firewall(site_factory, app_factory, lolroms_host):
    site = site_factory("gated")
    c = app_factory(site)
    scan(c)
    assert tree(c)["node"]["files"] > 0
    select(c, "Atari")
    sync(c)
    assert EXPECTED_ATARI <= on_disk(c.data)
    listing = [h for p, h in site.requests if not p.startswith(("/robots.txt", "/rss.xml"))]
    assert listing and all(h.get("User-Agent") == "LoLROMs Downloader/1.0"
                           and h.get("X-LoLRoms-Token") == "TransparentBanana" for h in listing)
    assert "blocked" not in _log(c)


def test_robots_txt_disallowing_everything_does_not_stop_the_sanctioned_downloader(
        site_factory, app_factory, lolroms_host):
    site = site_factory("gated")                     # its robots.txt says Disallow: /
    c = app_factory(site)
    scan(c, "Atari")
    assert tree(c, "Atari")["node"]["files"] > 0


def test_other_sites_keep_rom_syncs_own_name_and_their_robots_txt(site_factory, app_factory):
    site = site_factory("gated")                     # not treated as lolroms here
    c = app_factory(site)
    scan(c)
    assert tree(c)["node"]["files"] == 0                     # robots.txt: Disallow: / is respected
    agents = {h.get("User-Agent", "") for _, h in site.requests}
    assert agents and all("lolroms-sync/" in a for a in agents)
    assert not any("X-LoLRoms-Token" in h for _, h in site.requests)


def test_a_changed_token_is_read_from_bulk_download_py(site_factory, app_factory, lolroms_host):
    site = site_factory("gated")
    site.token = site.script_token = "NewToken42"    # the owner changed the script's token
    c = app_factory(site)
    scan(c, "Atari")
    assert tree(c, "Atari")["node"]["files"] > 0
    assert "Updated Rom Sync's downloader identity" in _log(c)
    s = c.get("/api/settings").json()["settings"]
    assert s["site_token"] == "NewToken42" and s["site_agent"] == "LoLROMs Downloader/1.0"
    site.reset_log()
    scan(c, "Atari")                                 # the saved identity is used straight away
    assert not any(p.startswith("/bulk_download.py") for p, _ in site.requests)


def test_still_refused_stops_with_a_clear_message_and_changes_nothing(site_factory, app_factory,
                                                                       lolroms_host):
    site = site_factory("gated")
    c = app_factory(site)
    scan(c)
    before = tree(c)["node"]["files"]
    site.token = "SomethingElse"                     # the site moved on; the script still shows the old one
    site.script_token = "TransparentBanana"
    st = scan(c)
    assert st["job"]["phase"] == "failed" and "refusing Rom Sync" in st["job"]["message"]
    assert tree(c)["node"]["files"] == before                # no folder or file was dropped
    site.script_status = 403                         # the script itself can't be read either
    st = sync(c)
    assert st["job"]["phase"] == "failed"
    assert not on_disk(c.data)


def test_block_page_is_told_apart_from_other_errors():
    page = b"<title>Attention Required! | Cloudflare</title><h1>Sorry, you have been blocked</h1>"
    assert site_access.blocked(403, {}, page)
    assert site_access.blocked(403, {"cf-mitigated": "challenge"}, b"")
    assert not site_access.blocked(403, {}, b"<title>Forbidden</title>")
    assert not site_access.blocked(200, {}, page)
    assert not site_access.blocked(404, {}, page)


def test_identity_is_read_from_the_real_script_layout():
    script = ('session.headers.update({\n"User-Agent": "LoLROMs Downloader/1.0",\n'
              '"X-LoLRoms-Token": "TransparentBanana"\n})\n')
    assert site_access.parse_script(script) == ("LoLROMs Downloader/1.0", "TransparentBanana")
    assert site_access.parse_script("print('hello')") is None
    assert site_access.is_lolroms("https://lolroms.com/Atari") and site_access.is_lolroms("https://www.lolroms.com/")
    assert not site_access.is_lolroms("https://example.com/lolroms.com")
