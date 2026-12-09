"""The take against the hazzan's own sound (like.py) — how it was found and chosen (LAB_NOTES §46).

On a sung line the ears hear the hazzan himself poorly, so "his phones, looked for in the take" (fit) measures the
student against a garbled string. This lab compares the two audios frame against frame — the phone model's hidden
layers, or its posteriors — along a DTW path, and asks of each way: does it tell a sung word that was said from a
word of another line, and from a word that was cut out?

    like_lab.py feat <second recordings dir> <the server's cache dir> <feat dir> [exam ...]
        the phone model's layers 12, 18, 24 (float16) and its posteriors, kept per clip: every sung take of the exams
        (as it was sent; with the word cut for a skip exam) and every hazzan line. Needs torch and the phone model
        (HF_HOME); 3 MB a clip. DEGRADE=<bench/degrade.py parts>: the takes changed first (kept in <feat dir>_<parts>)
    like_lab.py rows <feat dir> <out rows.json> [exam ...]
        per take, a path between take and hazzan in each feature space and per hazzan word what the path says
        (like.against's numbers for the server's own way, 'S128'; d / dw / c / st for the others). One row per word
        with the server's facts. FEAT=<suffix>: the takes of a DEGRADE run. VARIANTS=a,b
    like_lab.py eval <rows.json> [variant = S128]
        each way's AUC: said against a word of another line (word by word, take by take), said against a cut word;
        and a logistic over the server's facts with and without it, 8 folds by pizmon

exams (default): pz_right pz_wline pz_skip — bench/exam_pizmon.py's, DK_LAB_V = where they are kept.
What it found on 154 right takes, 153 of another line, 111 cut words (words of two consonants or more): one ear
alone tells a said word from another line's at AUC .77-.79, the best of the ears .81, 'fit' .74; the path's likeness
.84 (layer 12, the hazzan's frames weighed by their sound; layers 18 and 24 the same, the posteriors .81, the path
held at both ends of the take .82; projected to 128, 64 or 32 numbers: the same). A logistic over the server's facts:
.876, with the likeness .895. The server's own lines (like.py) give these rows' numbers to the third decimal."""
import sys, os, json, hashlib, subprocess, time, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import numpy as np
import replay as RP, earlook as EL
import words as WD, like as LK
SR = 16000; LAYERS = (12, 18, 24); EXAMS = ['pz_right', 'pz_wline', 'pz_skip']

def key_take(jb, r): return 'T_' + hashlib.sha1(f"{jb['o']}|{jb['to'][0]}|{jb['to'][1]}|{r.get('skip_t') or ''}".encode()).hexdigest()[:16]
def key_haz(jb): return 'H_' + hashlib.sha1(f"{jb['b']}|{jb['tb'][0]}|{jb['tb'][1]}".encode()).hexdigest()[:16]
def jobs_of(exams):
    J = [(name, r) for name in exams for r in RP.load(name)]
    return sorted(J, key=lambda t: (t[1]['per'], t[1]['ps'], t[0]))

# ---------------------------------------------------------------- feat
def cmd_feat(mp3, cache, FD, exams):
    import torch
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
    import exam_pizmon as EP
    torch.set_num_threads(int(os.environ.get('THREADS', '1')))
    PH = os.environ.get('DK_PHONE_MODEL', 'facebook/wav2vec2-xlsr-53-espeak-cv-ft')
    FE = Wav2Vec2FeatureExtractor.from_pretrained(PH); M = Wav2Vec2ForCTC.from_pretrained(PH).eval(); BLANK = M.config.pad_token_id
    DGS = os.environ.get('DEGRADE'); DG = None; TD = FD
    if DGS:
        import degrade as DGM
        DG = DGM.parts(DGS); TD = FD + '_' + ''.join(c for c in DGS if c.isalnum())
    os.makedirs(FD, exist_ok=True); os.makedirs(TD, exist_ok=True)
    def save(path, x):
        inp = FE(x, sampling_rate=SR, return_tensors='pt')
        with torch.inference_mode(): out = M(inp.input_values, output_hidden_states=True)
        p = torch.softmax(out.logits[0].float(), -1).numpy()
        np.savez(path + '.part.npz', **{f'h{l}': out.hidden_states[l][0].float().numpy().astype(np.float16) for l in LAYERS}, post=p.astype(np.float16), blank=np.int32(BLANK), spf=np.float32(x.shape[0] / SR / p.shape[0]))
        os.replace(path + '.part.npz', path)
    HAZ = {}
    def hazzan(b, t0, t1):   # as app.ref_seg cuts his line
        if b not in HAZ:
            HAZ.clear(); raw = open(os.path.join(cache, 'mp3_' + hashlib.sha1(b.encode()).hexdigest()), 'rb').read()
            HAZ[b] = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], input=raw, capture_output=True, timeout=300).stdout, dtype=np.float32)
        a = max(0.0, t0); return HAZ[b][int(a * SR):int(min(t1, a + 60) * SR)]
    J = jobs_of(exams); t0 = time.time(); made = 0
    for n, (name, r) in enumerate(J, 1):
        jb = r['job']; pt = os.path.join(TD, key_take(jb, r) + '.npz'); ph = os.path.join(FD, key_haz(jb) + '.npz')
        if not os.path.exists(pt):
            pcm = EP.clip(os.path.join(mp3, jb['o']), jb['to'][0] - .25, jb['to'][1] + .25)
            if r.get('skip_t'): pcm = EP.cut_out(pcm, *r['skip_t'])
            if DG:
                wav = DGM.degrade(EP.wav_of(pcm), r['per'] * 1000 + r['ps'], DG)
                pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], input=wav, capture_output=True, timeout=120).stdout
            save(pt, np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0); made += 1
        if not os.path.exists(ph): save(ph, hazzan(jb['b'], *jb['tb'])); made += 1
        if n % 25 == 0: print(f'  {n}/{len(J)} takes, {made} clips heard  [{int(time.time() - t0)} s]', flush=True)
    print(f'{len(J)} takes, {made} clips heard -> {TD}  [{int(time.time() - t0)} s]')

# ---------------------------------------------------------------- rows
RNG = np.random.default_rng(0); PROJ = {k: (RNG.standard_normal((1024, k)) / np.sqrt(k)).astype(np.float32) for k in (128, 64, 32)}
def unit(h, center=True):
    h = h.astype(np.float32)
    if center: h = h - h.mean(0, keepdims=True)
    return h / (np.linalg.norm(h, axis=1, keepdims=True) + 1e-8)
# a way of making the two clips' frames comparable (rows of length one; their product is the likeness)
VAR = {'L12': lambda z: unit(z['h12']), 'L12a': lambda z: unit(z['h12']),   # (L12a: the path held at both ends of the take)
       'L18': lambda z: unit(z['h18']), 'L24': lambda z: unit(z['h24']), 'L12nc': lambda z: unit(z['h12'], False),
       'L12p128': lambda z: unit(z['h12'].astype(np.float32) @ PROJ[128]), 'L12p64': lambda z: unit(z['h12'].astype(np.float32) @ PROJ[64]), 'L12p32': lambda z: unit(z['h12'].astype(np.float32) @ PROJ[32]),
       'L1218': lambda z: np.concatenate([unit(z['h12']), unit(z['h18'])], 1) / np.sqrt(2),
       'pp': lambda z: (lambda p: np.sqrt(p / (p.sum(1, keepdims=True) + 1e-8)))(np.delete(z['post'].astype(np.float32), int(z['blank']), axis=1))}

def dtw(Sm, free=True):
    """like.path, with the choice of holding the path at both ends of the take (free=False)"""
    if free: return LK.path(Sm)
    C = (1.0 - Sm).astype(np.float32); n, m = C.shape; D = np.full((n + 1, m + 1), np.inf, dtype=np.float32); D[0, 0] = 0
    for d in range(n + m - 1):
        i = np.arange(max(0, d - m + 1), min(n - 1, d) + 1); j = d - i
        D[i + 1, j + 1] = C[i, j] + np.minimum(np.minimum(D[i, j], D[i, j + 1]), D[i + 1, j])
    i, j = n, m; path = []
    while i > 0 and j > 0:
        path.append((i - 1, j - 1)); a, b, c = D[i - 1, j - 1], D[i - 1, j], D[i, j - 1]
        if a <= b and a <= c: i -= 1; j -= 1
        elif b <= c: i -= 1
        else: j -= 1
    return path[::-1]

def word_scores(Sm, nb, spb, RW, free=True):
    path = dtw(Sm, free); byj = collections.defaultdict(list); out = {}; col = Sm.mean(0)
    for i, j in path: byj[j].append(i)
    for k, w in enumerate(RW):
        if w.get('t0') is None or w.get('t1') is None: continue
        f0 = int(w['t0'] / spb); f1 = max(f0 + 1, int(round(w['t1'] / spb))); pts = [(i, j) for j in range(f0, min(f1, Sm.shape[1])) for i in byj.get(j, [])]
        if not pts: continue
        v = np.array([Sm[i, j] for i, j in pts]); wt = np.array([nb[j] for i, j in pts]) + 1e-3; base = np.array([col[j] for i, j in pts])
        out[k] = {'d': float(v.mean()), 'dw': float((v * wt).sum() / wt.sum()), 'c': float((v - base).mean()), 'st': len({i for i, _ in pts}) / max(1, f1 - f0)}
    return out

def cmd_rows(FD, OUT, exams):
    TD = FD + ('_' + os.environ['FEAT'] if os.environ.get('FEAT') else ''); USE = os.environ['VARIANTS'].split(',') if os.environ.get('VARIANTS') else list(VAR) + ['S128']
    rows = []; t0 = time.time(); skipped = 0; J = jobs_of(exams)
    for n, (name, r) in enumerate(J, 1):
        jb = r['job']; out = r['out']; TW = out['take']['words']; RW = (out.get('ref') or {}).get('words') or []
        pt = os.path.join(TD, key_take(jb, r) + '.npz'); ph = os.path.join(FD, key_haz(jb) + '.npz')
        if not RW or len(RW) != len(TW) or not os.path.exists(pt) or not os.path.exists(ph): skipped += 1; continue
        A = np.load(pt); B = np.load(ph); spa, spb = float(A['spf']), float(B['spf']); nb = 1.0 - B['post'][:, int(B['blank'])].astype(np.float32)
        rv = out['take'].get('rival') or {}
        X = WD.take_facts(TW, out.get('fit') or None, out.get('vowels_nikud')); P = set(range(len(TW))) if 'wline' in r else set(r.get('planted') or [])
        sc = collections.defaultdict(dict)
        if 'S128' in USE:   # the server's own lines
            for k, d in enumerate(LK.against(LK.feat(A['h12']), LK.feat(B['h12']), nb.astype(np.float16), spa, spb, RW)):
                if d.get('like') is not None: sc[k].update({'S128_dw': d['like'], 'S128_d': d['like'], 'S128_c': d['c'], 'S128_st': d['st'], 'S128_t0': d['t0'], 'S128_t1': d['t1']})
        for v in USE:
            if v == 'S128': continue
            for k, d in word_scores(VAR[v](A) @ VAR[v](B).T, nb, spb, RW, not v.endswith('a')).items():
                for a, b in d.items(): sc[k][f'{v}_{a}'] = round(b, 4)
        for k, x in enumerate(X):
            rows.append({'src': name, 'pid': str(r['per']), 'ps': r['ps'], 'i': k, 'bad': int(k in P), 'n': x['n'], 'best': x['best'], 'fit': x['fit'], 'skel': x['skel'], 'hskel': x['hskel'], 'vskel': x['vskel'],
                         'kept': x['kept'], 'drop': x['drop'], 'drop_ph': x['drop_ph'], 'm_best': x['m_best'], 'gain': rv.get('gain'), 't0': TW[k].get('t0'), 't1': TW[k].get('t1'), **sc.get(k, {})})
        if n % 50 == 0: print(f'  {n}/{len(J)}  [{int(time.time() - t0)} s]', flush=True)
    json.dump(rows, open(OUT, 'w')); print(f'{len(J) - skipped} takes ({skipped} without features), {len(rows)} words -> {OUT}  [{int(time.time() - t0)} s]')

# ---------------------------------------------------------------- eval
def cmd_eval(path, MAIN='S128'):
    import wordfit as WF
    R = json.load(open(path)); W2 = [r for r in R if r['n'] >= 2]; src = lambda s: [r for r in W2 if r['src'].endswith(s)]
    G, B, SK = src('right'), src('wline'), src('skip'); cut = {(r['pid'], r['ps']): r['i'] for r in SK if r['bad']}
    SG = [r for r in SK if not r['bad'] and abs(r['i'] - cut.get((r['pid'], r['ps']), -9)) != 1]; SB = [r for r in SK if r['bad']]
    VARS = sorted({k.rsplit('_', 1)[0] for r in R for k in r if k.endswith('_dw')}); nt = lambda rows: len({(r['pid'], r['ps']) for r in rows})
    print(f'{nt(G)} right takes ({len(G)} words of 2+ consonants), {nt(B)} of another line ({len(B)}), {len(SB)} cut words (against {len(SG)} said words of those takes)')
    def takes(rows, k):
        T = collections.defaultdict(list)
        for r in rows:
            if r.get(k) is not None: T[(r['pid'], r['ps'])].append(r[k])
        return [EL.med(v) for v in T.values()]
    def line(k):
        a = [r.get(k) for r in G]; b = [r.get(k) for r in B]; c = [r.get(k) for r in SG]; d = [r.get(k) for r in SB]
        if EL.med(a) is None or EL.med(b) is None: return
        s = f'  {k:12} {EL.med(a):6.2f} {EL.med(b):11.2f} {EL.auc(a, b):6.3f}   take by take {EL.auc(takes(G, k), takes(B, k)):.3f}'
        print(s + (f'   | cut {EL.med(d):5.2f}  AUC {EL.auc(c, d):.3f}' if EL.med(d) is not None else ''))
    print(f'  {"":12} {"said":>6} {"other line":>11} {"AUC":>6}')
    for k in ('best', 'fit', 'skel', 'hskel', 'vskel'): line(k)
    for v in VARS:
        for a in ('d', 'dw', 'c'): line(f'{v}_{a}')
    for v in VARS:
        c = [r.get(f'{v}_st') for r in SG]; d = [r.get(f'{v}_st') for r in SB]
        if EL.med(c) is not None and EL.med(d) is not None: print(f'  {v}_st: the take the path gives the word, against its length in the hazzan — said {EL.med(c):.2f}, cut {EL.med(d):.2f}, AUC {EL.auc(c, d):.3f}')
    print(f'  take by take, the rival-line test (gain): AUC {1 - EL.auc(takes(G, "gain"), takes(B, "gain")):.3f}')
    def cv(names, pos, neg, K=8):
        rows = [dict(r, y=1) for r in pos] + [dict(r, y=0) for r in neg]; pids = sorted({r['pid'] for r in rows}, key=int); fold = {p: i % K for i, p in enumerate(pids)}
        X = np.array([[1.0] + [(r.get(k) if r.get(k) is not None else 0.0) for k in names] for r in rows]); y = np.array([r['y'] for r in rows], float); f = np.array([fold[r['pid']] for r in rows])
        X[:, 1:] = (X[:, 1:] - X[:, 1:].mean(0)) / (X[:, 1:].std(0) + 1e-6); p = np.zeros(len(y))
        for k in range(K):
            tr = f != k; w8 = np.where(y[tr] == 1, .5 / max(1, y[tr].sum()), .5 / max(1, (1 - y[tr]).sum())) * tr.sum()
            p[f == k] = X[f == k] @ WF.fit_logistic(X[tr], y[tr], w8, 1.0)
        return EL.auc(list(p[y == 1]), list(p[y == 0]))
    base = ['best', 'fit', 'skel', 'hskel', 'vskel', 'kept', 'drop', 'drop_ph', 'm_best']; M = [f'{MAIN}_dw', f'{MAIN}_c']
    print('  a logistic over the facts, out of fold (8 folds by pizmon): AUC said against a word of another line / against a cut word')
    for lab, names in (('what the server had', base), (f'+ {MAIN}', base + M), (f'{MAIN} alone', M)):
        print(f'     {lab:22} {cv(names, G, B):.3f} / {cv(names + ([f"{MAIN}_st"] if MAIN in lab else []), SG, SB) if SB else float("nan"):.3f}')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['feat'] and len(a) >= 4: cmd_feat(a[1], a[2], a[3], a[4:] or EXAMS)
    elif a[:1] == ['rows'] and len(a) >= 3: cmd_rows(a[1], a[2], a[3:] or EXAMS)
    elif a[:1] == ['eval'] and len(a) >= 2: cmd_eval(a[1], *a[2:3])
    else: print(__doc__)
