import unittest

from seo_audit.config import AuditConfig
from seo_audit.crawler import CrawledPage, CrawlResult
from seo_audit.parser import parse_page
from tests.site import start_server


def test_cfg(**kw) -> AuditConfig:
    return AuditConfig(allow_private=True, crawl_delay_s=0, retries=0, connect_timeout=2, read_timeout=4, **kw)


class SiteCase(unittest.TestCase):
    """Starts the imperfect demo website once per test class."""

    @classmethod
    def setUpClass(cls):
        cls.server, cls.base = start_server()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()


def fake_crawl(*pages_html: str, host="shop.test") -> CrawlResult:
    """Build a CrawlResult from raw HTML strings without any network."""
    result = CrawlResult(start_url=f"https://{host}/", final_url=f"https://{host}/", host=host)
    for i, html in enumerate(pages_html):
        url = f"https://{host}/" if i == 0 else f"https://{host}/p{i}"
        result.pages.append(CrawledPage(url, url, parse_page(html.encode(), url), 200, False, 0.1))
    return result
