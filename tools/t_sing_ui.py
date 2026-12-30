"""v7.1, in a browser: "Sing the whole pizmon" in the embed (static/embed.js) — the button is there only on a server that can follow one; the words to sing from; one recording, sent once; the lines as they are found and checked;
what is said at the end; a word plays the hazzan and then the singer; a line can be practiced by itself; and nothing of an answer that comes after the person has gone elsewhere.

No models and no server of ours: a stand-in answers. Needs playwright and its chromium.    python -B tools/t_sing_ui.py [folder for pictures]"""
import asyncio, http.server, json, os, sys, threading, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from playwright.async_api import async_playwright
PIC = sys.argv[1] if len(sys.argv) > 1 else None; fails = []
def need(ok, *what):
    if not ok: fails.append(' '.join(map(str, what)))
    print('  ', 'ok ' if ok else 'BAD', *what)
LINES = ['אנכי שמעי. נגד עמי', 'קבץ נא לעמך', 'חי זוכר הברית']; LY = {'v': 1, 's': {'26': {'l': LINES, 'b': 'a.mp3', 't': {'a.mp3': '20,0;60,1;90,-1'}}, '27': {'l': LINES, 'b': 'a.mp3', 't': {'a.mp3': '20,0;60,1;90,-1', 'b.mp3': '30,0;70,1;95,-1'}}, 't23': {'l': LINES[:2], 'ln': LINES[:2], 'b': 'tehillim-023.mp3', 't': {}}}}
def w(t, m, a, b=None, **k): return {'w': t, 'm': m, 'you': [a, a + .5], 'him': [b, b + .5] if b else None, **k}
def line(k, frm, to, words, kind='line', **o): return {'k': k, 'kind': kind, 'from': frm, 'to': to, 'say': None, 'words': words, 'swapped': [], **o}
raw = lambda l: {**l, 'words': [{'w': x['w'], 'm': None, 'you': None, 'him': None} for x in l['words']], 'swapped': []}
A = line(0, 1.0, 4.0, [w('אנכי', 'ok', 1, 2.1), w('שמעי', 'off', 2, 3), w('נגד', 'unsure', 2.6, 4), w('עמי', 'ok', 3.2, 5, throat=['ע'])]); B = line(1, 5.0, 7.0, [w('קבץ', 'ok', 5), w('נא', 'ok', 5.6), w('לעמך', 'ok', 6.2)], 'line'); C = raw(line(2, 11.0, 12.0, [w('זוכר', None, 11), w('הברית', None, 11.5)], 'again'))
base = {'pid': '26', 'ref': 'a.mp3', 'dur': 13.0, 'lost': [{'from': 7.5, 'to': 10.5}], 'unheard': [3, 5], 'followed': 2, 'of': 3, 'todo': 2}; STEP = [None, {**base, 'done': 0, 'lines': [raw(A), raw(B), C]}, {**base, 'done': 1, 'lines': [A, raw(B), C]}, {**base, 'done': 2, 'lines': [A, B, C], 'count': {'lines': 2, 'words': 7, 'ok': 5, 'unsure': 1, 'off': 1}}]
A2 = line(0, 1.0, 4.0, [w('אנכי', 'ok', 1, 2.1), w('שמעי', 'off', 2, 3), w('נגד', 'off', 2.6, 4), w('עמי', 'off', 3.2, 5)], swapped=[2])
OTHER = {'swapped': {**base, 'done': 1, 'todo': 1, 'lines': [A2], 'count': {'lines': 1, 'words': 4, 'ok': 1, 'unsure': 0, 'off': 3}}, 'no line checked': {**base, 'done': 2, 'lines': [{**raw(A), 'err': True}, {**raw(B), 'err': True}], 'lost': [], 'count': {'lines': 0, 'words': 0, 'ok': 0, 'unsure': 0, 'off': 0}}}
NOW = {'caps': ['sing', 'him'], 'n': 0, 'hold': False, 'say': None, 'none': False, 'end': None, 'breaks': False, 'slow': 0, 'keeps': 'temporary', 'words': '', 'ask': (0, True)}; GOT = []; ASKED = []
n = 16000 * 12; WAV = b'RIFF' + (36 + 2 * n).to_bytes(4, 'little') + b'WAVEfmt ' + (16).to_bytes(4, 'little') + b'\x01\x00\x01\x00' + (16000).to_bytes(4, 'little') + (32000).to_bytes(4, 'little') + b'\x02\x00\x10\x00data' + (2 * n).to_bytes(4, 'little') + bytes(2 * n)
class Stub(http.server.BaseHTTPRequestHandler):
    def send(s, b, t='application/json', code=200): s.send_response(code); s.send_header('Content-Type', t); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_POST(s):
        u = urllib.parse.urlsplit(s.path); body = s.rfile.read(int(s.headers.get('content-length') or 0))
        if u.path == '/sing': GOT.append((dict(urllib.parse.parse_qsl(u.query)), len(body), s.headers.get('content-type'))); NOW['n'] = 0; return s.send(json.dumps({'err': NOW['say']} if NOW['say'] else {'job': 'j1'}).encode(), code=429 if NOW['say'] else 202)
        if u.path == '/check': NOW['words'] = dict(urllib.parse.parse_qsl(u.query))['words']; return s.send(b'{"job": "c1"}', code=202)
        if u.path == '/review': ASKED.append(json.loads(urllib.parse.unquote(s.headers['x-dk-meta']))); wait, ok = NOW['ask']; time.sleep(wait); return s.send(json.dumps({'id': 'r%d' % len(ASKED), 'token': 't'} if ok else {'err': 'the disk is full'}).encode(), code=200 if ok else 503)
        s.send(b'{}', code=404)
    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/': return s.send(open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read().encode(), 'text/html; charset=utf-8')
        if u.path == '/site': return s.send(('<!doctype html><html lang="en" dir="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0;background:#2A1317;font-family:system-ui}</style></head><body>%s<script>window.__whole=[]</script><script src="/embed.js"></script></body></html>' % (q.get('dir') or 'ltr', '<div data-dikduk data-api="http://%s" data-pz="%s"%s></div>' % (s.headers['Host'], q.get('pz') or '26', ' data-whole="1"' if q.get('whole') else '') * int(q.get('n') or 1))).encode(), 'text/html; charset=utf-8')
        if u.path == '/embed.js': return s.send(open(os.path.join(ROOT, 'static', 'embed.js'), encoding='utf-8').read().encode(), 'text/javascript; charset=utf-8')
        if u.path == '/lyrics': time.sleep(NOW['slow']); return s.send(json.dumps(LY).encode())
        if u.path == '/own': return s.send(('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="d"></div><script src="/embed.js"></script><script>Dikduk.mount(document.getElementById("d"), {api: location.origin, pz: "26", lyrics: %s})</script></body></html>' % json.dumps({'v': 1, 's': {'26': LY['s']['26']}})).encode(), 'text/html; charset=utf-8')
        if u.path == '/health': return s.send(json.dumps({'ok': True, 'version': 7.1, 'caps': NOW['caps'] and NOW['caps'] + ['meta_header'], 'ears': {}, 'reviews': True, 'storage': {'takes': NOW['keeps']}}).encode())
        if u.path == '/job/c1':   # a line's check: every word was said
            W = NOW['words'].replace('.', '').split(); T = [{'w': x, 'n': 3, 'skel': 1.0, 'hskel': .9, 'kept': 1.0, 'pw': 0.0, 'said': .95, 'gone': 0.0, 't0': .3 + .4 * i, 't1': .6 + .4 * i, 'throat': [], 'miss': [], 'vow': [], 'notes': []} for i, x in enumerate(W)]
            return s.send(json.dumps({'state': 'done', 'result': {'words': W, 'take': {'words': T, 'dur': 3.0, 'phones': ['a'] * 20, 'gap': .05, 'rival': None, 'snr': 40}, 'ref': None, 'fit': None, 'vowel_names': {}, 'server': 'stand-in'}}).encode())
        if u.path.startswith('/review/'): return s.send(b'{"state": "waiting"}')
        if u.path == '/job/j1':
            if not NOW['hold']: NOW['n'] = min(NOW['n'] + 1, 3)
            i = NOW['n']; J = {'state': 'done' if i == 3 else 'running', 'stage': 'checking line', 'queued': 0}
            if NOW['none']: J['result' if i == 3 else 'part'] = {**base, 'done': 0, 'todo': 0, 'lines': [], 'lost': [], 'count': {'lines': 0, 'words': 0, 'ok': 0, 'unsure': 0, 'off': 0}}
            elif i: J['result' if i == 3 else 'part'] = OTHER[NOW['end']] if i == 3 and NOW['end'] else STEP[i]
            if NOW['breaks'] and i == 3: J = {'state': 'error', 'err': 'the ears stopped'}
            return s.send(json.dumps(J).encode())
        if u.path == '/him': return s.send(b'{"him": null}')
        if u.path == '/ref': return s.send(json.dumps({'t0': float(q['t0']), 'words': []}).encode())
        s.send(b'{}', code=404)
    def log_message(s, *a): pass
SPY = "(() => { window.__aud = []; const A = window.Audio; window.Audio = function (...a) { const x = new A(...a); x.__src = String(a[0]); x.__log = []; const p = x.play.bind(x); x.play = () => { x.__log.push(Math.round(x.currentTime * 100) / 100); return p(); }; __aud.push(x); return x; }; const M = navigator.mediaDevices, g = M.getUserMedia.bind(M); window.__mics = []; window.__late = 0; M.getUserMedia = async c => { await new Promise(r => setTimeout(r, __late)); const s = await g(c); __mics.push(s); return s; }; })()"
S = '.dk [data-r=%s]'
async def sound(r):
    a = (r.request.headers.get('range') or '').replace('bytes=', '').split('-'); i = int(a[0] or 0); j = int(a[1]) if len(a) > 1 and a[1] else len(WAV) - 1
    await r.fulfill(status=206, body=WAV[i:j + 1], headers={'Content-Type': 'audio/wav', 'Accept-Ranges': 'bytes', 'Content-Range': f'bytes {i}-{j}/{len(WAV)}'})
async def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Stub); threading.Thread(target=srv.serve_forever, daemon=True).start(); base_ = f'http://127.0.0.1:{srv.server_port}'
    async with async_playwright() as p:
        X = await p.chromium.launch(args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        async def page(path):
            C_ = await X.new_context(viewport={'width': 390, 'height': 844}, permissions=['microphone']); P = await C_.new_page(); P.errs = []; P.on('pageerror', lambda e: P.errs.append(str(e))); await P.add_init_script(SPY); await P.route('https://www.pizmonim.org/**', sound); await P.goto(base_ + path); await P.wait_for_timeout(700); return P
        text = lambda P, r: P.locator(S % r).inner_text(); vis = lambda P, r: P.locator(S % r).is_visible(); shot = lambda P, n: P.screenshot(path=os.path.join(PIC, n + '.png'), full_page=True) if PIC else asyncio.sleep(0)
        # 1. an older server
        NOW['caps'] = ['him']; P = await page('/site'); need(await vis(P, 'lines') and not await vis(P, 'whole'), 'an older server: the lines, and no such button'); await P.context.close()
        P = await page('/site?whole=1'); need(await vis(P, 'lines') and not await vis(P, 'sw'), 'and a page that asks for it opens on the lines all the same'); await P.context.close()
        # ... and the lab page: it finds its server, opens what its address asks for, and shows the way to the whole only where there is one
        for caps in (['him'], ['sing', 'him'], None):
            NOW['caps'] = caps; P = await page('/?pz=26&line=2'); st = await P.locator('#srv').inner_text(); need(st == 'Ready' and LINES[1] in await P.locator('#lineWords').inner_text() and await P.locator('#wholeP').is_visible() == bool(caps and 'sing' in caps) and not P.errs, 'the lab page,', caps, '->', st, P.errs[:2]); await P.context.close()
        # 2. from the lines to the whole
        NOW['caps'] = ['sing', 'him']; P = await page('/site'); need(await vis(P, 'whole') and await text(P, 'whole') == 'Sing the whole pizmon', 'the button is there'); await P.click(S % 'whole'); await P.wait_for_timeout(200)
        need(await vis(P, 'sw') and not await vis(P, 'lines') and [x.strip() for x in (await text(P, 'swText')).split('\n') if x.strip()] == LINES, 'the words to sing from'); await shot(P, 'sing_1_words')
        await P.click(S % 'swRec'); await P.wait_for_timeout(1500); r = await text(P, 'swRec'); need(r.startswith('■ Stop · 0:0') and 'Sing now' in await text(P, 'swNote'), 'it records, and says so', r); await P.click(S % 'swRec'); await P.wait_for_timeout(900)
        need(len(GOT) == 1 and {k: v for k, v in GOT[0][0].items() if k != 'me'} == {'pid': '26', 'ref': 'a.mp3'} and len(GOT[0][0]['me']) >= 6 and GOT[0][1] > 1000 and GOT[0][2].startswith('audio/'), 'sent once, with the pizmon and the hazzan', GOT)
        await P.wait_for_selector('.dk-wl', timeout=9000); need(await text(P, 'swSay') == 'I found 2 lines. Checking them one by one…' and await P.locator('.dk-wl').count() == 4 and await P.locator('.dk-wl.wait').count() == 2 and not await vis(P, 'swSing'), 'the lines that were found, before they are checked', await text(P, 'swSay')); need((await text(P, 'swKey')).endswith('Pale: not checked yet.'), 'and what the pale ones are', await text(P, 'swKey')); await shot(P, 'sing_2_found')
        await P.wait_for_selector('.dk-wd.off', timeout=9000); need(await P.locator('.dk-wl.wait').count() == 1 and await P.locator('.dk-wd.off').count() == 1, 'the first is checked'); await P.wait_for_selector(S % 'swAgain', state='visible', timeout=9000)
        need(await text(P, 'swSay') == '5 of 7 words came through, in the 2 lines you sang. Missing: 1. I couldn’t hear 1 clearly.', 'the end of it', await text(P, 'swSay')); need('Pale' not in await text(P, 'swKey') and await vis(P, 'swKey'), 'nothing is pale any more', await text(P, 'swKey')); await shot(P, 'sing_3_done')
        rows = [' '.join((await P.locator('.dk-wl').nth(i).inner_text()).split()) for i in range(4)]; need('Line 1 · 0:01' in rows[0] and 'Missing: שמעי' in rows[0] and 'the ע was said like alef' in rows[0], 'the first line: what is missing, and its throat letter', rows[0])
        need('I could not follow you here' in rows[2] and '0:07' in rows[2], 'what was not followed, in its place', rows[2]); need('Line 3' in rows[3] and 'the end of it, once more' in rows[3] and 'Practice' not in rows[3], 'a line that is not judged says so', rows[3])
        need([await P.locator('.dk-wd.' + m).count() for m in ('ok', 'unsure', 'off')] == [5, 1, 1] and await P.locator('.dk-wd.off').get_attribute('aria-label') == 'שמעי: missing' and 'did not find between the ones you sang: 4, 6.' in await text(P, 'swOut') and 'follow yet (their words are not here with vowels): 1.' in await text(P, 'swOut'), 'the marks, the lines that were not found, and how many cannot be followed')
        # 3. a word, a line
        await P.locator('.dk-wd').nth(1).click(); await P.wait_for_timeout(1500); L_ = await P.evaluate('__aud.map(a => [a.__src.slice(0, 5), a.__log])'); him = [l for s, l in L_ if s == 'https']; you = [l for s, l in L_ if s == 'blob:']
        need(len(him) == 1 and abs(him[0][-1] - 2.9) < .12 and len(you) == 1 and you[0], 'a word: the hazzan, and then the singer', L_)
        await P.locator('.dk-wd').nth(4).click(); await P.wait_for_timeout(300); L2 = await P.evaluate('__aud.map(a => [a.__src.slice(0, 5), a.__log.length])'); need([k for s, k in L2 if s == 'https'] == [1] and [k for s, k in L2 if s == 'blob:'] == [len(you[0]) + 1], 'where there is no hazzan, the singer at once', L2)
        need(await P.locator('[data-one]').nth(1).get_attribute('aria-label') == 'Practice line 2 by itself', 'a button that says which line'); await P.locator('[data-one]').nth(1).click(); await P.wait_for_timeout(300); need(await vis(P, 's3') and not await vis(P, 'sw') and LINES[1] in await text(P, 'lineWords'), 'a line is practiced by itself'); need(not P.errs, 'no errors on the page', P.errs[:3]); await P.context.close()
        # 4. opened that way; no line found; busy; an answer that comes too late
        GOT.clear(); NOW['none'] = True; P = await page('/site?whole=1'); need(await vis(P, 'sw') and not await vis(P, 'lines'), 'data-whole="1": the pizmon opens on it'); need('from beginning to end' in await P.locator('.dk-lede').inner_text(), 'and the page says what it is for')
        await P.set_input_files(S % 'swFile', {'name': 'a.m4a', 'mimeType': 'audio/mp4', 'buffer': WAV[:60000]}); await P.wait_for_timeout(5500); need((await text(P, 'swSay')).startswith('I could not follow any line') and await vis(P, 'swAgain') and len(GOT) == 1, 'a file, and no line in it: said plainly', await text(P, 'swSay'))
        NOW['none'] = False; NOW['say'] = 'busy just now'; await P.click(S % 'swAgain'); await P.wait_for_timeout(150); need(await vis(P, 'swSing') and not await vis(P, 'swSay'), 'again, from the words'); await P.set_input_files(S % 'swFile', {'name': 'a.m4a', 'mimeType': 'audio/mp4', 'buffer': WAV[:60000]}); await P.wait_for_timeout(700)
        need('busy just now' in await text(P, 'err') and await vis(P, 'swRec') and await P.locator(S % 'swRec').is_enabled() and not await vis(P, 'swBusy'), 'a server that says no: its words, and he can try again', await text(P, 'err')); NOW['say'] = None
        await P.set_input_files(S % 'swFile', {'name': 'a.m4a', 'mimeType': 'audio/mp4', 'buffer': WAV[:60000]}); await P.wait_for_timeout(1900); need(await P.locator('.dk-wl').count() == 4, 'the next one goes through'); await P.click(S % 'swLines'); await P.wait_for_timeout(3600)
        need(await vis(P, 'lines') and not await vis(P, 'sw'), 'he went back to the lines while it was checked: he is left there'); await P.locator('.dk-ln').first.click(); await P.wait_for_timeout(300); need(await vis(P, 's3') and not await vis(P, 'sw') and not P.errs, 'and picks one', P.errs[:3])
        # ... and loaded anew it goes by the same name with the server: the new recording takes the place of the one that the reload left behind
        file = {'name': 'a.m4a', 'mimeType': 'audio/mp4', 'buffer': WAV[:60000]}; GOT.clear(); Q = await page('/site?whole=1')
        for i in range(2): await Q.set_input_files(S % 'swFile', file); await Q.wait_for_timeout(500); await Q.reload(); await Q.wait_for_timeout(700)
        await Q.context.close(); Q = await page('/site?whole=1'); await Q.set_input_files(S % 'swFile', file); await Q.wait_for_timeout(500); await Q.context.close()
        me = [g[0].get('me') for g in GOT]; need(len(me) == 3 and me[0] == me[1] != me[2], 'a page loaded anew keeps its name for the server, another one has its own', me)
        # 5. a recording that is running when he leaves is dropped
        await P.locator('[data-change=s2]').click(); await P.click(S % 'whole'); GOT.clear(); await P.click(S % 'swRec'); await P.wait_for_timeout(1200); await P.click(S % 'swLines'); await P.wait_for_timeout(1000); need(not GOT, 'a recording that is running when he leaves is dropped, not sent', GOT)
        await P.click(S % 'whole'); await P.wait_for_timeout(150); need(await text(P, 'swRec') == '● Record', 'and he can begin another', await text(P, 'swRec')); await P.context.close()
        # 6. (v7.2) sent in vain: it can be sent again, but not while the next one is recorded (a tap on it took Stop away, and the microphone stayed open)
        send = lambda P: P.set_input_files(S % 'swFile', file); mics = lambda P: P.evaluate("__mics.filter(s => s.getTracks().some(t => t.readyState === 'live')).length")
        GOT.clear(); NOW['say'] = 'busy just now'; P = await page('/site?whole=1'); await send(P); await P.wait_for_timeout(600); need(await vis(P, 'swSend') and await text(P, 'swSend') == 'Check again', 'sent in vain: it can be sent again')
        NOW['say'] = None; await P.click(S % 'swRec'); await P.wait_for_timeout(1200); need(not await vis(P, 'swSend') and (await text(P, 'swRec')).startswith('■ Stop') and await mics(P) == 1, 'not while the next one is recorded', await text(P, 'swRec'))
        await P.click(S % 'swRec'); await P.wait_for_timeout(900); need(len(GOT) == 2 and await mics(P) == 0, 'that one is sent, and the microphone is closed', len(GOT), await mics(P))
        # ... a file is chosen while the microphone is being opened, and is not taken: Record as it was
        await P.wait_for_selector(S % 'swAgain', state='visible', timeout=9000); await P.click(S % 'swAgain'); NOW['say'] = 'busy just now'; await P.evaluate('window.__late = 700'); await P.click(S % 'swRec'); await send(P); await P.wait_for_timeout(1300); need(await text(P, 'swNote') == 'Phone close to your mouth, no music behind you.' and await text(P, 'swRec') == '● Record' and await mics(P) == 0, 'a file instead, while the microphone was being opened', await text(P, 'swNote')); NOW['say'] = None
        # ... the check breaks off: what was checked stays, and nothing says that it goes on; then two words that changed places, and no line checked at all
        NOW['breaks'] = True; await send(P); await P.wait_for_selector('.dk-wd.off', timeout=9000); await P.wait_for_timeout(2000); need('the ears stopped' in await text(P, 'err') and not await vis(P, 'swSay') and await vis(P, 'swKey') and await vis(P, 'swSend') and await P.locator('.dk-wl').count() == 4, 'a check that broke off does not go on saying that it checks', await vis(P, 'swSay')); NOW['breaks'] = False
        for end, want, again in (('swapped', '1 of 4 words came through, in the line you sang. Missing: 1. Out of order: 2.', False), ('no line checked', 'I found the lines you sang, but could not check them this time.', True)):
            NOW['end'] = end; await send(P); await P.wait_for_timeout(5400); need(await text(P, 'swSay') == want and await vis(P, 'swSend') == again, end + ':', await text(P, 'swSay'))
            if end == 'swapped': L_ = [await x.get_attribute('aria-label') for x in await P.locator('.dk-wd.off').all()]; need(L_ == ['שמעי: missing', 'נגד: out of order', 'עמי: out of order'] and 'Red: missing or out of order.' in await text(P, 'swKey'), '... and so say the key and the labels of the words', L_)
            else: await P.click(S % 'swSend'); need(not await vis(P, 'swSay') and await vis(P, 'swBusy'), '... which goes when it is sent again'); await P.wait_for_selector(S % 'swSay', state='visible', timeout=9000)
            NOW['end'] = None
        need(not P.errs, 'no errors on the page', P.errs[:3]); await P.context.close()
        # ... another hazzan is picked among the lines: the lines stay (the page that opens on the whole went back to it); a question that was not sent does not go along to the next line
        P = await page('/site?whole=1&pz=27'); await P.click(S % 'swLines'); await P.locator('.dk [data-r=recs] select').select_option('b.mp3'); await P.wait_for_timeout(300); need(await vis(P, 'lines') and not await vis(P, 'sw') and await P.locator('.dk [data-r=recs] select').input_value() == 'b.mp3', 'another hazzan: the lines stay')
        await P.locator('.dk-ln').first.click(); await P.evaluate("(() => { const q = r => document.querySelector('.dk [data-r=' + r + ']'); q('askForm').hidden = false; q('askNote').value = 'is my ayin right?'; })()"); await P.locator('[data-change=s2]').click(); await P.locator('.dk-ln').nth(1).click()
        need(await P.evaluate("(() => { const q = r => document.querySelector('.dk [data-r=' + r + ']'); return q('askForm').hidden && !q('askNote').value; })()"), 'a question about the last line does not go with the next one'); await P.context.close()
        # ... the words for "Tune the checker to your voice" come when he sings already: the card stays shut
        P = await page('/own'); NOW['slow'] = 2.5; await P.evaluate("document.querySelector('.dk [data-r=vcOpen]').click()"); await P.click(S % 'whole'); await P.click(S % 'swRec'); await P.wait_for_timeout(3200); need(not await vis(P, 'vc') and (await text(P, 'swRec')).startswith('■ Stop'), 'the voice card does not open over a recording'); await P.click(S % 'swLines'); NOW['slow'] = 0
        await P.evaluate("document.querySelector('.dk [data-r=vcOpen]').click()"); await P.wait_for_timeout(400); need(await vis(P, 'vc') and not P.errs, 'afterwards it does', P.errs[:3]); await P.context.close()
        # ... the site takes the checker off the page while the lines are checked, and shows it again: nothing says that it goes on, and he can send it again or sing it again
        P = await page('/site?whole=1'); await send(P); await P.wait_for_selector('.dk-wl.wait', timeout=9000); await P.evaluate("document.querySelector('.dk')._dkStop()"); await P.wait_for_timeout(2500); need([await vis(P, r) for r in ('swSay', 'swBusy', 'swSend', 'swAgain')] == [False, False, True, True], 'stopped by the site: nothing says that it goes on', [await vis(P, r) for r in ('swSay', 'swBusy', 'swSend', 'swAgain')]); await P.context.close()
        # ... two checkers on one page: each has a name of its own (with one for both, each ended the other's check), also when the page is loaded anew
        P = await page('/site?whole=1&n=2'); GOT.clear()
        for go in range(2):
            for i in range(2): await P.locator(S % 'swFile').nth(i).set_input_files(file); await P.wait_for_timeout(300)
            await P.reload(); await P.wait_for_timeout(700)
        me = [g[0].get('me') for g in GOT]; need(len(me) == 4 and me[:2] == me[2:] and me[0] != me[1], 'two checkers on one page: two names, kept', me); await P.context.close()
        P = await page('/own'); await P.evaluate("Dikduk.mount(document.getElementById('d'), {api: location.origin, pz: '26'})"); me = await P.evaluate("Object.keys(sessionStorage).filter(k => k.startsWith('dk.me'))"); need(len(me) == 1, 'mounted anew by the site: the name it had', me); await P.context.close()
        # ... a question to a hazzan is still on its way when he goes on: sent in vain it is not lost; sent, it leaves the next one alone
        NOW['keeps'] = 'persistent'; P = await page('/site')
        async def line_(k): await P.locator('.dk-ln').nth(k).click(); await P.set_input_files(S % 'file', file); await P.click(S % 'check'); await P.wait_for_selector(S % 's4', state='visible', timeout=9000); await P.wait_for_timeout(200)
        Y = "document.querySelector('.dk [data-r=recBtn]').getBoundingClientRect().top"
        async def ask(t): await P.click(S % 'askBtn'); await P.fill(S % 'askNote', t); await P.click(S % 'askSend'); await P.wait_for_timeout(100); await P.locator('[data-change=s2]').click()
        NOW['ask'] = (1.2, False); await line_(0); await ask('is my ayin right?'); await P.locator('.dk-ln').nth(1).click(); await P.wait_for_timeout(1800); need('Could not send it' in await text(P, 'err') and 'is my ayin right?' in await text(P, 'err'), 'a question sent in vain, when he is at the next line: he is told, and has his words', await text(P, 'err')); await P.locator('[data-change=s2]').click()
        NOW['ask'] = (2.5, True); await line_(0); await ask('and here?'); await line_(1); await P.click(S % 'askBtn'); await P.fill(S % 'askNote', 'one more'); await P.wait_for_timeout(2600); need(len(ASKED) == 2 and ASKED[1]['note'] == 'and here?' and await vis(P, 'askForm') and await P.locator(S % 'askNote').input_value() == 'one more' and 'Sent' not in await text(P, 'askMsg'), 'one that arrives late leaves the next one alone', await vis(P, 'askForm'), await P.locator(S % 'askNote').input_value(), await text(P, 'askMsg'))
        # ... or he sings the same line again: what was sent in vain is said where he is, and a question he writes meanwhile is not taken for the one that was sent
        await P.context.close(); P = await page('/site'); NOW['ask'] = (2.5, False); await line_(0); await P.click(S % 'askBtn'); await P.fill(S % 'askNote', 'my het?'); await P.click(S % 'askSend'); await P.wait_for_timeout(100); await P.click(S % 'againLine'); await P.click(S % 'recBtn')
        await P.wait_for_timeout(1200); y = await P.evaluate(Y); await P.wait_for_timeout(1800); got = [await text(P, 'err'), await P.evaluate(Y) == y, (await text(P, 'recBtn'))[:6]]; need(got == ['', True, '■ Stop'], 'sent in vain while he sings the line again: nothing is said and Stop stays where it is', got)
        await P.click(S % 'recBtn'); await P.wait_for_timeout(1300); need('Could not send it' in await text(P, 'err') and 'my het?' in await text(P, 'err'), '... he is told when he has sung', await text(P, 'err')); await P.context.close()
        P = await page('/site'); NOW['ask'] = (3, True); await line_(0); await P.click(S % 'askBtn'); await P.fill(S % 'askNote', 'the first'); await P.click(S % 'askSend'); await P.wait_for_timeout(100); await P.click(S % 'againLine'); await P.set_input_files(S % 'file', file); await P.click(S % 'check')
        await P.wait_for_selector(S % 's4', state='visible', timeout=9000); await P.fill(S % 'askNote', 'the second'); await P.wait_for_timeout(3200); got = [ASKED[-1]['note'], await vis(P, 'askForm'), await P.locator(S % 'askNote').input_value(), await text(P, 'askMsg')]; need(got == ['the first', True, 'the second', ''], 'one that arrives late leaves a new one about the same line alone', got)
        # ... a question without words is no word for the next one's form; what he writes on is not sent, and stays; and the site that stops the checker meanwhile does not take the "Sent" away
        await P.context.close(); P = await page('/site'); NOW['ask'] = (3, True); await line_(0); await P.click(S % 'askBtn'); await P.click(S % 'askSend'); await P.wait_for_timeout(100); await P.click(S % 'againLine'); await P.set_input_files(S % 'file', file); await P.click(S % 'check')
        await P.wait_for_selector(S % 's4', state='visible', timeout=9000); await P.wait_for_timeout(3200); need(await vis(P, 'askForm') and 'Sent' not in await text(P, 'askMsg'), 'one without words arrives late: the form of the next take stays', await vis(P, 'askForm'), await text(P, 'askMsg')); await P.context.close()
        P = await page('/site'); NOW['ask'] = (1, True); await line_(0); await P.click(S % 'askBtn'); await P.fill(S % 'askNote', 'my het?'); await P.click(S % 'askSend'); await P.fill(S % 'askNote', 'my het? and the ayin?'); await P.wait_for_timeout(1500)
        got = [ASKED[-1]['note'], await P.locator(S % 'askNote').input_value(), 'Sent' in await text(P, 'askMsg')]; need(got == ['my het?', 'and the ayin?', True], 'what he wrote on while it was sent stays in the box', got); await P.context.close()
        P = await page('/site'); await line_(0); await P.click(S % 'askBtn'); await P.fill(S % 'askNote', 'my het?'); await P.click(S % 'askSend'); await P.evaluate("document.querySelector('.dk')._dkStop()"); await P.wait_for_timeout(1500)
        got = [await vis(P, 'askForm'), 'Sent' in await P.evaluate("document.querySelector('.dk [data-r=askMsg]').textContent")]; need(got == [False, True], 'stopped by the site meanwhile: "Sent" all the same', got)
        await P.context.close(); P = await page('/own'); await line_(0); await P.click(S % 'askBtn'); await P.fill(S % 'askNote', 'my het?'); await P.click(S % 'askSend'); await P.wait_for_timeout(100); await P.evaluate("Dikduk.mount(document.getElementById('d'), {api: location.origin, pz: '26'})"); await P.wait_for_timeout(1800)
        need(await vis(P, 'qs'), 'the site mounts the checker anew meanwhile: his question stands in its list')
        need(not P.errs, 'no errors on the page', P.errs[:3]); await P.context.close(); NOW['keeps'] = 'temporary'
        # ... on a page that is written from right to left the numbers of an English sentence stand where they belong, and the words of a line in their order
        for d in ('ltr', 'rtl'):
            P = await page('/site?whole=1&dir=' + d); await send(P); await P.wait_for_selector(S % 'swAgain', state='visible', timeout=9000); at = await P.evaluate("(() => { const e = document.querySelector('.dk [data-r=swSay]').firstChild, r = document.createRange(), x = i => { r.setStart(e, i); r.setEnd(e, i + 1); return r.getBoundingClientRect().left; }; return [x(0), x(2), ...[...document.querySelectorAll('.dk-wl')[0].querySelectorAll('.dk-wd')].map(b => b.getBoundingClientRect().left)]; })()")
            need(at[0] < at[1] and at[2] > at[3] > at[4] > at[5], d + ': "5 of 7 words" reads from left to right, the Hebrew from right to left', [round(x) for x in at]); await P.context.close()
        await X.close()
    srv.shutdown()
asyncio.run(main()); print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
