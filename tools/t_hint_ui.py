"""v6.9, in a browser: the one vowel hint of a sung line, on the lab page (static/index.html) and in the embed (static/embed.js): asked for when it
should be, shown under the notes on a ticked word, never on another; and not asked by a site that says data-hint="0".

No models and no server of ours: a stand-in answers /lyrics, /ref and /check with made-up answers.
Needs playwright and its chromium.    python -B tools/t_hint_ui.py [folder for two pictures]"""
import asyncio, http.server, json, os, sys, threading, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from playwright.async_api import async_playwright
import rule
PIC = sys.argv[1] if len(sys.argv) > 1 else None; fails = []
def need(ok, *what):
    if not ok: fails.append(' '.join(map(str, what)))
    print('  ', 'ok ' if ok else 'BAD', *what)
LINE = 'תשע ושלשים מלאכות'; W = LINE.split(); LY = {'v': 1, 's': {'26': {'l': [LINE], 'b': 'a.mp3', 't': {'a.mp3': '20,0;80,-1'}}}}; NOW = {'said': [1, 1, 1], 'hint': None}; ASKED = []
H = lambda i, page='O', fam=('oh-oo', 'ah'): {'i': i, 'k': 1, 'page': page, 'haz': page, 'you': 'A', 'fam': list(fam), 'margin': 4.2, 'word': W[i], 'pointed': W[i]}
def answer(ask):
    good = dict(skel=.9, hskel=.9, vskel=.9, kept=1.0, drop=-30, swap=-60, drop_ph=-9, swap_ph=-9, pw=.1); bad = dict(skel=.01, hskel=.01, vskel=.01, kept=.0, drop=5, swap=-60, drop_ph=1, swap_ph=-9, pw=.99)
    TW = [{'w': w, 'n': 3, 'cons': [], 'notes': [], 'throat': [], 'miss': [], 'phones': ['a'], 't0': 1.2 * i, 't1': 1.2 * i + 1.1, **(good if ok else bad), 'said': .97 if ok else .1, 'gone': .01 if ok else .3} for i, (w, ok) in enumerate(zip(W, NOW['said']))]
    o = {'words': W, 'take': {'dur': 5.8, 'snr': 40, 'words': TW, 'phones': [{'p': 'a', 't': .1 * i} for i in range(30)], 'gap': .1, 'rival': None}, 'fit': [{'fit': .8, 't0': 0, 't1': 1}] * 3, 'vowels': None, 'ref': {'t0': 2.0, 't1': 8.0, 'words': [{'w': w, 't0': 1.2 * i, 't1': 1.2 * i + 1.1, 'throat': [], 'phones': ['a']} for i, w in enumerate(W)]}}
    if ask: o['vowel_hint'] = {'bar': 3.0, 'vowels': 8, 'ears': 'x', 'hint': NOW['hint']}
    sm = rule.summarize(o); o['score_parts'] = rule.score_parts(o, sm); o['score'] = rule.score_of(o['score_parts'], sm['marks']); return o
class Stub(http.server.BaseHTTPRequestHandler):
    def send(s, b, t='application/json'): s.send_response(200); s.send_header('Content-Type', t); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); page = lambda body: ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>' + body + '</body></html>').encode(); read = lambda n: open(os.path.join(ROOT, 'static', n), encoding='utf-8').read()
        if u.path == '/': return s.send(read('index.html').encode(), 'text/html; charset=utf-8')
        if u.path in ('/site', '/site0'): return s.send(page(f'<div data-dikduk data-api="http://{s.headers["Host"]}" data-pz="26" data-line="1"{" data-hint=0" if u.path == "/site0" else ""}></div><script src="/embed.js"></script>'), 'text/html; charset=utf-8')
        if u.path == '/embed.js': return s.send(read('embed.js').encode(), 'text/javascript; charset=utf-8')
        if u.path == '/lyrics': return s.send(json.dumps(LY).encode())
        if u.path == '/health': return s.send(json.dumps({'ok': True, 'version': 6.9, 'caps': ['vowel_hint'], 'ears': {}, 'storage': {'takes': 'temporary'}}).encode())
        if u.path == '/ref': return s.send(json.dumps({'t0': 2.0, 'words': []}).encode())
        s.send_response(404); s.end_headers()
    def do_POST(s): s.rfile.read(int(s.headers.get('Content-Length') or 0)); ask = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(s.path).query)).get('hint'); ASKED.append(ask); s.send(json.dumps(answer(ask)).encode())
    def log_message(s, *a): pass
WAV = b'RIFF' + (36 + 32000).to_bytes(4, 'little') + b'WAVEfmt ' + (16).to_bytes(4, 'little') + b'\x01\x00\x01\x00' + (16000).to_bytes(4, 'little') + (32000).to_bytes(4, 'little') + b'\x02\x00\x10\x00data' + (32000).to_bytes(4, 'little') + bytes(32000)
async def walk(P, where, sel, tile, on):
    q = lambda n: sel % n; text = lambda n: P.evaluate('s => { const e = document.querySelector(s); return !e || e.hidden ? null : e.textContent; }', q(n))
    async def check(said, hint):
        NOW.update(said=said, hint=hint)
        if await P.evaluate('s => { const e = document.querySelector(s); return !!e && e.offsetParent !== null; }', q('againLine')): await P.click(q('againLine')); await P.wait_for_timeout(200)
        await P.set_input_files(q('file'), {'name': 't.wav', 'mimeType': 'audio/wav', 'buffer': WAV}); await P.wait_for_timeout(250); await P.click(q('check')); await P.wait_for_timeout(700); return await text('vhint')
    t = await check([1, 1, 1], H(1))
    if not on: need(ASKED[-1] is None and t is None, where, 'a site that says data-hint="0": the hint is not asked for, and none is shown', ASKED[-1], t); return
    need(ASKED[-1] == '1', where, 'a sung line with a hazzan: the hint is asked for'); need(t is not None and W[1] in t and 'the hazzan sings “oh” there, and yours sounded more like “ah”' in t and 'A hint, not a mark' in t, where, 'the hint, in words', t)
    if PIC: await P.screenshot(path=os.path.join(PIC, where.replace(' ', '_') + '_hint.png'), full_page=True)
    await P.evaluate('window.__n = 0; document.addEventListener("click", e => { if (e.target.closest("[data-i=\\"1\\"]")) __n++; }, true)'); await P.click(q('vhint') + ' button'); need(await P.evaluate('__n') == 1, where, 'its button plays that word (as a tap on it does)')
    need((await P.evaluate('s => [...document.querySelectorAll(s)].map(b => b.querySelector("small").textContent)', tile)) == ['✓'] * 3, where, 'the marks are what they were: the hint is not a mark')
    need(await check([1, 0, 1], H(1)) is None, where, 'on a word that is not ticked: nothing'); need(await check([1, 1, 1], None) is None, where, 'nothing to say: nothing is said'); need(await check([1, 1, 1], H(0, 'E', ('eh-ee', 'oh-oo'))) is not None, where, 'and again when there is one')
    need(not await P.evaluate('document.documentElement.scrollWidth > innerWidth'), where, 'nothing wider than the phone')
async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub); threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{srv.server_port}'
    async with async_playwright() as p:
        B = await p.chromium.launch()
        for where, path, sel, tile, on in (('the lab page', '/', '#%s', '#res .w', True), ('the embed', '/site', '.dk [data-r=%s]', '.dk .dk-w', True), ('the embed, hints off', '/site0', '.dk [data-r=%s]', '.dk .dk-w', False)):
            C = await B.new_context(viewport={'width': 400, 'height': 850}, device_scale_factor=2); P = await C.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e))); await P.goto(base + path); await P.wait_for_timeout(900)
            if path == '/': await P.fill('#pid', '26'); await P.click('#go'); await P.wait_for_timeout(500); await P.locator('.ln[data-k="0"]').click()
            await walk(P, where, sel, tile, on); need(not errs, where, 'no errors on the page', errs[:3]); await C.close()
        await B.close()
    srv.shutdown()
asyncio.run(main()); print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
