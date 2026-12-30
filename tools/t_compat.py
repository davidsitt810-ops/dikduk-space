"""The pages of this checkout against an OLDER server: people get the pages from GitHub within a minute, the Mac's server only
changes when update.sh is run. The embed and the lab page check a pasuk there: a tile for every word, a sentence, no page
error, the strict switch works, and no shva notes from a server that sends none (before v4.9); and the letters page of that
server opens a letter by its link. (v7.2: the test makes its page itself; it needed a demo_old.html that is not in the repository.)
usage: t_compat.py [the older server, default http://127.0.0.1:7863]   (start one from a checkout of its commit)"""
import asyncio, http.server, os, sys, threading, requests
from playwright.async_api import async_playwright
H = os.path.dirname(os.path.abspath(__file__)); fails = []; B = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:7863').rstrip('/')
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        n = self.path.split('?')[0].lstrip('/'); b = f'<!doctype html><meta charset="utf-8"><div data-dikduk data-api="{B}" data-th="23" data-line="2"></div><script src="/embed.js"></script>'.encode() if n == 'demo' else open(os.path.join(H, '..', 'static', n), 'rb').read() if n in ('embed.js', 'index.html') else None
        self.send_response(200 if b else 404); self.send_header('content-type', 'text/javascript; charset=utf-8' if n.endswith('.js') else 'text/html; charset=utf-8'); self.send_header('content-length', str(len(b or b''))); self.end_headers(); self.wfile.write(b or b'')
    def log_message(self, *a): pass
S = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site); threading.Thread(target=S.serve_forever, daemon=True).start(); SITE = f'http://127.0.0.1:{S.server_port}/'; TAKE = os.path.join(H, 'take_alouf_23_2_shvadrop.wav')
async def main():
    V = requests.get(B + '/health', timeout=60).json()['version']; print('the older server is version', V, '| in the line:', N := len(requests.get(B + '/lyrics', timeout=60).json()['s']['t23']['l'][1].split()), 'words')
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); c = await b.new_context(viewport={'width': 390, 'height': 844}); P = await c.new_page(); errs = []; P.on('pageerror', lambda e: errs.append(str(e)))
        await P.goto(SITE + 'demo'); await P.wait_for_function("()=>/Ready/.test(document.querySelector('.dk [data-r=srv]')?.textContent||'')", timeout=60000)
        f = await P.query_selector_all('.dk input[type=file]'); await f[0].set_input_files(TAKE); await P.wait_for_timeout(300); await P.click('.dk [data-r=check]')
        await P.wait_for_function("()=>{const b=document.querySelector('.dk [data-r=busy]');return b&&b.hidden===true&&document.querySelector('.dk [data-r=say]').textContent}", timeout=300000)
        v = await P.evaluate("()=>({say: document.querySelector('.dk [data-r=say]').textContent, notes: document.querySelector('.dk [data-r=notes]').textContent, words: document.querySelectorAll('.dk .dk-w').length})"); print('embed:', v)
        if v['words'] != N: fails.append(('embed: not every word has its tile', v))
        if V < 4.9 and 'shva' in v['notes']: fails.append(('a shva note from a server that sends none?', v))
        await P.click('.dk [data-r=strict]'); await P.wait_for_timeout(300); v2 = await P.evaluate("()=>document.querySelector('.dk [data-r=say]').textContent"); print('strict:', v2)
        if not v2: fails.append(('strict: no sentence', v2))
        await c.add_init_script(f"if(location.origin+'/'==='{SITE}')localStorage.setItem('dk.api','{B}')"); await P.goto(SITE + 'index.html?th=23&line=2'); await P.wait_for_function("()=>!document.querySelector('#s3').hidden", timeout=60000)
        await P.set_input_files('#file', TAKE); await P.click('#check'); await P.wait_for_function("()=>document.querySelector('#busy').hidden&&(!document.querySelector('#s4').hidden||document.querySelector('#err').textContent)", timeout=300000)
        v = await P.evaluate("()=>({say: document.querySelector('#say').textContent, words: document.querySelectorAll('#res .w').length, err: document.querySelector('#err').textContent})"); print('lab page:', v)
        if v['words'] != N or not v['say'] or v['err']: fails.append(('lab page', v))
        await P.goto(B + '/letters?c=ח'); await P.wait_for_timeout(2000)
        big = await P.evaluate("()=>document.querySelector('#big') && !document.querySelector('#card').hidden ? document.querySelector('#big').textContent : null"); print('letters ?c=ח ->', big)
        if big != 'ח': fails.append(('deep link', big))
        if errs: fails.append(('page errors', errs))
        await b.close()
    print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
asyncio.run(main())
