# Results

> **TODO (you must fill this in before submitting):** the report below has to come from a real run on the
> website you choose. Delete these TODO notes when done. Do not submit invented numbers.

## Website chosen

**URL:** `https://...`

**Why I chose it:** *(2-4 sentences. Good reasons: it is a real product website a marketing team would care about;
its pages are server-rendered HTML so a raw-HTML crawler can see them; it has enough pages (20+) to make the metrics
meaningful; its robots.txt allows crawling. Say what you checked.)*

## How this report was generated

```bash
python -m seo_audit.cli <URL> --format markdown --max-pages 30 --out report.md
```
Run date: `...`. LLM used for the action list: `...` (or "rule-based, no LLM").

## SEO report

*(Paste the contents of `report.md` here, or copy the screenshot/JSON path if you prefer.)*

## What I notice in these results

*(2-4 sentences in your own words: the lowest-scoring metric, one surprising finding, and one thing you
double-checked by hand, e.g. opened a flagged page and confirmed the title length.)*

---
Example of the report format (from an offline demo site, not the chosen website): `docs/sample_report_demo_site.md`.
