"""This checkout's pages and last steps, in front of a server that is already running — for the page tests of a change
to the pages or to the rule while the one dev server is busy with an exam (a second server is another 3.5 GB of
models; this is a few megabytes).

It serves this checkout's lab page (/, /try) and embed (/embed.js) and passes everything else to the back server.
Every answer of a check that comes back through it (/check, /job/<id>) gets this checkout's own last steps — the lines
app.run_check ends with, which need no models: each word's 'said' (words.rate_words), each vowel note's opinion and
trust (rule.rate_notes), the score — and this checkout's version. So the page sees what a server of this checkout
would send, as long as the change is in those steps and not in the ears.

usage: front.py [port=7863] [back=http://127.0.0.1:7861]      SAID=<weights json>: weights being tried (wordfit.py)
       FRONT_OFF=1: pages only, the answers as the back server gives them (this checkout's pages on that server)"""
import sys, os, json, re, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import requests
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
import rule, words as WD
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7863; BACK = (sys.argv[2] if len(sys.argv) > 2 else 'http://127.0.0.1:7861').rstrip('/')
if os.environ.get('SAID'): _m = json.load(open(os.environ['SAID'])); WD.NAMES, WD.SAID_W = _m['names'], _m['w']
VERSION = float(re.search(r'^VERSION = ([0-9.]+)', open(os.path.join(ROOT, 'app.py'), encoding='utf-8').read(), re.M).group(1))
NIK = {}   # job id -> the line's nikud (the score counts its shvas), from the request that queued it

def page():
    """the lab page as app.home() serves it"""
    body = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}[hidden]{display:none!important}</style>'
            '</head><body>' + body + '</body></html>')

def finish(out, nikud=None):
    """a check's answer with this checkout's last steps (app.run_check's closing lines)"""
    if os.environ.get('FRONT_OFF') or not isinstance(out, dict) or 'take' not in out or 'words' not in out: return out
    for t in out['take']['words']: t.pop('said', None)
    out.pop('words_said', None)
    for k in ('vowels', 'vowels_nikud'):
        for ds in (out.get(k) or {}).values():
            for d in ds:
                for f in ('ph', 'phc', 'phd', 'p'): d.pop(f, None)
    out.pop('vowels_trust', None); out.pop('vowels_2nd', None)
    rule.rate_notes(out); WD.rate_words(out)
    sm = rule.summarize(out); n_shva = (nikud or '').count('ְ') if nikud is not None else None
    if n_shva is not None: out['score_parts'] = rule.score_parts(out, sm, n_shva)
    if out.get('score_parts'): out['score'] = rule.score_of(out['score_parts'], sm['marks'])
    out['version'] = VERSION; out['front'] = True
    return out

class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    def log_message(self, *a): pass
    def _send(self, code, body, ctype, extra=None):
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body))); self.send_header('Access-Control-Allow-Origin', '*')
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in (('Access-Control-Allow-Origin', '*'), ('Access-Control-Allow-Methods', 'GET, POST, OPTIONS'), ('Access-Control-Allow-Headers', '*')): self.send_header(k, v)
        self.end_headers()
    def _pass(self, method):
        path = self.path.split('?')[0]
        if method == 'GET' and path in ('/', '/try'): return self._send(200, page().encode(), 'text/html; charset=utf-8')
        if method == 'GET' and path == '/embed.js': return self._send(200, open(os.path.join(ROOT, 'static', 'embed.js'), 'rb').read(), 'application/javascript; charset=utf-8', {'Cache-Control': 'no-store'})
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)) if method == 'POST' else None
        hd = {k: v for k, v in self.headers.items() if k.lower() in ('content-type', 'range', 'accept')}
        try: r = requests.request(method, BACK + self.path, data=body, headers=hd, timeout=900)
        except Exception as e: return self._send(502, json.dumps({'err': 'front: ' + str(e)[:200]}).encode(), 'application/json')
        ctype = r.headers.get('Content-Type', 'application/octet-stream'); data = r.content
        if 'json' in ctype and (path == '/check' or path.startswith('/job/')):
            try:
                j = r.json(); nik = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query)).get('nikud', '') if path == '/check' else None
                if path == '/check':
                    if j.get('job'): NIK[j['job']] = nik
                    else: j = finish(j, nik)
                elif j.get('state') == 'done' and isinstance(j.get('result'), dict): j['result'] = finish(j['result'], NIK.get(path.split('/')[-1]))
                data = json.dumps(j, ensure_ascii=False).encode()
            except Exception as e: print('front: answer left as it came:', e, flush=True)
        if path == '/health' and 'json' in ctype:
            try: j = r.json(); j['version'] = VERSION; j['front'] = BACK; data = json.dumps(j).encode()
            except Exception: pass
        extra = {k: r.headers[k] for k in ('Content-Range', 'Accept-Ranges', 'Cache-Control') if k in r.headers}
        self._send(r.status_code, data, ctype, extra)
    def do_GET(self): self._pass('GET')
    def do_POST(self): self._pass('POST')

if __name__ == '__main__':
    print(f'front on {PORT}: the pages and the last steps of {ROOT} (v{VERSION}), the ears of {BACK}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
