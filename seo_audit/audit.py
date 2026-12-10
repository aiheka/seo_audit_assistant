"""Orchestrates crawl -> metrics -> action plan into one JSON-serialisable audit report."""
from __future__ import annotations

from datetime import datetime, timezone

from .config import AuditConfig, LLMConfig
from .crawler import crawl
from .llm import build_action_plan
from .metrics import compute_all

PAGE_SUMMARY_KEYS = ("url", "passed")


def run_audit(url: str, cfg: AuditConfig | None = None, use_llm: bool = True,
              llm_cfg: LLMConfig | None = None, llm_client=None) -> dict:
    cfg = cfg or AuditConfig()
    result = crawl(url, cfg)
    scored = compute_all(result)
    kwargs = {"client": llm_client} if llm_client else {}
    actions = build_action_plan(scored["metrics"], scored["overall"], use_llm, llm_cfg, **kwargs)

    caveats = list(result.notes)
    if result.truncated:
        reasons = {"page_limit": f"the {cfg.max_pages}-page limit was reached",
                   "time_budget": "the time budget ran out",
                   "link_check_limit": "some links were not checked"}
        caveats.append("Partial audit: " + reasons.get(result.truncated_reason, "limits were reached") +
                       f". {result.not_crawled} discovered page(s) were not audited; scores describe the "
                       f"{len(result.pages)} audited pages.")
    caveats.append("Pages are read as raw HTML; content that only appears after JavaScript runs is not seen.")

    return {
        "url": url,
        "final_url": result.final_url,
        "audited_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "crawl": {
            "pages_audited": len(result.pages), "max_pages": cfg.max_pages,
            "pages_discovered_not_audited": result.not_crawled,
            "internal_links_checked": sum(1 for l in result.links.values() if l.checked),
            "internal_links_not_checked": result.links_unchecked,
            "blocked_by_robots_txt": len(result.skipped_robots),
            "truncated": result.truncated, "truncated_reason": result.truncated_reason,
            "duration_seconds": result.duration,
        },
        "overall": scored["overall"],
        "metrics": scored["metrics"],
        "action_list": actions,
        "caveats": caveats,
    }
