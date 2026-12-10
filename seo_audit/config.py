"""All tunable settings in one place (thresholds, weights, limits)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

USER_AGENT = "SEOAuditBot/1.0 (+educational SEO audit; respects robots.txt)"
ROBOTS_TOKEN = "SEOAuditBot"

# Pass rules fixed by the brief.
TITLE_RANGE = (30, 60)
META_RANGE = (70, 160)

# How much each metric contributes to the overall score (sums to 100).
WEIGHTS = {
    "indexability": 25,   # if a page cannot be indexed, nothing else about it matters
    "title_meta": 25,     # the search-result snippet: drives rankings and click-through
    "broken_links": 20,   # wasted crawl budget, bad user experience
    "headings": 15,       # content structure for search engines, screen readers and AI parsers
    "structured_data": 15,  # machine-readable facts: rich results and AI answer engines
}

# A metric "passes" when at least this % of pages (or links) are fine.
PASS_THRESHOLD = {
    "indexability": 90.0,
    "title_meta": 90.0,
    "headings": 90.0,
    "structured_data": 50.0,   # not every page type (legal, login) needs schema
    "broken_links": 100.0,     # brief: zero broken links
}
WARN_THRESHOLD = 60.0          # below pass but at/above this -> "warn", else "fail"


@dataclass
class AuditConfig:
    max_pages: int = 20
    hard_max_pages: int = 50
    max_link_checks: int = 150
    time_budget_s: float = 75.0
    connect_timeout: float = 5.0
    read_timeout: float = 10.0
    max_body_bytes: int = 2_000_000
    max_redirects: int = 5
    retries: int = 1
    crawl_delay_s: float = 0.1
    link_workers: int = 6
    respect_robots: bool = True
    allow_private: bool = False     # tests / local demo only: allow localhost targets
    user_agent: str = USER_AGENT

    @classmethod
    def from_env(cls) -> "AuditConfig":
        return cls(allow_private=os.environ.get("SEO_ALLOW_PRIVATE") == "1")


@dataclass
class LLMConfig:
    provider: str = ""        # "anthropic" | "openai" (any OpenAI-compatible API) | "" (none)
    api_key: str = ""
    base_url: str = ""
    model: str = ""
    timeout: float = 30.0
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "LLMConfig":
        env = os.environ.get
        provider = (env("LLM_PROVIDER") or "").lower()
        if not provider:
            if env("ANTHROPIC_API_KEY"):
                provider = "anthropic"
            elif env("LLM_API_KEY") and env("LLM_BASE_URL"):
                provider = "openai"
        if provider == "anthropic":
            return cls("anthropic", env("ANTHROPIC_API_KEY", ""), "https://api.anthropic.com",
                       env("LLM_MODEL", "claude-haiku-5-5"))
        if provider == "openai":
            return cls("openai", env("LLM_API_KEY", ""), env("LLM_BASE_URL", ""),
                       env("LLM_MODEL", ""))
        return cls()

    @property
    def configured(self) -> bool:
        return bool(self.provider and self.api_key if self.provider == "anthropic"
                    else self.provider == "openai" and self.base_url and self.model)
