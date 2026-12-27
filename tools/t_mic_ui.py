"""v7.2, in a browser: the microphone is refused, then allowed. "The microphone is blocked for this page" goes as soon as it records — for a line on the lab page (static/index.html) and in the embed
(static/embed.js), on the embed's voice card and in the booth (static/record.html): it stood there, red, over a recording that ran.

No models and no server of ours: a stand-in answers. Needs playwright and its chromium.    python -B tools/t_mic_ui.py"""
import asyncio, http.server, json, os, sys, threading, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from playwright.async_api import async_playwright
LINES = ['אנכי שמעי נגד עמי', 'קבץ נא לעמך']; LY = {'v': 1, 's': {'26': {'l': LINES, 'b': 'a.mp3', 't': {'a.mp3': '20,0;60,1;90,-1'}}, 't23': {'l': LINES, 'ln': LINES, 'b': 'tehillim-023.mp3', 't': {}}}}; fails = []
SET = {'david': {'title': 'Booth', 'intro': 'Read.', 'tasks': [{'id': k, 'words': l, 'text': '26:1', 'do': 'right'} for k, l in zip('ab', LINES)]}}
class Stub(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        p = urllib.parse.urlsplit(s.path).path; read = lambda n: open(os.path.join(ROOT, 'static', n), encoding='utf-8').read(); head = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'
        b, t, c = {'/': lambda: (read('index.html'), 'text/html', 200), '/record': lambda: (read('record.html'), 'text/html', 200), '/embed.js': lambda: (read('embed.js'), 'text/javascript', 200), '/site': lambda: (f'{head}<div data-dikduk data-api="http://{s.headers["Host"]}" data-pz="26" data-line="1"></div><script src="/embed.js"></script></body></html>', 'text/html', 200),
                   '/lyrics': lambda: (json.dumps(LY), 'application/json', 200), '/scripts': lambda: (json.dumps(SET), 'application/json', 200), '/health': lambda: (json.dumps({'ok': True, 'version': 7.2, 'caps': [], 'ears': {}, 'storage': {'takes': 'temporary'}}), 'application/json', 200)}.get(p, lambda: ('{}', 'application/json', 404))()
        b = b.encode(); s.send_response(c); s.send_header('Content-Type', t + '; charset=utf-8'); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s, *a): pass
NO = "(() => { const M = navigator.mediaDevices, g = M.getUserMedia.bind(M); window.__no = 0; M.getUserMedia = c => __no-- > 0 ? Promise.reject(new DOMException('no', 'NotAllowedError')) : g(c); })()"
async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub); threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{srv.server_port}'; E = '.dk [data-r=%s]'
    async with async_playwright() as p:
        B = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        async def lab(P): await P.fill('#pid', '26'); await P.click('#go'); await P.wait_for_timeout(300); await P.locator('.ln[data-k="0"]').click()
        async def card(P): await P.evaluate("document.querySelector('.dk [data-r=vcOpen]').click()"); await P.wait_for_timeout(300)
        async def booth(P): await P.fill('#name', 'Test'); await P.click('#begin'); await P.wait_for_timeout(300)
        async def nothing(P): pass
        for where, path, go, rec, said in (('a line on the lab page', '/', lab, '#recBtn', '#err'), ('a line in the embed', '/site', nothing, E % 'recBtn', E % 'err'), ('the voice card', '/site', card, E % 'vcRec', E % 'err'), ('the booth', '/record?set=david', booth, '#rec', '#err')):
            C = await B.new_context(viewport={'width': 390, 'height': 844}, permissions=['microphone']); await C.add_init_script(NO); P = await C.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e))); await P.goto(base + path); await P.wait_for_timeout(900); await go(P)
            text = lambda sel: P.locator(sel).inner_text(); await P.evaluate('window.__no = 1'); await P.click(rec); await P.wait_for_timeout(300); a = await text(said); r = await text(rec)
            await P.click(rec); await P.wait_for_timeout(900); b = await text(said); q = await text(rec); await P.click(rec); await P.wait_for_timeout(700); ok = a.startswith('The microphone') and 'Record' in r and not b and q.startswith('■ Stop') and not errs
            print('  ', 'ok ' if ok else 'BAD', f'{where}: refused: "{a[:44]}…"; recording ({q}): "{b[:44]}"', *errs[:2])
            if not ok: fails.append(where)
            await C.close()
        await B.close()
    srv.shutdown()
asyncio.run(main()); print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
