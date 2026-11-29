"""The checker on a reader it has never heard. Each of his pesukim is the student's take; the hazzan is Rabbi Alouf's
recording of the same pasuk and the perek's other pesukim are the rival lines, as the site checks Tehillim. Through
the live server (/check) and the page's own rule (rule.summarize). Only his intact reading, so every word is right:
every ✕ is a false alarm, every "not sure" a word the checker could not confirm, every throat "plain" / vowel note /
shva note a claim to look at (a fault of the checker, or a real difference of his reading from the nikud).
usage: exam_voice.py <align dir> <audio> <name> [N=150] [seed=7]
  <audio>: the book file (perakim carry book_t0), or a per-perek file pattern with {n} (e.g. .../hbofPsa_{n:03d}.mp3)
writes exam_<name>.json next to this script (or in DK_LAB_V) and prints the summary. DK_LAB: the lab folder with Rabbi
Alouf's index (default: the folder above this script); DK_URL: the server; DK_REPO: the code whose rule.py is used"""
import sys, os, json, random, subprocess, time, collections
import requests
REPO = os.environ.get('DK_REPO', '/home/claude/dikduk-space'); sys.path.insert(0, REPO)   # DK_REPO: the code whose rule.py makes the page's marks
import rule
HERE = os.path.dirname(os.path.abspath(__file__))
S = os.environ.get('DK_LAB') or os.path.dirname(HERE)   # the lab folder: out/tehillim-alouf/tehillim_alouf.json (tools/bench/bench_index.py makes it)
OUT = os.environ.get('DK_LAB_V') or HERE                # where the exams are written (tools/big and tools/bench read them from there)
AL, SRC, NAME = sys.argv[1:4]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 150; SEED = int(sys.argv[5]) if len(sys.argv) > 5 else 7
BASE = os.environ.get('DK_URL', 'http://127.0.0.1:7861')
IDX = json.load(open(os.path.join(S, 'out', 'tehillim-alouf', 'tehillim_alouf.json'), encoding='utf-8'))['perakim']
def perakim_of(spec):
    out = []
    for part in spec.split(','):
        a, _, b = part.partition('-'); out += list(range(int(a), int(b or a) + 1))
    return set(out)
ONLY = perakim_of(os.environ['PERAKIM']) if os.environ.get('PERAKIM') else None   # e.g. the held-out perakim
jobs = []
for f in sorted(os.listdir(AL)):
    if not f.endswith('.json'): continue
    A = json.load(open(os.path.join(AL, f), encoding='utf-8')); n = A['perek']
    if ONLY is not None and n not in ONLY: continue
    R = IDX.get(str(n))
    if not R or len(R['pesukim']) != len(A['pesukim']): continue
    for i, (p, q) in enumerate(zip(A['pesukim'], R['pesukim'])):
        if p['t0'] is None or q['t0'] is None or q['t1'] is None or len(p['words']) < 3 or any(w['t0'] is None for w in p['words']): continue
        if p['p'] < .45 or p['t1'] - p['t0'] > 30: continue      # the alignment itself is doubtful / too long for one take
        jobs.append((n, i))
random.seed(SEED); random.shuffle(jobs); jobs = jobs[:N]
if os.environ.get('ONLY_PS'):   # re-check just these pesukim (perek:pasuk from 1), e.g. after a fix
    want_ps = {tuple(int(x) for x in s.split(':')) for s in os.environ['ONLY_PS'].split(',')}
    jobs = [(n, i) for n, i in jobs if (n, i + 1) in want_ps]
print(f'{NAME}: {len(jobs)} pesukim', flush=True)
# PLANT=OU: a planted mistake (tools/mistake_lab.py) — the page's o-vowels written u (holam, kamatz katan, hataf kamatz ->
# kubutz; holam male -> shuruk), the Name kept, so the correct reader now "says o where the page says u". Run it with
# NO_REF=1: the reader says those vowels exactly as the hazzan does, and the hazzan comparison (and the v4.9 rule that
# drops a nikud note the hazzan shares) would hide every planted mistake. Rows get 'planted' (word indices) and 'nw'.
PLANT = os.environ.get('PLANT'); NO_REF = bool(os.environ.get('NO_REF'))
RAW = bool(os.environ.get('RAW'))   # RAW=1: each row also keeps the vowel ear's slots (take and hazzan) and the server's notes, to try other note rules offline
# FULLOUT=1 (v6.0): the server's whole answer for every take is kept too (exam_<name>.full.jsonl, about 20 KB a take),
# so that anything the page could show — today's rule or a new one, a planted line, another gate — can be replayed
# offline with rule.summarize itself (tools/bench/replay.py), without another run of the server
FULLOUT = bool(os.environ.get('FULLOUT'))
# PLANT=SKIP: a skipped word — one word of two letters or more, chosen at random (seeded by perek and pasuk), cut out of
# the take's audio (its aligned span, a 10 ms crossfade at the join); the page and the hazzan unchanged, so run it
# WITHOUT NO_REF. Rows get 'planted' [the word] and 'skip_t'; with RAW=1 also each word's drop / swap evidence.
SKIP = PLANT == 'SKIP'
# PLANT=REPLACE (v6.1): another word said in a word's place — the word's aligned span replaced by the audio of another
# word of the same reader (the same perek, 0.7 to 1.3 times as long, other consonants, two or more of them; a 10 ms
# crossfade at each join), as tools/exam_alouf.py made its "wrongword". The page and the hazzan unchanged: run it
# WITHOUT NO_REF. Rows get 'planted' [the word] and 'repl' (the word said instead, its span in the reader's file).
REPL = PLANT == 'REPLACE'
# PLANT=LINE (v6.1): the wrong line — the take is this pasuk, read right, and the page is ANOTHER pasuk of the same perek
# (as many words, give or take one; chosen at random, seeded): its words, its nikud, its hazzan. None of the page's
# words was said. The perek's other pesukim go along as the rival lines, the pasuk really read among them, as the site
# sends them (NO_ALTS=1: none — a line with nothing to tell the wrong line by). Rows get 'planted' (every word) and
# 'wline' (the pasuk on the page).
LINE = PLANT == 'LINE'
# SPANS=<exam name> (with PLANT=SKIP or REPLACE): each word's span as the SERVER placed it in that exam's kept answers
# (the same reader's correct reading, as recorded: exam_<name>.full.jsonl) instead of the alignment's. The alignment's
# word spans are the word's core — on Faraj's chanted reading two thirds of what the server gives the word (its held
# last vowel, the breath after it are outside) — so a cut by them leaves a tail of the word in the take, and a word
# spliced in sits beside what is left of the one it replaces: a "replaced" word half of which is still there. The
# server's spans tile the take, so the whole word goes. The word said instead is taken from any take of that exam
# (0.7 to 1.3 times as long, two consonants or more, not the Name, its consonants not nearly the word's own).
SPANS = os.environ.get('SPANS'); SP = {}
if SPANS:
    for _l in open(os.path.join(OUT, f'exam_{SPANS}.full.jsonl'), encoding='utf-8'):
        try: _r = json.loads(_l); SP[(_r['per'], _r['ps'])] = _r['out']['take']['words']
        except ValueError: pass
# DEGRADE=phone: the take as a phone in a room would send it — a small room's early echoes, pink noise 20 dB under the
# singing, and Opus at 24 kbps (a low browser bitrate); DEGRADE=noisy: the same with the noise 10 dB under. Or the parts
# one by one, comma-separated: room (the echoes), snr=<dB> (the noise), kbps=<n> (Opus) — DEGRADE=kbps=24 is the codec
# alone, DEGRADE=room,snr=20,kbps=64 the phone at a higher bitrate. Seeded by perek and pasuk; the hazzan's recording
# is left as it is (it is the site's own).
DEGRADE = os.environ.get('DEGRADE'); DG = {}
if DEGRADE:
    for part in {'phone': 'room,snr=20,kbps=24', 'noisy': 'room,snr=10,kbps=24'}.get(DEGRADE, DEGRADE).split(','):
        k, _, v = part.partition('='); DG[k] = float(v) if v else 1.0
    assert DG and set(DG) <= {'room', 'snr', 'kbps'}, f'DEGRADE=phone, noisy, or parts of room,snr=<dB>,kbps=<n>: {DEGRADE}'
def degrade(wav, seed):
    import numpy as np
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 's16le', 'pipe:1'], input=wav, capture_output=True, timeout=120).stdout
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32); sr = 16000
    if len(x) < sr // 10: return wav
    y = x.copy()
    if DG.get('room'):
        for ms, g in ((11, .35), (23, .22), (37, .14), (53, .08)):   # early reflections of a small room
            d = int(sr * ms / 1000); y[d:] += g * x[:-d]
    if 'snr' in DG:
        n = len(y); rng = np.random.default_rng(seed); f = np.fft.rfftfreq(n, 1 / sr)
        spec = rng.normal(size=len(f)) + 1j * rng.normal(size=len(f)); spec[0] = 0; spec[1:] /= np.sqrt(f[1:])   # pink: power 1/f
        noise = np.fft.irfft(spec, n).astype(np.float32)
        e = (y[: n // 320 * 320].reshape(-1, 320) ** 2).mean(1); act = e[e >= .2 * np.percentile(e, 95)]   # the singing's own level
        y = y + noise * np.sqrt(float(act.mean()) / max(1e-9, float((noise ** 2).mean())) / 10 ** (DG['snr'] / 10))
    y = y * min(1.0, 30000 / max(1.0, float(np.abs(y).max())))
    raw = np.clip(y, -32768, 32767).astype(np.int16).tobytes()
    if 'kbps' in DG:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0', '-c:a', 'libopus', '-b:a', f'{int(DG["kbps"])}k', '-f', 'ogg', 'pipe:1'],
                             input=raw, capture_output=True, timeout=120).stdout
        return subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 'wav', 'pipe:1'], input=raw, capture_output=True, timeout=120).stdout
    return subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0', '-f', 'wav', 'pipe:1'], input=raw, capture_output=True, timeout=120).stdout
FINALS = str.maketrans('ךםןףץ', 'כמנפצ')   # the alignment writes every letter in its plain form, and the Name as אדני
if PLANT and not SKIP and not REPL and not LINE:
    sys.path.insert(0, HERE)
    from plant import planter, KINDS
    assert PLANT in KINDS, 'PLANT=OU, IE, EI, EA, UO, SKIP or REPLACE'
    plant = planter(PLANT)   # tools/plant.py: the page rewritten so that the correct reader "says" another vowel
CACHE = {}
def align(n):
    if n not in CACHE: CACHE[n] = json.load(open(os.path.join(AL, f'{n}.json'), encoding='utf-8'))
    return CACHE[n]
def cut(n, a, b):
    A = align(n)
    if '{n' in SRC: path, off = SRC.format(n=n), 0.0
    else: path, off = SRC, A['book_t0']
    return subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, off + a):.3f}', '-i', path, '-t', f'{b - a:.3f}', '-ac', '1', '-ar', '16000', '-f', 'wav', '-'],
                          capture_output=True, timeout=120).stdout
def cut_skip(n, a, b, wa, wb):
    """the take [a, b] with the span [wa, wb] cut out (a 10 ms crossfade at the join), as a 16 kHz mono wav"""
    import numpy as np, struct
    A = align(n)
    if '{n' in SRC: path, off = SRC.format(n=n), 0.0
    else: path, off = SRC, A['book_t0']
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, off + a):.3f}', '-i', path, '-t', f'{b - a:.3f}', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                         capture_output=True, timeout=120).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    i0 = max(0, int(round((wa - a) * 16000))); i1 = min(len(x), max(i0, int(round((wb - a) * 16000)))); f = 160
    head, tail = x[:i0], x[i1:]
    if len(head) >= f and len(tail) >= f:
        r = np.linspace(0, 1, f, dtype=np.float32); y = np.concatenate([head[:-f], head[-f:] * (1 - r) + tail[:f] * r, tail[f:]])
    else: y = np.concatenate([head, tail])
    pcm = np.clip(y, -32768, 32767).astype(np.int16).tobytes()
    return b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, 16000, 32000, 2, 16) + b'data' + struct.pack('<I', len(pcm)) + pcm
def skel_of(w): return ''.join(c for c in w.translate(FINALS) if c not in 'אעהוי')   # the consonants the ears can hold on to
def is_name(w): return 'יהוה' in w or w == 'יי' or w.endswith('יי') or 'אדני' in w
def near(a, b):
    """consonants nearly the same: one's are the other's with a letter more or less, or one letter apart"""
    def sub(x, y):
        it = iter(y); return all(c in it for c in x)
    return sub(a, b) or sub(b, a) or (len(a) == len(b) and len(a) >= 3 and sum(x != y for x, y in zip(a, b)) <= 1)
DONORS = None
def donors():
    """every word of the SPANS exam that could be said in another's place: (perek, its span in the reader's file, letters, consonants, seconds)"""
    global DONORS
    if DONORS is None:
        DONORS = []
        for (n2, i2), TW2 in SP.items():
            try: a2 = align(n2)['pesukim'][i2]['t0'] - .25
            except Exception: continue
            for t in TW2:
                if t.get('t0') is None or (t.get('n') or 0) < 2 or is_name(t['w']) or t['t1'] - t['t0'] < .15: continue
                DONORS.append((n2, a2 + t['t0'], a2 + t['t1'], t['w'], skel_of(t['w']), t['t1'] - t['t0']))
    return DONORS
def pcm_of(n, a, b):
    import numpy as np
    A = align(n)
    if '{n' in SRC: path, off = SRC.format(n=n), 0.0
    else: path, off = SRC, A['book_t0']
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, off + a):.3f}', '-i', path, '-t', f'{max(.01, b - a):.3f}', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True, timeout=120).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32)
def cut_replace(n, a, b, wa, wb, va, vb, nv=None):
    """the take [a, b] with the span [wa, wb] replaced by the reader's own [va, vb] (of perek nv; a 10 ms crossfade at each join), as a 16 kHz mono wav"""
    import numpy as np, struct
    x = pcm_of(n, a, b); v = pcm_of(n if nv is None else nv, va, vb); i0 = max(0, int(round((wa - a) * 16000))); i1 = min(len(x), max(i0, int(round((wb - a) * 16000)))); f = 160
    def join(u, w):
        if len(u) >= f and len(w) >= f:
            r = np.linspace(0, 1, f, dtype=np.float32); return np.concatenate([u[:-f], u[-f:] * (1 - r) + w[:f] * r, w[f:]])
        return np.concatenate([u, w])
    y = join(join(x[:i0], v), x[i1:]); pcm = np.clip(y, -32768, 32767).astype(np.int16).tobytes()
    return b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, 16000, 32000, 2, 16) + b'data' + struct.pack('<I', len(pcm)) + pcm
# rows are kept as they come (exam_<name>.jsonl), so a stopped run picks up where it was
JL = os.path.join(OUT, f'exam_{NAME}.jsonl'); rows = []
if os.path.exists(JL):
    rows = [json.loads(l) for l in open(JL, encoding='utf-8') if l.strip()]
have = {(r['per'], r['ps']) for r in rows}; jl = open(JL, 'a', encoding='utf-8'); t_start = time.time()
fl = open(os.path.join(OUT, f'exam_{NAME}.full.jsonl'), 'a', encoding='utf-8') if FULLOUT else None
def keep(r):
    rows.append(r); jl.write(json.dumps(r, ensure_ascii=False) + '\n'); jl.flush()
for done, (n, i) in enumerate(jobs, 1):
    if (n, i) in have: continue
    A = align(n); R = IDX[str(n)]; p = A['pesukim'][i]; q = R['pesukim'][i]; skip_t = None; repl = None; qi = i
    if (REPL or SKIP) and SPANS:
        TWs = SP.get((n, i)); rnd = random.Random(n * 1000 + i); a0 = p['t0'] - .25; wav = None
        if not TWs or len(TWs) != len(p['words']): continue
        cand = [j for j, t in enumerate(TWs) if (t.get('n') or 0) >= 2 and t.get('t0') is not None and t['t1'] - t['t0'] >= .15 and not (REPL and is_name(t['w']))]; rnd.shuffle(cand)
        for j in cand:
            wa, wb = a0 + TWs[j]['t0'], a0 + TWs[j]['t1']
            if SKIP: skip_t = [wa, wb]; wav = cut_skip(n, a0, p['t1'] + .25, wa, wb); break
            d = wb - wa; sk = skel_of(TWs[j]['w']); pool = [v for v in donors() if .7 * d <= v[5] <= 1.3 * d and not near(sk, v[4]) and not (v[0] == n and abs(v[1] - wa) < 1e-6)]
            if not pool: continue
            v = rnd.choice(pool); repl = {'w': v[3], 't': [v[1], v[2]], 'per': v[0], 'hole': [wa, wb]}
            wav = cut_replace(n, a0, p['t1'] + .25, wa, wb, v[1], v[2], v[0]); break
        if wav is None: continue
        nik, planted, nw = q['nikud'], [j], len(p['words'])
    elif REPL:
        rnd = random.Random(n * 1000 + i); cand = [j for j, w in enumerate(p['words']) if len(skel_of(w['w'])) >= 2]; rnd.shuffle(cand); wav = None
        for j in cand:
            d = p['words'][j]['t1'] - p['words'][j]['t0']; sk = skel_of(p['words'][j]['w'])
            pool = [v for k2, p2 in enumerate(A['pesukim']) if k2 != i and p2.get('t0') is not None for v in p2['words'] if v.get('t0') is not None and d > 0 and .7 * d <= v['t1'] - v['t0'] <= 1.3 * d and len(skel_of(v['w'])) >= 2 and skel_of(v['w']) != sk]
            if not pool: continue
            v = rnd.choice(pool); repl = {'w': v['w'], 't': [v['t0'], v['t1']]}
            wav = cut_replace(n, p['t0'] - .25, p['t1'] + .25, p['words'][j]['t0'], p['words'][j]['t1'], v['t0'], v['t1']); nik, planted, nw = q['nikud'], [j], len(p['words']); break
        if wav is None: continue
    elif SKIP:
        cand = [j for j, w in enumerate(p['words']) if len(w['w']) >= 2]
        j = random.Random(n * 1000 + i).choice(cand); skip_t = [p['words'][j]['t0'], p['words'][j]['t1']]
        wav = cut_skip(n, p['t0'] - .25, p['t1'] + .25, *skip_t); nik, planted, nw = q['nikud'], [j], len(p['words'])
    elif LINE:
        cand = [k for k, x in enumerate(R['pesukim']) if k != i and x.get('text') and x.get('nikud') and x.get('t0') is not None and abs(len(x['text'].split()) - len(p['words'])) <= 1]
        if not cand: continue
        qi = random.Random(n * 1000 + i).choice(cand); q = R['pesukim'][qi]; wav = cut(n, p['t0'] - .25, p['t1'] + .25)
        nik, planted, nw = q['nikud'], list(range(len(q['text'].split()))), len(q['text'].split())
    else: wav = cut(n, p['t0'] - .25, p['t1'] + .25)
    if DEGRADE: wav = degrade(wav, n * 1000 + i)
    alts = '' if os.environ.get('NO_ALTS') else '|'.join(x['text'] for k, x in enumerate(R['pesukim']) if k != qi and x.get('text'))
    if not SKIP and not REPL and not LINE: nik, planted, nw = (plant(q['nikud'], random.Random(n * 1000 + i) if os.environ.get('PLANT_ONE') else None) if PLANT else (q['nikud'], None, None))
    prm = {'words': q['text'], 'nikud': nik, 'alts': alts}
    if os.environ.get('DK_STUDENT'): prm.update({'student': os.environ['DK_STUDENT'], **({'enroll': 1} if os.environ.get('DK_ENROLL') else {})})   # (v5.7) a student's own vowel ear (DK_ENROLL=1: his enrollment)
    if not NO_REF: prm.update({'ref': R['file'], 't0': q['t0'], 't1': q['t1']})
    try:
        r = requests.post(BASE + '/check', params=prm, data=wav, headers={'Content-Type': 'application/octet-stream'}, timeout=900)
        out = r.json()
        if r.status_code != 200: keep({'per': n, 'ps': i, 'err': out.get('err', r.status_code)}); continue
    except Exception as e:
        keep({'per': n, 'ps': i, 'err': str(e)[:200]}); continue
    sm = rule.summarize(out)
    if fl: fl.write(json.dumps({'per': n, 'ps': i, 'nikud': nik, 'dur': round(p['t1'] - p['t0'] + .5, 2), 'align_p': p['p'], **({'planted': planted} if PLANT else {}), **({'skip_t': skip_t} if SKIP else {}), **({'repl': repl} if REPL else {}), **({'wline': qi} if LINE else {}), 'out': out}, ensure_ascii=False) + '\n'); fl.flush()
    keep({'per': n, 'ps': i, 'words': out['words'], 'dur': round(p['t1'] - p['t0'] + .5, 2), 'align_p': p['p'], 'marks': sm['marks'], 'why': sm['why'],
                 'line_wrong': sm['line_wrong'], 'cant_hear': sm['cant_hear'], 'no_speech': sm['no_speech'], 'clean': sm['clean'], 'head': rule.head_median(out['take']['words']),
                 'throat': sm['throat'], 'vowels': sm['vowels'], 'shva': sm['shva'], 'rival': sm['rival'], 'gap': sm['gap'],
                 'strict': rule.strict_of(sm['marks'], sm['why'], sm['clean'], sm['cant_hear'])[0],
                 'vclean': sm.get('vclean'), 'noisy': sm.get('noisy'), 'snr': sm.get('snr'),   # (v5.7) the vowel gate, the too-noisy line, the noise estimate
                 **({'student': out.get('student'), 'kept': out.get('student_kept')} if os.environ.get('DK_STUDENT') else {}),
                 **({'planted': planted, 'nw': nw} if PLANT else {}),
                 **({'repl': repl} if REPL else {}), **({'wline': qi} if LINE else {}),
                 **({'skip_t': skip_t, 'skip_ok': len(out['words']) == nw and (lambda a, b: a == b or (b.startswith('אדני') or 'אדני' in b) and 'יהוה' in a)(out['words'][planted[0]].translate(FINALS), p['words'][planted[0]]['w'].translate(FINALS))} if SKIP else {}),
                 **({'raw': {'nikud': nik, 'tw': [[(v['k'], v['heard'], v['mass'], v['p']) for v in (w.get('vow') or [])] for w in out['take']['words']],
                             'rw': [[(v['k'], v['heard'], v['mass'], v['p']) for v in (w.get('vow') or [])] for w in ((out.get('ref') or {}).get('words') or [])],
                             'sv': out.get('vowels'), 'svn': out.get('vowels_nikud'),
                             # the word rule's inputs (rule.marks_of), to try other drop / swap bars offline
                             'rule_in': {'tw': [{k: w.get(k) for k in ('n', 'skel', 'kept', 'pw', 'hskel', 'vskel', 'drop', 'swap')} for w in out['take']['words']],   # vskel (v6.0): the vowel head's own letter score, for a word-level vowel gate
                                         'fit': [(f or {}).get('fit') for f in (out.get('fit') or [])]}}} if RAW else {})})
    if done % 10 == 0: print(f'  {done}/{len(jobs)}  [{int(time.time() - t_start)} s]', flush=True)
jl.close(); want = set(jobs)
if fl: fl.close(); rows = [r for r in rows if (r['per'], r['ps']) in want]
json.dump(rows, open(os.path.join(OUT, f'exam_{NAME}.json'), 'w', encoding='utf-8'), ensure_ascii=False)

ok = [r for r in rows if 'err' not in r]
W = sum(len(r['marks']) for r in ok); C = collections.Counter(m for r in ok for m in r['marks'])
CL = [r for r in ok if r['clean']]; Wc = sum(len(r['marks']) for r in CL); Cc = collections.Counter(m for r in CL for m in r['marks'])
St = collections.Counter(m for r in CL for m in r['strict'])
pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
print(f'\n== {NAME}: {len(ok)} takes ({len(rows) - len(ok)} errors), clean {len(CL)} ({pct(len(CL), len(ok))}), line called wrong {sum(r["line_wrong"] for r in ok)}, can\'t hear {sum(r["cant_hear"] for r in ok)}')
print(f'  all words {W}: ✕ {C["off"]} ({pct(C["off"], W)}), not sure {C["unsure"]} ({pct(C["unsure"], W)}), ✓ {C["ok"]} ({pct(C["ok"], W)})')
print(f'  on clean takes {Wc}: ✕ {Cc["off"]} ({pct(Cc["off"], Wc)}), not sure {Cc["unsure"]} ({pct(Cc["unsure"], Wc)}); strict ✕ {St["off"]} ({pct(St["off"], Wc)})')
for c in 'עח':
    th = collections.Counter(t['v'] for r in ok for t in r['throat'] if t['c'] == c); n_ = sum(th.values())
    hz = collections.Counter(t['hazzan'] for r in ok for t in r['throat'] if t['c'] == c)
    print(f'  {c} (n={n_}): throat {pct(th["throat"], n_)}, unsure {pct(th["unsure"], n_)}, plain {pct(th["plain"], n_)}   | the hazzan on the same letters: ' + ', '.join(f'{k} {v}' for k, v in hz.most_common()))
nv = sum(len(r['vowels']) for r in ok); ns = sum(len(r['shva']) for r in ok)
print(f'  vowel notes {nv} ({pct(nv, Wc)} of clean words): ' + ', '.join(f'{a}->{b} {k}' for (a, b), k in collections.Counter((v['ref'], v['you']) for r in ok for v in r['vowels']).most_common(6)))
print(f'  shva notes {ns}: ' + ', '.join(f'{k} {v}' for k, v in collections.Counter((s['want'], s['you'], s['rule']) for r in ok for s in r['shva']).most_common(6)))
fa = [(r['per'], r['ps'] + 1, r['words'][k], r['why'][k], round(r['head'] or 0, 2)) for r in ok for k, m in enumerate(r['marks']) if m == 'off']
print(f'  false alarms ({len(fa)}):', *fa[:25], sep='\n    ')
