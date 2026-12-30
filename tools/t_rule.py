"""The page on Tehillim 23:1 with three takes of Rabbi Alouf's own reading: as he said it, with two words swapped, with one
left out. (v7.2) It fails unless the first is all ticks and the other two are told. Until then it only printed, and its
swapped take was cut inside a word, so that every word of it rightly came through: the two are cut here now, at the
server's own word times. t_canthear, t_wrongline, t_noaudio and t_live open and end their page as this one does.
Needs a server with the models, and Playwright.
usage: t_rule.py [address of the page, default http://127.0.0.1:7861/]"""
import asyncio, json, os, sys, tempfile, wave
import numpy as np, requests
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); URL = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:7861').rstrip('/') + '/'; bad = []
TAKE = os.path.join(HERE, 'take_alouf_23_1.wav')
def ok(what, good, got=''):
    print(('ok   ' if good else 'FAIL ') + what + ('' if good else ': ' + json.dumps(got, ensure_ascii=False)))
    if not good: bad.append(what)
def run(main):
    """main(page) in a phone's browser; ends with 1 when anything was not as it should be"""
    async def go():
        async with async_playwright() as pw:
            b = await pw.chromium.launch(); c = await b.new_context(viewport={'width': 390, 'height': 844}); P = await c.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e)))
            await main(P); ok('no error in the page', not errs, errs); await b.close()
    asyncio.run(go()); print('\nALL GOOD' if not bad else f'\n{len(bad)} BAD: ' + '; '.join(bad)); sys.exit(1 if bad else 0)
STATE = """()=>{const q=s=>document.querySelector(s),all=(s,f)=>[...document.querySelectorAll(s)].map(f);return {say:q('#say').textContent,marks:all('#res .w',w=>[...w.classList].find(c=>['ok','unsure','off'].includes(c))||''),
  labels:all('#res .w small',x=>x.textContent),notes:all('#notes li',l=>l.textContent),throat:q('#thP').hidden?[]:all('#th .tr',t=>t.textContent.replace(/\\s+/g,' ').trim()),err:q('#err').textContent}}"""
async def check(P, line, take):
    """a fresh page on that pasuk of perek 23, this recording, checked -> what the page says of it"""
    await P.goto(f'{URL}?th=23&line={line}'); await P.wait_for_function("()=>!document.querySelector('#s3').hidden", timeout=60000); await P.set_input_files('#file', take); await P.click('#check')
    await P.wait_for_function("()=>document.querySelector('#busy').hidden&&(!document.querySelector('#s4').hidden||document.querySelector('#err').textContent)", timeout=300000); return await P.evaluate(STATE)

async def takes(P):
    with wave.open(TAKE, 'rb') as w: x = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2')
    W = 'מזמור לדוד יי רעי לא אחסר'; TW = requests.post(URL + 'check', params={'words': W}, data=open(TAKE, 'rb').read(), headers={'Content-Type': 'audio/wav'}, timeout=300).json()['take']['words']
    s, e = ([int(t[k] * 16000) for t in TW] for k in ('t0', 't1'))
    with tempfile.TemporaryDirectory() as d:
        def cut(name, *parts):
            p = os.path.join(d, name)
            with wave.open(p, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(np.concatenate(parts).tobytes())
            return p
        v = await check(P, 1, TAKE); ok('as he said it: every word ticked, and it says so', v['marks'] == ['ok'] * 6 and 'Every word came through' in v['say'], v)
        # (the word after a cut has lost a little of its beginning: it may be "couldn't hear", never red)
        v = await check(P, 1, cut('swap.wav', x[:s[1]], x[s[2]:e[2]], x[s[1]:e[1]], x[e[2]:])); m = v['marks']; ok('words 2 and 3 swapped: those two out of order, no other word red', m[1:3] == ['off'] * 2 and v['labels'][1:3] == ['out of order'] * 2 and m[3:4] in (['ok'], ['unsure']) and m[:1] + m[4:] == ['ok'] * 3, v)
        v = await check(P, 1, cut('skip.wav', x[:s[1]], x[e[1]:])); m = v['marks']; ok('word 2 left out: missing, no other word red', m[1:2] == ['off'] and v['labels'][1] == 'missing' and m[2:3] in (['ok'], ['unsure']) and m[:1] + m[3:] == ['ok'] * 4, v)

if __name__ == '__main__': run(takes)
