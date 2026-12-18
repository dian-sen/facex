#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地起一个静态服务，用手机浏览器打开 facex-web.html（所有解析都在浏览器里跑）。"""
import http.server
import os
import socketserver
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8777
ROOT = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    os.chdir(ROOT)
    print("facex web: http://127.0.0.1:%d/facex-web.html" % PORT)
    print("手机同一局域网: http://<本机IP>:%d/facex-web.html" % PORT)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("0.0.0.0", PORT), Handler) as httpd:
        httpd.serve_forever()
