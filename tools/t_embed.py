"""The site-native embed (embed.js) on the demo site, against the local server: mounts, loads the line, takes an uploaded
file, renders words, throat rows and notes without page errors. The demo site: tools/bench/demo_site.sh <a folder> [server].
(v7.2) It fails when that does not come; before, it only printed, and its page and its take were not in the repository.
usage: t_embed.py [demo page, default http://127.0.0.1:8099/demo_th23.html] [take, default Rabbi Alouf's 23:1]"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); bad = []
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8099/demo_th23.html'
TAKE = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'take_alouf_23_1.wav')
def ok(what, good, got=''):
    print(('ok   ' if good else 'FAIL ') + what + ('' if good else ': ' + json.dumps(got, ensure_ascii=False)))
    if not good: bad.append(what)
async def run():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        c = await b.new_context(viewport={'width': 390, 'height': 844})
        P = await c.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e)))
        await P.goto(URL); await P.wait_for_function("()=>window.Dikduk&&/Ready/.test(document.querySelector('.dk [data-r=srv]')?.textContent||'')&&document.querySelector('.dk [data-r=lineWords]')?.textContent.trim()", timeout=60000)
        print('version:', await P.evaluate("()=>window.Dikduk.version")); hero = await P.evaluate("()=>document.querySelector('.dk [data-r=lineWords]').textContent.trim()")
        files = await P.query_selector_all('.dk input[type=file]'); ok('a place for a file', len(files) > 0)
        await files[0].set_input_files(TAKE); await P.wait_for_timeout(500)
        await P.click('.dk [data-r=check]')
        await P.wait_for_function("()=>{const b=document.querySelector('.dk [data-r=busy]');return b&&b.hidden===true&&document.querySelectorAll('.dk .dk-w').length>0}", timeout=180000)
        st = await P.evaluate("""()=>({say:document.querySelector('.dk [data-r=say]').textContent,
          words:[...document.querySelectorAll('.dk .dk-w')].map(w=>w.querySelector('b').textContent+' '+w.className.replace('dk-w','').trim()+' '+w.querySelector('small').textContent),
          notes:document.querySelector('.dk [data-r=notes]')?.textContent.trim(),
          th:[...document.querySelectorAll('.dk [data-r=th] .dk-tr, .dk .dk-tr')].map(t=>t.textContent.replace(/\\s+/g,' ').trim().slice(0,120))})""")
        print(json.dumps(st, ensure_ascii=False, indent=1)); ok('every word of the line has its tile, and there is a sentence', len(st['words']) == len(hero.split()) and st['say'], (hero, st))
        if len(sys.argv) < 3: ok("Rabbi Alouf's own reading: six ticks, no note, two throat letters, compared with the hazzan", all(' ok ' in w for w in st['words']) and len(st['words']) == 6 and not st['notes'] and st['say'].startswith('Every word came through as the hazzan sings it') and len(st['th']) == 2 and all(t.count('from the throat') == 2 for t in st['th']), st)
        os.makedirs(os.path.join(HERE, '..', 'shots'), exist_ok=True)
        await P.screenshot(path=os.path.join(HERE, '..', 'shots', 'embed-demo.png'), full_page=True)
        ok('no error in the page', not errs, errs)
        await b.close()
asyncio.run(run()); print('\nALL GOOD' if not bad else f'\n{len(bad)} BAD: ' + '; '.join(bad)); sys.exit(1 if bad else 0)
