"""v6.7, in a browser: a recording that is cut at its edge, the button that says when to sing, and the hazzan's line from
where he begins it — on the lab page (static/index.html) and in the embed (static/embed.js).

No models and no server of ours: a stand-in answers /lyrics (two made-up lines), /ref (a line that begins 1.4 s before
its time) and /check (made-up answers), and the browser's own stand-in microphone is recorded.
Needs playwright and its chromium.    python -B tools/t_edge_ui.py [folder for two pictures]"""
import asyncio, copy, http.server, json, os, sys, threading, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from playwright.async_api import async_playwright
import edges as ED, words as WD, rule
PIC = sys.argv[1] if len(sys.argv) > 1 else None
fails = []
def need(ok, *what):
    if not ok: fails.append(' '.join(map(str, what)))
    print('  ', 'ok ' if ok else 'BAD', *what)
LINES = ['תשע ושלשים מלאכות', 'קבץ נא לעמך בהר קדש']; LY = {'v': 1, 's': {'26': {'l': LINES, 'b': 'a.mp3', 't': {'a.mp3': '20,0;80,1;140,-1'}}}}

def answer(said, hot, moved=True):
    """an answer of the server for the line with that many words: said = is each word heard? hot: which edge of the recording
       is in the middle of the singing"""
    W = next(l for l in LINES if len(l.split()) == len(said)).split(); L = [(.1 + 1.2 * i, 1.3 + 1.2 * i) for i in range(len(W))]
    good = dict(skel=.9, hskel=.9, vskel=.9, kept=1.0, drop=-30, swap=-60, drop_ph=-9, swap_ph=-9, pw=.1); bad = dict(skel=.01, hskel=.01, vskel=.01, kept=.0, drop=40, swap=-60, drop_ph=15, swap_ph=-9, pw=.99)
    TW = [{'w': w, 'n': 3, 'cons': [], 'notes': [], 'throat': [], 'miss': [], 'phones': ['a'], 't0': a, 't1': b, **(good if ok else bad), 'said': .97 if ok else .02, 'gone': .01 if ok else .98} for w, (a, b), ok in zip(W, L, said)]
    o = {'words': W, 'take': {'dur': 5.8, 'snr': 40, 'words': TW, 'phones': [{'p': 'a', 't': .1 * i} for i in range(30)], 'gap': .1, 'rival': None, 'edge': {'lead': 0, 'tail': 0, 'hot': hot}}, 'fit': [{'fit': .8 if ok else .01, 't0': a, 't1': b} for (a, b), ok in zip(L, said)], 'words_said': True, 'vowels_off': 'sung', 'vowel_names': {}}
    WD.edge_guard(o); R = {'t0': 2.0, 't1': 8.0, 'from': .6 if moved else 2.0, 'words': [{'w': w, 't0': a, 't1': b, 'throat': [], 'phones': ['a']} for w, (a, b) in zip(W, L)]}
    o['ref'] = ED.page_ref(R); sm = rule.summarize(o); o['score_parts'] = rule.score_parts(o, sm); o['score'] = rule.score_of(o['score_parts'], sm['marks']); return o, sm['marks']
CASES = {'a clipped start': ([0, 1, 1], 'start', 'starts in the middle', ['unsure', 'ok', 'ok']), 'a clipped end': ([1, 1, 0], 'end', 'stops in the middle', ['ok', 'ok', 'unsure']), 'clipped both ways': ([0, 1, 1, 1, 0], 'both', 'starts and stops', ['unsure', 'ok', 'ok', 'ok', 'unsure']),
         'a first word left out, quiet before it': ([0, 1, 1], None, None, ['off', 'ok', 'ok']), 'clipped, and every word heard': ([1, 1, 1], 'both', None, ['ok', 'ok', 'ok']), 'clipped, and a hole in the middle': ([1, 0, 1], 'both', None, ['ok', 'off', 'ok'])}
NOW = {'case': None}
class Stub(http.server.BaseHTTPRequestHandler):
    def send(s, b, t='application/json'): s.send_response(200); s.send_header('Content-Type', t); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); q = dict(urllib.parse.parse_qsl(u.query)); page = lambda body: ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}[hidden]{display:none!important}</style></head><body>' + body + '</body></html>').encode()
        read = lambda n: open(os.path.join(ROOT, 'static', n), encoding='utf-8').read()
        if u.path == '/': return s.send(page(read('index.html')), 'text/html; charset=utf-8')
        if u.path == '/site': return s.send(page(f'<div data-dikduk data-api="http://{s.headers["Host"]}" data-pz="26" data-line="1"></div><script src="/embed.js"></script>'), 'text/html; charset=utf-8')
        if u.path == '/embed.js': return s.send(read('embed.js').encode(), 'text/javascript; charset=utf-8')
        if u.path == '/lyrics': return s.send(json.dumps(LY).encode())
        if u.path == '/health': return s.send(json.dumps({'ok': True, 'version': 6.7, 'caps': [], 'ears': {}, 'storage': {'takes': 'temporary'}}).encode())
        if u.path == '/ref': return s.send(json.dumps({'t0': float(q['t0']), 'from': round(float(q['t0']) - 1.4, 2), 'words': []}).encode())
        s.send_response(404); s.end_headers()
    def do_POST(s): s.rfile.read(int(s.headers.get('Content-Length') or 0)); s.send(json.dumps(answer(*CASES[NOW['case']][:2])[0]).encode())
    def log_message(s, *a): pass

SPY = """(() => { window.__play = []; const d = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, 'currentTime');
 Object.defineProperty(HTMLMediaElement.prototype, 'currentTime', { get() { return d.get.call(this); }, set(v) { if (!String(this.dataset.src || '').startsWith('blob:')) __play.push(v); return d.set.call(this, v); } }); })();"""
async def walk(P, where, sel, tiles):
    q = lambda n: sel % n
    text = lambda n: P.evaluate('s => { const e = document.querySelector(s); return !e || e.hidden ? null : e.textContent; }', q(n))
    await P.wait_for_selector(q('recBtn'), state='visible'); await P.wait_for_timeout(600)
    await P.click(q('hearLine')); need((await P.evaluate('__play.pop()')) == .6, where, '▶ plays his line from where he begins it, not from the site\'s time (2.0)')
    for name, (said, hot, line, marks) in CASES.items():
        NOW['case'] = name; await P.evaluate("""s => { window.__log = []; const el = document.querySelector(s); if (window.__mo) __mo.disconnect(); window.__mo = new MutationObserver(() => __log.push(el.textContent)); __mo.observe(el, { childList: true, characterData: true, subtree: true }); }""", q('recBtn'))
        await P.click(q('recBtn')); await P.wait_for_timeout(1100); note = await text('recNote')
        if name == 'a clipped start':
            log = await P.evaluate('__log'); need(log[0] == 'Wait…' and log[1].startswith('■ Stop · 0.0') and note.startswith('Sing now'), where, 'the button: wait, then stop; the line under it says when to sing', log[:2], note)
            await P.click(q('recBtn')); await P.click(q('recBtn')); await P.wait_for_timeout(120); need((await text('recBtn') or '').startswith('■ Stop'), where, 'Stop keeps listening a moment more (tapped twice: once)'); await P.wait_for_timeout(600)
        else: await P.click(q('recBtn')); await P.wait_for_timeout(650)
        need(await text('took') is not None and not await P.evaluate('s => document.querySelector(s).hidden', q('check')), where, name + ': the take is there', await text('took')); await P.click(q('check')); await P.wait_for_timeout(500)
        e = await text('edge'); got = await P.evaluate('s => [...document.querySelectorAll(s)].map(b => b.querySelector("small").textContent)', tiles); lab = {'ok': '✓', 'unsure': 'couldn’t hear', 'off': 'missing'}
        need((e is None) == (line is None) and (line is None or line in e), where, name + ': the line about the recording', e); need(got == [lab[m] for m in marks], where, name + ': the words', got); need(answer(said, hot)[1] == marks, where, name + ': as the server counts them')
        say = await text('say'); need(line is None or 'closer' not in say, where, name + ': one piece of advice, not two', say)
        if name == 'a clipped start':
            await P.evaluate('__play = []'); await P.locator(tiles).first.click(); await P.wait_for_timeout(100); need(abs((await P.evaluate('__play[0]')) - (2.0 + .1 - 1.4 - .1)) < .002, where, 'a tap on the first word plays him there', await P.evaluate('__play[0]'))
            if PIC: await P.screenshot(path=os.path.join(PIC, where.replace(' ', '_') + '.png'), full_page=True)
        await P.click(q('againLine')); await P.wait_for_timeout(200)
    need(not await P.evaluate('document.documentElement.scrollWidth > innerWidth'), where, 'nothing wider than the phone')

async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub); threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{srv.server_port}'
    async with async_playwright() as p:
        B = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        for where, path, sel, tiles in (('the lab page', '/', '#%s', '#res .w'), ('the embed', '/site', '.dk [data-r=%s]', '.dk .dk-w')):
            C = await B.new_context(viewport={'width': 400, 'height': 850}, device_scale_factor=2, permissions=['microphone']); await C.add_init_script(SPY); P = await C.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e))); print(where)
            await P.goto(base + path); await P.wait_for_timeout(900)
            if path == '/': await P.fill('#pid', '26'); await P.click('#go'); await P.wait_for_timeout(500); await P.locator('.ln[data-k="0"]').click()
            await walk(P, where, sel, tiles); need(not errs, where, 'no errors on the page', errs[:3]); await C.close()
        await B.close()
    srv.shutdown()
asyncio.run(main()); print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
