"""Render an audit dict as Markdown (used for RESULTS.md) or a short text summary."""
from __future__ import annotations

ICON = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}


def _cell(text, limit=70) -> str:
    text = "" if text is None else str(text).replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def to_markdown(audit: dict, max_rows: int = 15) -> str:
    o, c = audit["overall"], audit["crawl"]
    out = [f"## SEO report for {audit['final_url']}", "",
           f"- Audited at: {audit['audited_at']}",
           f"- Pages audited: {c['pages_audited']} (limit {c['max_pages']}); "
           f"internal links checked: {c['internal_links_checked']}; duration: {c['duration_seconds']}s",
           f"- **Overall SEO score: {o['score']}/100 (grade {o['grade']})**", "",
           "| Metric | Weight | Score | Result |", "|---|---|---|---|"]
    for m in audit["metrics"].values():
        out.append(f"| {m['name']}{' (required)' if m['mandatory'] else ''} | {m['weight']} | "
                   f"{m['score']} | {ICON[m['status']]} |")
    out.append("")
    for m in audit["metrics"].values():
        out += [f"### {m['name']} - {m['score']}/100 ({ICON[m['status']]})", "", m["summary"], "",
                f"- **Why it matters:** {m['why_it_matters']}",
                f"- **How it is measured:** {m['how_measured']}",
                f"- **Good vs bad:** {m['good_vs_bad']}", ""]
        rows = m["details"]
        if m["key"] == "title_meta":
            out += ["| Page | Title length | Meta length | Issues |", "|---|---|---|---|"]
            out += [f"| {_cell(r['url'])} | {r['title_length']} | {r['meta_description_length']} | "
                    f"{_cell(', '.join(r['issues']) or 'ok', 60)} |" for r in rows[:max_rows]]
        elif m["key"] == "broken_links":
            if rows:
                out += ["| Broken link | Status | Found on |", "|---|---|---|"]
                out += [f"| {_cell(r['broken_url'])} | {r['status'] or r['error']} | "
                        f"{_cell(', '.join(r['found_on'][:3]))}{' +more' if r['found_on_count'] > 3 else ''} |"
                        for r in rows[:max_rows]]
            else:
                out.append("No broken internal links.")
        else:
            bad = [r for r in rows if not r["passed"]]
            if bad:
                out += ["| Page | Issues |", "|---|---|"]
                out += [f"| {_cell(r['url'])} | {_cell(', '.join(r['issues']), 80)} |" for r in bad[:max_rows]]
            else:
                out.append("All audited pages pass.")
        if len(rows) > max_rows:
            out += ["", f"_Showing {max_rows} rows; the JSON output has all {len(rows)}._"]
        out.append("")
    a = audit["action_list"]
    out += [f"### Prioritised action list ({'written by an LLM' if a['source'] == 'llm' else 'rule-based'})", ""]
    if a.get("note"):
        out += [f"_{a['note']}_", ""]
    for i in a["items"]:
        out.append(f"{i['priority']}. **{i['action']}** (effort: {i['effort']}) - {i['why']}")
    if not a["items"]:
        out.append("Nothing to fix this week.")
    out += ["", "### Caveats", ""] + [f"- {x}" for x in audit["caveats"]]
    return "\n".join(out) + "\n"


def to_text(audit: dict) -> str:
    o = audit["overall"]
    lines = [f"{audit['final_url']}", f"Overall SEO score: {o['score']}/100 (grade {o['grade']})", ""]
    for m in audit["metrics"].values():
        lines.append(f"[{ICON[m['status']]}] {m['name']}: {m['score']}/100 - {m['summary']}")
    lines += ["", "Action list:"] + [f"  {i['priority']}. {i['action']}" for i in audit["action_list"]["items"]]
    return "\n".join(lines)
