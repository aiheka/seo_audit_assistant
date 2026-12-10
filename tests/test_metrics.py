import unittest

from seo_audit.crawler import crawl
from seo_audit.metrics import compute_all, grade, indexability, title_meta
from tests.helpers import SiteCase, fake_crawl, test_cfg


def page(title="", desc="", body="<h1>x</h1>", head=""):
    t = f"<title>{title}</title>" if title is not None else ""
    d = f'<meta name="description" content="{desc}">' if desc is not None else ""
    return f"<html><head>{t}{d}{head}</head><body>{body}</body></html>"


class LengthBoundaryTests(unittest.TestCase):
    """The brief's pass rule: title 30-60, description 70-160 (inclusive)."""

    def passed(self, tlen, dlen):
        return title_meta(fake_crawl(page("t" * tlen, "d" * dlen)))["details"][0]["passed"]

    def test_title_boundaries(self):
        self.assertFalse(self.passed(29, 100))
        self.assertTrue(self.passed(30, 100))
        self.assertTrue(self.passed(60, 100))
        self.assertFalse(self.passed(61, 100))

    def test_description_boundaries(self):
        self.assertFalse(self.passed(40, 69))
        self.assertTrue(self.passed(40, 70))
        self.assertTrue(self.passed(40, 160))
        self.assertFalse(self.passed(40, 161))

    def test_missing_title_and_description(self):
        m = title_meta(fake_crawl(page(None, None)))
        self.assertEqual(m["score"], 0.0)
        self.assertEqual(set(m["details"][0]["issues"]), {"title_missing", "meta_description_missing"})

    def test_unicode_length_counts_characters_not_bytes(self):
        self.assertTrue(self.passed(30, 100) and title_meta(fake_crawl(page("é" * 30, "d" * 100)))["score"] == 100)


class IndexabilityRules(unittest.TestCase):
    def test_noindex_and_canonical_cases(self):
        good = page("t" * 40, "d" * 80, head='<link rel="canonical" href="https://shop.test/">')
        noindex = page("t" * 40, "d" * 80, head='<meta name="robots" content="noindex"><link rel="canonical" href="https://shop.test/p1">')
        no_canon = page("t" * 40, "d" * 80)
        other = page("t" * 40, "d" * 80, head='<link rel="canonical" href="https://elsewhere.com/x">')
        same_site_other = page("t" * 40, "d" * 80, head='<link rel="canonical" href="https://shop.test/main">')
        m = indexability(fake_crawl(good, noindex, no_canon, other, same_site_other))
        flags = [r["issues"] for r in m["details"]]
        self.assertEqual(flags, [[], ["noindex"], ["canonical_missing"], ["canonical_other_domain"], []])
        self.assertEqual(m["score"], 40.0)


class FullSiteMetrics(SiteCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.audit = compute_all(crawl(cls.base + "/", test_cfg()))
        cls.m = cls.audit["metrics"]

    def test_exact_scores_on_known_site(self):
        self.assertEqual({k: v["score"] for k, v in self.m.items()},
                         {"title_meta": 60.0, "broken_links": 77.8, "headings": 80.0,
                          "structured_data": 40.0, "indexability": 80.0})
        self.assertEqual(self.audit["overall"]["score"], 69)

    def test_broken_links_report_page_they_were_found_on(self):
        rows = {r["broken_url"].replace(self.base, ""): r for r in self.m["broken_links"]["details"]}
        self.assertEqual(set(rows), {"/missing", "/error"})
        self.assertEqual(rows["/missing"]["status"], 404)
        self.assertEqual(rows["/error"]["status"], 500)
        self.assertEqual(rows["/missing"]["found_on"], [self.base + "/"])

    def test_every_metric_explains_itself(self):
        for m in self.m.values():
            for field in ("why_it_matters", "how_measured", "good_vs_bad", "summary"):
                self.assertTrue(m[field])

    def test_weights_sum_to_100_and_grade_scale(self):
        self.assertEqual(sum(self.audit["overall"]["weights"].values()), 100)
        self.assertEqual([grade(s) for s in (95, 85, 75, 65, 10)], list("ABCDF"))

    def test_same_input_gives_same_score(self):
        again = compute_all(crawl(self.base + "/", test_cfg()))
        self.assertEqual(again["overall"]["score"], self.audit["overall"]["score"])


if __name__ == "__main__":
    unittest.main()
