"""Polite, safe HTTP fetching: redirects are followed manually so every hop is checked."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests

from .config import ROBOTS_TOKEN, AuditConfig
from .urls import host_is_public, normalize


@dataclass
class FetchResult:
    url: str
    final_url: str | None = None
    status: int | None = None
    headers: dict = field(default_factory=dict)      # lower-case keys
    body: bytes | None = None
    redirects: list[str] = field(default_factory=list)
    error: str | None = None                          # dns | timeout | connection | ssl | blocked | redirects | too_large
    elapsed: float = 0.0

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def is_html(self) -> bool:
        return self.content_type in ("text/html", "application/xhtml+xml")

    @property
    def ok(self) -> bool:
        return self.error is None and self.status is not None and self.status < 400


class Fetcher:
    def __init__(self, cfg: AuditConfig):
        self.cfg = cfg
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": cfg.user_agent, "Accept": "text/html,*/*;q=0.8"})

    def close(self):
        self.session.close()

    def get(self, url: str, method: str = "GET", want_body: bool = True, text_ok: bool = False) -> FetchResult:
        """Fetch with retry on transient failures (timeouts, connection errors, 5xx)."""
        result = self._once(url, method, want_body, text_ok)
        for _ in range(self.cfg.retries):
            transient = result.error in ("timeout", "connection") or (result.status or 0) >= 500
            if not transient:
                break
            time.sleep(0.3)
            result = self._once(url, method, want_body, text_ok)
        return result

    def _once(self, url: str, method: str, want_body: bool, text_ok: bool = False) -> FetchResult:
        res = FetchResult(url=url)
        started = time.monotonic()
        current = url
        try:
            for _ in range(self.cfg.max_redirects + 1):
                parts = urlsplit(current)
                if parts.scheme not in ("http", "https") or not parts.hostname:
                    res.error = "blocked"
                    return res
                if not self.cfg.allow_private and not host_is_public(parts.hostname):
                    res.error = "blocked"           # SSRF guard: private / loopback / link-local
                    return res
                try:
                    r = self.session.request(
                        method, current, allow_redirects=False, stream=True,
                        timeout=(self.cfg.connect_timeout, self.cfg.read_timeout))
                except requests.exceptions.Timeout:
                    res.error = "timeout"
                    return res
                except requests.exceptions.SSLError:
                    res.error = "ssl"
                    return res
                except requests.exceptions.ConnectionError as exc:
                    text = str(exc).lower()
                    dns = any(s in text for s in ("name or service not known", "getaddrinfo",
                                                   "nodename nor servname", "temporary failure in name",
                                                   "no address associated"))
                    res.error = "dns" if dns else "connection"
                    return res
                except requests.exceptions.RequestException:
                    res.error = "connection"
                    return res
                try:
                    location = r.headers.get("Location")
                    if r.status_code in (301, 302, 303, 307, 308) and location:
                        res.redirects.append(current)
                        current = normalize(urljoin(current, location))
                        continue
                    res.status = r.status_code
                    res.final_url = current
                    res.headers = {k.lower(): v for k, v in r.headers.items()}
                    readable = res.is_html or (text_ok and res.content_type.startswith("text/"))
                    if want_body and method == "GET" and readable and r.status_code < 400:
                        chunks, size = [], 0
                        for chunk in r.iter_content(65536):
                            size += len(chunk)
                            if size > self.cfg.max_body_bytes:
                                res.error = "too_large"
                                return res
                            chunks.append(chunk)
                        res.body = b"".join(chunks)
                    return res
                finally:
                    r.close()
            res.error = "redirects"
            return res
        finally:
            res.elapsed = round(time.monotonic() - started, 3)

    def check_status(self, url: str) -> FetchResult:
        """Status of a link target. HEAD first (cheap); anything >= 400 is confirmed with GET
        because many servers answer HEAD wrongly (405/403/404)."""
        head = self.get(url, method="HEAD", want_body=False)
        if head.error is None and (head.status or 0) < 400:
            return head
        return self.get(url, method="GET", want_body=False)


class Robots:
    """robots.txt for one origin. Missing / unreadable robots.txt means 'everything allowed'."""

    def __init__(self, fetcher: Fetcher, origin: str, enabled: bool = True):
        self.enabled = enabled
        self.parser = None
        self.note = None
        if not enabled:
            return
        res = fetcher.get(origin.rstrip("/") + "/robots.txt", text_ok=True)
        if res.status == 200 and res.body is not None:
            parser = RobotFileParser()
            parser.parse(res.body.decode("utf-8", "replace").splitlines()[:5000])
            self.parser = parser
        elif res.status is None or res.status >= 500:
            self.note = "robots.txt unavailable; treated as allow-all"

    def allowed(self, url: str) -> bool:
        if not self.enabled or self.parser is None:
            return True
        return self.parser.can_fetch(ROBOTS_TOKEN, url)
