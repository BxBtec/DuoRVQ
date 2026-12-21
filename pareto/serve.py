"""Loopback-only preview. Never serve working directories, music or .git metadata."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse

ROOT=Path(__file__).resolve().parents[1]
PAGES={'/':'index.html','/index.html':'index.html',
    '/REPRODUCE.md':'REPRODUCE.md','/pareto/protocol.md':'pareto/protocol.md',
    '/pareto/results/REPORT.md':'pareto/results/REPORT.md',
    '/pareto/mp3/REPORT.md':'pareto/mp3/REPORT.md',
    '/pareto/mp3/protocol.md':'pareto/mp3/protocol.md',
    '/08_formatos/README.md':'08_formatos/README.md',
    '/publicacion/output/pdf/within-frame.pdf':'publicacion/output/pdf/within-frame.pdf',
    '/publicacion/output/pdf/supplement.pdf':'publicacion/output/pdf/supplement.pdf'}
MIME={'.html':'text/html; charset=utf-8','.md':'text/plain; charset=utf-8','.pdf':'application/pdf'}


class Report(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.report(False)

    def do_GET(self):
        self.report(True)

    def report(self,include):
        url=urlsplit(self.path).path
        if url=='/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        path=ROOT/PAGES.get(url,'')
        if path.resolve()!=path or not path.is_file():
            self.send_error(404)
            return
        data=path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Content-Type',MIME[path.suffix])
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        if include:self.wfile.write(data)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8764)
    args=p.parse_args()
    with HTTPServer(('127.0.0.1',args.port),Report) as http:
        print(f'DuoRVQ at http://127.0.0.1:{args.port}/',flush=True)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
