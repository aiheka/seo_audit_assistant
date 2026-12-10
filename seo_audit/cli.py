"""Command line interface:  python -m seo_audit.cli https://example.com --format markdown"""
from __future__ import annotations

import argparse
import json
import sys

from .audit import run_audit
from .config import AuditConfig
from .crawler import CrawlError
from .report import to_markdown, to_text
from .urls import InvalidURL, clean_user_url


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Audit a website's SEO.")
    ap.add_argument("url")
    ap.add_argument("--max-pages", type=int, default=20)
    ap.add_argument("--format", choices=["text", "json", "markdown"], default="text")
    ap.add_argument("--no-llm", action="store_true", help="skip the LLM; use the rule-based action list")
    ap.add_argument("--out", help="write output to this file instead of the screen")
    args = ap.parse_args(argv)

    cfg = AuditConfig.from_env()
    if not 1 <= args.max_pages <= cfg.hard_max_pages:
        print(f"--max-pages must be between 1 and {cfg.hard_max_pages}", file=sys.stderr)
        return 2
    cfg.max_pages = args.max_pages
    try:
        url = clean_user_url(args.url, cfg.allow_private)
        audit = run_audit(url, cfg, use_llm=not args.no_llm)
    except (InvalidURL, CrawlError) as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 1
    text = {"json": lambda a: json.dumps(a, indent=2), "markdown": to_markdown, "text": to_text}[args.format](audit)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"Wrote {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
