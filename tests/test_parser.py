import unittest

from seo_audit.parser import parse_page


def p(html, headers=None):
    return parse_page(html.encode(), "https://s.test/page", headers)


class ParserTests(unittest.TestCase):
    def test_title_and_meta_are_whitespace_normalised(self):
        d = p("<title>\n  Hello   World </title><META NAME='Description' CONTENT=' a   b '>")
        self.assertEqual((d.title, d.meta_description), ("Hello World", "a b"))

    def test_svg_title_is_not_the_page_title(self):
        d = p("<body><svg><title>icon</title></svg></body>")
        self.assertIsNone(d.title)
        d = p("<head><title>Real</title></head><body><svg><title>icon</title></svg></body>")
        self.assertEqual(d.title, "Real")

    def test_missing_tags(self):
        d = p("<html><body><p>hi</p></body></html>")
        self.assertIsNone(d.title)
        self.assertIsNone(d.meta_description)
        self.assertEqual(d.headings, [])

    def test_links_resolved_deduped_and_filtered(self):
        d = p('<a href="/a#x">1</a><a href="/a">2</a><a href="mailto:a@b.c">3</a><a href="https://o.com">4</a>')
        self.assertEqual(d.links, ["https://s.test/a", "https://o.com/"])

    def test_base_href_is_respected(self):
        d = p('<base href="https://s.test/docs/"><a href="intro">x</a>')
        self.assertEqual(d.links, ["https://s.test/docs/intro"])

    def test_robots_meta_and_header(self):
        d = p('<meta name="ROBOTS" content="NoIndex, Follow">', {"x-robots-tag": "noindex"})
        self.assertIn("noindex", d.robots_directives)
        self.assertEqual(d.x_robots_tag, "noindex")

    def test_canonical_is_resolved(self):
        d = p('<link rel="Canonical" href="/clean">')
        self.assertEqual((d.canonical, d.canonical_count), ("https://s.test/clean", 1))

    def test_json_ld_graph_arrays_and_invalid(self):
        html = ('<script type="application/ld+json">{"@graph":[{"@type":"Organization"},{"@type":["WebSite","X"]}]}</script>'
                '<script type="application/ld+json">{oops</script>'
                '<script type="application/ld+json">{"name":"no type"}</script>')
        d = p(html)
        self.assertEqual([b.valid for b in d.jsonld], [True, False, False])
        self.assertEqual(d.jsonld[0].types, ["Organization", "WebSite", "X"])

    def test_malformed_html_does_not_crash(self):
        d = p("<html><head><title>Unclosed<body><h1>Hi<h2>there<a href=/x>")
        self.assertIsNotNone(d)


if __name__ == "__main__":
    unittest.main()
