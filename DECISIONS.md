# Decisions

## Assumptions (and why)
- **Scope of "crawl a site":** breadth-first from the entered URL, same site only, default 20 / max 50 pages. A full crawl is slow and unbounded; the cap keeps an audit under about a minute. `www` and the bare domain are one site; other subdomains are external.
- **Per-page rules become site scores:** the brief gives pass rules per page, so a metric's score = % of audited pages that pass. A metric "passes" at 90% of pages (structured data 50%, because legal or login pages rarely need schema; broken links 100%, the brief says zero).
- **Overall score:** not defined in the brief, so a weighted average of the five scores: indexability 25, title/meta 25, broken links 20, headings 15, structured data 15. Reasoning: a page that cannot be indexed or has a poor snippet loses the most traffic.
- **Broken link** = final HTTP status 4xx/5xx after redirects, or a timeout/connection failure. Checked with HEAD, confirmed with GET (many servers answer HEAD wrongly). One retry on timeouts/5xx to avoid false alarms. Links to non-HTML files are checked but not audited.
- **Respect robots.txt** (the brief is silent). Blocked URLs are not fetched and are listed, not scored.
- **Bare domains mean https://.** Credentials in URLs, non-http schemes and private/internal addresses are rejected (SSRF protection).
- **Canonical pointing to another page on the same site passes** (intentional consolidation). A missing canonical, a different domain, several canonicals, or noindex fails.
- **LLM isolation:** the LLM receives only counts and issue codes, never titles, URLs or page text, because page text is untrusted and could contain prompt injection. Its output is validated; invalid output falls back to rules.
- Title/meta lengths count characters after collapsing whitespace. Duplicate titles are reported but do not affect the pass rule, which the brief defines by length only.

## Unclear or missing in the brief
- "Top 5 metrics" vs "overall score": no formula given -> weighted average above.
- "Each page" without saying which pages -> the audited sample; the report states how many pages were audited and whether the crawl was cut short.
- "Internal link" undefined -> same site as above; fragments, mailto:, tel:, javascript: ignored.
- No time/size limits given -> 75 s budget, 2 MB per page, a synchronous API (simple, within 5 minutes of demo time).
- JavaScript-rendered sites: not specified -> not supported, stated as a caveat in every report.

## Three choices I would most want to revisit
1. **The weights and pass thresholds.** They are reasoned judgement, not data. With ranking or traffic data I would calibrate them.
2. **Breadth-first sampling of N pages.** It favours pages near the homepage. Using the sitemap to sample page types (product, blog, docs) would be fairer, and the sync API should become a background job with progress.
3. **No JavaScript rendering.** Many modern product sites would be under-reported; a headless browser fallback would fix that at the cost of speed and complexity.
