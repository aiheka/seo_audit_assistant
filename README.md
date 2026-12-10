# SEO Audit Assistant

Enter a website URL. The app crawls the site, measures **five SEO metrics**, computes an **overall SEO score**,
and produces a **prioritised action list** a marketer can act on this week.
Every metric value and the score come from the crawler. An LLM only writes the action list, and it never sees page content.

| # | Metric | Required by brief? | Weight |
|---|---|---|---|
| 1 | Title tags & meta descriptions (lengths 30-60 / 70-160) | yes | 25 |
| 2 | Broken internal links (4xx / 5xx, with the page each was found on) | yes | 20 |
| 3 | Indexability & canonical tags | my choice | 25 |
| 4 | Heading structure (one H1, no skipped levels) | my choice | 15 |
| 5 | Structured data (JSON-LD / schema.org), a signal for AI search | my choice | 15 |

Why each matters, exactly how it is measured, and what counts as good or bad is shown in the UI under every metric,
in the JSON (`why_it_matters`, `how_measured`, `good_vs_bad`) and in `DECISIONS.md`.

## Setup (Python 3.10+)

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows PowerShell      (macOS/Linux: source .venv/bin/activate)
python -m pip install -r requirements.txt
```

## Run the web app

```bash
python -m seo_audit               # open http://127.0.0.1:5000
```

Type a URL, choose how many pages to audit (10-50), click **Run audit**. An audit usually takes 20-60 seconds.

## Run from the command line

```bash
python -m seo_audit.cli https://example.com                      # short summary
python -m seo_audit.cli https://example.com --format markdown --out report.md
python -m seo_audit.cli https://example.com --format json --max-pages 30
python -m seo_audit.cli https://example.com --no-llm             # rule-based action list
```

## API

`POST /api/audit` with `{"url": "https://example.com", "max_pages": 20, "use_llm": true}`
(`max_pages` 1-50 and `use_llm` are optional).

```bash
curl -X POST http://127.0.0.1:5000/api/audit -H "Content-Type: application/json" -d '{"url":"example.com"}'
```

Response (abridged): `overall {score, grade, weights}`, `metrics {title_meta, broken_links, headings, structured_data, indexability}`
(each with `score`, `status` pass/warn/fail, `summary`, `why_it_matters`, `how_measured`, `good_vs_bad`, `stats`, `issue_counts`,
`details`), `action_list {source: "llm"|"rules", items[]}`, `crawl {...}`, `caveats[]`.

Errors are always `{"error": {"code", "message"}}`:

| HTTP | code | when |
|---|---|---|
| 400 | `invalid_request`, `missing_url`, `invalid_url`, `invalid_max_pages`, `invalid_use_llm` | bad input |
| 422 | `blocked_url` | address is private/internal (SSRF protection) |
| 422 | `robots_blocked`, `not_html` | site forbids crawling that URL / it is not a web page |
| 429 | `busy` | two audits already running |
| 502 | `site_unreachable`, `site_http_error` | DNS/connection/TLS failure, or the start URL returns 4xx/5xx |
| 500 | `internal_error` | unexpected failure (details only in server logs) |

## AI action list (optional)

Without any key the app still works and returns a deterministic rule-based list (`source: "rules"`). To use an LLM set
environment variables before starting the app (any provider with an OpenAI-compatible API works, including free tiers):

```powershell
# Anthropic
$env:ANTHROPIC_API_KEY="sk-ant-..."                       # optional: $env:LLM_MODEL="claude-haiku-5-5"

# Groq / Gemini / Ollama (OpenAI-compatible)
$env:LLM_PROVIDER="openai"
$env:LLM_BASE_URL="https://api.groq.com/openai/v1"        # Gemini: https://generativelanguage.googleapis.com/v1beta/openai
                                                          # Ollama: http://localhost:11434/v1
$env:LLM_API_KEY="..."                                    # not needed for Ollama
$env:LLM_MODEL="<a current model name from your provider>"
```

## Tests

```bash
python -m unittest discover -s tests -v        # 54 tests, no internet needed
```

Tests start a small deliberately-imperfect website on localhost (`tests/site.py`) and cover: boundary lengths (29/30/60/61
and 69/70/160/161), exact scores on a known site, broken links and the pages they are on, robots.txt, redirects, HEAD-405
fallback, page limits, oversized pages, unreachable/404/non-HTML start URLs, SSRF blocking, API validation errors,
LLM garbage/failure fallback, and "the LLM cannot change any score".
Practise offline: `set SEO_ALLOW_PRIVATE=1` (PowerShell: `$env:SEO_ALLOW_PRIVATE="1"`), run `python -m tests.site`, audit http://127.0.0.1:8000.

## Architecture

```
 Browser UI / CLI / curl
        |  POST /api/audit {url}
        v
 api.py  -- validates input, limits concurrency, maps errors to JSON
        |
 audit.py -> crawler.py --- fetcher.py (HTTP: manual redirects, SSRF guard, retries, size cap, robots.txt)
        |        |  parser.py (HTML -> title, meta, headings, links, canonical, robots, JSON-LD)
        |        '-> pages + status of every internal link
        v
 metrics.py   five deterministic metrics + weighted overall score     <- ALL numbers come from here
        v
 llm.py       sees only counts and issue codes (no URLs, no page text) -> validated JSON actions,
              or a rule-based list if no LLM / bad output
        v
 JSON report  (+ report.py -> Markdown for RESULTS.md)
```

Crawl: breadth-first from the URL, same site only (`www` = non-www, other subdomains external), up to `max_pages`
pages (default 20, max 50) and a 75 s time budget; every internal link found, including to pages beyond the limit, is
status-checked (HEAD, confirmed with GET; up to 150 links). Partial audits are labelled in the report.

## Limitations

- Reads raw HTML only: pages that build their content with JavaScript are not seen (pick a server-rendered site).
- Only the first N pages reached by breadth-first crawl are audited, so the score describes that sample.
- Structured data = JSON-LD only (no Microdata/RDFa). No page-speed, backlink, or keyword metrics.
- DNS rebinding between the safety check and the request is not fully prevented; run behind a firewall if exposed publicly.
- Flask development server, no authentication or rate limiting per user.
