"""A whole recording laid over its words (linesync.py), with no model: made-up sounds whose right answer is known.

    python -B tools/t_linesync.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, linesync as LS
bad = 0
def need(ok, *what):
    global bad
    print(('ok    ' if ok else 'WRONG ') + ' '.join(map(str, what))); bad += not ok
rng = np.random.default_rng(0); C = 30; L = [list(rng.integers(2, C, n)) for n in (12, 9, 14, 11, 10)]; L.insert(2, [])   # five lines, and one with no letters
def sound(parts, sure=.85, noise=0.0):
    """each part: a line's units, or ('any', n): n letters of nobody's, or ('quiet', frames)"""
    F = []; at = []
    for p in parts:
        if p[0] == 'quiet': F += [0] * p[1]; continue
        u = list(rng.integers(2, C, p[1])) if p[0] == 'any' else p[1]; a = len(F)
        for c in u: F += [int(c)] * int(rng.integers(1, 4)) + [0] * int(rng.integers(1, 9))
        if p[0] == 'line': at.append((p[2], a, len(F)))
    F = np.array(F); heard = F.copy()
    if noise: on = np.flatnonzero((F != 0) & np.concatenate([[True], F[1:] != F[:-1]])); hit = on[rng.random(len(on)) < noise]; heard[hit] = rng.integers(2, C, len(hit))
    lp = np.full((len(F), C), (1 - sure) / (C - 1)); lp[np.arange(len(F)), heard] = sure; return np.log(lp), at
line = lambda k: ('line', L[k], k)
def ask(what, parts, **kw):
    lp, at = sound(parts, **kw); R = LS.track(lp, L); ok = [r['k'] for r in R] == [k for k, _, _ in at] and all(abs(r['at'][0] - a) <= 3 and abs(r['at'][1] - b) <= 12 for r, (_, a, b) in zip(R, at)); need(ok, what, [(r['k'], r['at'], r['cost']) for r in R]); return R
ask('the lines in their order', [line(k) for k in (0, 1, 3, 4, 5)]); ask('an introduction, quiet between the lines, and an end that is nobody\'s', [('any', 25), ('quiet', 60), line(0), ('quiet', 150), line(1), line(3), ('any', 30), line(4), line(5), ('quiet', 200)])
ask('a refrain: the first line comes back', [line(k) for k in (0, 1, 0, 3, 0, 4)]); ask('a line sung twice', [line(k) for k in (0, 1, 1, 3)]); ask('a line left out', [line(k) for k in (0, 1, 4, 5)]); ask('it begins in the middle', [line(k) for k in (3, 4, 5)])
R = ask('one letter in three heard wrong', [('any', 10), line(0), line(1), ('quiet', 80), line(3), line(4), line(5)], noise=.33); need(all(0 < r['cost'] < LS.SURE for r in R), 'and what it costs says so', [r['cost'] for r in R])
lp, _ = sound([('any', 60)]); R = LS.track(lp, L); need(all(r['cost'] > LS.SURE for r in R), 'a recording of something else: no line found that is to be trusted', [(r['k'], r['cost']) for r in R])
lp, at = sound([line(1)]); R = LS.track(lp, L); W = [(0, 3), (3, 3), (3, 9)]; w = LS.words(R[0], W); need(w[1] is None and w[0][0] == R[0]['u'][0][0] * .02 and w[2][1] == round((R[0]['u'][8][1] + 1) * .02, 2) and w[0][1] <= w[2][0], 'the words\' own times', w)
need(LS.track(lp, [[], []]) == [] and LS.track(lp[:0], L) == [], 'no words, or no sound: nothing')
for n in (1000, 16000 * 5, 16000 * 21, 16000 * 22, 16000 * 100 + 7, 16000 * 399):
    fr = lambda m: max(0, (m - 400) // 320 + 1); W = LS.windows(n); x = np.arange(n); got = LS.hear(lambda c: np.stack([c[:fr(len(c)) * 320:320] if len(c) >= 400 else c[:0], c[:fr(len(c)) * 320:320] if len(c) >= 400 else c[:0]], 1), x)[:, 0]; need(len(got) == fr(n) and (len(got) < 2 or (np.diff(got) == 320).all()), f'{n / 16000:.1f} s in {len(W)} windows: every frame once, in its place', len(got))
print('ALL GOOD' if not bad else f'{bad} WRONG'); sys.exit(bool(bad))
