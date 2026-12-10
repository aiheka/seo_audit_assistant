"""A tiny deliberately-imperfect website used by the tests and for offline demos.

Run it yourself:  python -m tests.site   then audit http://127.0.0.1:8000
(needs SEO_ALLOW_PRIVATE=1 because localhost is blocked by default).
"""
from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

GOOD_TITLE = "Acme Analytics - Product Analytics for Teams"                      # 44 chars
GOOD_DESC = ("Acme Analytics helps product teams understand user behaviour with "
             "dashboards, funnels and retention reports.")                           # 100 chars
LONG_DESC = "x" * 170

ORG = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"Acme"}</script>'


def page(title=GOOD_TITLE, desc=GOOD_DESC, body="<h1>Welcome</h1>", head_extra="", canonical=None):
    parts = ["<!doctype html><html><head><meta charset='utf-8'>"]
    if title is not None:
        parts.append(f"<title>{title}</title>")
    if desc is not None:
        parts.append(f'<meta name="description" content="{desc}">')
    if canonical:
        parts.append(f'<link rel="canonical" href="{canonical}">')
    parts.append(head_extra + "</head><body>" + body + "</body></html>")
    return "".join(parts)


def build_pages(base: str) -> dict:
    return {
        "/": page(canonical=base + "/", head_extra=ORG, body=(
            "<h1>Acme</h1><h2>Features</h2>"
            '<a href="/about">About</a> <a href="/products">Products</a> <a href="/pricing">Pricing</a> '
            '<a href="/missing">Gone</a> <a href="/error">Oops</a> <a href="/private/area">Private</a> '
            '<a href="/old">Old</a> <a href="/guide.pdf">Guide</a> <a href="/no-head">NoHead</a> '
            '<a href="mailto:hi@acme.test">Mail</a> <a href="https://external.invalid/x">Ext</a> '
            '<a href="#top">Top</a> <a href="/about/">About again</a>')),
        "/about": page(title="About", desc=None, canonical=base + "/about",
                       body="<h1>About us</h1><a href='/'>Home</a>"),
        "/products": page(desc=LONG_DESC, canonical=base + "/products",
                          body="<h1>Products</h1><h1>More products</h1><h3>Skipped level</h3>"),
        "/pricing": page(head_extra='<meta name="robots" content="noindex, follow">'
                                    '<script type="application/ld+json">{broken json</script>',
                         body="<h1>Pricing</h1>"),
        "/no-head": page(canonical=base + "/no-head", head_extra=ORG, body="<h1>No head</h1>"),
        "/private/area": page(body="<h1>Private</h1>"),
        # not linked from the home page, so it never changes the baseline numbers:
        "/links-huge": page(body="<h1>Index</h1><a href='/huge'>big page</a>"),
        "/huge": page(body="<h1>Huge</h1>" + "<p>filler text</p>" * 400),
    }


class _Handler(BaseHTTPRequestHandler):
    pages: dict = {}

    def log_message(self, *args):
        pass

    def _serve(self, send_body: bool):
        path = self.path.split("?")[0]
        self.server.hits.append((self.command, path))
        if path == "/robots.txt":
            return self._send(200, "User-agent: *\nDisallow: /private/\n", "text/plain", send_body)
        if path == "/old":
            self.send_response(301)
            self.send_header("Location", "/about")
            self.end_headers()
            return
        if path == "/error":
            return self._send(500, "boom", "text/plain", send_body)
        if path == "/guide.pdf":
            return self._send(200, "%PDF-1.4", "application/pdf", send_body)
        if path == "/no-head" and not send_body and self.command == "HEAD":
            return self._send(405, "", "text/plain", False)
        if path in self.pages:
            return self._send(200, self.pages[path], "text/html; charset=utf-8", send_body)
        return self._send(404, "<h1>Not found</h1>", "text/html", send_body)

    def _send(self, status, body, ctype, send_body):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if send_body:
            self.wfile.write(data)

    def do_GET(self):
        self._serve(True)

    def do_HEAD(self):
        self._serve(False)


def start_server(port: int = 0):
    """Start the demo site in a background thread. Returns (server, base_url)."""
    handler = type("Handler", (_Handler,), {})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.hits = []
    base = f"http://127.0.0.1:{server.server_address[1]}"
    handler.pages = build_pages(base)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, base


if __name__ == "__main__":
    srv, url = start_server(8000)
    print(f"Demo site running at {url}  (Ctrl+C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
