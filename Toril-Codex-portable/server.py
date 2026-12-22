"""Portable static server for the Toril Codex SPA.
Serves ./dist; unknown paths under /c/ or without an extension fall back to
index.html so deep links to dossiers work."""
import os, sys
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")

class SpaHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = self.translate_path(self.path)
        if os.path.isfile(path):
            return super().do_GET()
        # SPA fallback: dossier routes and extensionless paths.
        import posixpath, urllib.parse
        pure = urllib.parse.urlsplit(self.path).path
        last = pure.rstrip('/').rpartition('/')[2]
        if pure.startswith('/c/') or ('.' not in last):
            index = os.path.join(ROOT, 'index.html')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(os.path.getsize(index)))
            self.end_headers()
            with open(index, 'rb') as f:
                self.wfile.write(f.read())
            return
        self.send_error(404)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3000))
    print(f"serving {ROOT} on 0.0.0.0:{port} (SPA fallback)")
    HTTPServer(('0.0.0.0', port), partial(SpaHandler, directory=ROOT)).serve_forever()
