"""URL validation, normalisation and SSRF protection."""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit

SKIP_PREFIXES = ("mailto:", "tel:", "javascript:", "data:", "sms:", "ftp:", "file:", "blob:", "whatsapp:")
NON_HTML_EXT = {
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico", ".zip", ".gz", ".mp4", ".mp3",
    ".css", ".js", ".json", ".xml", ".txt", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".woff", ".woff2",
}
_HOST_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$")


class InvalidURL(ValueError):
    """The user-supplied URL cannot be audited. `.code` is a stable API error code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_user_url(raw, allow_private: bool = False) -> str:
    """Validate what the user typed and return a normalised absolute http(s) URL."""
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidURL("invalid_url", "Please enter a website URL, e.g. https://example.com")
    text = raw.strip()
    if len(text) > 2048:
        raise InvalidURL("invalid_url", "That URL is too long (max 2048 characters).")
    if re.search(r"\s", text):
        raise InvalidURL("invalid_url", "A URL cannot contain spaces.")
    if "://" not in text:
        if re.match(r"^[a-z][a-z0-9+.-]*:", text, re.I) and not re.match(r"^[^/]+:\d+(/|$)", text):
            raise InvalidURL("invalid_url", "Only http:// and https:// URLs can be audited.")
        text = "https://" + text                     # assumption: bare domains mean https
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise InvalidURL("invalid_url", "That does not look like a valid URL.")
    if parts.scheme not in ("http", "https"):
        raise InvalidURL("invalid_url", "Only http:// and https:// URLs can be audited.")
    if parts.username or parts.password:
        raise InvalidURL("invalid_url", "URLs containing a username or password are not accepted.")
    host = (parts.hostname or "").lower()
    if not host:
        raise InvalidURL("invalid_url", "The URL has no website address.")
    is_ip = _is_ip(host)
    if not is_ip and not _HOST_RE.match(host):
        raise InvalidURL("invalid_url", "That does not look like a valid website address.")
    if not is_ip and "." not in host and not (allow_private and host == "localhost"):
        raise InvalidURL("invalid_url", "That does not look like a valid website address (e.g. example.com).")
    if port is not None and not 1 <= port <= 65535:
        raise InvalidURL("invalid_url", "Invalid port number.")
    return normalize(text)


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def normalize(url: str) -> str:
    """Lower-case scheme/host, drop fragment and default port, ensure a path."""
    url, _ = urldefrag(url.strip())
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    if ":" in host:                                   # IPv6 literal
        host = f"[{host}]"
    default = {"http": 80, "https": 443}.get(p.scheme)
    netloc = host if (p.port is None or p.port == default) else f"{host}:{p.port}"
    return urlunsplit((p.scheme.lower(), netloc, p.path or "/", p.query, ""))


def dedupe_key(url: str) -> str:
    """Two URLs with the same key are treated as the same page (/about == /about/)."""
    p = urlsplit(normalize(url))
    path = p.path.rstrip("/") or "/"
    return urlunsplit((p.scheme, p.netloc, path, p.query, ""))


def site_host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def same_site(url: str, base_host: str) -> bool:
    """Same site = same host ignoring a leading www. Other subdomains count as external."""
    return site_host(url) == base_host


def resolve_link(base: str, href: str):
    """Return an absolute http(s) URL for an <a href>, or None if it is not a web link."""
    href = (href or "").strip()
    if not href or href.startswith("#") or href.lower().startswith(SKIP_PREFIXES):
        return None
    try:
        absolute = urljoin(base, href)
        if urlsplit(absolute).scheme not in ("http", "https"):
            return None
        return normalize(absolute)
    except ValueError:
        return None


def looks_like_html_path(url: str) -> bool:
    path = urlsplit(url).path.lower()
    dot = path.rfind(".")
    return dot < path.rfind("/") or path[dot:] not in NON_HTML_EXT


def host_is_public(host: str) -> bool:
    """True only if every address the host resolves to is a public internet address."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return True          # unresolvable: let the fetch fail with a proper DNS error
    for info in infos:
        try:
            if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
                return False
        except ValueError:
            return False
    return True
