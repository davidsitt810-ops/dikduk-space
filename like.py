"""The take against the hazzan's own SOUND, frame by frame (v6.3).

Until v6.2 the hazzan entered a word's verdict through letters: the phone ear wrote his line as phones and those
phones were looked for in the take ('fit', app.fit_against). On a sung line that ear hears the hazzan himself poorly
— a word of the archive's main recording, singing its own line, at a median of .64 where Rabbi Alouf's reading is at
.91 (LAB_NOTES §45) — so the student was measured against a garbled string. Here nothing is written down: the phone
model's hidden layer of the take and of the hazzan's line are compared frame against frame, a path of most likeness
is found between them (the hazzan's line walked from end to end; the take free to begin before it and to go on
after), and each of the hazzan's words gets what the path says about it:

  like — the mean likeness (cosine) along the path inside the word, each hazzan frame weighed by how much of it is
         sound and not the model's blank;
  c    — the same against what those hazzan frames are like to the WHOLE take (a word that is everywhere is nowhere);
  st   — how much of the take the path gives the word, against the word's length in the hazzan (a skipped word is
         squeezed into a few frames);
  t0, t1 — where in the take the path puts the word.

No model here and no torch: numpy only, so the server, the bench and the tests share these lines. The frames are
projected to DIM numbers by a fixed matrix of signs (made by integer arithmetic, the same on every machine) so a
hazzan line costs 100 KB in the cache, not 800."""
import numpy as np

LAYER = 12      # of the phone model's 24 (the layer the bench found best: tools/bench/like_rows.py)
DIM = 128


def _signs(n, m, seed=20261209):
    """n x m of +1 / -1 from splitmix64 over the cell's index: integer arithmetic only, no random generator whose
       stream could change under us (the hazzan's frames are kept on disk already projected)"""
    with np.errstate(over='ignore'):
        x = np.arange(n * m, dtype=np.uint64) * np.uint64(0x9E3779B97F4A7C15) + np.uint64(seed)
        x ^= x >> np.uint64(30); x *= np.uint64(0xBF58476D1CE4E5B9)
        x ^= x >> np.uint64(27); x *= np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return ((x >> np.uint64(63)).astype(np.float32) * 2 - 1).reshape(n, m)


_P = {}


def proj(width):
    if width not in _P: _P[width] = _signs(width, DIM) / np.float32(np.sqrt(DIM))
    return _P[width]


def feat(h):
    """a clip's hidden layer (T, width) -> (T, DIM) float16: projected, the clip's own mean taken off (the voice, the
       room), every frame of length one"""
    h = np.asarray(h, dtype=np.float32) @ proj(h.shape[1])
    h = h - h.mean(0, keepdims=True)
    return (h / (np.linalg.norm(h, axis=1, keepdims=True) + 1e-8)).astype(np.float16)


def sound(lp, blank):
    """per frame, how much of it is not the model's blank (from its log-probabilities) -> (T,) float16"""
    return (1.0 - np.exp(np.asarray(lp, dtype=np.float32)[:, blank])).astype(np.float16)


def path(Sm):
    """the path of most likeness through Sm (take frames x hazzan frames): every hazzan frame, first to last; the take
       from wherever it fits best to wherever it fits best -> [(take frame, hazzan frame)]"""
    C = (1.0 - Sm).astype(np.float32); n, m = C.shape
    D = np.full((n + 1, m + 1), np.inf, dtype=np.float32); D[:, 0] = 0
    for d in range(n + m - 1):   # one anti-diagonal at a time: its cells need only the two before it
        i = np.arange(max(0, d - m + 1), min(n - 1, d) + 1); j = d - i
        left = np.where(j == 0, np.inf, D[i + 1, j])   # (the hazzan's first frame is entered from before the take only)
        D[i + 1, j + 1] = C[i, j] + np.minimum(np.minimum(D[i, j], D[i, j + 1]), left)
    i = int(np.argmin(D[1:, m])) + 1; j = m; out = []
    while i > 0 and j > 0:
        out.append((i - 1, j - 1)); a, b, c = D[i - 1, j - 1], D[i - 1, j], D[i, j - 1]
        if j == 1:
            if b < a: i -= 1; continue
            break
        if a <= b and a <= c: i -= 1; j -= 1
        elif b <= c: i -= 1
        else: j -= 1
    return out[::-1]


def against(a, b, nb, spf_take, spf_ref, ref_words):
    """a: the take's frames (feat), b: the hazzan's, nb: the hazzan's sound per frame (sound), the seconds per frame
       of each, ref_words: the hazzan's words with their times in his line ('t0', 't1')
       -> per word {'like', 'c', 'st', 't0', 't1'} or {'like': None} where the word has no time or no frame"""
    a = np.asarray(a, dtype=np.float32); b = np.asarray(b, dtype=np.float32); nb = np.asarray(nb, dtype=np.float32)
    if a.shape[0] < 2 or b.shape[0] < 2: return [{'like': None} for _ in ref_words]
    Sm = a @ b.T; pts = path(Sm); col = Sm.mean(0); by = {}
    for i, j in pts: by.setdefault(j, []).append(i)
    out = []
    for w in ref_words:
        if w.get('t0') is None or w.get('t1') is None: out.append({'like': None}); continue
        f0 = int(w['t0'] / spf_ref); f1 = max(f0 + 1, int(round(w['t1'] / spf_ref)))
        P = [(i, j) for j in range(f0, min(f1, Sm.shape[1])) for i in by.get(j, [])]
        if not P: out.append({'like': None}); continue
        v = np.array([Sm[i, j] for i, j in P]); wt = np.array([nb[j] for _, j in P]) + 1e-3; base = np.array([col[j] for _, j in P])
        ii = [i for i, _ in P]
        out.append({'like': round(float((v * wt).sum() / wt.sum()), 3), 'c': round(float((v - base).mean()), 3),
                    'st': round(len(set(ii)) / max(1, f1 - f0), 3), 't0': round(min(ii) * spf_take, 3), 't1': round((max(ii) + 1) * spf_take, 3)})
    return out
