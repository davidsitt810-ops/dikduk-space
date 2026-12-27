"""Where does each line of the archive really begin? (v6.7, LAB_NOTES §63; the bench only, nothing published)

The site's line times are taps, and a tap comes after the sound. The server finds the hazzan's true beginning for itself
(app.line_span, edges.py); this asks the same question of every timed line at once — for the site's data, where a late
time is a highlight that comes after the word and a line that plays without its first word.

    line_starts.py hear <lyrics.json> <recordings dir> <out.jsonl> [main|all]
        each event's sound, from up to 4 s before its time (never before the line before it began) to the line's end,
        heard by the server's two letter ears; the line's words laid over it with the start left free. One row an event:
        {'pid', 'f', 'e', 'k', 't0', 't1', and edges.span's: 'on', 'last': where its first letter begins and its last one
        ends, 'first', 'line', 'end': the shares of consonants the ears put at the same moments, 'ok', 'okend', 'gain' (a
        large move: what it is worth), 'a', 'b': the cut}. Rows already there are skipped. <recordings dir> = fetch: each recording comes from the archive by curl and is removed
        when it has been heard (a computer with no room for 2.7 GB). <lyrics.json> may be the site's address.
        DEVICE=mps (a Mac's GPU)   PART=i/n   STOP_AFTER=<s>   THREADS=2   HALF=1 (bfloat16: a processor made for it)
    line_starts.py report <lyrics.json> <out.jsonl> [starts.json]
        how late the times are, and the site's list: for every event whose line begins MIN (default .3) s or more before
        its time, the recording, the event's index, the line, the time as it is and the time it should be

The models and heads are the server's (HF_HOME, letter_head.pt); app.py is not loaded (srvtext.py reads its text lines)."""
import sys, os, json, time, subprocess, contextlib, tempfile, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
import numpy as np
import edges as ED
SR = 16000; ARCHIVE = os.environ.get('ARCHIVE', 'https://www.pizmonim.org/MP3/'); AGENT = 'Mozilla/5.0 (pizmonim dikduk checker)'   # (app.ARCHIVE, app.UA)

def curl(url, path): return subprocess.run(['curl', '-fsSL', '-m', '180', '--retry', '2', '-A', AGENT, '-o', path, url]).returncode == 0   # (the system's own curl: it trusts what the system trusts)
def read_lyrics(src):
    if not src.startswith('http'): return json.load(open(src, encoding='utf-8'))['s']
    with tempfile.TemporaryDirectory() as d:
        if not curl(src, os.path.join(d, 'l.json')): sys.exit('the lyrics could not be fetched: ' + src)
        return json.load(open(os.path.join(d, 'l.json'), encoding='utf-8'))['s']
@contextlib.contextmanager
def recording(where, f):
    """a recording's samples, or None: from a folder, or fetched for the moment"""
    if where != 'fetch': p = os.path.join(where, f); yield audio(p) if os.path.exists(p) else None; return
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'r'); yield audio(p) if curl(ARCHIVE + urllib.parse.quote(f), p) else None

def audio(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, timeout=600).stdout
    return np.frombuffer(raw, dtype=np.float32)

class Ears:
    """the phone ear's log-probs and the letter head's, as app.run_model and app.head_lp give them"""
    def __init__(self, threads=2, half=False, device='cpu'):
        import torch, torch.nn as nn, srvtext
        from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
        torch.set_num_threads(threads); self.torch = torch; self.half = half; self.dev = device; self.T = srvtext.load(os.environ.get('HF_HOME')); self.V = self.T['VOCAB']
        ph, ar = 'facebook/wav2vec2-xlsr-53-espeak-cv-ft', 'jonatasgrosman/wav2vec2-large-xlsr-53-arabic'
        self.fe = Wav2Vec2FeatureExtractor.from_pretrained(ph); self.ph = Wav2Vec2ForCTC.from_pretrained(ph).eval().to(device); self.pad = self.ph.config.pad_token_id
        self.afe = Wav2Vec2FeatureExtractor.from_pretrained(ar); self.ar = Wav2Vec2ForCTC.from_pretrained(ar).eval().to(device)
        ck = torch.load(os.path.join(ROOT, 'letter_head.pt'), map_location='cpu'); self.layer = int(str(ck.get('layer', 'h12')).replace('h', '')); self.s2i = {c: i for i, c in enumerate(ck['sym'])}
        self.ar.wav2vec2.encoder.layers = self.ar.wav2vec2.encoder.layers[:self.layer + 1]   # (the layers after the head's are not needed)
        class LetterHead(nn.Module):   # app.LetterHead
            def __init__(s, d_in=1024, h=384, n=24, k=5, layers=3):
                super().__init__(); s.inp = nn.Sequential(nn.LayerNorm(d_in), nn.Linear(d_in, h), nn.GELU(), nn.Dropout(0.15))
                s.convs = nn.ModuleList([nn.Sequential(nn.Conv1d(h, h, k, padding=k // 2), nn.GELU(), nn.Dropout(0.15)) for _ in range(layers)])
                s.norms = nn.ModuleList([nn.LayerNorm(h) for _ in range(layers)]); s.out = nn.Linear(h, n)
            def forward(s, x):
                y = s.inp(x)
                for conv, norm in zip(s.convs, s.norms): y = norm(y + conv(y.transpose(1, 2)).transpose(1, 2))
                return s.out(y)
        self.head = LetterHead(d_in=ck.get('d_in', 1024), n=len(ck['sym'])); self.head.load_state_dict(ck['state']); self.head.eval()
    def hear(self, x):
        torch = self.torch
        with torch.inference_mode(), (torch.autocast('cpu', dtype=torch.bfloat16) if self.half else contextlib.nullcontext()):
            lp = torch.log_softmax(self.ph(self.fe(x, sampling_rate=SR, return_tensors='pt').input_values.to(self.dev)).logits[0].float(), -1).float().cpu().numpy()
            h = self.ar.wav2vec2(self.afe(x, sampling_rate=SR, return_tensors='pt').input_values.to(self.dev), output_hidden_states=True).hidden_states[self.layer].float().cpu()
        with torch.inference_mode(): return lp, torch.log_softmax(self.head(h), -1)[0].numpy()
    def ears(self, x, words):
        """the two ears' arguments for edges.place (app.line_span's own steps)"""
        from order import line_tokens
        lp, hlp = self.hear(x); sk = [self.T['skeleton'](w) for w in words]; sets, key, per = [], {}, []
        for s in sk:   # app.phone_line_tokens
            t = []
            for _, _, alts in s:
                kk = ','.join(alts)
                if kk not in key: key[kk] = len(sets); sets.append(alts)
                t.append(lp.shape[1] + key[kk])
            per.append(t)
        lp2 = np.concatenate([lp, np.stack([np.logaddexp.reduce(lp[:, [self.V[p] for p in alts]], axis=1) for alts in sets], 1)], 1) if sets else lp
        hp2, hper, space = line_tokens(hlp, words, self.s2i, self.T['he_read'])
        return [dict(lp=lp2, best=np.maximum(lp.max(1), lp2.max(1)), per_word=per, letters=[[k for k, _, _ in s] for s in sk], blank=self.pad, spf=len(x) / SR / lp.shape[0]),
                dict(lp=hp2, best=np.maximum(hlp.max(1), hp2.max(1)), per_word=hper, letters=[[k for k, c in enumerate(self.T['he_read'](w)) if c in self.s2i] for w in words], blank=0, spf=len(x) / SR / hlp.shape[0], space=space)]

def jobs(LY, which):
    """[(pid, file, is the main one, [(event, line, t0, t1, floor)])], the main recordings first"""
    R = []
    for pid, s in LY.items():
        if pid.startswith('t') or not isinstance(s.get('t'), dict): continue
        for f, ev in s['t'].items():
            if which == 'main' and f != s.get('b'): continue
            E = [tuple(map(int, q.split(','))) for q in str(ev).split(';') if q]; rows = []; last = 0.0
            for i, (t, k) in enumerate(E):
                t0 = t / 10; t1 = E[i + 1][0] / 10 if i + 1 < len(E) else t0 + 8
                if 0 <= k < len(s['l']) and t0 > 0: rows.append((i, k, t0, t1, max(0.0, t0 - ED.BACK, last if last < t0 - .05 else 0.0)))
                if k >= 0: last = t0
            if rows: R.append((pid, f, f == s.get('b'), rows))
    return sorted(R, key=lambda r: (not r[2], r[0], r[1]))

def cmd_hear(ly, mp3, out, which='main'):
    LY = read_lyrics(ly); R = jobs(LY, which); t_start = time.time(); STOP = float(os.environ.get('STOP_AFTER', 0)); have = set()
    if os.environ.get('PART'): i, n = map(int, os.environ['PART'].split('/')); R = R[i::n]
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            try: r = json.loads(l); have.add((r['pid'], r['f'], r['e']))
            except ValueError: pass
    todo = sum((p, f, e[0]) not in have for p, f, _, rows in R for e in rows); print(f'{len(R)} recordings, {sum(len(r[3]) for r in R)} line events, {todo} to hear', flush=True)
    if not todo: return
    E = Ears(int(os.environ.get('THREADS', '2')), os.environ.get('HALF') == '1', os.environ.get('DEVICE', 'cpu')); he = E.T['he_words']; done = 0; fl = open(out, 'a', encoding='utf-8')
    for pid, f, main, rows in R:
        rows = [e for e in rows if (pid, f, e[0]) not in have]
        if not rows: continue
        if STOP and time.time() - t_start > STOP: print('stopped by the clock', flush=True); break
        with recording(mp3, f) as x:
            if x is None or not len(x): print('  not at hand:', f, flush=True); continue   # (no row: another run asks for it again)
            for e, k, t0, t1, floor in rows:
                row = {'pid': pid, 'f': f, 'main': main, 'e': e, 'k': k, 't0': t0, 't1': t1}; W = he(LY[pid]['l'][k]); end = min(t1, t0 + 16.0) + .25
                w = x[int(floor * SR):int(end * SR)]
                if not W or len(w) < SR or t0 - floor < .1: row['skip'] = 'no words' if not W else 'nothing before it' if t0 - floor < .1 else 'past the end'
                else:
                    w = np.ascontiguousarray(w); C = ED.span(E.ears(w, W), w, SR, t0 - floor, min(t1, t0 + 16.0) - floor); row.update({k: round(floor + v, 2) if k in ('a', 'b', 'on', 'last') else int(v) if k in ('ok', 'okend') else v for k, v in C.items()})
                fl.write(json.dumps(row, ensure_ascii=False) + '\n'); done += 1
                if done % 100 == 0: fl.flush(); print(f'  {done}/{todo}  [{int(time.time() - t_start)} s]', flush=True)
        fl.flush()
    fl.close(); print(f'{done} heard now  [{int(time.time() - t_start)} s]')

def cmd_report(ly, inp, out=None):
    LY = read_lyrics(ly); R = [json.loads(l) for l in open(inp, encoding='utf-8')]; MIN = float(os.environ.get('MIN', '.3')); H = [r for r in R if 'on' in r]; G = [r for r in H if r['ok'] and r.get('gain', ED.WORTH) >= ED.WORTH]
    late = np.array([r['t0'] - r['on'] for r in G]); pc = lambda v: f'{100 * float(np.mean(v)):.1f}%'
    print(f'{len(R)} line events, {len(H)} heard; the two ears agree where the line begins in {len(G)} ({pc([r["ok"] for r in H])})')
    print('its first letter comes before the site\'s time by .1 s or more in', pc(late >= .1), '| .3 s', pc(late >= .3), '| .5 s', pc(late >= .5), '| 1 s', pc(late >= 1), '| 2 s', pc(late >= 2), '| more than .5 s AFTER the time in', pc(late <= -.5))
    L = [{'pid': r['pid'], 'f': r['f'], 'main': r['main'], 'e': r['e'], 'k': r['k'], 'line': LY[r['pid']]['l'][r['k']], 'is': r['t0'], 'should': r['a'], 'late': round(r['t0'] - r['on'], 2)} for r in G if r['t0'] - r['on'] >= MIN]
    print(f'{len(L)} events late by {MIN:g} s or more, in {len({(r["pid"], r["f"]) for r in L})} recordings of {len({r["pid"] for r in L})} pizmonim')
    if out: json.dump(L, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0); print('written:', out)

if __name__ == '__main__': {'hear': cmd_hear, 'report': cmd_report}[sys.argv[1]](*sys.argv[2:])
