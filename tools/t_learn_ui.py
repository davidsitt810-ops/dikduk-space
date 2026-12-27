"""v5.7 on the lab page: the too-noisy line and Learn my voice. A fresh browser (its own student id) on Tehillim 23:1:
learning off -> no panel, no student id learning off -> no panel, no student id sent; on -> the panel, and each check goes with the id;, and each check goes with the id; Rabbi Alouf's take as
recorded is kept (1 of 30), the same take with the noise 5 dB under is not (and shows the noise line, with no vowel
notes), the very same recording again is not kept twice (v6.5.2: still 1 of 30) and has no noise line; a second recording
(here the first one made quieter) -> 2 of 30; after a reload the switch and the id are remembered; learning off -> no id
sent, and the panel stays with what is still kept and its Forget (v6.62); Forget needs a second tap, then says so, and
the panel is gone on the next visit. (The switch and the panel are in step 4, with the take's result.)
TRAINED_ID=<id> (a student whose head is made on this server) adds: the panel for a made head, switched off and on
again (never forgotten). Needs the local v5.7 server on 7861."""
import asyncio, os, subprocess, sys, json, tempfile
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); URL = os.environ.get('DK_URL', 'http://127.0.0.1:7861/')
SECOND = os.path.join(tempfile.mkdtemp(prefix='dk_learn_'), 'take_quieter.wav')   # another recording to the server: the same reading, 3 dB down
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(HERE, 'take_alouf_23_1.wav'), '-af', 'volume=-3dB', SECOND], check=True)
fails = []
def need(ok, *what):
    if not ok: fails.append(what)
    print('  ', 'ok ' if ok else 'BAD', *what)

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); c = await b.new_context(viewport={'width': 390, 'height': 844}); P = await c.new_page()
        errs = []; P.on('pageerror', lambda e: errs.append(str(e))); sent = []; got = {}
        P.on('request', lambda r: sent.append(r.url) if '/check' in r.url else None)
        async def on_resp(r):
            if '/job/' in r.url or urlparse(r.url).path.endswith('/check'):
                try:
                    j = await r.json(); j = j.get('result') if isinstance(j.get('result'), dict) else j
                    if isinstance(j, dict) and 'take' in j: got['j'] = j
                except Exception: pass
        P.on('response', on_resp)
        async def check(name):
            if await P.evaluate("()=>!document.querySelector('#s4').hidden"): await P.click('#againLine'); await P.wait_for_timeout(300)
            got.pop('j', None); n0 = len(sent)
            await P.set_input_files('#file', os.path.join(HERE, name)); await P.wait_for_timeout(300); await P.click('#check')
            await P.wait_for_function("()=>document.querySelector('#busy').hidden===true&&document.querySelector('#say').textContent", timeout=300000)
            await P.wait_for_timeout(1200)
            v = await P.evaluate("""()=>({say:document.querySelector('#say').textContent, noisy:document.querySelector('#noisy').hidden?null:document.querySelector('#noisy').textContent,
               me:document.querySelector('#meP').hidden?null:document.querySelector('#meTxt').textContent, btns:[...document.querySelectorAll('#meBtns button')].map(x=>x.textContent),
               vow:[...document.querySelectorAll('#notes li')].map(l=>l.textContent).filter(t=>/where the (hazzan|nikud)/.test(t))})""")
            q = parse_qs(urlparse(sent[-1]).query) if len(sent) > n0 else {}
            return v, got.get('j'), q
        await P.goto(URL + '?th=23&line=1'); await P.wait_for_timeout(3000)
        print('learning off (a fresh browser):')
        need(await P.evaluate("()=>document.querySelector('#meP').hidden&&!document.querySelector('#learn').checked"), 'no panel, the switch off')
        v, j, q = await check('take_alouf_23_1.wav')
        need('student' not in q and 'enroll' not in q, 'no student id sent', sorted(q))
        need(v['noisy'] is None, 'no noise line on the take as recorded')
        print('learning on:')
        await P.click('#learn'); await P.wait_for_timeout(1500)
        me = await P.evaluate("()=>document.querySelector('#meP').hidden?null:document.querySelector('#meTxt').textContent")
        need(me is not None and '0 of 30' in me, 'the panel, 0 of 30', me)
        sid = await P.evaluate("()=>localStorage.getItem('dk.student')")
        v, j, q = await check('take_alouf_23_1.wav')
        need(q.get('student') == [sid] and q.get('enroll') == ['1'], 'the id and enroll sent', q.get('student'), q.get('enroll'))
        need(j is not None and j.get('student_kept') is True and (j.get('student') or {}).get('kept') == 1, 'the server kept it', j and j.get('student_kept'), j and j.get('student'))
        need(v['me'] is not None and '1 of 30' in v['me'], 'the panel says 1 of 30', v['me'])
        need('Forget my takes' in v['btns'], 'Forget my takes offered', v['btns'])
        v, j, q = await check('take_alouf_23_1_noisier.wav')
        need(j is not None and not j.get('student_kept'), 'the noisy take not kept')
        need(v['noisy'] is not None and 'vowels were only partly checked' in v['noisy'], 'the noise line, vowels only partly checked (v6.0: the notes the phone ear confirms show)', v['noisy'])
        need(v['me'] is not None and '1 of 30' in v['me'], 'still 1 of 30', v['me'])
        said = lambda v, j: f"This take was not kept: {j.get('student_say')}. " in v['me']   # (v7.2: such a server says why; an older one does not)
        if j.get('student_kept') is False and 'student_why' in j: need(said(v, j), 'and why it was not kept', j['student_why'], v['me'])
        v, j, q = await check('take_alouf_23_1.wav')
        need(v['noisy'] is None and v['me'] is not None and '1 of 30' in v['me'], 'the same recording again: no noise line, not kept twice (still 1 of 30)', v['noisy'], v['me'])
        if 'student_why' in j: need(j['student_why'] == 'same' and said(v, j), 'and why', j['student_why'], v['me'])
        print('what a v7.2 server can say besides (made-up answers):')
        for name, more, text, button in (('no place for a new voice', dict(state='enrolling', kept=0, room=False, room_why='the reason'), 'New takes are not kept now: the reason.', None), ('no room for more of his', dict(state='enrolling', kept=3, room=False, room_why='the reason'), '3 of 30 clear takes kept. New takes are not kept now: the reason.', 'Forget my takes'),
                ("an older server's no", dict(state='enrolling', kept=0, room=False), 'this server is not taking new voices', None), ('a newer vowel ear', dict(state='trained', kept=30, on=True, learn_again='the reason'), 'learned again from the takes you gave: the reason.', 'Learn my voice again')):
            c = await P.evaluate("""st=>{const was=ME;meShow({id:'x',need:30,not_learned:[],kept_here:true,...st});const o=[document.querySelector('#meTxt').textContent,[...document.querySelectorAll('#meBtns button')].map(x=>x.textContent)];meShow(was);return o;}""", more)
            need(text in c[0] and (button in c[1] if button else not c[1]), name, *c)
        print('a reload:')
        await P.reload(); await P.wait_for_timeout(3500)
        v, j, q = await check(SECOND)
        st = await P.evaluate("()=>({on:document.querySelector('#learn').checked, sid:localStorage.getItem('dk.student')})")
        need(st['on'] and st['sid'] == sid and q.get('student') == [sid], 'the switch and the id remembered', st, q.get('student'))
        need(v['me'] is not None and '2 of 30' in v['me'], 'a second recording: 2 of 30', v['me'])
        print('learning off, with takes kept:')
        await P.click('#learn'); await P.wait_for_timeout(1500)
        me = await P.evaluate("()=>document.querySelector('#meP').hidden?null:document.querySelector('#meTxt').textContent")
        need(me is not None and 'Still on the server: 2 clear takes' in me, 'the panel stays: 2 takes still kept', me)
        v, j, q = await check('take_alouf_23_1.wav')
        need('student' not in q and 'enroll' not in q, 'no student id sent', sorted(q))
        need(v['me'] is not None and '2 clear takes' in v['me'] and 'Forget my takes' in v['btns'], 'after a check as well, with Forget', v['me'], v['btns'])
        print('forget:')
        await P.click('#meBtns button:has-text("Forget my takes")'); await P.wait_for_timeout(800)
        t = await P.evaluate("()=>[...document.querySelectorAll('#meBtns button')].map(x=>x.textContent)")
        need(any('Tap again' in x for x in t), 'a second tap asked for', t)
        await P.click('#meBtns button:has-text("Tap again")'); await P.wait_for_timeout(2500)
        me = await P.evaluate("()=>document.querySelector('#meTxt').textContent")
        need(me.startswith('Forgotten') and not await P.evaluate("()=>document.querySelector('#learn').checked"), 'forgotten: said, and learning is off', me)
        print('the next visit:')
        await P.reload(); await P.wait_for_timeout(3500)
        v, j, q = await check('take_alouf_23_1.wav')
        need('student' not in q and v['me'] is None, 'no student id sent, no panel', sorted(q), v['me'])
        tid = os.environ.get('TRAINED_ID')
        if tid:
            print(f'a made head ({tid}):')
            await P.evaluate("id=>{localStorage.setItem('dk.student',id);localStorage.setItem('dk.learn','1');}", tid); await P.reload(); await P.wait_for_timeout(3500)
            v, j, q = await check('take_alouf_23_1.wav')
            need(j is not None and (j.get('student') or {}).get('heard_with_own') is True and not j.get('student_kept'), 'heard with his own head, nothing more kept', j and j.get('student'))
            me = await P.evaluate("()=>({t:document.querySelector('#meTxt').textContent,b:[...document.querySelectorAll('#meBtns button')].map(x=>x.textContent)})")
            need('heard with your own voice model' in me['t'] and 'Switch it off' in me['b'] and 'Forget my voice' in me['b'], 'the made-head panel', me)
            await P.click('#meBtns button:has-text("Switch it off")'); await P.wait_for_timeout(1500)
            me = await P.evaluate("()=>({t:document.querySelector('#meTxt').textContent,b:[...document.querySelectorAll('#meBtns button')].map(x=>x.textContent)})")
            need('switched off' in me['t'] and 'Switch it on' in me['b'], 'switched off', me)
            v, j, q = await check('take_alouf_23_1.wav')
            need(j is not None and (j.get('student') or {}).get('heard_with_own') is False, 'off: heard with the shipped head', j and j.get('student'))
            await P.click('#meBtns button:has-text("Switch it on")'); await P.wait_for_timeout(1500)
            me = await P.evaluate("()=>document.querySelector('#meTxt').textContent")
            need('heard with your own voice model' in me, 'on again', me)
            v, j, q = await check('take_alouf_23_1.wav')
            need(j is not None and (j.get('student') or {}).get('heard_with_own') is True, 'on: heard with his own head', j and j.get('student'))
        need(not errs, 'no page errors', errs)
        await b.close()
    print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
asyncio.run(main())
