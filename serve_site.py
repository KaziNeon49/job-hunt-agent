"""Run the website locally, with the same /proxy/ paths Netlify provides.

    python serve_site.py        -> http://localhost:8503
"""
import http.server
import sys
import urllib.request
from functools import partial
from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"
PROXY = {"/proxy/himalayas/": "https://himalayas.app/", "/proxy/jobicy/": "https://jobicy.com/",
         "/proxy/remoteok/": "https://remoteok.com/", "/proxy/remotive/": "https://remotive.com/"}


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        for local, real in PROXY.items():
            if self.path.startswith(local):
                url = real + self.path[len(local):]
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 job-hunt-agent (local)"})
                    with urllib.request.urlopen(req, timeout=40) as r:
                        body = r.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except Exception as e:
                    self.send_error(502, str(e))
                return
        super().do_GET()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8503
    http.server.ThreadingHTTPServer(("", port), partial(Handler, directory=str(SITE))).serve_forever()
