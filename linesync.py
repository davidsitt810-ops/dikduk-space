"""A WHOLE recording laid over the words of its pizmon (v6.9; LAB_NOTES §66): which line is being sung, from when to when, and when each word is — with
nobody tapping. The sung ear (sungear.py) writes what it hears of the whole recording, window by window, and one walk over it (track) finds the lines:

  a line      costs what its letters and vowels are worse than what the ear itself wrote there;
  nobody's    sound (an introduction, instruments, a line that is not in the words) costs a little a frame, and for each letter the ear wrote in it
              what any letter at all costs (ln 27 nats): so a line is taken where its words explain what is heard better than that;
  a premium   for every unit of a line (LINE): somebody who sings a pizmon sings its lines, so a line that is heard badly still beats nobody's sound;
  the order   the line after the last one sung is the likeliest: a little more premium (NEXT) and no price; the same line again costs a little (REPEAT),
              any other more (JUMP: a refrain, a line left out).

numpy only. tools/autosync.py runs it on a file; tools/t_linesync.py checks it."""
import numpy as np

TOLL, LETTER, JUMP, REPEAT, LINE, NEXT = 0.02, 3.3, 12.0, 4.0, 1.5, 0.5   # chosen on 32 whole recordings (§66)
SPF = 0.02      # seconds a frame
SURE = 3.0      # nats a unit over the ear's own writing: a line found at more is not to be trusted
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

def track(lp, L, toll=TOLL, letter=LETTER, jump=JUMP, repeat=REPEAT, line=LINE, nxt=NEXT):
    """lp (T, C) log-probs, symbol 0 the blank; L: each line's units, [] for a line that has none
       -> [{'k': line, 'at': (first, last frame), 'u': [(first, last frame) a unit], 'cost': nats a unit over the ear's own writing}], in the order they are sung"""
    lp = np.asarray(lp, dtype=np.float32); T = lp.shape[0]; K = [k for k, y in enumerate(L) if len(y)]; n = len(K)
    if not n or not T: return []
    rel = lp - lp.max(1, keepdims=True); g = lp.argmax(1); fc = (toll + letter * ((g != 0) & np.concatenate([[True], g[1:] != g[:-1]]))).astype(np.float32); ext = []; first = []; skip = []
    for k in K: first.append(len(ext)); e = [0] * (2 * len(L[k]) + 1); e[1::2] = [int(u) for u in L[k]]; ext += e; skip += [False] * 3 + [i % 2 == 1 and e[i] != e[i - 2] for i in range(3, len(e))]
    ext = np.array(ext); skip = np.array(skip); first = np.array(first); last = np.append(first[1:], len(ext)) - 1; S = len(ext); NEG = np.float32(-1e9); I = np.arange(S); J = np.arange(n)
    U_ = np.array([len(L[k]) for k in K], np.float32); C = np.full((n + 1, n), jump, np.float32); C[J, J] = repeat; C[J[:-1], J[:-1] + 1] = -nxt * U_[1:]; C[n, 0] = -nxt * U_[0]; C -= line * U_   # (what it costs to go from line to line; the last row: from the beginning of the recording)
    v = np.full(S, NEG, np.float32); A = np.full(n + 1, NEG, np.float32); A[n] = 0.0   # v: the best way to be in each state of each line; A[j]: the best way to have line j behind us, in its last letter or after it
    Af = np.zeros((T + 1, n + 1), bool); Af[0, n] = True; Es = np.zeros((T + 1, n), bool); bp = np.zeros((T, S), np.int8); src = np.zeros((T, n), np.int16)
    a = np.empty(S, np.float32); b = np.full(S, NEG, np.float32); w = np.full(S, NEG, np.float32); q = np.empty((4, S), np.float32)
    for t in range(T):
        Z = A[:, None] - C; j = Z.argmax(0); src[t] = j; st = Z[j, J]; a[1:] = v[:-1]; a[first] = NEG; b[2:] = np.where(skip[2:], v[:-2], NEG); w[first] = st; w[first + 1] = st
        q[0] = v; q[1] = a; q[2] = b; q[3] = w; m = q.argmax(0); bp[t] = m; v = q[m, I] + rel[t, ext]; F = A - fc[t]
        e1, e2 = v[last], v[last - 1]; Es[t + 1] = e2 > e1; e = np.append(np.maximum(e1, e2), NEG); Af[t + 1] = F >= e; A = np.maximum(F, e)
    out = []; j = int(A.argmax()); t = T; free = bool(Af[t, j])
    while t > 0:
        if free: t -= 1; free = bool(Af[t, j]); continue   # (this frame was nobody's)
        s = int(last[j]) - int(Es[t, j]); U = {}; end = t - 1; cost = 0.0
        while True:   # frame t - 1 is in state s of line j
            i = s - int(first[j]); cost -= float(rel[t - 1, ext[s]])
            if i % 2: U.setdefault(i // 2, [t - 1, t - 1])[0] = t - 1
            m = int(bp[t - 1, s]); t -= 1
            if m == 3: break
            s -= m
        u = [tuple(U[i]) for i in range(len(L[K[j]]))]; out.append({'k': K[j], 'at': (u[0][0], u[-1][1]), 'u': u, 'cost': round(cost / len(u), 2)}); j = int(src[t, j]); free = bool(Af[t, j])
    return out[::-1]

def words(r, W, spf=SPF):
    """one found line and its words' places in its units ([(first, last + 1)]) -> [[from, to] a word, in seconds]"""
    return [[round(r['u'][a][0] * spf, 2), round((r['u'][b - 1][1] + 1) * spf, 2)] if b > a else None for a, b in W]
