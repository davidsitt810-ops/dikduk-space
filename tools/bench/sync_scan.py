"""Are the archive's line times right? (David, Dec 9: "Yes, scan it" — the bench only, nothing published)

The site's sync events say where each line of a pizmon starts in a recording ("t,k;t,k;...": tenths of a second and
the line's index; -1 = no line). The checker cuts the hazzan's line by them — the first event of the line, up to the
next event (app.sync_lines) — so an event that points at the line before or after hands the student ANOTHER line as
his hazzan. The sung exams met such clips one by one, by ear (replay.PZ_BAD, LAB_NOTES §45-46); this looks at all.

    sync_scan.py hear <lyrics.json> <recordings dir> <out dir> [main|all]
        every event's clip heard by Whisper (base; in the bench only): how much does the SOUND add to the words of
        the event's own line, and to the words of the lines around it (2 each side)? Teacher forcing, Hebrew, no
        timestamps: per line the mean over its words of  log p(word | sound) - log p(word | no sound).
        When a neighbour wins, every line of the pizmon is scored (which line is it?). One file per recording, the
        main recordings first; a recording already heard is skipped.  THREADS=2  PART=i/n (this run's share)
    sync_scan.py second <lyrics.json> <recordings dir> <out dir>
        a second opinion where a neighbour won: the PHONE ear (the server's own; app.py's consonant skeletons read
        without loading the server: srvtext.py) — the best CTC path of the own line against its neighbours', per frame
    sync_scan.py report <lyrics.json> <out dir> [suspects.json [suspects.md]]
        the events that both ears give to another line, the surest first; how many are the checker's own clips

What the two margins are worth was measured on the sung exam's clips (a clip under its own label = a right time; the
same clip under the label of the line before or after = a time off by one line; LAB_NOTES §48)."""
import sys, os, json, hashlib, subprocess, time, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import numpy as np
SR = 16000; NEAR = 2; MIN_S = 1.5; MAX_S = 30.0; WIN_PAD = 1.0; WIN_MIN = 6.0

def events(s, f):
    """a recording's sync events as the page and the server read them -> [{'e', 'k', 't0', 't1', 'first'}]
       ('first': the first event of its line — the clip the checker cuts for the hazzan)"""
    ev = [tuple(map(int, x.split(','))) for x in ((s.get('t') or {}).get(f) or '').split(';') if x]; out = []; seen = set()
    for i, (t, k) in enumerate(ev):
        out.append({'e': i, 'k': k, 't0': t / 10, 't1': ev[i + 1][0] / 10 if i + 1 < len(ev) else t / 10 + 8, 'first': k >= 0 and k not in seen}); seen.add(k)
    return out

def recordings(LY, which='all'):
    """(pid, file, is the main one) — the main recordings first"""
    R = [(pid, f, f == s.get('b')) for pid, s in LY.items() if not pid.startswith('t') and isinstance(s.get('t'), dict) for f in s['t']]
    R.sort(key=lambda r: (not r[2], r[0], r[1]))
    return [r for r in R if r[2]] if which == 'main' else R

def key(pid, f): return hashlib.sha1(f'{pid}|{f}'.encode()).hexdigest()[:16]

def audio(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, timeout=600).stdout
    return np.frombuffer(raw, dtype=np.float32)

def near_of(lines, k, reach=NEAR):
    """the lines around line k that a time off by a line or two would point at (not a line with the same words)"""
    return [j for j in range(k - reach, k + reach + 1) if j != k and 0 <= j < len(lines) and lines[j] and lines[j] != lines[k]]

class Whisper:
    def __init__(self, size='base', threads=2):
        import torch
        from transformers import WhisperFeatureExtractor, WhisperTokenizer, WhisperForConditionalGeneration
        torch.set_num_threads(threads); self.torch = torch; name = 'openai/whisper-' + size
        self.fe = WhisperFeatureExtractor.from_pretrained(name); self.tok = WhisperTokenizer.from_pretrained(name, language='he', task='transcribe')
        self.m = WhisperForConditionalGeneration.from_pretrained(name).eval(); self.pre = list(self.tok.prefix_tokens); self.eot = self.tok.eos_token_id; self._t = {}
        self.full = os.environ.get('WINDOW') == 'full'; self.null = self.encode(np.zeros(SR * 2, dtype=np.float32), True)
    def encode(self, x, full=None):
        """the encoder's last layer for a clip. Whisper's window is 30 s (a shorter clip is padded with silence), so a 5-second line costs as
           much as a 30-second one; here the window is cut to the clip plus WIN_PAD of that silence (at least WIN_MIN) and the encoder's own
           layers are run on the shorter input: three times faster, and the scan's margins come out the same (r = .96-.98 with the full
           window's on 120 sung clips, the same sign on 98-100%, the off-by-one AUC .989 against .988: LAB_NOTES §49). WINDOW=full: as made"""
        torch = self.torch; x = x[:int(MAX_S * SR)]; feat = self.fe(x, sampling_rate=SR, return_tensors='pt').input_features; enc = self.m.model.encoder
        with torch.inference_mode():
            if self.full if full is None else full: return enc(feat).last_hidden_state
            n = int(min(feat.shape[-1], max(WIN_MIN * 100, np.ceil(len(x) / 160) + WIN_PAD * 100))); n += n % 2
            h = torch.nn.functional.gelu(enc.conv1(feat[:, :, :n])); h = torch.nn.functional.gelu(enc.conv2(h)).permute(0, 2, 1); h = h + enc.embed_positions.weight[:h.shape[1]]
            for layer in enc.layers: h = layer(h, None, None)[0]
            return enc.layer_norm(h)
    def toks(self, w):
        if w not in self._t: self._t[w] = self.tok.encode(' ' + w, add_special_tokens=False)
        return self._t[w]
    def lines(self, enc, lines):
        """lines (lists of words) -> per line, per word, the mean log-probability of the word's tokens (given the sound and the words before it)"""
        torch = self.torch; T = [[self.toks(w) for w in ws] for ws in lines]; flat = [[t for ts in tw for t in ts] for tw in T]; L = max(len(f) for f in flat)
        ids = torch.tensor([self.pre + f + [self.eot] * (L - len(f)) for f in flat])
        with torch.inference_mode(): lg = torch.log_softmax(self.m(encoder_outputs=(enc.expand(len(flat), -1, -1),), decoder_input_ids=ids).logits.float(), -1).numpy()
        out = []
        for b, tw in enumerate(T):
            p = len(self.pre) - 1; row = []
            for ts in tw:
                row.append(float(np.mean([lg[b, p + k, t] for k, t in enumerate(ts)])) if ts else None); p += len(ts)
            out.append(row)
        return out

def gains(lp, lp0):
    """per word: what the sound adds (None where the word has no tokens)"""
    return [None if (a is None or b is None) else a - b for a, b in zip(lp, lp0)]
def mean(v):
    v = [x for x in v if x is not None]; return float(np.mean(v)) if v else None

# ---------------------------------------------------------------- hear
def cmd_hear(ly, mp3, OUT, which='all'):
    import srvtext
    he_words = srvtext.load()['he_words']; LY = json.load(open(ly, encoding='utf-8'))['s']; os.makedirs(OUT, exist_ok=True)
    E = Whisper(os.environ.get('WHISPER', 'base'), int(os.environ.get('THREADS', '2'))); R = recordings(LY, which)
    if os.environ.get('PART'): i, n = map(int, os.environ['PART'].split('/')); R = R[i::n]
    NULL = {}; t0 = time.time(); done = heard = 0; STOP = float(os.environ.get('STOP_AFTER', 0))
    def null_of(pid, lines):
        if pid not in NULL:
            if len(NULL) > 50: NULL.clear()
            idx = [j for j, l in enumerate(lines) if l]; v = E.lines(E.null, [lines[j] for j in idx]) if idx else []; NULL[pid] = {j: a for j, a in zip(idx, v)}   # per word
        return NULL[pid]
    for n, (pid, f, main) in enumerate(R, 1):
        out = os.path.join(OUT, f'w_{key(pid, f)}.json')
        if os.path.exists(out): continue
        if STOP and time.time() - t0 > STOP: break
        s = LY[pid]; lines = [he_words(l) for l in s['l']]; path = os.path.join(mp3, f); rec = {'pid': pid, 'f': f, 'main': main, 'ev': []}
        if not os.path.exists(path): rec['err'] = 'no recording'
        else:
            x = audio(path); rec['dur'] = round(len(x) / SR, 1); l0 = null_of(pid, lines)
            for ev in events(s, f):
                k = ev['k']; row = dict(ev); rec['ev'].append(row)
                if k < 0: continue
                if k >= len(lines) or not lines[k]: row['skip'] = 'no such line'; continue
                a = int(ev['t0'] * SR); b = int(min(ev['t1'], ev['t0'] + MAX_S) * SR)
                if ev['t1'] - ev['t0'] < MIN_S or b - a < MIN_S * SR: row['skip'] = 'short' if a < len(x) else 'past the end'; continue
                cand = [k] + near_of(lines, k); enc = E.encode(x[a:b]); gw = [gains(lp, l0[j]) for lp, j in zip(E.lines(enc, [lines[j] for j in cand]), cand)]; g = [mean(v) for v in gw]
                row['c'] = cand; row['g'] = [round(v, 3) for v in g]; row['gw'] = [None if v is None else round(v, 2) for v in gw[0]]; heard += 1   # (gw: the own line word by word)
                if len(g) > 1 and g[0] < max(g[1:]):   # a neighbour wins: which line of the pizmon is it?
                    uniq = {}
                    for j, l in enumerate(lines):
                        if l and tuple(l) not in uniq: uniq[tuple(l)] = j
                    idx = [j for j in uniq.values() if j not in cand]
                    if idx:
                        ga = [mean(gains(lp, l0[j])) for lp, j in zip(E.lines(enc, [lines[j] for j in idx]), idx)]; j = int(np.argmax(ga))
                        if ga[j] > max(g): row['far'] = [idx[j], round(ga[j], 3)]
        json.dump(rec, open(out + '.part', 'w')); os.replace(out + '.part', out); done += 1
        if done % 10 == 0: print(f'  {n}/{len(R)} recordings, {heard} clips heard  [{int(time.time() - t0)} s]', flush=True)
    print(f'{done} recordings heard now ({heard} clips), {sum(os.path.exists(os.path.join(OUT, f"w_{key(p, f)}.json")) for p, f, _ in R)} of {len(R)} at hand  [{int(time.time() - t0)} s]')

def margin(row):
    """the own line's gain less the best neighbour's (None when there is nothing to compare with)"""
    g = row.get('g')
    return (g[0] - max(g[1:])) if g and len(g) > 1 else None

def load(OUT, LY=None):
    R = []
    for fn in sorted(os.listdir(OUT)):
        if fn.startswith('w_') and fn.endswith('.json'):
            rec = json.load(open(os.path.join(OUT, fn))); p = os.path.join(OUT, 'p_' + fn[2:])
            if os.path.exists(p):
                P = json.load(open(p))
                for row in rec['ev']:
                    if str(row['e']) in P: row['p'] = P[str(row['e'])]
            R.append(rec)
    return R

# ---------------------------------------------------------------- second
def cmd_second(ly, mp3, OUT):
    import torch, srvtext, order as OR
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
    torch.set_num_threads(int(os.environ.get('THREADS', '2'))); T = srvtext.load(); he_words, skeleton, VOCAB = T['he_words'], T['skeleton'], T['VOCAB']; PAD = VOCAB.get('<pad>', 0)
    PH = os.environ.get('DK_PHONE_MODEL', 'facebook/wav2vec2-xlsr-53-espeak-cv-ft'); FE = Wav2Vec2FeatureExtractor.from_pretrained(PH); M = Wav2Vec2ForCTC.from_pretrained(PH).eval()
    LY = json.load(open(ly, encoding='utf-8'))['s']; t0 = time.time(); heard = 0; ASK = float(os.environ.get('ASK', 0)); STOP = float(os.environ.get('STOP_AFTER', 0))
    def score(lp, lines):
        sets, keyd, per = [], {}, []
        for words in lines:
            toks = []
            for w in words:
                for k, c, alts in skeleton(w):
                    kk = ','.join(alts)
                    if kk not in keyd: keyd[kk] = len(sets); sets.append(alts)
                    toks.append(lp.shape[1] + keyd[kk])
            per.append(toks)
        lp_ext = np.concatenate([lp, np.stack([np.logaddexp.reduce(lp[:, [VOCAB[p] for p in alts]], axis=1) for alts in sets], 1)], 1) if sets else lp
        return [round(OR.ctc_best(lp_ext, t, PAD) / lp.shape[0], 4) if t else None for t in per]
    for fn in sorted(os.listdir(OUT)):
        if not (fn.startswith('w_') and fn.endswith('.json')): continue
        out = os.path.join(OUT, 'p_' + fn[2:])
        if os.path.exists(out): continue
        if STOP and time.time() - t0 > STOP: break
        rec = json.load(open(os.path.join(OUT, fn))); ask = [r for r in rec['ev'] if margin(r) is not None and margin(r) < ASK]; P = {}
        if ask:
            lines = [he_words(l) for l in LY[rec['pid']]['l']]; x = audio(os.path.join(mp3, rec['f']))
            for r in ask:
                a = int(r['t0'] * SR); b = int(min(r['t1'], r['t0'] + MAX_S) * SR); inp = FE(x[a:b], sampling_rate=SR, return_tensors='pt')
                with torch.inference_mode(): lp = torch.log_softmax(M(inp.input_values).logits[0].float(), -1).numpy()
                P[str(r['e'])] = score(lp, [lines[j] for j in r['c']] + ([lines[r['far'][0]]] if r.get('far') else [])); heard += 1
        json.dump(P, open(out + '.part', 'w')); os.replace(out + '.part', out)
    print(f'{heard} clips heard by the phone ear  [{int(time.time() - t0)} s]')

# ---------------------------------------------------------------- report
def pmargin(row):
    p = row.get('p'); n = len(row.get('c') or [])
    if not p or p[0] is None: return None
    oth = [v for v in p[1:n] if v is not None]
    return p[0] - max(oth) if oth else None

def cmd_report(ly, OUT, out_json=None, out_md=None):
    import srvtext
    LY = json.load(open(ly, encoding='utf-8'))['s']; R = load(OUT); W = float(os.environ.get('W_BAR', -.3)); P = float(os.environ.get('P_BAR', -.02))
    ev = [(rec, r) for rec in R for r in rec['ev'] if r['k'] >= 0]; heard = [(rec, r) for rec, r in ev if r.get('g')]
    print(f'{len(R)} recordings ({sum(r["main"] for r in R)} main) of {len({r["pid"] for r in R})} pizmonim; {len(ev)} line events; heard {len(heard)}; '
          f'too short to hold a line (< {MIN_S} s) {sum(r.get("skip") == "short" for _, r in ev)}; past the end of the recording {sum(r.get("skip") == "past the end" for _, r in ev)}; no such line {sum(r.get("skip") == "no such line" for _, r in ev)}')
    cmp_ = [(rec, r, margin(r)) for rec, r in heard if margin(r) is not None]; neg = [t for t in cmp_ if t[2] < 0]
    print(f'with a neighbour to compare: {len(cmp_)}; Whisper gives a neighbour more than the own line: {len(neg)} ({100 * len(neg) / max(1, len(cmp_)):.1f}%)')
    asked = [t for t in neg if t[1].get('p')]; both = [t for t in asked if pmargin(t[1]) is not None and pmargin(t[1]) < 0]
    print(f'  the phone ear asked on {len(asked)} of them: it too prefers a neighbour on {len(both)}')
    S = []
    for rec, r, m in both:
        pm = pmargin(r)
        if m >= W or pm >= P: continue
        g = r['g']; c = r['c']; j = c[1 + int(np.argmax(g[1:]))]; p = r['p']; pj = c[1 + int(np.argmax([v if v is not None else -9 for v in p[1:len(c)]]))]
        s = LY[rec['pid']]
        S.append({'pid': rec['pid'], 'f': rec['f'], 'main': rec['main'], 'first': r['first'], 'e': r['e'], 'k': r['k'], 't0': r['t0'], 't1': r['t1'], 'w': round(m, 2), 'p': round(pm, 3), 'own_gain': g[0],
                  'sounds_like': j, 'phone_says': pj, 'agree': j == pj, 'far': r.get('far'), 'line': s['l'][r['k']], 'like_line': s['l'][j]})
    S.sort(key=lambda x: (not x['agree'], x['w'] / .9 + x['p'] / .06))
    sure = [x for x in S if x['agree']]
    print(f'suspects (Whisper < {W}, the phone ear < {P}): {len(S)}; both name the SAME other line: {len(sure)} — of them the line after {sum(x["sounds_like"] == x["k"] + 1 for x in sure)}, the line before {sum(x["sounds_like"] == x["k"] - 1 for x in sure)}, two away {sum(abs(x["sounds_like"] - x["k"]) == 2 for x in sure)}')
    chk = [x for x in sure if x['main'] and x['first']]
    print(f'  the checker\'s own clips among them (the main recording, the line\'s first event): {len(chk)} of {sum(1 for rec, r in heard if rec["main"] and r["first"])} heard')
    byrec = collections.Counter((x['pid'], x['f']) for x in sure)
    print(f'  in {len(byrec)} recordings; most in one: {byrec.most_common(5)}')
    if out_json: json.dump(S, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    if out_md:
        with open(out_md, 'w', encoding='utf-8') as fh:
            fh.write('| pizmon | recording | line | at | sounds like line | Whisper | phone ear | checker\'s clip |\n|---|---|---|---|---|---|---|---|\n')
            for x in sure: fh.write(f"| {x['pid']} | {x['f']} | {x['k'] + 1} | {int(x['t0'] // 60)}:{x['t0'] % 60:04.1f} | {x['sounds_like'] + 1} | {x['w']:+.2f} | {x['p']:+.3f} | {'yes' if x['main'] and x['first'] else ''} |\n")
    return S

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['hear'] and len(a) >= 4: cmd_hear(a[1], a[2], a[3], *a[4:5])
    elif a[:1] == ['second'] and len(a) >= 4: cmd_second(a[1], a[2], a[3])
    elif a[:1] == ['report'] and len(a) >= 3: cmd_report(a[1], a[2], *a[3:5])
    else: print(__doc__)
