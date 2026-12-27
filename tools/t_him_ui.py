"""v7.0, in a browser: the line's words light up as the hazzan sings them, on the lab page (static/index.html) and in the embed (static/embed.js) — at the times /him gives, only from a server that has them, and the line is as it
was when he is done; and he stops when the student begins to record.

No models and no server of ours: a stand-in answers /lyrics, /him, /ref, and gives a sound for his recording. Needs playwright and its chromium.    python -B tools/t_him_ui.py [folder for two pictures]"""
import asyncio, http.server, json, os, sys, threading, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from playwright.async_api import async_playwright
PIC = sys.argv[1] if len(sys.argv) > 1 else None; fails = []
def need(ok, *what):
    if not ok: fails.append(' '.join(map(str, what)))
    print('  ', 'ok ' if ok else 'BAD', *what)
LINES = ['תשע ושלשים. מלאכות עתה', 'קבץ נא לעמך']; LY = {'v': 1, 's': {'26': {'l': LINES, 'b': 'a.mp3', 't': {'a.mp3': '20,0;60,1;90,-1'}}}}; HIM = {2.0: [.2, 1.0, None, 2.6], 6.0: None}; NOW = {'caps': ['him']}; ASKED = []
n = 16000 * 10; WAV = b'RIFF' + (36 + 2 * n).to_bytes(4, 'little') + b'WAVEfmt ' + (16).to_bytes(4, 'little') + b'\x01\x00\x01\x00' + (16000).to_bytes(4, 'little') + (32000).to_bytes(4, 'little') + b'\x02\x00\x10\x00data' + (2 * n).to_bytes(4, 'little') + bytes(2 * n)
class Stub(http.server.BaseHTTPRequestHandler):
    def send(s, b, t='application/json'): s.send_response(200); s.send_header('Content-Type', t); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); q = dict(urllib.parse.parse_qsl(u.query)); read = lambda n: open(os.path.join(ROOT, 'static', n), encoding='utf-8').read()
        if u.path == '/': return s.send(read('index.html').encode(), 'text/html; charset=utf-8')
        if u.path == '/site': return s.send(('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div data-dikduk data-api="http://%s" data-pz="26" data-line="1"></div><script src="/embed.js"></script></body></html>' % s.headers['Host']).encode(), 'text/html; charset=utf-8')
        if u.path == '/embed.js': return s.send(read('embed.js').encode(), 'text/javascript; charset=utf-8')
        if u.path == '/lyrics': return s.send(json.dumps(LY).encode())
        if u.path == '/health': return s.send(json.dumps({'ok': True, 'version': 7.0, 'caps': NOW['caps'], 'ears': {}, 'storage': {'takes': 'temporary'}}).encode())
        if u.path == '/him': ASKED.append(q); return s.send(json.dumps({'him': HIM.get(float(q['t0']))}).encode())
        if u.path == '/ref': return s.send(json.dumps({'t0': float(q['t0']), 'words': []}).encode())
        s.send_response(404); s.end_headers()
    def log_message(s, *a): pass
SPY = "(() => { window.__aud = []; const A = window.Audio; window.Audio = function (...a) { const x = new A(...a); __aud.push(x); return x; }; })()"
async def walk(P, where, sel, fw, on):
    q = lambda n: sel % n; look = lambda: P.evaluate('([s, f]) => { const e = document.querySelector(s), a = __aud[0]; return {t: a ? a.currentTime : null, playing: !!a && !a.paused, text: e.textContent, lit: [...e.querySelectorAll(f)].filter(x => x.classList.contains("on")).length, spans: e.querySelectorAll(f).length}; }', [q('lineWords'), fw])
    await P.wait_for_selector(q('hearLine'), state='visible'); await P.wait_for_timeout(500); was = await look(); need(was['text'] == LINES[0] and was['spans'] == 0, where, 'the line as it is written', was['text'])
    need((len(ASKED) == 1 and ASKED[0] == {'f': 'a.mp3', 't0': '2', 'words': LINES[0]}) if on else not ASKED, where, 'the words\' times are asked for when the line is picked' if on else 'a server that has no such times is not asked', ASKED)
    await P.click(q('hearLine')); seen = []
    for _ in range(120):
        await P.wait_for_timeout(80); x = await look(); seen.append(x)
        if not x['playing'] and x['t'] and x['t'] > 5: break
    await P.wait_for_timeout(120); seen.append(await look())
    want = lambda t: max([0] + [i + 1 for i, s in enumerate(HIM[2.0]) if s is not None and s <= t - 2.0]); live = [x for x in seen if x['playing'] and x['t'] > 2.02]
    if not on: need(all(x['spans'] == 0 for x in seen) and len(live) > 8, where, 'and nothing lights up'); return
    off = [x for x in live if want(x['t'] - .15) > x['lit'] or x['lit'] > want(x['t'] + .1)]; need(len(live) > 8 and not off, where, 'the words light up as he sings them, one that was not heard with the next', [(round(x['t'], 1), x['lit']) for x in live[::6]], off[:2])
    need({x['lit'] for x in live} == {0, 1, 2, 4} and all(x['text'] == LINES[0] for x in seen), where, 'the text itself does not change, its full stop included'); need(seen[-1]['spans'] == 0 and not seen[-1]['playing'], where, 'when he is done the line is as it was')
    await P.click(q('hearLine')); await P.wait_for_timeout(1500); x = await look(); need(x['playing'] and x['lit'] == 2, where, 'again', x['lit'])
    if PIC: await P.screenshot(path=os.path.join(PIC, where.replace(' ', '_') + '_him.png'))
    await P.click(q('recBtn')); await P.wait_for_timeout(300); x = await look(); need(not x['playing'] and x['spans'] == 0, where, 'the student taps Record: the hazzan stops, and the line is as it was'); await P.wait_for_timeout(900); await P.click(q('recBtn')); await P.wait_for_timeout(700)
async def sound(r):
    """his recording, in parts as a player asks for them (or it could not go back to the line's beginning)"""
    a = (r.request.headers.get('range') or '').replace('bytes=', '').split('-'); i = int(a[0] or 0); j = int(a[1]) if len(a) > 1 and a[1] else len(WAV) - 1
    await r.fulfill(status=206, body=WAV[i:j + 1], headers={'Content-Type': 'audio/wav', 'Accept-Ranges': 'bytes', 'Content-Range': f'bytes {i}-{j}/{len(WAV)}'})
async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub); threading.Thread(target=srv.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{srv.server_port}'
    async with async_playwright() as p:
        B = await p.chromium.launch(args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        for where, path, sel, fw in (('the lab page', '/', '#%s', '.fw'), ('the embed', '/site', '.dk [data-r=%s]', '.dk-fw')):
            for on in (True, False):
                NOW['caps'] = ['him'] if on else ['vowel_hint']; ASKED.clear(); C = await B.new_context(viewport={'width': 400, 'height': 850}, permissions=['microphone']); P = await C.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e))); await P.add_init_script(SPY)
                await P.route('https://www.pizmonim.org/**', sound); await P.goto(base + path); await P.wait_for_timeout(700)
                if path == '/': need(await P.locator('#srv').inner_text() == 'Ready', where, 'the server is found', await P.locator('#srv').inner_text()); await P.fill('#pid', '26'); await P.click('#go'); await P.wait_for_timeout(400); await P.locator('.ln[data-k="0"]').click()
                await walk(P, where + ('' if on else ', an older server'), sel, fw, on); need(not errs, where, 'no errors on the page', errs[:3]); await C.close()
        await B.close()
    srv.shutdown()
asyncio.run(main()); print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
