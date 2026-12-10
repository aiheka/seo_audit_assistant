"""The five SEO metrics and the overall score. Everything here is plain deterministic code:
no LLM is involved in any value, status or score."""
from __future__ import annotations

from collections import Counter
from urllib.parse import urlsplit

from .config import META_RANGE, PASS_THRESHOLD, TITLE_RANGE, WARN_THRESHOLD, WEIGHTS
from .crawler import CrawlResult
from .urls import dedupe_key, site_host

MAX_DETAIL_LINKS = 25        # found_on pages listed per broken link


def _pct(good: int, total: int) -> float:
    return round(100.0 * good / total, 1) if total else 100.0


def _status(key: str, score: float) -> str:
    if score >= PASS_THRESHOLD[key]:
        return "pass"
    return "warn" if score >= WARN_THRESHOLD else "fail"


def _base(key, name, mandatory, score, summary, why, how, rule, stats, issue_counts, details) -> dict:
    return {
        "key": key, "name": name, "mandatory": mandatory,
        "score": score, "status": _status(key, score), "weight": WEIGHTS[key],
        "summary": summary, "why_it_matters": why, "how_measured": how, "good_vs_bad": rule,
        "stats": stats, "issue_counts": dict(issue_counts), "details": details,
    }


# --------------------------------------------------------------------------------------------
def title_meta(crawl: CrawlResult) -> dict:
    rows, issues, titles = [], Counter(), Counter()
    for cp in crawl.pages:
        d = cp.data
        title, desc = d.title or "", d.meta_description or ""
        found = []
        if not title:
            found.append("title_missing")
        elif len(title) < TITLE_RANGE[0]:
            found.append("title_too_short")
        elif len(title) > TITLE_RANGE[1]:
            found.append("title_too_long")
        if not desc:
            found.append("meta_description_missing")
        elif len(desc) < META_RANGE[0]:
            found.append("meta_description_too_short")
        elif len(desc) > META_RANGE[1]:
            found.append("meta_description_too_long")
        issues.update(found)
        if title:
            titles[title.lower()] += 1
        rows.append({"url": cp.url, "title": title or None, "title_length": len(title),
                     "meta_description": desc or None, "meta_description_length": len(desc),
                     "passed": not found, "issues": found})
    passed = sum(r["passed"] for r in rows)
    duplicates = sum(c for c in titles.values() if c > 1)
    score = _pct(passed, len(rows))
    return _base(
        "title_meta", "Title tags & meta descriptions", True, score,
        f"{passed} of {len(rows)} pages have a title (30-60 chars) and meta description (70-160 chars).",
        "The title and description are the headline and blurb people see in Google results. "
        "Missing or badly sized ones get rewritten or truncated by search engines, which lowers click-through.",
        f"For every crawled page: read the <title> and <meta name=description>, count characters "
        f"(whitespace collapsed). A page passes only if the title is {TITLE_RANGE[0]}-{TITLE_RANGE[1]} "
        f"characters AND the description is {META_RANGE[0]}-{META_RANGE[1]} characters. Score = % of pages passing.",
        f"Good: both present and within range. Bad: missing, too short or too long. "
        f"Metric passes at {PASS_THRESHOLD['title_meta']:.0f}% of pages.",
        {"pages_audited": len(rows), "pages_passing": passed, "pages_sharing_a_title_with_another_page": duplicates},
        issues, rows)


def broken_links(crawl: CrawlResult) -> dict:
    checked = [l for l in crawl.links.values() if l.checked]
    broken = [l for l in checked if l.broken]
    rows = []
    for l in sorted(broken, key=lambda x: (-len(x.found_on), x.url)):
        rows.append({"broken_url": l.url, "status": l.status,
                     "error": l.error, "found_on": l.found_on[:MAX_DETAIL_LINKS],
                     "found_on_count": len(l.found_on)})
    issues = Counter()
    for l in broken:
        issues["unreachable" if l.error else ("server_error_5xx" if (l.status or 0) >= 500 else "client_error_4xx")] += 1
    score = _pct(len(checked) - len(broken), len(checked))
    stats = {"internal_links_checked": len(checked), "broken_links": len(broken),
             "links_not_checked": crawl.links_unchecked,
             "links_skipped_robots": sum(1 for l in crawl.links.values() if l.skipped_reason)}
    summary = (f"{len(broken)} broken internal link(s) out of {len(checked)} checked." if broken
               else f"No broken internal links found ({len(checked)} checked).")
    if not checked:
        summary = "No internal links were found to check."
    return _base(
        "broken_links", "Broken internal links", True, score, summary,
        "Broken links send visitors and search crawlers to error pages. That wastes crawl budget, "
        "hurts trust and conversions, and leaks the link value pointing at those pages.",
        "Every internal link (<a href> on the same site) found on crawled pages is requested once "
        "(HEAD, confirmed with GET). HTTP 4xx/5xx, timeouts and connection failures count as broken. "
        "Score = % of checked links that work.",
        "Good: zero broken links (the metric passes only at 0). Bad: any link answering 4xx/5xx or unreachable.",
        stats, issues, rows)


def headings(crawl: CrawlResult) -> dict:
    rows, issues = [], Counter()
    for cp in crawl.pages:
        hs = cp.data.headings
        h1s = [t for lvl, t in hs if lvl == 1]
        found = []
        if not h1s:
            found.append("h1_missing")
        elif len(h1s) > 1:
            found.append("h1_multiple")
        if h1s and not any(h1s):
            found.append("h1_empty")
        prev = None
        for lvl, _ in hs:
            if prev is not None and lvl > prev + 1:
                found.append("heading_level_skipped")
                break
            prev = lvl
        issues.update(found)
        rows.append({"url": cp.url, "h1": h1s[0] if h1s else None, "h1_count": len(h1s),
                     "heading_count": len(hs), "passed": not found, "issues": found})
    passed = sum(r["passed"] for r in rows)
    return _base(
        "headings", "Heading structure (H1 & hierarchy)", False, _pct(passed, len(rows)),
        f"{passed} of {len(rows)} pages have exactly one H1 and a clean heading hierarchy.",
        "Headings tell search engines, screen readers and AI answer engines what a page is about and how "
        "its sections nest. A single clear H1 is the strongest on-page topic signal; AI systems also "
        "split pages into answer-sized chunks along headings.",
        "For each page, list h1-h6 in document order. A page passes if it has exactly one non-empty H1 "
        "and never jumps down more than one level (e.g. H1 straight to H3). Score = % of pages passing.",
        f"Good: one H1, no skipped levels. Bad: no H1, several H1s, empty H1 or skipped levels. "
        f"Passes at {PASS_THRESHOLD['headings']:.0f}% of pages.",
        {"pages_audited": len(rows), "pages_passing": passed}, issues, rows)


def structured_data(crawl: CrawlResult) -> dict:
    rows, issues, types = [], Counter(), Counter()
    home_types: list[str] = []
    for i, cp in enumerate(crawl.pages):
        blocks = cp.data.jsonld
        valid = [b for b in blocks if b.valid]
        invalid = [b for b in blocks if not b.valid]
        found = []
        if not blocks:
            found.append("no_structured_data")
        if invalid:
            found.append("invalid_json_ld")
        page_types = sorted({t for b in valid for t in b.types})
        types.update(page_types)
        if i == 0:
            home_types = page_types
        issues.update(found)
        rows.append({"url": cp.url, "valid_blocks": len(valid), "invalid_blocks": len(invalid),
                     "types": page_types, "passed": bool(valid) and not invalid, "issues": found})
    passed = sum(r["passed"] for r in rows)
    return _base(
        "structured_data", "Structured data (JSON-LD / schema.org)", False, _pct(passed, len(rows)),
        f"{passed} of {len(rows)} pages have valid JSON-LD structured data.",
        "Structured data states facts in a machine-readable way (what the company is, what the product "
        "costs, FAQs). It unlocks rich results in Google and is one of the clearest signals AI search "
        "tools such as Google AI Overviews, ChatGPT and Perplexity can read without guessing.",
        "Each page's <script type=application/ld+json> blocks are parsed. A block is valid if it is "
        "well-formed JSON and declares at least one schema.org @type. A page passes with at least one "
        "valid block and no broken blocks. Microdata/RDFa are not counted. Score = % of pages passing.",
        f"Good: valid JSON-LD (e.g. Organization, Product, Article, FAQPage). Bad: none, or malformed. "
        f"Passes at {PASS_THRESHOLD['structured_data']:.0f}% of pages because not every page type needs it.",
        {"pages_audited": len(rows), "pages_passing": passed,
         "schema_types_found": dict(types.most_common(15)), "homepage_types": home_types},
        issues, rows)


def _noindex(page) -> bool:
    directives = set(page.robots_directives)
    header = {d.strip() for d in page.x_robots_tag.replace(";", ",").split(",")}
    return bool({"noindex", "none"} & directives) or bool({"noindex", "none"} & header) \
        or any(h.startswith("noindex") for h in header)


def indexability(crawl: CrawlResult) -> dict:
    rows, issues = [], Counter()
    for cp in crawl.pages:
        d = cp.data
        found, note = [], None
        if _noindex(d):
            found.append("noindex")
        canon = d.canonical
        if d.canonical_count == 0:
            found.append("canonical_missing")
        elif not canon:
            found.append("canonical_invalid")
        elif dedupe_key(canon) == dedupe_key(cp.url):
            pass
        elif site_host(canon) == crawl.host:
            note = f"canonical points to another page on this site: {canon}"   # intentional consolidation
        else:
            found.append("canonical_other_domain")
        if d.canonical_count > 1:
            found.append("canonical_multiple")
        issues.update(found)
        rows.append({"url": cp.url, "canonical": canon, "canonical_count": d.canonical_count,
                     "noindex": "noindex" in found, "note": note, "passed": not found, "issues": found})
    passed = sum(r["passed"] for r in rows)
    blocked = crawl.skipped_robots
    return _base(
        "indexability", "Indexability & canonical tags", False, _pct(passed, len(rows)),
        f"{passed} of {len(rows)} pages can be indexed and declare a valid canonical URL.",
        "A page that search engines are told not to index (noindex) can never rank, and a missing or wrong "
        "canonical tag lets duplicate URLs split ranking signals. An accidental noindex is one of the "
        "costliest SEO mistakes.",
        "For each page: look for noindex in <meta name=robots|googlebot> and in the X-Robots-Tag header, and "
        "read <link rel=canonical>. A page passes if it is not noindex and has exactly one canonical that "
        "points to itself or to another page on the same site. Score = % of pages passing. "
        "URLs blocked by robots.txt are listed but not audited.",
        f"Good: indexable with a self-referencing canonical. Bad: noindex, no canonical, canonical to another "
        f"domain, or several canonicals. Passes at {PASS_THRESHOLD['indexability']:.0f}% of pages.",
        {"pages_audited": len(rows), "pages_passing": passed, "urls_blocked_by_robots_txt": len(blocked),
         "blocked_examples": blocked[:10]}, issues, rows)


# --------------------------------------------------------------------------------------------
def grade(score: float) -> str:
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F"


def compute_all(crawl: CrawlResult) -> dict:
    metrics = [title_meta(crawl), broken_links(crawl), headings(crawl),
               structured_data(crawl), indexability(crawl)]
    total_w = sum(m["weight"] for m in metrics)
    overall = round(sum(m["score"] * m["weight"] for m in metrics) / total_w)
    return {
        "overall": {"score": overall, "grade": grade(overall),
                    "weights": {m["key"]: m["weight"] for m in metrics},
                    "formula": "weighted average of the five metric scores (0-100)"},
        "metrics": {m["key"]: m for m in metrics},
    }
