"""The server's own work without its ears (v7.2): app.py is really loaded and served, only the two big listening models are made up
(nothing is fetched, a few seconds in all), so what a check SAYS means nothing here — the doors, the queue, the files, the site's
addresses, the learned voices, the lists and the log are the real code. Each check holds one thing that the server has to do.
Needs torch, fastapi, uvicorn, requests and ffmpeg (not transformers).    python -B tools/t_server.py [another tree]"""
import asyncio, contextlib, glob, gzip, http.server, io, json, logging, os, shutil, socket, struct, sys, tempfile, threading, time, types, urllib.error, urllib.parse, urllib.request, warnings
warnings.filterwarnings('ignore')
T0 = time.time(); ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); TMP = tempfile.mkdtemp(prefix='dk_server_')
for v in ('SPACE_ID', 'GH_TOKEN', 'DK_LYRICS', 'DK_NIKUD', 'DK_FULL_HEAD', 'DK_LETTER_HEAD', 'DK_STUDENT_NEW', 'DK_JOB_PER'): os.environ.pop(v, None)
os.environ.update(DK_CACHE=TMP, DK_KEY='k1', DK_PUBLIC='1', DK_DURABLE='1', DK_NO_WARM='1', DK_WHISPER='off', DK_THREADS='2', DK_PAGE_BASE='', DK_DEVICE='cpu', NO_PROXY='127.0.0.1')
import numpy as np, requests, torch, urllib3
# ---------------------------------------------------------------- the made-up ears: the right shapes, numbers that depend on the sound only
NS = types.SimpleNamespace; HEARD = [0]
PH = ['<pad>', '<s>', '</s>', '<unk>'] + 'b v ɡ ɣ d ð z ħ h x χ t k l m n s p f ts q r ɾ ʁ ʃ θ ʕ ʔ a ɑ e ɛ i ɪ o ɔ u ʊ ə j w'.split(); LE = ['<pad>', '<s>', '</s>', '<unk>', '|'] + list('ءآأإابةتثجحخدذرزسشصضطظعغفقكلمنهوي')
class Ear:
    def __init__(s, n):
        s.n = n; s.config = NS(_commit_hash='made-up', hidden_size=1024); layer = NS(feed_forward=NS(output_dense=NS(weight=torch.ones(2, 2)))); s.wav2vec2 = NS(encoder=NS(layers=[layer] * 24))
    def eval(s): return s
    def to(s, d): return s
    def __call__(s, v, **k):
        HEARD[0] += 1; g = torch.Generator().manual_seed(int(v.abs().sum() * 100) % 2 ** 31); T = max(1, v.shape[-1] // 320); h = torch.randn(1, T, 1024, generator=g)
        return NS(logits=torch.randn(1, T, s.n, generator=g) * 3, hidden_states=[h] * 25)
inp = lambda x, **k: NS(input_values=torch.as_tensor(np.asarray(x, dtype=np.float32))[None]); TOK = NS(get_vocab=lambda: {c: i for i, c in enumerate(LE)}, pad_token_id=0)
class Proc:
    tokenizer = TOK
    def __call__(s, x, **k): return inp(x)
json.dump({c: i for i, c in enumerate(PH)}, open(TMP + '/vocab.json', 'w'))
sys.modules['transformers'] = NS(Wav2Vec2ForCTC=NS(from_pretrained=lambda n, **k: Ear(len(PH) if 'espeak' in n else len(LE))), Wav2Vec2FeatureExtractor=NS(from_pretrained=lambda n, **k: inp), Wav2Vec2Processor=NS(from_pretrained=lambda n, **k: Proc()))
sys.modules['huggingface_hub'] = NS(hf_hub_download=lambda *a, **k: TMP + '/vocab.json')
os.makedirs(TMP + '/students/voice-old'); json.dump({'learning': 1}, open(TMP + '/students/voice-old/status.json', 'w'))   # a learning that the last stop of this server broke off
# ---------------------------------------------------------------- the stand-in for the other sites
SITE = {}; ASKED = []   # SITE[path] = bytes | a bytearray (sent without its length) | a tuple of bytes (gzipped and in chunks, as a CDN answers) | a number (the status) | 'slow' (100 KB a second; ?n = it says there are n bytes)
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s):
        a = SITE.get(s.path, 404); ASKED.append(s.path)
        with contextlib.suppress(OSError):
            s.send_response(a if isinstance(a, int) else 200)
            n = s.path.partition('?')[2] or (str(len(a)) if type(a) is bytes else '')
            if n: s.send_header('Content-Length', n)
            if type(a) is tuple: s.send_header('Content-Encoding', 'gzip'); s.send_header('Transfer-Encoding', 'chunked'); z = gzip.compress(a[0]); a = b''.join(b'%x\r\n%s\r\n' % (len(z[i:i + 9000]), z[i:i + 9000]) for i in range(0, len(z), 9000)) + b'0\r\n\r\n'
            s.end_headers()
            if a == 'slow':
                for _ in range(int(n or 2000000) // 5000): s.wfile.write(b'x' * 5000); s.wfile.flush(); time.sleep(.05)
            elif not isinstance(a, int): s.wfile.write(a)
S = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site); S.daemon_threads = True; threading.Thread(target=S.serve_forever, daemon=True).start(); HERE = f'http://127.0.0.1:{S.server_port}'
sys.path[:0] = [ROOT]; os.chdir(ROOT); out0 = io.StringIO()
with contextlib.redirect_stdout(out0): import app, uvicorn
app.ARCHIVE = HERE + '/mp3/'
with socket.socket() as k: k.bind(('127.0.0.1', 0)); PORT = k.getsockname()[1]
LOG = io.StringIO(); H = logging.StreamHandler(LOG); [logging.getLogger(n).addHandler(H) for n in ('uvicorn.error', 'uvicorn.access')]; [logging.getLogger(n).setLevel(logging.INFO) for n in ('uvicorn.error', 'uvicorn.access')]
U = uvicorn.Server(uvicorn.Config(app.app, host='127.0.0.1', port=PORT, log_config=None)); threading.Thread(target=U.run, daemon=True).start()
while not U.started: time.sleep(.02)
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def ask(path, data=None, ip='203.0.113.1', h=None, **q):
    r = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}' + ('?' + urllib.parse.urlencode(q) if q else ''), data=data, headers={'cf-connecting-ip': ip, **(h or {})})
    try:
        with OP.open(r, timeout=60) as f: s, b = f.status, f.read()
    except urllib.error.HTTPError as e: s, b = e.code, e.read()
    try: return s, json.loads(b)
    except ValueError: return s, b.decode('utf-8', 'replace')
def wav(x, fmt=1): b = (np.asarray(x) * 32767).astype('<i2').tobytes() if fmt == 1 else np.asarray(x, dtype='<f4').tobytes(); w = 2 if fmt == 1 else 4; return b'RIFF' + struct.pack('<I', 36 + len(b)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, fmt, 1, 16000, 16000 * w, w, 8 * w) + b'data' + struct.pack('<I', len(b)) + b
TONE = np.sin(np.arange(32000) / 9) * .3; TAKE = wav(TONE); LINE = 'מזמור לדוד יי רעי לא אחסר'; NIK = app.TEHILLIM_LYR['t23']['ln'][0]
def page_job(who='x', state='running'): j = app.uuid.uuid4().hex[:12]; app.JOBS[j] = {'state': state, 'stage': '', 't': time.time(), 'bg': False, 'who': who}; return j
@contextlib.contextmanager
def own_clock():
    "app's clock goes on only where app sleeps or a check says so: how busy the machine is makes no difference"
    C = NS(**vars(time)); C.s = 0; t, m, me = time.time(), time.monotonic(), threading.get_ident(); C.time = lambda: t + C.s; C.monotonic = lambda: m + C.s
    def sleep(n):
        if n < 1 or threading.get_ident() == me: C.s += n; n = 0   # (longer ones in other threads are the housekeeping's)
        time.sleep(n)
    async def asleep(n): C.s += n; await asyncio.sleep(0)
    C.sleep = sleep; app.time = C; app.asyncio = NS(**{**vars(asyncio), 'sleep': asleep})
    try: yield C
    finally: app.time = time; app.asyncio = asyncio; app.LOCK.rest = 0; getattr(app, 'SILENT', {}).clear()
class Body(io.RawIOBase):   # what a far site sends, on that clock: parts, each (seconds, bytes); a silence lasts as long as app has patience for it
    def __init__(s, C, parts, patience): s.C, s.P, s.patience, s.b = C, list(parts), patience, b''
    def readable(s): return True
    def readinto(s, m):
        if not s.b and s.P:
            dt, s.b = s.P.pop(0); s.C.s += min(dt, s.patience)
            if dt > s.patience: raise TimeoutError
        n = min(len(m), len(s.b)); m[:n] = s.b[:n]; s.b = s.b[n:]; return n
def far(C, after, parts=(), told=0, status=200):
    "in the place of requests.get: the answer comes `after` so many seconds (None: the site cannot be reached), says how many bytes follow (told: so many more than come; None: it does not say), and then its parts"
    def get(url, timeout=None, **k):
        con, sil = timeout if isinstance(timeout, tuple) else (timeout, timeout)
        if after is None or after > sil: C.s += con if after is None else sil; raise requests.Timeout('nothing came')
        C.s += after; r = requests.Response(); r.status_code, r.url = status, url
        r.raw = urllib3.HTTPResponse(io.BufferedReader(Body(C, parts, sil), 1 << 16), {} if told is None else {'content-length': str(told + sum(len(b) for _, b in parts))}, status, preload_content=False); return r
    return get
def full_disk(name):   # open() on a disk that gets full in the middle of a file with `name` in its path
    def o(p, m='r', *a, **k):
        f = open(p, m, *a, **k)
        if 'w' in m and name in str(p): f.write(b'half'); f.close(); raise OSError(28, 'No space left on device')
        return f
    return o
def voices(**k):   # a set of voices of its own, small enough to be learned in a second
    m = app.student_mod; m.N_READY, m.N_ANCHOR, m.EPOCHS, m.W_STUDENT = 4, 3, 1, 1; return m.Students(tempfile.mkdtemp(dir=TMP), app.LetterHead, app.FULL_SYM, k.pop('shipped', ROOT + '/full_head.pt'), app.vowel_clear, app.pron_of, **{**dict(ear='12-made-up', hear=app.shipped_slots), **k})
GOOD = {'clean': True, 'marks': ['ok'] * 6}; SLOTS = [{'vow': []}] * 6
def give(V, sid, n, **k): return [V.keep(sid, np.random.RandomState(i).randn(120, 1024).astype(np.float32), NIK, app.he_words(LINE), SLOTS, GOOD, sha=f'{i}', **k) for i in range(n)]
def anchor(): p = os.path.join(TMP, 'anchor.npz'); np.savez(p, h12q=np.ones((120, 1024), dtype=np.int8), h12s=np.ones(120, dtype=np.float16)); return [(p, app.pron_of(NIK), 120)] * 3
def learned(V):
    while V.job: time.sleep(.02)
CHECKS = []; REAL_GET = app.get_capped
def check(f): CHECKS.append(f); return f
def want(c, said): assert c, said

@check
def a_voice_goes_on_by_itself():
    "#62 the server looks at its start for the learnings its last stop broke off, begins after a quiet minute, and one odd folder keeps none of the others"
    s = ask('/student', id='voice-old')[1]; want(s['state'] == 'training' and s['interrupted'], s); app.STU.waiting.clear()
    V = voices(); L = ['voice-aaa', 'voice-bbb', 'voice-ccc', 'voice-ddd']
    for i, v in enumerate(L): give(V, v, 4); V._set_status(v, learning=i + 1)
    p = V.dir(L[0]) + '/items.jsonl'; os.unlink(p); os.mkdir(p); V._set_status(L[1], learning='x'); open(V.dir(L[2]) + '/status.json', 'w').write('[1]'); V._set_status(L[3], resumed=None)
    began = []; go = V.train_async; V.train_async = lambda sid, a, resume=False: began.append((sid, C.s)) or go(sid, anchor, resume); real, app.STU = app.STU, V
    try:
        with own_clock() as C: page_job(); C.sleep = lambda n, f=C.sleep: f(n) or C.s < 30 or app.JOBS.clear(); app.resume_learning()
    finally: app.STU = real
    learned(V); want([v for v, _ in began] == [L[0], L[3]] and began[0][1] > 89 and began[1][1] > began[0][1] + 59, began); want(V.status(L[3])['state'] == 'trained', V.status(L[3])); want(V.status(L[2])['state'], 'a page that asks for such a voice gets no answer')
@check
def too_long_a_line():
    "#5 a line longer than any line there is, is refused at every door"
    for W, say in (' '.join(['שלום'] * 61), '60 words'), (' '.join(['שלום' * 3] * 51), '600 letters'):   # (51 words of 12 letters)
      for p, k in (('/check', dict(data=TAKE)), ('/ref', dict(f='tehillim-023.mp3', t0=0, t1=2)), ('/follow', dict(data=TAKE))): r = ask(p, words=W, **k); want(r[0] == 400 and say in str(r[1]), (p, r[0], str(r[1])[:90]))
      try: app.analyse(TONE.astype(np.float32), app.he_words(W)); want(0, 'analyse() took it (the booth)')
      except ValueError as e: want(say in str(e), e)
@check
def odd_things_from_outside():
    "#5 odd marks, times and names are refused"
    t = time.thread_time(); app.NAME_CUT.search('ש' + 'ֶׁ' * 800); want(time.thread_time() - t < 1, f'{time.thread_time() - t:.1f} s for one letter with 1600 marks')
    for p, k in ('/check', dict(data=TAKE)), ('/ref', dict(f='tehillim-023.mp3')):
        r = ask(p, words=LINE, nikud=NIK + 'ַ' * 6000, **k); want(r[0] == 400 and '60 words' in str(r[1]), (p, 'a nikud without end', r[0], str(r[1])[:90]))
        for t0, t1 in ('nan', 2), (0, 'inf'): r = ask(p, words=LINE, t0=t0, t1=t1, **({**k, 'ref': 'tehillim-023.mp3'} if p == '/check' else k)); want(r[0] == 400 and 'number' in str(r[1]), (p, t0, t1, r[0], str(r[1])[:90]))
    got = []; app.get_capped = lambda u, *a, **k: got.append(u) or 1 / 0
    try:
        for f in '../index.html', 'a/../../x.mp3':
            try: app.fetch_archive(f); want(0, 'fetched')
            except ValueError: pass
            except ZeroDivisionError: want(0, ('asked for', got))
    finally: app.get_capped = REAL_GET
@check
def a_slow_site():
    "#23 a file of another site is waited for so long and no longer, and not again right after"
    SITE['/mp3/slow.mp3'] = 'slow'; t = time.time()
    try: app.get_capped(HERE + '/mp3/slow.mp3', limit=.3); want(0, 'it came')
    except app.requests.RequestException: want(time.time() - t < 2, f'{time.time() - t:.1f} s')
    app.SILENT.clear(); SITE.update({'/mp3/slow.mp3?2000000': 'slow', '/mp3/slow.mp3?30000': 'slow'}); t = time.time(); want(len(app.get_capped(HERE + '/mp3/slow.mp3?30000', limit=5, soon=.15)) == 30000, 'a slow one that would have come')
    try: app.get_capped(HERE + '/mp3/slow.mp3?2000000', limit=5, soon=.15); want(0, 'it came')
    except app.requests.RequestException: want(time.time() - t < 3, f'one that cannot come in time: {time.time() - t:.1f} s')
@check
def how_long_another_site_is_waited_for():
    "#23 the one worker's patience with another site, and what is left alone for a minute afterwards: that site, one file of it, or nothing"
    even = lambda kb, mb: [(1, b'x' * int(kb * 1000))] * int(mb * 1000 / kb); bad = []   # (mb megabytes at kb a second)
    for what, site, came, secs, alone in (
            ('it cannot be reached', (None,), False, 5, 'the site'), ('it is silent', (99,), False, 15, 'the site'), ('it stops in the middle', (0, even(200, 2) + [(99, b'')], 9999), False, 25, 'the site'),
            ('200 bytes a second, and no length told', (0, even(.2, 1), None), False, 120, 'the site'), ('5 KB a second', (0, even(5, 3)), False, 15, 'the site'), ('a slow 503', (6, (), 0, 503), False, 6, 'the site'),
            ('a quick 404', (1, (), 0, 404), False, 1, None), ('a slow 404', (6, (), 0, 404), False, 6, 'the file'), ('it breaks off in the middle', (0, even(200, 2), 9999), False, 10, 'the file'),
            ('the largest recording at 250 KB a second', (0, even(250, 38.8)), False, 15, 'the file'), ('the same at 500 KB', (0, even(500, 38.8)), True, 77, None),
            ('6 MB at 300 KB a second after a long silence', (14, even(300, 6)), True, 34, None), ('11 MB at 100 KB a second after it', (14, even(100, 11)), False, 30, 'the file')):
        with own_clock() as C:
            def get(url, site=(0, [(0, b'x')])):
                app.requests = NS(**{**vars(requests), 'get': far(C, *site)})
                try: return len(app.get_capped(url)) > 0
                except (requests.RequestException, urllib3.exceptions.HTTPError): return False
                except ValueError: return None   # not asked
            try:
                ok = get('http://far.site/1.mp3', site); w = C.s; one, two = [get(f'http://far.site/{i}.mp3') for i in (1, 2)]; C.s += 61; again = get('http://far.site/1.mp3')
            finally: app.requests = requests
        got = 'the site' if two is None else 'the file' if one is None else None
        if ok is not came or not secs <= w <= secs + 2 or got != alone or not again: bad.append(f"{what}: {'it came' if ok else 'given up'} after {w:.0f} s ({secs}), left alone: {got} ({alone})")
    want(not bad, ' · '.join(bad))
@check
def only_sound_is_kept():
    "#24 a web page answered in place of a recording is not kept as one"
    SITE['/mp3/a.mp3'] = b'<html>one moment</html>' * 90
    with contextlib.suppress(ValueError): app.ref_seg('a.mp3', 0, 1); want(0, 'a web page was heard')
    SITE['/mp3/a.mp3'] = TAKE; want(app.ref_seg('a.mp3', 0, 1).shape[0] > 15000, 'the recording is not asked for again')
    SITE['/mp3/b.mp3'] = b'<html>one moment</html>' * 90
    with contextlib.suppress(ValueError): app.hint_seg('b.mp3', 0, 1); want(0, 'a web page was heard (the hint)')
    SITE['/mp3/b.mp3'] = TAKE; want(app.hint_seg('b.mp3', 0, 1).shape[0] > 15000, 'the recording is not asked for again (the hint)')
    SITE['/mp3/c.mp3'] = bytearray(TAKE[:30000]); app.ref_seg('c.mp3', 0, .5); SITE['/mp3/c.mp3'] = TAKE; want(len(app.fetch_archive('c.mp3')) == len(TAKE), 'half a recording is kept, though its answer did not say how long it is')
    SITE['/mp3/e.mp3'] = (TAKE,); ASKED.clear(); want([app.fetch_archive('e.mp3') for _ in range(2)] == [TAKE] * 2 and len(ASKED) == 1, ('one that comes gzipped and in chunks', ASKED))
    SITE['/mp3/d.mp3'] = TAKE; app.open = full_disk('mp3_')
    try: want(len(app.fetch_archive('d.mp3')) == len(TAKE), 'a full disk')
    finally: del app.open
    ASKED.clear(); want([len(app.fetch_archive('d.mp3')) for _ in range(2)] == [len(TAKE)] * 2 and len(ASKED) == 1, ('kept once there is room', ASKED)); want(not glob.glob(TMP + '/*.part*'), 'half a file left behind')
    real, tempfile.tempdir = tempfile.tempdir, tempfile.mkdtemp(dir=TMP); app.os = NS(**{**vars(os), 'fdopen': lambda fd, m: os.close(fd) or full_disk('')(TMP + '/x', m)})
    try: app.decode_audio(TAKE); want(0, 'decoded from a full disk')
    except OSError: want(not os.listdir(tempfile.tempdir), 'half a take left behind')
    finally: app.os = os; tempfile.tempdir = real
@check
def the_number_in_the_queue():
    "#43 the number a page shows: how many are before you"
    J = [page_job(f'p{i}', 'running' if not i else 'queued') for i in range(4)]
    for i, j in enumerate(J): app.JOBS[j]['t'] = i; r = ask('/job/' + j)[1]; want(r.get('queued') == i, (i, r))
@check
def the_number_beside_whole_pizmonim():
    "#43 a whole pizmon counts as before you only while a piece of it is heard, or waits in front of you"
    inside, go, ran, said = threading.Semaphore(0), threading.Semaphore(0), [], []
    def piece(who, more):
        def f(say): inside.release(); go.acquire(timeout=20); ran.append(who); return app.More({}, piece(who, more - 1)) if more else {}
        return f
    P = [app.new_job(piece(f'pizmon {i}', 4)) for i in range(3)]; [app.JOBS[j].update(sing=True) for j in P]
    inside.acquire(timeout=20); go.release(); inside.acquire(timeout=20); you = app.new_job(piece('you', 0))   # (one of them has its first piece behind it already)
    while app.JOBS[you]['state'] == 'queued': said.append((len(ran), ask('/job/' + you)[1]['ahead'])); go.release(); inside.acquire(timeout=20)
    go.release(99); real = ran + ['you']; want(said and all(n == real.index('you') - r for r, n in said), (said, ran))
    while any(app.JOBS[j]['state'] in ('queued', 'running') for j in P + [you]): time.sleep(.01)
@check
def one_network():
    "#63 the fifth check of one network is told so, not that the server is busy"
    [page_job('203.0.113.7', 'queued') for _ in range(app.JOB_PER)]; r = ask('/check', TAKE, '203.0.113.7', words=LINE, job=1); want(r[0] == 429 and 'network' in str(r[1]), r)
@check
def the_hazzans_helper_files():
    "#64 a helper file of the hazzan's line cut short is made again"
    W = app.he_words(LINE); a = ('tehillim-023.mp3', .2, 2.2, W, False, NIK); app.ref_line(*a); p = app.ref_key(*a)[:-5] + '.like.npz'; b = open(p, 'rb').read(); open(p, 'wb').write(b[:len(b) // 2])
    x = app.ref_like(*a); want(x[0].shape[0] > 50 and os.path.getsize(p) == len(b), 'still cut short'); want(not glob.glob(os.path.dirname(p) + '/*part*'), 'half a file left behind')
    n = []; E = NS(size='made-up', hear=lambda x, w: n.append(1) or {'feat': np.ones((90, 8), dtype=np.float32), 'lp': [-1.0, None], 'lp0': [-2.0, None]}); app.ref_wh(E, *a); p = app.ref_key(*a)[:-5] + '.wh_made-up.npz'; b = open(p, 'rb').read(); open(p, 'wb').write(b[:len(b) // 2])
    want(app.ref_wh(E, *a)['lp'] == [-1.0, None] and len(n) == 2 and os.path.getsize(p) == len(b), "Whisper's of his line is still cut short"); app.ref_wh(E, *a); want(len(n) == 2, 'heard again though it is kept')
@check
def one_minute_in_all():
    "#65 a letter, or a line not analysed yet, waits for the pages' checks a minute in all, not at each step"
    app.WORKER[0] = -1; page_job()
    for p, k in ('/letter', dict(data=TAKE, c='ח')), ('/ref', dict(f='tehillim-023.mp3', t0=2, t1=4, words=LINE)):
        with own_clock() as C: r = ask(p, **k)
        want(r[0] == 200 and 50 < C.s < 100, (p, r[0], f'{C.s:.0f} s'))
    app.JOBS.clear(); app.JOBS[page_job()]['sing'] = True   # a whole pizmon goes on for minutes: beside it nobody waits a minute, and nobody is followed live
    with own_clock() as C: r = ask('/letter', data=TAKE, c='ח'); want(r[0] == 200 and C.s < 5, ('a letter beside a whole pizmon', r[0], f'{C.s:.0f} s'))
    want(ask('/follow', TAKE, words=LINE)[0] == 429, 'live following beside a whole pizmon')
    with own_clock() as C:   # (only a learning gives way to it)
        with app.LOCK: want(C.s > 50, f'a learning goes on after {C.s:.0f} s beside a whole pizmon')
    app.JOBS.clear(); page_job()
    with own_clock() as C:   # and past it, it rests after a step for twice as long as that took
        app.SINCE.t = C.time() - 99
        with app.LOCK: C.s += 3
        t = C.s
        with app.LOCK: w = C.s - t
        app.SINCE.t = None
    want(5.9 < w < 6.2, f'{w:.1f} s of rest after a step of 3 s')
    # and those whose minute is over go one at a time beside a page's check (the worker is this thread now)
    app.WORKER[0] = threading.get_ident(); order = []; stop = [0]
    def late():
        while not stop[0]:
            with app.LOCK: order.append('.'); time.sleep(.004)
    T = [threading.Thread(target=app.since, args=(time.time() - 99, late)) for _ in range(4)]; [t.start() for t in T]; time.sleep(.05)
    for _ in range(25):
        order.append('w')   # (from here on it waits: what they do while it does not ask for the lock costs nobody anything)
        with app.LOCK: order.append('P'); time.sleep(.002)
        time.sleep(.001)
    stop[0] = 1; [t.join() for t in T]; app.WORKER[0] = WORKER; runs = [len(r.split('w')[1]) for r in ''.join(order).split('P')[1:-1]]; want(sum(runs) < len(runs), f'steps of theirs begun while a page check waited: {runs}')
@check
def a_network_s_new_voices():
    "#60 a place is taken by a voice that kept a take, and /check says why a take was not kept"
    for i in range(6): r = ask('/check', wav(TONE[:12000]), '203.0.113.8', words='שלום עליכם', student=f'singer-{i}xx', enroll=1)[1]
    want(r.get('student_kept') is False and r.get('student_why') == 'no_nikud' and r.get('student_say'), {k: v for k, v in r.items() if k.startswith('student')})
    V = voices(); want([give(V, f'reader-{i}xx', 1, who='n1')[0] for i in range(6)] == [None] * 5 + ['network'], 'five a day'); want(give(V, 'reader-7xx', 1, who='n2') == [None], 'another network')
    want(give(V, 'reader-0xx', 1, who='n1') == ['same'], 'the same take twice'); want(V.status('reader-9xx', 'n1')['room'] is False and V.status('reader-9xx', 'n2')['room'] is True, 'room')
    real, np.savez = np.savez, lambda *a, **k: open('/none/none')
    try: want(give(V, 'reader-8xx', 1, who='n3') == ['disk'] and not V._today('n3'), 'a disk that takes nothing')
    finally: np.savez = real
    got = []; app.STU.keep = lambda *a, **k: got.append(k.get('who'))
    try: ask('/check', TAKE, '203.0.113.9', words=LINE, student='singer-zzz', enroll=1); want(got == ['203.0.113.9'], ('the sender, for the count', got))
    finally: del app.STU.keep
    app.STU.new = [time.strftime('%Y%m%d'), {'203.0.113.9': set('abcde')}]; want([ask('/student', ip=ip, id='singer-zzz')[1]['room'] for ip in ('203.0.113.9', '203.0.113.10')] == [False, True], 'room for this network')
@check
def a_damaged_file_of_a_voice():
    "a kept take or a model that cannot be read, and a full disk, cost a voice that much and no more"
    V = voices(); v = 'voice-eee'; give(V, v, 5); open(V.dir(v) + '/items/0.npz', 'wb').write(b'x'); V.train_async(v, anchor); learned(V); want(V.status(v)['state'] == 'trained', V.status(v))
    open(V.dir(v) + '/head.pt', 'wb').write(b'x'); V.heads.clear(); want(V.head(v) is None and 'cannot be used' in str(V.status(v)['learn_again']), V.status(v))
    v = 'voice-fff'; give(V, v, 4); app.student_mod.open = full_disk('head.pt')
    try: V.train_async(v, anchor); learned(V)
    finally: del app.student_mod.open
    want('No space' in str(V.status(v)['error']) and not glob.glob(V.dir(v) + '/*.tmp'), (V.status(v), os.listdir(V.dir(v))))
    v = 'voice-ggg'; give(V, v, 3); p = V.dir(v) + '/items.jsonl'; L = open(p, encoding='utf-8').read().splitlines(); open(p, 'w', encoding='utf-8').write('\n'.join([L[0], L[1][:40], L[2]]) + '\n')
    give(V, v, 4); want([it['n'] for it in V._items(v)] == [0, 2, 3, 4], ('after a line that cannot be read no take is written over another', [it['n'] for it in V._items(v)]))
@check
def a_learning_broken_off():
    "#62 a learning that a restart broke off goes on by itself, twice at most, and says so"
    V = voices(); r = V.root; give(V, 'voice-aaa', 4); hold = threading.Event()
    def stop(): hold.wait(20); raise SystemExit   # as when the server is stopped in the middle: nothing is written after it
    back = lambda: app.student_mod.Students(os.path.dirname(r), app.LetterHead, app.FULL_SYM, ROOT + '/full_head.pt', app.vowel_clear, app.pron_of, ear='12-made-up', hear=app.shipped_slots)
    want(V.train_async('voice-aaa', stop)[0], 'not begun')
    for n in range(2):
        V = back(); want(V.broken_off() == ['voice-aaa'], f'after restart {n + 1}: not taken up'); s = V.status('voice-aaa'); want(s['state'] == 'training' and s['interrupted'], s)
        if not n: want(V.train_async('voice-aaa', stop, resume=True)[0], 'not taken up')
    V.train_async('voice-aaa', anchor, resume=True); learned(V); s = V.status('voice-aaa'); want(s['state'] == 'trained' and not s['interrupted'] and s['learn_again'] is None, s); want(back().broken_off() == [], 'again though it is made')
    give(V, 'voice-bbb', 4); V._set_status('voice-bbb', learning=1, resumed=2); V = back(); want(V.broken_off() == [], 'for ever'); s = V.status('voice-bbb'); want(s['state'] == 'failed' and s['interrupted'] and s['error'], s); hold.set()
@check
def the_anchor_line_by_line():
    "#62 a stop in the middle of Rabbi Alouf's lines loses one line of the work, not all"
    app.student_mod.N_ANCHOR = 3; real = app.arabic_lp, app.decode_audio; n = [0]
    class Long:   # (a whole perek takes a second to decode)
        def __getitem__(s, k): return np.random.RandomState(k.start % 999).randn(k.stop - k.start).astype(np.float32)
    def ear(x):
        n[0] += 1
        if n[0] == 9: raise KeyboardInterrupt
        return real[0](x)
    app.arabic_lp = ear; app.decode_audio = lambda b, *a: Long()
    try:
        with contextlib.suppress(KeyboardInterrupt): app.student_anchor()
        L = app.student_anchor(); want(len(L) == 3 and n[0] == 24, f'{n[0]} lines heard for 23'); app.student_anchor(); want(n[0] == 24, 'heard again')
    finally: app.arabic_lp, app.decode_audio = real
@check
def a_newer_vowel_ear():
    "#73 a voice made from an older vowel ear is told so, and learned again from the takes it gave"
    V = voices(); give(V, 'voice-ccc', 4); V.train_async('voice-ccc', anchor); learned(V); want(V.status('voice-ccc')['learn_again'] is None and V.train_async('voice-ccc', anchor) == (False, 'already made'), 'made from the ear that is here')
    p = TMP + '/newer.pt'; ck = torch.load(ROOT + '/full_head.pt', map_location='cpu'); ck['newer'] = 1; torch.save(ck, p); d = os.path.dirname(V.root); n = []; N = app.student_mod.Students(d, app.LetterHead, app.FULL_SYM, p, app.vowel_clear, app.pron_of, ear='12-made-up', hear=lambda h, w: n.append(1) or app.shipped_slots(h, w))
    s = N.status('voice-ccc'); want(s['state'] == 'trained' and s['on'] and s['learn_again'], s)
    V._set_status('voice-ccc', learning=int(time.time()) + 9); want(N.broken_off() == ['voice-ccc'] and V.broken_off() == [] and not V.status('voice-ccc')['interrupted'], 'broken off: of use only where another ear is shipped'); want(N.train_async('voice-ccc', anchor)[0], 'not learned again'); learned(N); want(N.status('voice-ccc')['learn_again'] is None and N.head('voice-ccc') is not None, N.status('voice-ccc')); want(len(n) == 4, f'{len(n)} of his 4 takes heard with the newer ear')
    O = app.student_mod.Students(d, app.LetterHead, app.FULL_SYM, p, app.vowel_clear, app.pron_of, ear='12-another'); s = O.status('voice-ccc'); want(s['kept'] == 0 and s['state'] == 'enrolling' and O.head('voice-ccc') is None, ('another Arabic ear', s))
@check
def the_site_s_two_addresses():
    "#72 the words come from the live site; from its old address only when that one does not answer and there are none"
    want(app.LYRICS_URLS[0].startswith('https://thepizmonim.com/') and app.NIKUD_URLS[0] == 'https://thepizmonim.com/app/nikud.json', app.LYRICS_URLS); app.LYRICS_URLS[:] = [HERE + '/live/lyrics.json', HERE + '/prev/lyrics.json']
    ly = lambda t: json.dumps({'v': 1, 's': {'9': {'n': t, 'l': ['שלום']}}}).encode(); SITE.update({'/live/lyrics.json': b'<html>one moment</html>', '/prev/lyrics.json': ly('old')}); later = lambda: app._LYR.update(t=app._LYR['t'] - 3600)
    now = lambda: (ask('/lyrics')[1]['s'].get('9') or {}).get('n'); st = lambda: ask('/health')[1]['lyrics']
    want(now() == 'old' and '/prev/' in st()['url'] and st()['err'], st()); SITE['/live/lyrics.json'] = ly('new'); want(now() == 'old', 'asked on every request'); app._LYR['t'] -= 300
    want(now() == 'new' and '/live/' in st()['url'] and st()['err'] is None and st()['pizmonim'] == 1, st()); SITE['/live/lyrics.json'] = 503; later(); ASKED.clear(); want(now() == 'new' and ASKED == ['/live/lyrics.json'] and st()['err'], (ASKED, st()))
    SITE['/live/lyrics.json'] = b'{"v": 1, "s": {}}'; later(); want(now() == 'new' and st()['err'], ('a file of the site without one pizmon takes the words away', st()))
    with own_clock() as C:
        app.requests = NS(**{**vars(requests), 'get': far(C, 0, [(1, b'x' * 20000)] * 99, None)})
        try: app.from_site({}, ['http://far.site/lyrics.json'], len, True, 30); want(C.s < 32, f'the site\'s file is waited for {C.s:.0f} s')
        finally: app.requests = requests
@check
def samples_that_are_no_numbers():
    "#91 a recording that is no sound is refused, and the lists open whatever a take's file holds"
    x = TONE.copy(); x[900:950] = np.nan; r = ask('/check', wav(x, 3), words=LINE); want(r[0] == 400, r[0]); d = TMP + '/takes/t'; os.makedirs(d, exist_ok=True)
    open(d + '/1.json', 'w').write('{"id": "t/1", "set": "t", "do": ["a"], "name": "n", "words": "a", "t": 1, "graded": true, "summary": {"marks": [], "hazzan": NaN}}')
    want([ask(p, set='t', key='k1')[0] for p in ('/takes', '/score', '/report', '/takes/full/t/1')] == [200] * 4, 'a list is closed')
@check
def the_report_card():
    "#88 the catch rate is over planted mistakes only"
    J = lambda do, marks, thr=(), vow=(), **lab: {'id': 'r/1', 'set': 'r', 'do': do, 'words': 'שלום עליכם חבר', 'labels': lab, 'graded': True, 'summary': {'marks': marks, 'throat': list(thr), 'vowels': list(vow), 'shva': list(vow)}}; T = lambda *a, **k: app.score_take(J(*a, **k))['tally']; ay = {'c': 'ע', 'w': 'עליכם', 'v': 'plain', 'mark': 'ok'}
    a = T('right', ['ok', 'unsure', 'ok']); b = T('skip', ['off', 'unsure', 'unsure'], word='שלום'); c = T('skip', ['unsure', 'ok', 'ok'], word='שלום'); d = T('free', ['ok'] * 3, [ay], words=['עליכם'])
    want([t.get('planted_unsure') for t in (a, b, c)] == [0, 0, 1] and d['caught'] == 1 and not d['missed'], (a, b, c, d))
    v = {'w': 'שלום', 'you': 'a', 'ref': 'o', 'c': 'ש', 'want': 'none'}; a = T('free', ['ok'] * 3, vow=[v], words=['שלום']); b = T('free', ['ok'] * 3, vow=[v], words=['חבר']); want((a['caught'], a['claims'], b['missed'], b['claims']) == (1, 0, 1, 2), ('a free take, a vowel and a shva told: of the word he changed, of another one', a, b))
    a = T('free', ['off', 'ok', 'ok'], [ay], note='left out shalom'); b = T('free', ['off', 'ok', 'ok'], [ay], words=['חבר']); want((a['false_alarm'], a['claims'], b['false_alarm'], b['claims']) == (0, 2, 2, 0), ('what he changed stands in his note alone, on a word', a, b))
    os.makedirs(TMP + '/takes/r'); json.dump(J('skip', ['off', 'unsure', 'unsure'], word='שלום'), open(TMP + '/takes/r/1.json', 'w')); r = ask('/report', set='r', key='k1')[1]['by_do']['skip']; want(r['caught_rate'] == 1, r)
@check
def pages_that_do_not_come():
    "#94 /health tells a page that could not be fetched from one nobody opened"
    app.PAGE_BASE = HERE + '/none/'; ask('/try'); r = ask('/health')[1]; app.PAGE_BASE = ''; want('404' in str(r.get('pages_failed', {}).get('index.html')), r.get('pages_failed'))
@check
def an_upload_that_breaks_off():
    "#101 an upload that breaks off, and a page that is gone"
    q = urllib.parse.urlencode({'words': LINE, 'job': 1}); head = f'POST /check?{q} HTTP/1.1\r\nHost: x\r\nContent-Length: {len(TAKE)}\r\n\r\n'.encode(); LOG.truncate(0); LOG.seek(0); n = len(app.JOBS); o = io.StringIO()
    with contextlib.redirect_stdout(o):
        for part in (len(TAKE) // 2, len(TAKE)): k = socket.create_connection(('127.0.0.1', PORT)); k.sendall(head + TAKE[:part]); time.sleep(.1 if part < len(TAKE) else 0); k.close(); time.sleep(.3)
    want('Traceback' not in LOG.getvalue() and 'broke off' in o.getvalue(), f'{len(LOG.getvalue().splitlines())} lines in the log'); want(len(app.JOBS) == n, 'computed for nobody')
@check
def the_log_without_keys():
    "a link's key and tokens, and a voice's whole id, are not in the log"
    LOG.truncate(0); LOG.seek(0); ask('/takes', key='k1', set='t'); ask('/review/x', t='tok22'); ask('/score', who='tok33'); ask('/student', id='voice-ddd'); time.sleep(.05); s = LOG.getvalue(); want('/takes?key=' in s and not any(k in s for k in ('k1&', 'tok22', 'tok33', 'voice-ddd')), s)
    s = app.student_mod.brief('voice-ddd', "[Errno 2] No such file: 'students/voice-ddd/head.pt'"); want('voice-ddd' not in s and 'head.pt' in s, s)

for _ in range(100):
    if app.WORKER[0]: break
    time.sleep(.02)
WORKER = app.WORKER[0]; bad = 0; start = time.time() - T0
for f in CHECKS:
    app.JOBS.clear(); t = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()): f()
        e = None
    except AssertionError as x: e = str(x)[:300]
    except Exception as x: e = f'{type(x).__name__}: {str(x)[:300]}'
    bad += e is not None; print(('ok   ' if e is None else 'FAIL ') + f.__doc__ + ('' if e is None else f' — {e}') + f' ({time.time() - t:.1f} s)', flush=True)
shutil.rmtree(TMP, ignore_errors=True); print(f'{len(CHECKS) - bad} of {len(CHECKS)} hold ({time.time() - T0:.1f} s, {start:.1f} of them the start)'); sys.stdout.flush(); os._exit(1 if bad else 0)
