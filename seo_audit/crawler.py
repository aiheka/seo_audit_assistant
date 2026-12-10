"""Breadth-first, same-site crawler that also checks every internal link it discovers."""
from __future__ import annotations

import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .config import AuditConfig
from .fetcher import Fetcher, Robots
from .parser import PageData, parse_page
from .urls import dedupe_key, looks_like_html_path, same_site, site_host


class CrawlError(Exception):
    """The audit cannot start (site unreachable, blocked, not HTML...). `.code` is an API error code."""

    def __init__(self, code: str, message: str, status: int = 502):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


@dataclass
class CrawledPage:
    url: str                    # final URL after redirects
    requested_url: str
    data: PageData
    status: int
    redirected: bool
    response_time: float


@dataclass
class LinkResult:
    url: str
    status: int | None = None
    error: str | None = None
    found_on: list[str] = field(default_factory=list)
    checked: bool = False
    skipped_reason: str | None = None

    @property
    def broken(self) -> bool:
        return self.checked and (self.error is not None or (self.status or 0) >= 400)


@dataclass
class CrawlResult:
    start_url: str
    final_url: str
    host: str
    pages: list[CrawledPage] = field(default_factory=list)
    links: dict[str, LinkResult] = field(default_factory=dict)
    skipped_robots: list[str] = field(default_factory=list)
    not_crawled: int = 0
    links_unchecked: int = 0
    truncated: bool = False
    truncated_reason: str | None = None
    notes: list[str] = field(default_factory=list)
    duration: float = 0.0


_ERROR_TEXT = {
    "dns": "The website address could not be found (DNS lookup failed). Check the spelling.",
    "timeout": "The website took too long to respond.",
    "connection": "Could not connect to the website.",
    "ssl": "The website's HTTPS certificate is invalid or could not be verified.",
    "blocked": "That address points to a private or internal network, which cannot be audited.",
    "redirects": "The website redirects too many times (possible redirect loop).",
    "too_large": "The page is larger than the 2 MB limit.",
}


def crawl(start_url: str, cfg: AuditConfig, fetcher: Fetcher | None = None) -> CrawlResult:
    started = time.monotonic()
    own_fetcher = fetcher is None
    fetcher = fetcher or Fetcher(cfg)
    try:
        return _crawl(start_url, cfg, fetcher, started)
    finally:
        if own_fetcher:
            fetcher.close()


def _origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def _crawl(start_url: str, cfg: AuditConfig, fetcher: Fetcher, started: float) -> CrawlResult:
    robots_cache: dict[str, Robots] = {}

    def robots_for(url: str) -> Robots:
        origin = _origin(url)
        if origin not in robots_cache:
            robots_cache[origin] = Robots(fetcher, origin, cfg.respect_robots)
        return robots_cache[origin]

    if not robots_for(start_url).allowed(start_url):
        raise CrawlError("robots_blocked", "This website's robots.txt does not allow crawling that URL, "
                         "so it was not audited.", 422)
    first = fetcher.get(start_url)
    if first.error:
        raise CrawlError("blocked_url" if first.error == "blocked" else "site_unreachable",
                         _ERROR_TEXT.get(first.error, "The website could not be fetched."),
                         422 if first.error == "blocked" else 502)
    if first.status >= 400:
        raise CrawlError("site_http_error", f"The website answered with HTTP {first.status} for that URL.", 502)
    if not first.is_html or first.body is None:
        raise CrawlError("not_html", "That URL does not return an HTML page "
                         f"(content type: {first.content_type or 'unknown'}).", 422)

    host = site_host(first.final_url)
    result = CrawlResult(start_url=start_url, final_url=first.final_url, host=host)
    if not robots_for(first.final_url).allowed(first.final_url):
        raise CrawlError("robots_blocked", "This website's robots.txt does not allow crawling that URL, "
                         "so it was not audited.", 422)
    for r in robots_cache.values():
        if r.note:
            result.notes.append(r.note)

    inbound: dict[str, list[str]] = {}          # dedupe_key -> pages linking to it
    first_url: dict[str, str] = {}              # dedupe_key -> first URL spelling seen
    statuses: dict[str, tuple[int | None, str | None]] = {}   # known from the crawl itself
    visited: set[str] = set()
    queue: deque[str] = deque()

    def register_links(page: PageData, page_url: str) -> None:
        for link in page.links:
            if not same_site(link, host):
                continue
            key = dedupe_key(link)
            if key == dedupe_key(page_url):
                continue                                 # self-link
            sources = inbound.setdefault(key, [])
            first_url.setdefault(key, link)
            if page_url not in sources:
                sources.append(page_url)
            if key not in visited and looks_like_html_path(link) and robots_for(link).allowed(link):
                visited.add(key)
                queue.append(link)
            elif key not in visited and not robots_for(link).allowed(link):
                visited.add(key)
                result.skipped_robots.append(link)

    def add_page(res, requested: str) -> None:
        data = parse_page(res.body, res.final_url, res.headers)
        result.pages.append(CrawledPage(res.final_url, requested, data, res.status,
                                        bool(res.redirects), res.elapsed))
        statuses[dedupe_key(res.final_url)] = (res.status, None)
        statuses[dedupe_key(requested)] = (res.status, None)
        register_links(data, res.final_url)

    visited.add(dedupe_key(first.final_url))
    visited.add(dedupe_key(start_url))
    add_page(first, start_url)

    while queue:
        if len(result.pages) >= cfg.max_pages:
            result.truncated, result.truncated_reason = True, "page_limit"
            break
        if time.monotonic() - started > cfg.time_budget_s:
            result.truncated, result.truncated_reason = True, "time_budget"
            break
        url = queue.popleft()
        time.sleep(cfg.crawl_delay_s)
        res = fetcher.get(url)
        key = dedupe_key(url)
        if res.error == "too_large":                     # page exists but is over the size cap: not broken
            statuses[key] = (res.status, None)
            result.notes.append(f"Skipped auditing an oversized page (over 2 MB): {url}")
            continue
        if res.error:
            statuses[key] = (None, res.error)
            continue
        statuses[key] = (res.status, None)
        if res.status >= 400 or not res.is_html or res.body is None:
            continue                                     # recorded as a link result, not audited
        final_key = dedupe_key(res.final_url)
        if not same_site(res.final_url, host) or any(dedupe_key(p.url) == final_key for p in result.pages):
            continue                                     # redirected off-site or to an already-audited page
        add_page(res, url)
        visited.add(final_key)

    result.not_crawled = len(queue)

    # ---- check every discovered internal link that the crawl did not already fetch ----------
    for key, sources in inbound.items():
        link = LinkResult(url=first_url[key], found_on=sources)
        if key in statuses:
            link.status, link.error = statuses[key]
            link.checked = True
        result.links[key] = link

    pending = [l for l in result.links.values() if not l.checked
               and l.url not in result.skipped_robots]
    for l in result.links.values():
        if l.url in result.skipped_robots:
            l.skipped_reason = "blocked by robots.txt"
    to_check, over = pending[:cfg.max_link_checks], pending[cfg.max_link_checks:]
    result.links_unchecked = len(over)

    def check(l: LinkResult) -> None:
        if time.monotonic() - started > cfg.time_budget_s + 20:
            return                                       # leave unchecked: hard stop
        res = fetcher.check_status(l.url)
        l.status, l.error, l.checked = res.status, res.error, True

    with ThreadPoolExecutor(max_workers=cfg.link_workers) as pool:
        list(pool.map(check, to_check))
    unchecked_now = [l for l in to_check if not l.checked]
    result.links_unchecked += len(unchecked_now)
    if result.links_unchecked:
        result.truncated = True
        result.truncated_reason = result.truncated_reason or "link_check_limit"
    result.duration = round(time.monotonic() - started, 2)
    return result
