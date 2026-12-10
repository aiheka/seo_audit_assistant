# AI usage

> Drafted from the real build log of this project. Read it, put it in your own voice, and change anything that is not true for you before submitting.

## Tools and what I used them for
- **Claude (chat):** planning the architecture, writing the crawler, parser, metrics, API, UI and tests, and drafting these documents.
- **Claude API / any OpenAI-compatible LLM (inside the product):** only to turn crawler findings into the action list.
- *(Add any other tool you used, e.g. Copilot, ChatGPT.)*

## Cases where the AI was wrong or gave a poor answer
1. **robots.txt fetched unsafely.** The first version of `Robots` re-requested robots.txt with a raw `session.get`, which skipped the redirect and SSRF checks and sent a second request. I noticed when re-reading the fetcher, because it did not use my own safe `Fetcher.get`. Fixed by adding a `text_ok` option so robots.txt goes through the same safe path.
2. **Oversized pages counted as broken links.** A page over the 2 MB cap came back as an "error", and the crawler stored that as a failed link, so a working page showed up as broken. I found it by walking through edge cases on paper after the crawler "worked" on the demo site. I wrote a failing regression test (`test_oversized_page_is_not_reported_as_broken`) and fixed the crawler.
3. **A test encoded the wrong behaviour.** The AI wrote an API test expecting `400 invalid_url` when auditing a private address; the code (correctly, by design) returns `422 blocked_url`. The failing test told me the expectation and the design disagreed; I decided 422 is right (the URL is well-formed, but not allowed) and fixed the test.

## One part I wrote or checked without AI
**TODO (you must write this truthfully).** Suggested: take one page from your chosen site, open "View page source", count the title and meta description characters yourself, and confirm they match the app's numbers; or re-derive one metric's score by hand. Explain why you picked it (for example: the length rules are the one part the brief fixes exactly, so an error there would be unforgivable).

## What I would improve with one more day
- Sample pages from the sitemap by page type instead of only breadth-first.
- Run audits as background jobs with live progress instead of one long request.
- Add a headless-browser fallback for JavaScript-rendered sites.
- Calibrate metric weights against real ranking data; add page speed and Open Graph metrics.
- Test the live LLM path against a real provider in CI (currently it is covered by mocked tests only).
