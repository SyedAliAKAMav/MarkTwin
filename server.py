"""Local JSON API and dashboard. Read-only, loopback only, no user data."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from assistant import briefing

ROOT=Path(__file__).resolve().parent

def make_server(snapshot, port=8080):
    class Handler(BaseHTTPRequestHandler):
        def send(self, data, status=200, kind='application/json'):
            self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data if isinstance(data,bytes) else json.dumps(data).encode())
        def do_GET(self):
            if self.headers.get('Host','').split(':')[0] not in ('127.0.0.1','localhost'): return self.send({'error':'Local only'},403)
            url=urlparse(self.path); q=parse_qs(url.query)
            if url.path=='/': return self.send((ROOT/'web/index.html').read_bytes(),kind='text/html; charset=utf-8')
            if url.path=='/app.js': return self.send((ROOT/'web/app.js').read_bytes(),kind='text/javascript; charset=utf-8')
            if url.path=='/styles.css': return self.send((ROOT/'web/styles.css').read_bytes(),kind='text/css; charset=utf-8')
            if url.path=='/api/snapshot': return self.send(snapshot)
            if url.path=='/api/briefing':
                try: return self.send(briefing(snapshot,q.get('task',['priorities'])[0],q.get('region',[None])[0],q.get('product',[None])[0]))
                except ValueError as e: return self.send({'error':str(e)},400)
            return self.send({'error':'Not found'},404)
        def log_message(self,*args): pass
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--snapshot',type=Path,default=ROOT/'output/snapshot.json'); p.add_argument('--port',type=int,default=8080); a=p.parse_args()
    server=make_server(json.loads(a.snapshot.read_text()),a.port); print(f'MarketTwin: http://127.0.0.1:{a.port}',flush=True); server.serve_forever()
