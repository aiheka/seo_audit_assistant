import json
import threading
import unittest
from unittest import mock

from seo_audit.api import create_app
from seo_audit.config import LLMConfig
from tests.helpers import SiteCase, test_cfg


class ApiTests(SiteCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client = create_app(test_cfg(), LLMConfig()).test_client()

    def post(self, body, client=None):
        return (client or self.client).post("/api/audit", json=body)

    def test_valid_request_returns_structured_report(self):
        r = self.post({"url": self.base + "/"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual(set(d["metrics"]), {"title_meta", "broken_links", "headings", "structured_data", "indexability"})
        self.assertEqual(d["overall"]["score"], 69)
        self.assertEqual(d["crawl"]["pages_audited"], 5)
        self.assertIn(d["action_list"]["source"], ("llm", "rules"))
        for m in d["metrics"].values():
            self.assertEqual({"score", "status", "summary", "why_it_matters", "how_measured", "good_vs_bad", "details"} - set(m), set())
        json.dumps(d)                                                  # fully serialisable

    def test_invalid_requests_get_clear_errors(self):
        cases = [
            ({"url": ""}, 400, "invalid_url"),
            ({"url": "ftp://example.com"}, 400, "invalid_url"),
            ({"url": "javascript:alert(1)"}, 400, "invalid_url"),
            ({"url": 42}, 400, "invalid_url"),
            ({}, 400, "missing_url"),
            ({"url": self.base, "max_pages": 0}, 400, "invalid_max_pages"),
            ({"url": self.base, "max_pages": 999}, 400, "invalid_max_pages"),
            ({"url": self.base, "max_pages": "5"}, 400, "invalid_max_pages"),
            ({"url": self.base, "max_pages": True}, 400, "invalid_max_pages"),
            ({"url": self.base, "use_llm": "yes"}, 400, "invalid_use_llm"),
        ]
        for body, status, code in cases:
            r = self.post(body)
            self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (status, code), body)
            self.assertTrue(r.get_json()["error"]["message"])

    def test_malformed_body_and_wrong_methods(self):
        self.assertEqual(self.client.post("/api/audit", data="not json").status_code, 400)
        self.assertEqual(self.client.post("/api/audit", json=[1, 2]).status_code, 400)
        self.assertEqual(self.client.get("/api/audit").status_code, 405)
        self.assertEqual(self.client.get("/api/nope").status_code, 404)

    def test_unreachable_and_broken_sites(self):
        self.assertEqual(self.post({"url": "http://127.0.0.1:1/"}).get_json()["error"]["code"], "site_unreachable")
        r = self.post({"url": self.base + "/missing"})
        self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (502, "site_http_error"))

    def test_private_targets_refused_in_production_mode(self):
        """SSRF: with allow_private off (the default), local and cloud-metadata addresses are refused."""
        from seo_audit.config import AuditConfig
        strict = create_app(AuditConfig(crawl_delay_s=0, retries=0), LLMConfig()).test_client()
        for target in (self.base + "/", "http://169.254.169.254/latest/meta-data", "http://[::1]/"):
            r = strict.post("/api/audit", json={"url": target})
            self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (422, "blocked_url"), target)

    def test_llm_cannot_change_scores(self):
        reply = json.dumps({"actions": [{"metric": "headings", "action": "Fix headings.", "why": "Clarity.", "effort": "low"}],
                            "overall": {"score": 100}, "score": 100})
        app = create_app(test_cfg(), LLMConfig("openai", "k", "http://x.invalid", "m"), llm_client=lambda c, f: reply)
        d = self.post({"url": self.base + "/"}, app.test_client()).get_json()
        self.assertEqual(d["action_list"]["source"], "llm")
        self.assertEqual(d["overall"]["score"], 69)

    def test_busy_server_returns_429(self):
        import time
        release = threading.Event()

        def slow(*a, **k):
            release.wait(5)
            return {"ok": True}
        with mock.patch("seo_audit.api.run_audit", slow):
            threads = [threading.Thread(target=lambda: self.post({"url": self.base + "/"})) for _ in range(2)]
            for t in threads:
                t.start()
            time.sleep(0.4)                         # both slots are now taken
            r = self.post({"url": self.base + "/"})
            release.set()
            for t in threads:
                t.join()
        self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (429, "busy"))

    def test_health_and_ui(self):
        self.assertEqual(self.client.get("/api/health").get_json()["status"], "ok")
        self.assertEqual(self.client.get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
