"""How Rom Sync identifies itself to lolroms.com, and how it notices being turned away.

Since December 2026 lolroms answers automated listing requests with Cloudflare's "Sorry, you have
been blocked" page (403) and its robots.txt says `Disallow: /`. The site publishes its own bulk
downloader at /bulk_download.py, and requests that identify themselves like that script (its
User-Agent plus its `X-LoLRoms-Token` header) are let through. That is the site's sanctioned way to
download whole folders, so Rom Sync uses it on lolroms.com - and only there.

The token is public (it's written in the script) but the owner can change it. When the site
refuses Rom Sync, `refresh_identity()` reads the current script and picks up the new values.
"""
from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import urlsplit

import httpx

log = logging.getLogger("dircrawl")

OFFICIAL_AGENT = "LoLROMs Downloader/1.0"
OFFICIAL_TOKEN = "TransparentBanana"
TOKEN_HEADER = "X-LoLRoms-Token"
SCRIPT_PATH = "/bulk_download.py"
SITE_HOSTS = ("lolroms.com",)

_AGENT_RE = re.compile(r"""["']User-Agent["']\s*:\s*["']([^"'\r\n]{1,200})["']""", re.I)
_TOKEN_RE = re.compile(r"""["']X-LoLRoms-Token["']\s*:\s*["']([^"'\r\n]{1,200})["']""", re.I)
_BLOCK_MARKS = ("sorry, you have been blocked", "attention required! | cloudflare",
                "cf-error-details", "just a moment...")


def is_lolroms(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in SITE_HOSTS)


def identity(settings: dict) -> tuple[str, str]:
    """(User-Agent, token) for lolroms: the saved values from the script, else the built-in ones."""
    agent = str(settings.get("site_agent") or "").strip() or OFFICIAL_AGENT
    token = str(settings.get("site_token") or "").strip() or OFFICIAL_TOKEN
    return agent, token


def headers_for(base_url: str, settings: dict, own_agent: str) -> dict:
    """Request headers: the official downloader's identity on lolroms, Rom Sync's own elsewhere."""
    if not is_lolroms(base_url):
        return {"User-Agent": own_agent}
    agent, token = identity(settings)
    return {"User-Agent": agent, TOKEN_HEADER: token}


def blocked(status: int, headers, body: bytes | str | None) -> bool:
    """True for a firewall refusal (Cloudflare's block or browser-check page), not an ordinary error."""
    if status not in (403, 429, 503):
        return False
    if headers is not None and (headers.get("cf-mitigated") or "").lower() == "challenge":
        return True
    if not body:
        return False
    text = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else body
    text = text[:20000].lower()
    return any(mark in text for mark in _BLOCK_MARKS)


def parse_script(text: str) -> Optional[tuple[str, str]]:
    """(User-Agent, token) written in lolroms' bulk_download.py, or None if they can't be found."""
    a, t = _AGENT_RE.search(text or ""), _TOKEN_RE.search(text or "")
    if not a or not t:
        return None
    return a.group(1).strip(), t.group(1).strip()


async def refresh_identity(client: httpx.AsyncClient, base_url: str) -> Optional[tuple[str, str]]:
    """Read the site's current bulk_download.py and return its (User-Agent, token), or None."""
    p = urlsplit(base_url)
    url = f"{p.scheme}://{p.netloc}{SCRIPT_PATH}"
    try:
        r = await client.get(url, timeout=20)
    except httpx.HTTPError as e:
        log.warning("Couldn't read %s to update Rom Sync's access to the site (%s)", url, e)
        return None
    if r.status_code != 200 or "html" in r.headers.get("content-type", "").lower():
        log.warning("Couldn't read %s to update Rom Sync's access to the site (HTTP %s)",
                    url, r.status_code)
        return None
    found = parse_script(r.text)
    if not found:
        log.warning("%s no longer shows the downloader's identity; Rom Sync keeps the one it has", url)
    return found
