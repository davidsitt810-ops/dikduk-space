"""A WHOLE recording laid over the words of its pizmon (v6.9; LAB_NOTES §66): which line is being sung, from when to when, and when each word is — with
nobody tapping. The sung ear (sungear.py) writes what it hears of the whole recording, window by window, and one walk over it (track) finds the lines:

  a line      costs what its letters and vowels are worse than what the ear itself wrote there;
  nobody's    sound (an introduction, instruments, a line that is not in the words) costs a little a frame, and for each letter the ear wrote in it
              what any letter at all costs (ln 27 nats): so a line is taken where its words explain what is heard better than that;
  a premium   for every unit that is sung (LINE): somebody who sings a pizmon sings its lines, so a line that is heard badly still beats nobody's sound;
  the order   the line after the last one sung is the likeliest: a little more premium (NEXT) and no price; the same line again costs a little (REPEAT),
              any other more (JUMP: a refrain, a line left out);
  a part      (v7.0) of a line can be sung alone, at a price (PART): its beginning, two words or more (the refrain that is written in every line and
              not sung each time), or its end, two words or more (half a line sung again). Not a middle: every line is in the walk twice, once to be
              begun at its beginning, once to be ended at its end.

numpy only. tools/autosync.py runs it on a file; tools/t_linesync.py checks it."""
import numpy as np

TOLL, LETTER, JUMP, REPEAT, LINE, NEXT = 0.02, 3.3, 12.0, 4.0, 1.5, 0.5   # chosen on 32 whole recordings (§66)
PART, LEAST = 18.0, 6   # (§66) nats for a part of a line, and the fewest units that are one
SPF = 0.02      # seconds a frame
SURE, SURE_PART = 3.0, 1.5   # nats a unit over the ear's own writing: a line found at more is not to be trusted, nor a part of a line at more than the second
def sure(r): return r['cost'] <= (SURE if r['whole'] else SURE_PART)
WIN, SIDE = 24.0, 3.0   # the ear hears a long recording in windows of so many seconds, and this much of each end is thrown away

def windows(n, sr=16000):
    """n samples -> [(first sample, last, first frame kept, last frame kept or None)] of windows that overlap"""
    out = []; hop = int((WIN - 2 * SIDE) * sr); side = int(SIDE * sr); a = 0
    while True:
        i, j = max(0, a - side), min(n, a + hop + side); u = int(round((a - i) / 320)); last = a + hop >= n - side
        out.append((i, j, u, None if last else u + hop // 320)); a += hop
        if last: return out

def hear(ear, x, sr=16000):
    """x: a whole recording (16 kHz, mono, -1..1); ear(clip) -> its log-probs (frames, units), the clip not yet normalized -> the recording's"""
    return np.concatenate([np.asarray(ear(x[i:j]))[u:v] for i, j, u, v in windows(len(x), sr)])

def track(lp, L, W=None, toll=TOLL, letter=LETTER, jump=JUMP, repeat=REPEAT, line=LINE, nxt=NEXT, part=PART):
    """lp (T, C) log-probs, symbol 0 the blank; L: each line's units, [] for a line that has none; W: each line's words, their places in its units ([(first, last + 1)]); without them no line is sung in part
       -> [{'k': line, 'at': (first, last frame), 'u': [(first, last frame) a unit, or None for one that is not sung, or not heard], 'whole': from its beginning to its end, 'cost': nats a unit over the ear's own writing}], in the order they are sung"""
    lp = np.asarray(lp, dtype=np.float32); T = lp.shape[0]; Y = [k for k, y in enumerate(L) if len(y)]
    if not Y or not T: return []
    rel = lp - lp.max(1, keepdims=True); g = lp.argmax(1); fc = (toll + letter * ((g != 0) & np.concatenate([[True], g[1:] != g[:-1]]))).astype(np.float32)
    # the states: every line's units with a blank between them; the second copies (the end of a line alone) after the first ones. ends: where a line can be left, and for what; starts: where it can be come into
    K = []; pos = []; ext = []; first = []; skip = []; ends = []; starts = []
    for copy in (0, 1):
        for i0, k in enumerate(Y):
            m = len(L[k]); ws = [w for w in (W[k] if W else []) if w[1] > w[0]]; j = len(K); o = len(ext); late = [a for i, (a, _) in enumerate(ws) if 0 < i < len(ws) - 1 and m - a >= LEAST]
            if copy and not late: continue
            K.append(k); pos.append(i0); first.append(o); e = [0] * (2 * m + 1); e[1::2] = [int(u) for u in L[k]]; ext += e; skip += [False] * 3 + [i % 2 == 1 and e[i] != e[i - 2] for i in range(3, len(e))]
            starts += [(o + 2 * a + z, part, j) for a in late for z in (0, 1)] if copy else [(o, 0.0, j), (o + 1, 0.0, j)]
            ends += [(o + 2 * b - z, part, j) for i, (_, b) in enumerate(ws) if not copy and 0 < i < len(ws) - 1 and b >= LEAST for z in (1, 0)] + [(o + 2 * m - 1, 0.0, j), (o + 2 * m, 0.0, j)]
    n = len(K); S = len(ext); ext, skip, first, pos = map(np.array, (ext, skip, first, pos)); NEG = np.float32(-1e9); I = np.arange(S); J = np.arange(n); U = np.array([len(L[k]) for k in K], np.float32)
    es, ep, el = map(np.array, zip(*ends)); ss, sp, sl = map(np.array, zip(*starts)); ep = ep.astype(np.float32); sp = sp.astype(np.float32); cut = np.flatnonzero(np.r_[True, el[1:] != el[:-1]]); lab = np.zeros(S, np.float32)
    for o, k in zip(first, K): lab[o + 1:o + 2 * len(L[k]) + 1:2] = line   # (the premium: when a unit begins)
    P, Q = pos[:, None], pos[None]; C = np.full((n + 1, n), jump, np.float32); C[:n][P == Q] = repeat; C[:n] = np.where(Q == P + 1, -nxt * U[None], C[:n]); C[n] = np.where(pos == 0, -nxt * U, jump)   # (from line to line; the last row: from the beginning of the recording)
    v = np.full(S, NEG, np.float32); A = np.full(n + 1, NEG, np.float32); A[n] = 0.0   # v: the best way to be in each state; A[j]: the best way to have line j behind us, in its last letter or after it
    Af = np.zeros((T + 1, n + 1), bool); Af[0, n] = True; Es = np.zeros((T + 1, n), np.int32); bp = np.zeros((T, S), np.int8); src = np.zeros((T, n), np.int16)
    a = np.empty(S, np.float32); b = np.full(S, NEG, np.float32); w = np.full(S, NEG, np.float32); q = np.empty((4, S), np.float32)
    for t in range(T):
        Z = A[:, None] - C; j = Z.argmax(0); src[t] = j; st = Z[j, J]; a[1:] = v[:-1]; a[first] = NEG; b[2:] = np.where(skip[2:], v[:-2], NEG); w[ss] = st[sl] - sp
        q[0] = v; q[1] = a + lab; q[2] = b + lab; q[3] = w + lab; m = q.argmax(0); bp[t] = m; v = q[m, I] + rel[t, ext]; F = A - fc[t]
        x = v[es] - ep; e = np.maximum.reduceat(x, cut); hit = np.flatnonzero(x == e[el])[::-1]; Es[t + 1][el[hit]] = es[hit]; e = np.append(e, NEG); Af[t + 1] = F >= e; A = np.maximum(F, e)
    out = []; j = int(A.argmax()); t = T; free = bool(Af[t, j])
    while t > 0:
        if free: t -= 1; free = bool(Af[t, j]); continue   # (this frame was nobody's)
        s = int(Es[t, j]); D = {}; cost = 0.0
        while True:   # frame t - 1 is in state s of line j
            i = s - int(first[j]); cost -= float(rel[t - 1, ext[s]])
            if i % 2: D.setdefault(i // 2, [t - 1, t - 1])[0] = t - 1
            m = int(bp[t - 1, s]); t -= 1
            if m == 3: break
            s -= m
        u = [tuple(D[i]) if i in D else None for i in range(len(L[K[j]]))]; out.append({'k': K[j], 'at': (D[min(D)][0], D[max(D)][1]), 'u': u, 'whole': None not in u, 'cost': round(cost / len(D), 2)}); j = int(src[t, j]); free = bool(Af[t, j])
    one = []
    for r in out[::-1]:   # a line's beginning, and then its end, with a word between them that was not heard: that is the line, sung once
        q = one[-1] if one else None
        if q and q['k'] == r['k'] and q['u'][-1] is None and r['u'][0] is None and r['at'][0] - q['at'][1] < 3.0 / SPF and max(i for i, x in enumerate(q['u']) if x) < min(i for i, x in enumerate(r['u']) if x):
            n1, n2 = (sum(x is not None for x in z['u']) for z in (q, r)); one[-1] = {'k': r['k'], 'at': (q['at'][0], r['at'][1]), 'u': [x or y for x, y in zip(q['u'], r['u'])], 'whole': True, 'cost': round((q['cost'] * n1 + r['cost'] * n2 + 2 * part + repeat) / len(r['u']), 2)}
        else: one.append(r)
    return one

def words(r, W, spf=SPF):
    """one found line and its words' places in its units ([(first, last + 1)]) -> [[from, to] a word, in seconds; None for a word that is not sung]"""
    return [[round(r['u'][a][0] * spf, 2), round((r['u'][b - 1][1] + 1) * spf, 2)] if b > a and r['u'][a] and r['u'][b - 1] else None for a, b in W]

def places(R, dur, L=None, lead=.15, tail=2.5, tie=.15, sure=SURE, rest=8.0, spf=SPF):
    """track()'s lines -> {line: (from, to, cost, which of R)}, in seconds: ONE place for each line that is sung whole and can be trusted, for whoever wants to hear it: the one the ear is surest of (the lowest cost; within `tie` of it, the first),
       from just before its first letter to just before the next line, or `tail` after its last letter (a last word is held long after it is written). Not a time when he rests
       for more than `rest` seconds in the middle of it (an instrument plays, or he sings something else there). L, the lines' units: a line with the very words of another (a refrain written out twice), if it was not found by its own
       number, has the other's place"""
    at = [(r['at'][0] * spf, (r['at'][1] + 1) * spf) for r in R]; out = {}
    def rests(r): u = [x for x in r.get('u') or [] if x]; return max([y[0] - x[1] for x, y in zip(u, u[1:])] or [0]) * spf
    good = [i for i, r in enumerate(R) if r['cost'] <= sure and r.get('whole', True) and rests(r) <= rest]
    def place(i): a, b = at[i]; nx = at[i + 1][0] - lead if i + 1 < len(R) else dur; return (max(0.0, a - lead), max(b + .1, min(nx, b + tail, dur)), R[i]['cost'], i)
    def best(C): lo = min(R[i]['cost'] for i in C); return place(next(i for i in C if R[i]['cost'] <= lo + tie))
    for k in {R[i]['k'] for i in good}: out[k] = best([i for i in good if R[i]['k'] == k])
    for k, y in enumerate(L or []):
        if k not in out and len(y):
            C = [i for i in good if list(L[R[i]['k']]) == list(y)]
            if C: out[k] = best(C)
    return out
