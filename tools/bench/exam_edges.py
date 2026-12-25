"""The sung exam with its takes cut where the words were really sung (v6.7, LAB_NOTES §63).

exam_pizmon.py cuts a take by the archive's times, a quarter second wider. The times are taps and come late: on 54% of the
third set's takes (of those both ears can place) the first letter was sung before the time by .1 s or more, and of the 18
words v6.5.2 called missing there, at least 13 were a first word that the cut itself had taken away. Here the two letter
ears find the line first (edges.py), the take is cut in the quiet before its first letter and after its last, and put
between a third of a second of quiet room on each side, as a phone's take begins and ends.

    exam_edges.py plan <lyrics.json> <right exam's name> <mp3 dir> <plan.json>
        the takes of a kept `right` exam (DK_LAB_V/exam_<name>.full.jsonl) with their true edges; where the ears do not
        agree the archive's cut is kept ('true': 0). HALF=1 (bfloat16)   STOP_AFTER=<s>: a run that is cut goes on
    exam_edges.py run <plan.json> <mp3 dir> <name>
        every take through the server (DK_URL), the hazzan by the site's time as the page sends it; rows as
        exam_pizmon.py's.  ONLY=true (the takes whose edges are known)  SAMPLE=<n>,<seed>
        SKIP1=1   the first word was NOT sung: after the quiet the take begins with the second (rows: 'planted')
        CLIP=<s>  that much of the beginning is not in the recording, and no quiet before it: a tap that came late
        CLIPEND=<s>  the same at the end: Stop tapped before the last word was over
    exam_edges.py cmp <exam A> <exam B> [moved]     two runs of the same takes, by the word's place in the line"""
import sys, os, json, re, time, subprocess, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
import numpy as np
import edges as ED, rule
SR = 16000; V = os.environ.get('DK_LAB_V') or '.'; BASE = os.environ.get('DK_URL', 'http://127.0.0.1:7861')
exam = lambda n: os.path.join(V, f'exam_{n}.full.jsonl')
def rows_of(n): return [json.loads(l) for l in open(exam(n), encoding='utf-8')]

def cmd_plan(ly, name, mp3, out):
    import line_starts as LS
    from order import line_tokens
    LY = LS.read_lyrics(ly); EV = ED.events({'s': LY}); have = {}; t0 = time.time(); STOP = float(os.environ.get('STOP_AFTER', 0))
    if os.path.exists(out + 'l'): have = {(p['per'], p['ps']): p for p in map(json.loads, open(out + 'l', encoding='utf-8'))}
    R = rows_of(name); todo = [r for r in R if (r['per'], r['ps']) not in have]; print(len(R), 'takes,', len(todo), 'to place', flush=True)
    if todo: E = LS.Ears(2, os.environ.get('HALF') == '1')
    fl = open(out + 'l', 'a', encoding='utf-8'); snd = {}
    for n, r in enumerate(sorted(todo, key=lambda r: (r['job']['o'], r['ps'])), 1):
        if STOP and time.time() - t0 > STOP: print('stopped by the clock', flush=True); break
        jb = r['job']; f = jb['o']; a, b = jb['to']; W = E.T['he_words'](jb['words'])
        if f not in snd: snd = {f: LS.audio(os.path.join(mp3, f))}
        x = snd[f]; floor = max([0.0, a - ED.BACK] + [t for t, k in EV.get(f, []) if k >= 0 and t < a - .05][-1:]); end = min(b, a + 16.0) + .25; w = np.ascontiguousarray(x[int(floor * SR):int(end * SR)])
        p = {'per': r['per'], 'ps': r['ps'], 'job': jb, 'true': 0, 'cut': [round(max(0.0, a - .25), 2), round(b + .25, 2)]}
        keep = {}; _place = ED.place
        def place(*q, **k): z = _place(*q, **k); keep[len(keep)] = z; return z   # (the letter head's own places, for where each word begins)
        ED.place = place
        try: g = E.begin(w, W) if len(w) >= SR else None
        finally: ED.place = _place
        if g:
            p.update(on=round(floor + g['on'], 2), last=round(floor + g['last'], 2), first=g['first'], line=g['line'])
            if g['ok']:
                e0 = g['last'] + .1; e1 = min(len(w) / SR, g['last'] + 1.2); st = {}
                for (i, k), (u, v) in keep[1]['at'].items(): st[i] = min(st.get(i, 1e9), u)
                p.update(true=1, cut=[round(floor + ED.cut_before(w, SR, g['on']), 2), round(floor + (ED.quietest(w, SR, e0, e1) if e1 - e0 > .1 else e1), 2)], starts={str(i): round(floor + u, 2) for i, u in sorted(st.items())})
        fl.write(json.dumps(p, ensure_ascii=False) + '\n'); fl.flush()
        if n % 50 == 0: print(f'  {n}/{len(todo)}  [{int(time.time() - t0)} s]', flush=True)
    fl.close(); P = [json.loads(l) for l in open(out + 'l', encoding='utf-8')]; json.dump(P, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    late = np.array([p['job']['to'][0] - p['on'] for p in P if p['true']]); print(f"{len(P)} takes, the edges known in {len(late)}; the first letter before the time by .1 s or more: {100 * np.mean(late >= .1):.0f}%, .3: {100 * np.mean(late >= .3):.0f}%, .5: {100 * np.mean(late >= .5):.0f}%, 1: {100 * np.mean(late >= 1):.0f}%")

def sound(path, a, b):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, a):.3f}', '-i', path, '-t', f'{b - a:.3f}', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()
def quiet(sec, x, rng):
    """a quiet room: soft low noise, 50 dB under the take's singing"""
    n = 320; e = (x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1); lev = float(np.sqrt(np.percentile(e, 90))); y = np.convolve(rng.normal(size=int(sec * SR) + 64), np.ones(24) / 24, 'same')[:int(sec * SR)]
    return (y / (y.std() + 1e-9) * lev * 10 ** (-50 / 20)).astype(np.float32)

def cmd_run(plan, mp3, name):
    import requests
    from exam_pizmon import wav_of
    P = json.load(open(plan, encoding='utf-8')); G = os.environ.get; SK, CL, CE = G('SKIP1') == '1', float(G('CLIP', 0)), float(G('CLIPEND', 0)); Q = .35
    if G('ONLY') == 'true' or SK or CL or CE: P = [p for p in P if p['true']]
    if SK: P = [p for p in P if len(p['starts']) >= 3]
    if G('SAMPLE'): n, seed = map(int, G('SAMPLE').split(',')); random.Random(seed).shuffle(P); P = sorted(P[:n], key=lambda p: (p['job']['b'], p['ps']))
    have = {(r['per'], r['ps']) for r in rows_of(name)} if os.path.exists(exam(name)) else set(); fl = open(exam(name), 'a', encoding='utf-8'); t0 = time.time(); errs = 0
    print(f'{name}: {len(P)} takes ({len(have)} already there)', flush=True)
    for n, p in enumerate(P, 1):
        if (p['per'], p['ps']) in have: continue
        jb = p['job']; a, b = p['cut']; rng = np.random.default_rng(p['per'] * 1000 + p['ps']); extra = {}; f = int(.02 * SR); r = np.linspace(0, 1, f, dtype=np.float32)
        if SK: S = sorted((int(i), t) for i, t in p['starts'].items()); a0, a = a, S[1][1] - .06; extra = {'planted': [S[0][0]], 'skip_t': [a0, round(a, 2)], 'agree': None}
        if CL: a = p['on'] + CL; extra = {'clip': CL}
        if CE: b = p['last'] - CE; extra = {'clipend': CE}
        x = sound(os.path.join(mp3, jb['o']), a, b)
        if len(x) < SR * .5: errs += 1; continue
        if not CL: x[:f] *= r
        if not CE: x[-f:] *= r[::-1]
        x = np.concatenate(([] if CL else [quiet(Q, x, rng)]) + [x] + ([] if CE else [quiet(Q, x, rng)]))
        try:
            q = requests.post(BASE + '/check', params={'words': jb['words'], 'ref': jb['b'], 't0': jb['tb'][0], 't1': jb['tb'][1], 'pid': jb['pid']}, data=wav_of((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()), headers={'Content-Type': 'application/octet-stream'}, timeout=900); o = q.json()
            if q.status_code != 200: errs += 1; print('  error', jb['pid'], jb['k'], str(o)[:120], flush=True); continue
        except Exception as e: errs += 1; print('  error', jb['pid'], jb['k'], str(e)[:120], flush=True); continue
        fl.write(json.dumps({'per': p['per'], 'ps': p['ps'], 'pid': jb['pid'], 'rec': jb['o'], 'nikud': None, 'dur': round(len(x) / SR, 2), 'job': {**jb, 'cut': [round(a, 2), round(b, 2)], 'true': p['true']}, **extra, 'out': o}, ensure_ascii=False) + '\n'); fl.flush()
        if n % 20 == 0: print(f'  {n}/{len(P)}  [{int(time.time() - t0)} s]', flush=True)
    fl.close(); print(f'== {name}: done, {errs} errors [{int(time.time() - t0)} s]')

def moved(r): R = r['out'].get('ref') or {}; return R.get('from') is not None and R['from'] < R['t0'] - .01
def dead(sm): return sm['cant_hear'] or sm['no_speech'] or sm['line_wrong']
def table(R, K, skip_planted=True):
    """marks by the word's place among the line's words that have letters to hear -> {place: Counter}, unusable takes"""
    C = {q: collections.Counter() for q in ('first', 'mid', 'last')}; d = 0
    for k in K:
        o = R[k]['out']; sm = rule.summarize(o); TW = o['take']['words']; L = [i for i, t in enumerate(TW) if (t.get('n') or 0) and t.get('skel') is not None]; d += bool(dead(sm))
        for i in L:
            if skip_planted and i in (R[k].get('planted') or []): continue
            C['first' if i == L[0] else 'last' if i == L[-1] else 'mid'][{'ok': 'ticked', 'off': 'missing'}.get(sm['marks'][i], 'unheard') if not dead(sm) else 'unheard'] += 1
    return C, d
def cmd_cmp(a, b, *w):
    A, B = ({(r['per'], r['ps']): r for r in rows_of(n)} for n in (a, b)); K = sorted(set(A) & set(B))
    if 'moved' in w: K = [k for k in K if moved(B[k])]
    if 'true' in w: K = [k for k in K if B[k]['job'].get('true')]
    print(len(K), 'takes in both', ' '.join(w)); f = lambda c: f"{100 * c['ticked'] / max(1, sum(c.values())):.1f}% ticked, {c['unheard']} couldn't hear, {c['missing']} missing of {sum(c.values())}"
    for n, R in ((a, A), (b, B)):
        C, d = table(R, K); print(f'{n:18s} all: {f(sum(C.values(), collections.Counter()))} | first: {f(C["first"])} | middle: {f(C["mid"])} | last: {f(C["last"])} | unusable takes {d}')
    ch = collections.Counter((x, y) for k in K for x, y in zip(rule.summarize(A[k]['out'])['marks'], rule.summarize(B[k]['out'])['marks']) if x != y); print('changed marks:', dict(ch))
    g = lambda r: ((r['out'].get('wh') or {}).get('gh') or [None])[0]; P = [(g(A[k]), g(B[k])) for k in K if moved(B[k])]; P = np.array([p for p in P if None not in p])
    if len(P): print(f"his first word in his clip, as Whisper hears it (what the sound adds, nats), {len(P)} moved lines: median {np.median(P[:, 0]):+.2f} -> {np.median(P[:, 1]):+.2f}")

if __name__ == '__main__': {'plan': cmd_plan, 'run': cmd_run, 'cmp': cmd_cmp}[sys.argv[1]](*sys.argv[2:])
