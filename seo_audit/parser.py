"""Extract SEO-relevant facts from one HTML page."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from .urls import normalize, resolve_link


@dataclass
class JsonLdBlock:
    valid: bool
    types: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class PageData:
    url: str
    title: str | None = None
    meta_description: str | None = None
    headings: list[tuple[int, str]] = field(default_factory=list)
    links: list[str] = field(default_factory=list)          # absolute http(s) hrefs, de-duplicated
    robots_directives: list[str] = field(default_factory=list)   # from <meta name=robots|googlebot>
    x_robots_tag: str = ""
    canonical: str | None = None
    canonical_count: int = 0
    jsonld: list[JsonLdBlock] = field(default_factory=list)


def _text(value) -> str:
    return " ".join((value or "").split())


def _collect_types(node, out: list[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _collect_types(item, out)
    elif isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str) and t.strip():
            out.append(t.strip())
        elif isinstance(t, list):
            out.extend(x.strip() for x in t if isinstance(x, str) and x.strip())
        for key, value in node.items():
            if key == "@graph" or isinstance(value, (dict, list)):
                _collect_types(value, out)


def parse_page(body: bytes, url: str, headers: dict | None = None) -> PageData:
    soup = BeautifulSoup(body, "html.parser")
    page = PageData(url=url)
    headers = headers or {}
    page.x_robots_tag = headers.get("x-robots-tag", "").lower()

    # <title>: the first one that is not an SVG <title> (those appear inside inline icons)
    titles = [t for t in soup.find_all("title") if t.find_parent("svg") is None]
    if titles:
        page.title = _text(titles[0].get_text())

    for meta in soup.find_all("meta"):
        name = (meta.get("name") or "").strip().lower()
        content = meta.get("content")
        if name == "description" and page.meta_description is None:
            page.meta_description = _text(content)
        elif name in ("robots", "googlebot", "bingbot") and content:
            page.robots_directives += [d.strip().lower() for d in content.split(",") if d.strip()]

    for tag in soup.find_all(re.compile(r"^h[1-6]$")):
        page.headings.append((int(tag.name[1]), _text(tag.get_text())))

    base = url
    base_tag = soup.find("base", href=True)
    if base_tag:
        base = resolve_link(url, base_tag["href"]) or url
    seen = set()
    for a in soup.find_all("a", href=True):
        link = resolve_link(base, a["href"])
        if link and link not in seen:
            seen.add(link)
            page.links.append(link)

    canon = [l for l in soup.find_all("link", href=True)
             if "canonical" in [r.lower() for r in (l.get("rel") or [])]]
    page.canonical_count = len(canon)
    if canon:
        href = canon[0]["href"].strip()
        page.canonical = resolve_link(base, href) if href else ""

    for script in soup.find_all("script", type=lambda t: t and t.strip().lower() == "application/ld+json"):
        raw = (script.string or script.get_text() or "").strip()
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            page.jsonld.append(JsonLdBlock(False, error="invalid JSON"))
            continue
        types: list[str] = []
        _collect_types(data, types)
        if types:
            page.jsonld.append(JsonLdBlock(True, types=types))
        else:
            page.jsonld.append(JsonLdBlock(False, error="no @type found"))
    return page
