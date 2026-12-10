# Sample report (offline demo site, NOT the chosen website)

Generated with `python -m tests.site` + the CLI to show the report format. The real report for the chosen site is in RESULTS.md.

## SEO report for http://demo-site.local/

- Audited at: 2026-12-10T07:52:38+00:00
- Pages audited: 5 (limit 20); internal links checked: 9; duration: 1.03s
- **Overall SEO score: 69/100 (grade D)**

| Metric | Weight | Score | Result |
|---|---|---|---|
| Title tags & meta descriptions (required) | 25 | 60.0 | WARN |
| Broken internal links (required) | 20 | 77.8 | WARN |
| Heading structure (H1 & hierarchy) | 15 | 80.0 | WARN |
| Structured data (JSON-LD / schema.org) | 15 | 40.0 | FAIL |
| Indexability & canonical tags | 25 | 80.0 | WARN |

### Title tags & meta descriptions - 60.0/100 (WARN)

3 of 5 pages have a title (30-60 chars) and meta description (70-160 chars).

- **Why it matters:** The title and description are the headline and blurb people see in Google results. Missing or badly sized ones get rewritten or truncated by search engines, which lowers click-through.
- **How it is measured:** For every crawled page: read the <title> and <meta name=description>, count characters (whitespace collapsed). A page passes only if the title is 30-60 characters AND the description is 70-160 characters. Score = % of pages passing.
- **Good vs bad:** Good: both present and within range. Bad: missing, too short or too long. Metric passes at 90% of pages.

| Page | Title length | Meta length | Issues |
|---|---|---|---|
| http://demo-site.local/ | 44 | 108 | ok |
| http://demo-site.local/about | 5 | 0 | title_too_short, meta_description_missing |
| http://demo-site.local/products | 44 | 170 | meta_description_too_long |
| http://demo-site.local/pricing | 44 | 108 | ok |
| http://demo-site.local/no-head | 44 | 108 | ok |

### Broken internal links - 77.8/100 (WARN)

2 broken internal link(s) out of 9 checked.

- **Why it matters:** Broken links send visitors and search crawlers to error pages. That wastes crawl budget, hurts trust and conversions, and leaks the link value pointing at those pages.
- **How it is measured:** Every internal link (<a href> on the same site) found on crawled pages is requested once (HEAD, confirmed with GET). HTTP 4xx/5xx, timeouts and connection failures count as broken. Score = % of checked links that work.
- **Good vs bad:** Good: zero broken links (the metric passes only at 0). Bad: any link answering 4xx/5xx or unreachable.

| Broken link | Status | Found on |
|---|---|---|
| http://demo-site.local/error | 500 | http://demo-site.local/ |
| http://demo-site.local/missing | 404 | http://demo-site.local/ |

### Heading structure (H1 & hierarchy) - 80.0/100 (WARN)

4 of 5 pages have exactly one H1 and a clean heading hierarchy.

- **Why it matters:** Headings tell search engines, screen readers and AI answer engines what a page is about and how its sections nest. A single clear H1 is the strongest on-page topic signal; AI systems also split pages into answer-sized chunks along headings.
- **How it is measured:** For each page, list h1-h6 in document order. A page passes if it has exactly one non-empty H1 and never jumps down more than one level (e.g. H1 straight to H3). Score = % of pages passing.
- **Good vs bad:** Good: one H1, no skipped levels. Bad: no H1, several H1s, empty H1 or skipped levels. Passes at 90% of pages.

| Page | Issues |
|---|---|
| http://demo-site.local/products | h1_multiple, heading_level_skipped |

### Structured data (JSON-LD / schema.org) - 40.0/100 (FAIL)

2 of 5 pages have valid JSON-LD structured data.

- **Why it matters:** Structured data states facts in a machine-readable way (what the company is, what the product costs, FAQs). It unlocks rich results in Google and is one of the clearest signals AI search tools such as Google AI Overviews, ChatGPT and Perplexity can read without guessing.
- **How it is measured:** Each page's <script type=application/ld+json> blocks are parsed. A block is valid if it is well-formed JSON and declares at least one schema.org @type. A page passes with at least one valid block and no broken blocks. Microdata/RDFa are not counted. Score = % of pages passing.
- **Good vs bad:** Good: valid JSON-LD (e.g. Organization, Product, Article, FAQPage). Bad: none, or malformed. Passes at 50% of pages because not every page type needs it.

| Page | Issues |
|---|---|
| http://demo-site.local/about | no_structured_data |
| http://demo-site.local/products | no_structured_data |
| http://demo-site.local/pricing | invalid_json_ld |

### Indexability & canonical tags - 80.0/100 (WARN)

4 of 5 pages can be indexed and declare a valid canonical URL.

- **Why it matters:** A page that search engines are told not to index (noindex) can never rank, and a missing or wrong canonical tag lets duplicate URLs split ranking signals. An accidental noindex is one of the costliest SEO mistakes.
- **How it is measured:** For each page: look for noindex in <meta name=robots|googlebot> and in the X-Robots-Tag header, and read <link rel=canonical>. A page passes if it is not noindex and has exactly one canonical that points to itself or to another page on the same site. Score = % of pages passing. URLs blocked by robots.txt are listed but not audited.
- **Good vs bad:** Good: indexable with a self-referencing canonical. Bad: noindex, no canonical, canonical to another domain, or several canonicals. Passes at 90% of pages.

| Page | Issues |
|---|---|
| http://demo-site.local/pricing | noindex, canonical_missing |

### Prioritised action list (rule-based)

1. **Rewrite titles and meta descriptions that are missing or outside the length range, starting with the homepage and top product pages.** (effort: low) - These form the snippet shown in search results, so fixing them lifts click-through. Found: pages with a title under 30 characters: 1, pages with no meta description: 1, pages with a meta description over 160 characters: 1.
2. **Add JSON-LD (Organization and WebSite on the homepage; Product, FAQPage or Article where relevant) and validate it.** (effort: medium) - Structured data makes pages eligible for rich results and easier for AI search to cite. Found: pages with no JSON-LD structured data: 2, pages with malformed JSON-LD: 1.
3. **Remove accidental noindex directives and add a self-referencing canonical tag to every page.** (effort: low) - Pages that are not indexable cannot rank at all. Found: pages set to noindex: 1, pages with no canonical tag: 1.
4. **Fix or redirect every broken internal link (update the link or add a 301 to the new page).** (effort: low) - Broken links waste crawl budget and send customers to error pages. Found: internal links returning a 4xx error: 1, internal links returning a 5xx error: 1.
5. **Give each page exactly one descriptive H1 and keep headings nested without skipping levels.** (effort: low) - Clear structure helps search engines and AI tools understand each page. Found: pages with more than one H1: 1, pages skipping a heading level: 1.

### Caveats

- Pages are read as raw HTML; content that only appears after JavaScript runs is not seen.
