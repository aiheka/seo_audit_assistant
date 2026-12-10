import os
import unittest

from seo_audit.config import AuditConfig
from seo_audit.crawler import CrawlError, crawl
from tests.helpers import SiteCase, test_cfg


class CrawlerBehaviour(SiteCase):
    def test_follows_internal_links_and_dedupes(self):
        r = crawl(self.base + "/", test_cfg())
        paths = sorted(p.url.replace(self.base, "") for p in r.pages)
        self.assertEqual(paths, ["/", "/about", "/no-head", "/pricing", "/products"])   # /about/ and /old not duplicated

    def test_robots_txt_is_respected(self):
        self.server.hits.clear()
        r = crawl(self.base + "/", test_cfg())
        self.assertTrue(any("/private/area" in u for u in r.skipped_robots))
        self.assertNotIn("/private/area", [path for _, path in self.server.hits])
        self.assertFalse(any("/private" in p.url for p in r.pages))

    def test_redirect_to_known_page_is_not_broken(self):
        r = crawl(self.base + "/", test_cfg())
        old = next(l for l in r.links.values() if l.url.endswith("/old"))
        self.assertTrue(old.checked and not old.broken)

    def test_head_405_falls_back_to_get(self):
        r = crawl(self.base + "/", test_cfg())
        self.assertFalse(r.links[next(k for k in r.links if k.endswith("/no-head"))].broken)

    def test_non_html_links_are_status_checked_not_crawled(self):
        r = crawl(self.base + "/", test_cfg())
        pdf = next(l for l in r.links.values() if l.url.endswith(".pdf"))
        self.assertEqual(pdf.status, 200)
        self.assertFalse(any(p.url.endswith(".pdf") for p in r.pages))

    def test_page_limit_marks_result_as_truncated(self):
        r = crawl(self.base + "/", test_cfg(max_pages=2))
        self.assertEqual(len(r.pages), 2)
        self.assertTrue(r.truncated)
        self.assertEqual(r.truncated_reason, "page_limit")
        self.assertGreater(r.not_crawled, 0)

    def test_single_page_limit_edge_case(self):
        r = crawl(self.base + "/", test_cfg(max_pages=1))
        self.assertEqual(len(r.pages), 1)
        self.assertTrue(r.links)          # links from the page are still checked

    def test_external_and_mailto_links_are_ignored(self):
        r = crawl(self.base + "/", test_cfg())
        self.assertFalse(any("external.invalid" in l.url or l.url.startswith("mailto") for l in r.links.values()))


    def test_oversized_page_is_not_reported_as_broken(self):
        r = crawl(self.base + "/links-huge", test_cfg(max_body_bytes=2000))
        huge = next(l for l in r.links.values() if l.url.endswith("/huge"))
        self.assertTrue(huge.checked and not huge.broken)
        self.assertFalse(any(p.url.endswith("/huge") for p in r.pages))


class CrawlFailures(SiteCase):
    def code(self, url, cfg=None):
        with self.assertRaises(CrawlError) as cm:
            crawl(url, cfg or test_cfg())
        return cm.exception.code

    def test_start_url_404(self):
        self.assertEqual(self.code(self.base + "/missing"), "site_http_error")

    def test_start_url_500(self):
        self.assertEqual(self.code(self.base + "/error"), "site_http_error")

    def test_start_url_not_html(self):
        self.assertEqual(self.code(self.base + "/guide.pdf"), "not_html")

    def test_nothing_listening(self):
        self.assertEqual(self.code("http://127.0.0.1:1/"), "site_unreachable")

    def test_robots_blocked_start_url(self):
        self.assertEqual(self.code(self.base + "/private/area"), "robots_blocked")

    def test_localhost_is_blocked_by_default(self):
        """SSRF protection: without allow_private the demo server must be refused."""
        cfg = AuditConfig(allow_private=False, crawl_delay_s=0, retries=0)
        self.assertEqual(self.code(self.base + "/", cfg), "blocked_url")


if __name__ == "__main__":
    unittest.main()
