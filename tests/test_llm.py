import json
import unittest

from seo_audit.config import LLMConfig
from seo_audit.crawler import crawl
from seo_audit.llm import build_action_plan, build_findings
from seo_audit.metrics import compute_all
from tests.helpers import SiteCase, test_cfg

CFG = LLMConfig("openai", "k", "http://llm.invalid/v1", "m")


class ActionPlanTests(SiteCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.scored = compute_all(crawl(cls.base + "/", test_cfg()))
        cls.metrics, cls.overall = cls.scored["metrics"], cls.scored["overall"]

    def plan(self, reply, use_llm=True, cfg=CFG):
        client = reply if callable(reply) else (lambda c, f: reply)
        return build_action_plan(self.metrics, self.overall, use_llm, cfg, client=client)

    def test_valid_llm_reply_is_used_and_cleaned(self):
        reply = '```json\n' + json.dumps({"actions": [
            {"metric": "indexability", "action": "Remove noindex from the pricing page.", "why": "It cannot rank.", "effort": "LOW"},
            {"metric": "title_meta", "action": "Fix short titles.", "why": "Better clicks.", "effort": "weird"},
        ]}) + '\n```'
        plan = self.plan(reply)
        self.assertEqual(plan["source"], "llm")
        self.assertEqual([i["metric"] for i in plan["items"]], ["indexability", "title_meta"])
        self.assertEqual([i["priority"] for i in plan["items"]], [1, 2])
        self.assertEqual(plan["items"][0]["effort"], "low")
        self.assertEqual(plan["items"][1]["effort"], "medium")      # invalid effort normalised

    def test_unknown_or_healthy_metrics_are_dropped(self):
        healthy = {k: dict(v, issue_counts={}) for k, v in self.metrics.items()}
        reply = json.dumps({"actions": [{"metric": "made_up", "action": "x", "why": "y", "effort": "low"},
                                        {"metric": "headings", "action": "a", "why": "b", "effort": "low"}]})
        plan = build_action_plan(healthy, self.overall, True, CFG, client=lambda c, f: reply)
        self.assertEqual(plan["items"], [])                         # nothing to fix at all

        plan = self.plan(json.dumps({"actions": [{"metric": "made_up", "action": "x", "why": "y", "effort": "low"}]}))
        self.assertEqual(plan["source"], "rules")                   # nothing valid left -> fallback

    def test_garbage_and_failures_fall_back_to_rules(self):
        def boom(c, f):
            raise TimeoutError()
        for reply in ("I cannot help", "{not json", '{"actions": "nope"}', "", boom):
            plan = self.plan(reply)
            self.assertEqual(plan["source"], "rules", reply)
            self.assertTrue(plan["items"])
            self.assertTrue(plan["note"])

    def test_no_llm_configured_or_disabled(self):
        self.assertEqual(self.plan("{}", cfg=LLMConfig())["source"], "rules")
        self.assertEqual(self.plan("{}", use_llm=False)["source"], "rules")

    def test_llm_never_sees_page_text_or_urls(self):
        captured = {}

        def spy(cfg, findings):
            captured.update(findings)
            return json.dumps({"actions": []})
        self.plan(spy)
        blob = json.dumps(captured)
        for secret in ("Acme Analytics", "About", self.base, "127.0.0.1", "/missing"):
            self.assertNotIn(secret, blob)
        self.assertEqual(captured, build_findings(self.metrics, self.overall))

    def test_rule_based_list_is_ordered_by_impact(self):
        items = self.plan("x", use_llm=False)["items"]
        self.assertEqual(items[0]["metric"], "title_meta")          # weight 25 x 40 points lost
        self.assertEqual([i["priority"] for i in items], list(range(1, len(items) + 1)))


if __name__ == "__main__":
    unittest.main()
