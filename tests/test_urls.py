import unittest

from seo_audit.urls import (InvalidURL, clean_user_url, dedupe_key, host_is_public, looks_like_html_path,
                            resolve_link, same_site, site_host)


class UrlValidation(unittest.TestCase):
    def test_valid_urls_are_normalised(self):
        self.assertEqual(clean_user_url("example.com"), "https://example.com/")
        self.assertEqual(clean_user_url("  HTTPS://Example.COM:443/a#frag "), "https://example.com/a")
        self.assertEqual(clean_user_url("http://example.com:8080/x?y=1"), "http://example.com:8080/x?y=1")

    def test_invalid_urls_are_rejected_with_a_code(self):
        bad = ["", "   ", None, 123, "ftp://example.com", "javascript:alert(1)", "http://user:pw@example.com",
               "not a url", "http://", "localhost", "https://exa mple.com", "http://example.com:99999",
               "https://" + "a" * 300 + ".com", "x" * 3000]
        for value in bad:
            with self.assertRaises(InvalidURL, msg=repr(value)) as cm:
                clean_user_url(value)
            self.assertEqual(cm.exception.code, "invalid_url")

    def test_private_addresses_are_not_public(self):
        for host in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "localhost"):
            self.assertFalse(host_is_public(host), host)

    def test_dedupe_and_same_site(self):
        self.assertEqual(dedupe_key("https://a.com/x/"), dedupe_key("https://A.com/x"))
        self.assertNotEqual(dedupe_key("https://a.com/x?a=1"), dedupe_key("https://a.com/x"))
        self.assertTrue(same_site("https://www.a.com/p", site_host("https://a.com")))
        self.assertFalse(same_site("https://blog.a.com/p", site_host("https://a.com")))

    def test_link_resolution_skips_non_web_links(self):
        base = "https://a.com/dir/page"
        for href in ("mailto:x@y.z", "tel:123", "javascript:void(0)", "#top", "", "   "):
            self.assertIsNone(resolve_link(base, href), href)
        self.assertEqual(resolve_link(base, "../x#f"), "https://a.com/x")
        self.assertEqual(resolve_link(base, "//cdn.com/a"), "https://cdn.com/a")

    def test_html_path_detection(self):
        self.assertTrue(looks_like_html_path("https://a.com/pricing"))
        self.assertTrue(looks_like_html_path("https://a.com/page.html"))
        self.assertFalse(looks_like_html_path("https://a.com/file.pdf"))


if __name__ == "__main__":
    unittest.main()
