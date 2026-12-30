"""Does the server START, does every route answer, does a check run through? (v7.2) checks.yml compiled app.py, which does not
notice a name that does not exist, a function renamed in one file only or a route that fails: four such mistakes planted
at once went through every check green, and would have been found by the Mac at its update. Here app.py is really loaded
and served. Only the three big listening models are made up (the right shapes, random numbers, nothing fetched), so what a
check SAYS means nothing here: only that every step of it ran. The site is made up too (one pizmon), nothing else is
asked. Needs torch, transformers, fastapi, uvicorn, requests (requirements.txt) and ffmpeg; about a minute:
    python -B tools/t_start.py"""
import builtins, http.server, json, os, re, shutil, socket, ssl, subprocess, sys, tempfile, threading, time, traceback, urllib.error, urllib.parse, urllib.request
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); TMP = tempfile.mkdtemp(prefix='t_start_'); T0 = time.time(); bad = []
def end():
    no = list(bad)   # (what is added from now on has no line of its own)
    for b in no: print('FAIL', b)
    print(f"{'the server starts, answers and checks' if not no else str(len(no)) + ' FAULTS'} ({time.time() - T0:.0f} s)"); sys.stdout.flush(); shutil.rmtree(TMP, ignore_errors=True); os._exit(1 if no else 0)
def still(): bad.append('it stands still: not done after 5 minutes'); end()
W = threading.Timer(300, still); W.daemon = True; W.start()
threading.excepthook = lambda a: bad.append(f'a thread of its own died: {a.exc_type.__name__}: {str(a.exc_value)[:200]}')   # (a wrong name in what app.py does beside the start, the booth's waiting takes or a learning broken off, was seen by nobody)

T23 = json.load(open(os.path.join(ROOT, 'lyrics_tehillim.json'), encoding='utf-8'))['s']['t23']; EV = [int(e.split(',')[0]) / 10 for e in T23['t']['tehillim-023.mp3'].split(';')]
PIZ = {'l': T23['l'][:3], 'n': 'made up', 'b': 'tehillim-023.mp3', 't': {'tehillim-023.mp3': T23['t']['tehillim-023.mp3']}}   # a "pizmon": lines without nikud, and a hazzan whose sound is in the repository; its pointed lines are a file of their own, as on the site, with the Name as the site writes it
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(s): b = json.dumps({'v': 1, 's': {'9001': PIZ}}).encode() if 'lyrics' in s.path else json.dumps({'v': 1, 's': {'9001': [re.sub('י[֑-ׇ]*ה[֑-ׇ]*ו[֑-ׇ]*ה', 'יְיָ', l) for l in T23['ln'][:3]]}}).encode() if 'nikud' in s.path else {'/takes': b'{"items": []}', '/drill/export': b'[]'}.get(s.path.split('?')[0], b''); s.send_response(200 if b else 404); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s, *a): pass
site = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site); threading.Thread(target=site.serve_forever, daemon=True).start()
with socket.socket() as s: s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]
for k in [k for k in os.environ if k.startswith('DK_') or k in ('SPACE_ID', 'GH_TOKEN')]: del os.environ[k]
os.environ.update(DK_CACHE=TMP, DK_KEY='k', DK_PUBLIC='1', DK_DURABLE='1', DK_NO_WARM='1', DK_WHISPER_WAIT='1', DK_WHISPER_TRIES='1', DK_THREADS='2', DK_PAGE_BASE='', DK_LYRICS=f'http://127.0.0.1:{site.server_port}/lyrics.json', DK_NIKUD=f'http://127.0.0.1:{site.server_port}/nikud.json', HF_HUB_OFFLINE='1', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1')

import numpy as np, transformers as TR, huggingface_hub as HUB
PHONES = ['<pad>', '<s>', '</s>', '<unk>'] + 'b v ɡ ɣ d ð z ħ h x χ t k l m n s p f ts q r ɾ ʁ ʃ θ ʕ ʔ a ɑ e ɛ i ɪ o ɔ u ʊ ə j w'.split()
LETTERS = ['<pad>', '<s>', '</s>', '<unk>', '|'] + list('ءآأإابةتثجحخدذرزسشصضطظعغفقكلمنهوي')
def put(name, v):
    p = os.path.join(TMP, name); json.dump({c: i for i, c in enumerate(v)}, open(p, 'w', encoding='utf-8'), ensure_ascii=False); return p
def ear(name, *a, **k):   # wav2vec2 with 1024 wide layers, as the heads were made for, but thin ones and no training (the Arabic one as wide inside as it is: the sung ear has a small matrix beside each of its big ones)
    return TR.Wav2Vec2ForCTC(TR.Wav2Vec2Config(vocab_size=len(PHONES if 'espeak' in name else LETTERS), hidden_size=1024, num_hidden_layers=18 if 'espeak' in name else 13, num_attention_heads=16, intermediate_size=16 if 'espeak' in name else 4096, conv_dim=(32,) * 7, num_conv_pos_embeddings=16, num_conv_pos_embedding_groups=16, do_stable_layer_norm=True, feat_extract_norm='layer', pad_token_id=0))
def whisper(*a, **k): return TR.WhisperForConditionalGeneration(TR.WhisperConfig(vocab_size=400, d_model=768, encoder_layers=12, decoder_layers=1, encoder_attention_heads=12, decoder_attention_heads=12, encoder_ffn_dim=16, decoder_ffn_dim=16, pad_token_id=0, bos_token_id=1, eos_token_id=1, decoder_start_token_id=2, suppress_tokens=None, begin_suppress_tokens=None))
class Tok:
    prefix_tokens = [2, 3, 4, 5]; eos_token_id = 1
    def encode(self, s, **k): return [10 + ord(c) % 380 for c in s.strip()]
def fake(cls, f): cls.from_pretrained = staticmethod(f)
FE = TR.Wav2Vec2FeatureExtractor(return_attention_mask=False)
fake(TR.Wav2Vec2ForCTC, ear); fake(TR.Wav2Vec2FeatureExtractor, lambda *a, **k: FE); fake(TR.WhisperForConditionalGeneration, whisper); fake(TR.WhisperTokenizer, lambda *a, **k: Tok()); fake(TR.WhisperFeatureExtractor, lambda *a, **k: TR.WhisperFeatureExtractor())
fake(TR.Wav2Vec2Processor, lambda *a, **k: TR.Wav2Vec2Processor(feature_extractor=FE, tokenizer=TR.Wav2Vec2CTCTokenizer(put('letters.json', LETTERS))))
HUB.hf_hub_download = lambda *a, **k: put('phones.json', PHONES)

# a step that fails is often only printed, and the check goes on without it (its word order, the line that fits better, what is
# kept of the hazzan): such a print, made while an error is being handled, is a fault here
real_print = builtins.print
def told(*x, **k):
    if sys.exc_info()[0] is not None and not k.get('file'): bad.append('a step failed and was only printed: ' + ' '.join(map(str, x))[:200])
    real_print(*x, **k)
builtins.print = told
sys.path.insert(0, ROOT); os.chdir(ROOT)
try: import app, uvicorn     # <- the server's own start
except BaseException: traceback.print_exc(); bad.append('the server does not start (the reason stands above)'); end()
threading.Thread(target=uvicorn.Server(uvicorn.Config(app.app, host='127.0.0.1', port=PORT, log_level='warning')).run, daemon=True).start()
OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def send(path, data=None, head={}, **q):
    u = f'http://127.0.0.1:{PORT}{urllib.parse.quote(path)}' + ('?' + urllib.parse.urlencode(q) if q else '')
    try:
        with OPEN.open(urllib.request.Request(u, data=data, headers=head), timeout=120) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
    except Exception as e: return 0, f'{type(e).__name__}: {e}'.encode()
def ask(path, want=200, data=None, head={}, has=None, **q):
    """the answer's JSON ({} when it has none); a fault when its status is not `want`, or `has` is not in it"""
    s, b = send(path, data, head, **q)
    if s != want: bad.append(f'{path}: {s}, not {want}: {b[-200:]!r}')
    elif has is not None and has.encode() not in b: bad.append(f'{path}: no {has!r} in its {len(b)} bytes')
    try: J = json.loads(b); return J if isinstance(J, dict) else {'list': J}
    except ValueError: return {}
for i in range(300):
    if send('/health')[0]: break
    time.sleep(.1)
else: bad.append('the server does not begin to serve'); end()

H = ask('/health'); E = H.get('ears') or {}
if H.get('ok') is not True or not H.get('version'): bad.append('/health does not say ok and a version')
for k, v in {**{k: E.get(k) for k in ('letter_head', 'vowel_head', 'classifier_v2', 'student')}, 'whisper': (E.get('whisper') or {}).get('size'), 'the vowel hint': (H.get('sung_hint') or {}).get('on'), 'the sung ear': isinstance(E.get('sung_ear'), str), "the hazzan's line times": (H.get('ear_times') or {}).get('recordings'), 'the pointed lines': ((H.get('sung_hint') or {}).get('nikud') or {'lines': 1}).get('lines', 1) is not False, 'classifiers': H.get('classifiers')}.items():
    if not v: bad.append(f'/health: {k} did not load' + (f" ({(H.get('sung_hint') or {}).get('why')})" if 'hint' in k else f" ({(E.get('whisper') or {}).get('why')})" if k == 'whisper' else ''))
# every page and list, by something only the real one has (a page that cannot be read is answered 200 all the same)
for p in ('/', '/try', '/record', '/letters', '/hazzan', '/sing'): ask(p, has='</script>')
ask('/embed.js', has='Dikduk'); ask('/letters.json', has='ayin-1.mp3'); ask('/scripts', has='"tasks"'); ask('/letters/audio/ayin-1.mp3'); ask('/tehillim/audio/tehillim-023.mp3')
L = ask('/lyrics').get('s') or {}
if not ('9001' in L and 't23' in L): bad.append(f"/lyrics: {len(L)} texts, the site's pizmon {'there' if '9001' in L else 'missing'}, Tehillim {'there' if 't23' in L else 'missing'}")
for p in ('/takes', '/reviews', '/feedback', '/drill', '/drill/export', '/report', '/score'): ask(p, key='k'); ask(p, want=403)

# one line read (with its nikud, through the queue, as the pages send it) and one sung (without), each against a hazzan
take = open('tools/take_alouf_23_1.wav', 'rb').read(); wav = {'Content-Type': 'audio/wav'}; line = T23['l'][0]; n = len(line.split())
def whole(what, J, *keys):
    ws = (J.get('take') or {}).get('words') or []; err = {k: v for k, v in J.items() if k.endswith('err')}; no = [k for k in keys if not any(x in J for x in k.split('|'))]
    if len(ws) != n or no or err: bad.append(f'{what}: {len(ws)} words of {n}, without {no}, errors {err}: {str(J)[:200]}')
def job(j):
    for i in range(400):
        J = ask(f'/job/{j}')
        if J.get('state') in ('done', 'error', None): return J
        time.sleep(.25)
    return J
j = ask('/check', 202, take, wav, words=line, nikud=T23['ln'][0], ref='tehillim-023.mp3', t0=EV[0], t1=EV[1], pid='t23', job=1, student='made-up-1', enroll=1, vc='U>O').get('job'); J = job(j) if j else {}
if J.get('state') != 'done': bad.append(f'a check through the queue: {str(J)[:300]}')
else: whole('a line read', J['result'], 'ref', 'fit', 'like', 'vowels_nikud', 'shva', 'score', 'student')
# what a singer did beside reading the line (order.read_as): made-up ears never come to an answer, so one is put in by hand, a
# second of something else first, words 3 and 4 left out, the last word twice, the first one a twin's. All that stands
# behind that step (the ears on a shortened recording, the words put back, the times) has to carry it through
def read_so(hlp, words, spf):
    T, a, b = len(hlp), round(1 / spf), round(.5 / spf); k = np.ones(T, bool); k[:a] = k[T - b:] = False; heard.clear(); heard.append(int(k.sum()))
    return {'keep': k, 'read': [0, 1, *range(4, n)], 'left': [(2, 4)], 'more': [{'at': 0, 'f0': 0, 'f1': a, 'twice': None}, {'at': n, 'f0': T - b, 'f1': T, 'twice': (n - 1, n)}]}
heard = []; place = lambda lp, *a, **k: heard.append(len(lp)) or real[2](lp, *a, **k)   # (how much of the recording the letter ear is asked about)
calls = []; spy = lambda f: lambda *a: calls.append(f.__name__) or f(*a)
real = app.how_read, app.twins_heard, app.head_place, app.name_again, app.this_or_other; app.how_read, app.twins_heard, app.head_place, app.name_again, app.this_or_other = read_so, lambda *a: [{'i': 0, 'j': 1, 'of': [0, 1], 'w': 'שיר', 'at': '30:1', 'gain': 9.0}], place, spy(app.name_again), spy(app.this_or_other)
J = ask('/check', 200, take, wav, words=line, nikud=T23['ln'][0], ref='tehillim-023.mp3', t0=EV[0], t1=EV[1], pid='t23'); app.how_read, app.twins_heard, app.head_place, app.name_again, app.this_or_other = real
whole('a line with something beside it', J, 'ref', 'fit', 'like', 'vowels_nikud', 'shva', 'score'); K = J.get('take') or {}; ws = K.get('words') or [{}] * n; M = K.get('more') or [{}, {}]; far = [t for w in ws for t in (w.get('t0'), w.get('t1')) if t is not None]
for what, good in {'the words left out': K.get('left') == [[2, 4]] and [bool(w.get('left')) for w in ws] == [i in (2, 3) for i in range(n)] and ws[2].get('t0') is None, 'the pieces': [m.get('at') for m in M] == [0, n] and M[1].get('twice') == [n - 1, n], 'the letter ear on the rest alone': len(heard) > 1 and heard[-1] == heard[0],
                   'the times put back': bool(far) and len(M) == 2 and M[0].get('t1', 9) - .03 <= min(far) and max(far) <= M[1].get('t0', 0) + .03 and abs(K.get('dur', 0) - M[1].get('t1', 9)) < .1, "the twin's word": [bool(w.get('twin')) for w in ws] == [i == 0 for i in range(n)] and ws[0].get('said') == 0,
                   'asked: the Name once more, this line or another': calls[:2] == ['name_again', 'this_or_other'], 'a left-out word has every field that a word has': not set.intersection(*(set(w) for i, w in enumerate(ws) if i not in (2, 3))) - set(ws[2])}.items():
    if not good: bad.append(f'a line with something beside it: {what}: left {K.get("left")}, more {K.get("more")}, words {[(w.get("t0"), w.get("t1"), w.get("left"), w.get("twin")) for w in ws]}')
whole('a line sung', ask('/check', 200, take, wav, words=line, ref='tehillim-023.mp3', t0=EV[0], t1=EV[1], pid='9001', hint=1), 'ref|ref_doubt', 'wh', 'score', 'vowel_hint|vowel_hint_off', 'se')
whole('a line with no hazzan, kept for the throat drill', ask('/check', 200, take, wav, words=line, drill='plain', key='k'), 'wh', 'score', 'drill_saved'); ask('/drill/export', key='k', has='"plain"')
# ... and the Name said "Hashem" (app.name_said), put in by hand for the same reason: he is asked nothing about its vowels and is not held against the hazzan there; a shva
# (הַשֵּׁם has none, the וְ of ולה' in 68:21 has one) is answered as it was heard
def hashem(hlp, words): x = app.ReadAs(words[2]); x.read = 'השמ'; return [*words[:2], x, *words[3:]], [2]
real = app.name_said, app.vowel_place, app.vowel_notes, app.shva_heard; vows = {}; slot = {'k': 0, 'c': 'ו', 'kind': 'na', 'rule': 1, 'heard': 'vowel'}; app.shva_heard = lambda lp, nk, m: vows.update(shva=nk) or {**real[3](lp, nk, m), '2': [slot]}; app.name_said = hashem; app.vowel_place = lambda *a: ({i: [{'k': 0, 'heard': 'u', 'mass': {'u': 1.0}, 'p': .9, 'f0': 1, 'f1': 3}] for i in range(n)}, {}); app.vowel_notes = lambda you, him, asked, *a: vows.update(you=you, asked=asked) or real[2](you, him, asked, *a)
J = ask('/check', 200, take, wav, words=line, nikud=T23['ln'][0], ref='tehillim-023.mp3', t0=EV[0], t1=EV[1], pid='t23'); app.name_said, app.vowel_place, app.vowel_notes, app.shva_heard = real
whole('a line with "Hashem" for the Name', J, 'ref', 'fit', 'like', 'vowels_nikud', 'shva', 'score'); K = J.get('take') or {}
if K.get('name') != [2] or (K.get('words') or [{}] * 3)[2].get('vow') or (J.get('like') or [{}] * 3)[2].get('like') is not None or (J.get('shva_heard') or {}).get('2') != [slot]: bad.append(f'"Hashem" for the Name: {K.get("name")}, {(K.get("words") or [0] * 3)[2]}, {(J.get("like") or [0] * 3)[2]}, {J.get("shva_heard")}')
if [[bool(vows.get(k, {}).get(i)) for i in range(n)] for k in ('you', 'asked')] != [[i != 2 for i in range(n)]] * 2 or app.PZ.HASHEM not in vows.get('shva', '').split(): bad.append(f'"Hashem" for the Name: its vowels are asked: {vows}')
# a whole pizmon in one recording: the made-up ear finds no line in it, so the walk's answer is put in by hand too (the first line, and its end once more), and every step before and after it is the server's
real = app.SI.pieces; at = {'k': 0, 'in': [0, n - 1], 'from': .2, 'to': EV[1] - .3, 'a': 0.0, 'b': EV[1], 'cost': .5}; app.SI.pieces = lambda *a: real(*a) and [] or [{**at, 'kind': 'line'}, {**at, 'kind': 'again', 'in': [n - 1, n - 1]}]
j2 = ask('/sing', 202, take, wav, pid='9001', me='page-1').get('job'); J = job(j2) if j2 else {}; app.SI.pieces = real; R = J.get('result') or {}; L = [l for l in R.get('lines') or [] if l.get('kind') == 'line']
if J.get('state') != 'done' or not R.get('count') or R.get('done') != R.get('todo') or not L or any(l.get('err') for l in R['lines']) or len(L[0]['words']) != n or all(w.get('m') is None for w in L[0]['words']): bad.append(f'a whole pizmon: {str(J)[:600]}')
ask('/sing', 404, take, wav, pid='no-such-pizmon'); ask('/him', f='tehillim-023.mp3', t0=EV[0], has='"him"')
ask('/ref', f='tehillim-023.mp3', t0=EV[1], t1=EV[2], words=T23['l'][1], has='"words"'); ask('/letter', 200, take, wav, c='ע', has='"v"'); ask('/follow', 200, take, wav, words=line, has='"done"'); ask('/check', 400, b'x' * 5000, words=line)
# mac/update.sh keeps a version or takes it back by what such an answer says of its own recording: this server takes that from it, and it reads the answer above right (as it would be with every word heard, and with none: these ears are made up)
raw = send(f'/job/{j}')[1].decode() if j else ''; k = raw.count('"said":')
if J.get('state') == 'done':
    U = subprocess.run(['bash', '-c', 'eval "$(sed \'$d\' mac/update.sh)"; set +e; TAKE=tools/take_alouf_23_1.wav; URL=$1; T0=$(date +%s); one_check 60; echo =; verdict "$2"; echo =; verdict "$3"', '_', f'http://127.0.0.1:{PORT}', *(re.sub(r'("said": *)[\d.eE+-]+', rf'\g<1>{x}', raw) for x in (.97, .03))], capture_output=True, text=True); a, b, c = (U.stdout.split('=\n') + ['', ''])[:3]
    if k != n or not re.search('heard only|all is well', a) or b.strip() != 'it checked it, and all is well' or not c.strip().startswith('it heard only 0 of its 6 words'): bad.append(f'mac/update.sh does not read this answer ({k} times "said" for {n} words): {U.stdout[-400:]}{U.stderr[-300:]}')

# the booth, a question to a hazzan, a hidden note, a student's voice: each kept, read back and answered
meta = lambda **m: {**wav, 'x-dk-meta': urllib.parse.quote(json.dumps(m, ensure_ascii=False))}
for text in ('9001:1', 't23:1'):
    t = ask('/submit', 202, take, meta(set='s', name='נסיון', task='1', text=text, do='right', mime='audio/wav')).get('id')
    for i in range(400):
        k = len(bad); R = ask(f'/takes/full/{t}', key='k')
        if R.get('graded') or len(bad) > k: break
        time.sleep(.25)
    if not R.get('graded') or R.get('error') or not R.get('summary'): bad.append(f"a booth take of {text} is not graded: {R.get('error') or str(R)[:200]}")
    elif text[0] != 't' and not (R.get('result') or {}).get('se'): bad.append(f"a booth take of a pizmon is graded without the sung ear, which a singer's check has: {(R.get('result') or {}).get('se_off')}")
ask(f'/takes/audio/{t}', key='k', has='WAVE'); ask(f'/takes/audio/{t}', 403); ask('/score', key='k', has='"scored"'); ask('/report', key='k', has='"right"')
S = subprocess.run([sys.executable, '-B', 'tools/save_takes.py', f'http://127.0.0.1:{PORT}', 'k', os.path.join(TMP, 'saved')], capture_output=True, text=True)   # and saved, as the guide says to before a Space is rebuilt
if S.returncode or not all(os.path.isfile(os.path.join(TMP, 'saved', f'{t}{x}')) for x in ('.json', '.wav')): bad.append(f'tools/save_takes.py: {S.stdout[-300:]}{S.stderr[-300:]}')
sys.path.insert(0, 'tools'); import save_takes; box = os.path.join(TMP, 'twice')   # (saved again after the rebuild, into the same folder: the drill of the first time was gone)
for drill in b'[{"made": "up"}]', b'[]': save_takes.get = lambda base, path, key, d=drill: (b'{"items": []}' if path == '/takes' else d, None); save_takes.main(['', 'http://x', 'k', box])
if [open(os.path.join(box, f)).read() for f in (os.listdir(box) if os.path.isdir(box) else [])] != ['[{"made": "up"}]']: bad.append('tools/save_takes.py: a second save took the drill of the first')
CA = os.path.join(TMP, 'home', 'dikduk', 'ca.pem'); os.makedirs(os.path.dirname(CA))   # ... and from the Mac, whose content filter signs every secure connection anew: a server that only the list of mac/install.sh vouches for
subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=x', '-addext', 'subjectAltName=IP:127.0.0.1', '-keyout', CA + '.key', '-out', CA], check=True, capture_output=True)
safe = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site); C = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); C.load_cert_chain(CA, CA + '.key'); safe.socket = C.wrap_socket(safe.socket, server_side=True); threading.Thread(target=safe.serve_forever, daemon=True).start()
for home, rc, say in ((os.path.join(TMP, 'home'), 0, '0 of 0 takes'), (TMP, 1, 'NOTHING saved')):   # (and without that list it must not take it)
    S = subprocess.run([sys.executable, '-B', 'tools/save_takes.py', f'https://127.0.0.1:{safe.server_port}', 'k', os.path.join(TMP, 'none')], capture_output=True, text=True, env={**{k: v for k, v in os.environ.items() if not k.startswith('SSL_CERT_')}, 'HOME': home})
    if S.returncode != rc or not S.stdout.startswith(say): bad.append(f"tools/save_takes.py {'on the Mac' if not rc else 'trusts a server that nobody vouches for'}: {S.stdout[-300:]}{S.stderr[-300:]}")
q = ask('/review', 201, take, meta(words=line, note='is this right?', who='w')); r = '/review/' + str(q.get('id'))
ask(r, t=q.get('token'), has='is this right?'); ask(r, 403); ask(r + '/audio', t=q.get('token'), has='WAVE'); ask('/reviews', key='k', has='is this right?')
ask(r + '/reply', 403, b'{"text": "no key"}'); ask(r + '/reply', 200, json.dumps({'text': 'made-up answer', 'by': 'x'}).encode(), key='k'); ask(r, t=q.get('token'), has='made-up answer')
answer = lambda want, text, has=None, **x: ask(r + '/reply', want, json.dumps({'text': text, **x}).encode(), key='k', has=has)   # (over: the answer that he knows to stand there; a page from before v7.2 sends none)
answer(409, 'a second one', by='y', over='', has='answered meanwhile by x'); answer(409, 'a second one', by='x', over='', has='your earlier answer'); ask(r, t=q.get('token'), has='made-up answer'); answer(200, 'made-up answer', by='x', over='')   # (his own sent twice is one)
answer(200, 'a second one', by='y', over='made-up answer'); answer(409, 'a third one', by='x', over='made-up answer', has='answered meanwhile by y'); answer(200, 'a third one', by='x'); got = ask(r, key='k', has='a third one'); hers = ask(r, t=q.get('token'), has='a third one'); ask(r + '/reply', 400, b'[1]', key='k')
if [a.get('text') for a in got.get('before') or []] != ['made-up answer', 'a second one']: bad.append('the answers that made room are not kept')
if 'before' in hers: bad.append('the singer gets the answers that made room')
ask(r + '/delete', 200, b'', key='k'); ask(r, 404, t=q.get('token'))
ask('/feedback', 201, take, meta(words=line, dismissed='made-up note')); ask('/feedback', key='k', has='made-up note')
ask('/student', id='made-up-1'); ask('/student/use', 200, b'', id='made-up-1', on=0); ask('/student/forget', 200, b'', id='made-up-1')

# and no route at all, asked for nothing or for nonsense, may fail (a route added tomorrow is asked too)
for R in list(app.app.routes):
    for m in sorted((getattr(R, 'methods', None) or set()) & {'GET', 'POST'}):
        for q in ({}, {'key': 'k'}):
            p = re.sub(r'\{[^}]*\}', 'x', R.path); s, b = send(p, b'' if m == 'POST' else None, **q)
            if not 0 < s < 500: bad.append(f'{m} {p} {q}: {s}: {b[-200:]!r}')
H = ask('/health'); Q = H.get('jobs') or {}
if Q.get('queued') or Q.get('running'): bad.append(f'the queue does not come to rest: {Q}')
if (H.get('jobs_taken') or 0) < 2: bad.append(f"/health: jobs_taken {H.get('jobs_taken')}, after two that went through the queue")   # the watch tells by it whether the checks go on
end()
