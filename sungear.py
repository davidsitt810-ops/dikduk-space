"""The sung ear (v6.8): an ear whose BASE was taught on singing (LAB_NOTES §64).

Every ear the word check had was taught on speech: a sung word scored .50 where a read one scores .90. This one is the Arabic
model's first twelve layers again, the ones the letter head and the vowel head read, with a small matrix beside each of their
big ones (LoRA) and a head of its own, taught on the timed lines of the pizmonim archive — the letters and the vowels of each
line, as the site's nikud says them. sung_ear.pt holds the small matrices and the head; the big ones are the model's own, which
the server has in memory already, and what goes into them (the sound turned into frames) it has made already for the other
ears: hearing a take costs twelve layers more.

What it says of a line (facts): the line's units, letters and vowels, are laid over the sound with any sound allowed before and
after it, and for each word two questions are asked:
  lr    is there ANYTHING that explains the word's place better than the word? The line with a free place where the word stands
        (each frame its best symbol, whatever it is; or nothing at all) against the line as the page has it, per unit of the
        word. Near 0: the word is what the ear itself would write there. A word left out, or another in its place: far under.
        Other sounds beside a word (it is sung twice; an "ay" between two words) are not held against it.
  need  what the line loses when the word is taken out of it, over every way of singing it, per unit: a word nobody sang is a
        burden to the line.
The word that falls furthest is taken as not sung, if it falls under PEEL, and the others are asked again without it (peel):
in a line with a word left out that word's units must go somewhere, and its neighbours were blamed for it, 23 of 48; now 2.

numpy only, but for the ear itself (torch)."""
import os, json, hashlib
import numpy as np

TOLL = 0.03     # nats a frame for a frame that is not the line's (edges.py's own)
NEG = -1e30

def _states(Y):
    """several parts of a line side by side, each as CTC has it (silence, unit, silence, unit ... silence)
       -> (the units, which state may come from two back, first state of each part, last state of each part)"""
    ext = []; skip = []; at = []
    for y in Y:
        at.append(len(ext)); e = [0] * (2 * len(y) + 1); e[1::2] = [int(u) for u in y]; ext += e; skip += [False] * min(3, len(e)) + [k % 2 == 1 and e[k] != e[k - 2] for k in range(3, len(e))]
    return np.array(ext, dtype=int), np.array(skip, bool), np.array(at, dtype=int), np.array(at[1:] + [len(ext)], dtype=int) - 1

def _chain(lp, parts, G):
    """the parts of a line one after another, any sound (G's price) before the first and between each two -> each part's F: F[t, k] = the
       best score of having said the parts before it and exactly its first k units in the first t frames. One walk over the frames for all
       of them (a line of 33 words with many words out took half a minute, a part at a time)"""
    T = lp.shape[0]; N = [len(y) for y in parts]; real = [p for p in range(len(parts)) if N[p]]; out = [None] * len(parts)
    if not real: return [G[:, None].copy() for _ in parts]
    ext, skip, at, last = _states([parts[p] for p in real]); S = len(ext); P = len(real); on = np.stack([at, at + 1]); no1 = at; V = np.full((T + 1, S), NEG); st = np.full((T + 1, P), NEG); st[0, 0] = G[0]
    v = np.full(S, NEG); run = np.full(P, NEG); run[0] = 0.0; a = np.empty(S); b = np.full(S, NEG)
    for t in range(T):
        a[1:] = v[:-1]; a[no1] = NEG; b[2:] = v[:-2]; v = np.maximum(np.maximum(v, a), np.where(skip, b, NEG)); v[on] = np.maximum(v[on], st[t])   # (a part may begin here)
        v += lp[t, ext]; V[t + 1] = v
        if P > 1: run[1:] = np.maximum(run[1:], np.maximum(v[last[:-1]], v[last[:-1] - 1]) - G[t + 1])
        st[t + 1] = G[t + 1] + run
    for j, p in enumerate(real):
        F = np.empty((T + 1, N[p] + 1)); q = V[:, at[j]:last[j] + 1]; F[:, 0] = np.maximum(st[:, j], q[:, 0]); F[:, 1:] = np.maximum(q[:, 1::2], q[:, 2::2]); out[p] = F
    for p in range(len(parts)):   # (a part with no word in it: whatever stands before it, and any sound after that)
        if out[p] is None: out[p] = (G[:, None].copy() if not any(N[:p]) else (G + np.maximum.accumulate(out[p - 1][:, -1] - G))[:, None])
    return out

def _ends(lp, Y, starts):
    """each of Y said whole on its own, from starts[j][t] on -> the best score of its last unit being said in the first t frames, (parts, T + 1)"""
    T = lp.shape[0]; ext, skip, at, last = _states(Y); S = len(ext); on = np.stack([at, at + 1]); st = np.stack(starts, 1); E = np.full((T + 1, len(Y)), NEG); v = np.full(S, NEG); a = np.empty(S); b = np.full(S, NEG)
    for t in range(T):
        a[1:] = v[:-1]; a[at] = NEG; b[2:] = v[:-2]; v = np.maximum(np.maximum(v, a), np.where(skip, b, NEG)); v[on] = np.maximum(v[on], st[t]); v += lp[t, ext]; E[t + 1] = np.maximum(v[last - 1], v[last])
    return E.T

def place(lp, y, W, out=(), toll=TOLL, more=True):
    """lp (T, C) log-probs, y the line's units, W [(first, last + 1)] each word's units in y (a space unit between two words), out: the words that
       are taken as not sung (any sound, or none, stands in their place)
       -> (the line's best score, [(lr, from frame, to frame)] a word: how much worse the page's word is than a free place, and where
       that place is; None for a word in `out`). more: the word may have other sounds beside it (a word sung twice, an "ay" between
       two words): they are not held against it"""
    lp = np.asarray(lp, dtype=np.float64); T = lp.shape[0]; G = np.concatenate([[0.0], np.cumsum(lp.max(1) - toll)]); y = [int(u) for u in y]
    parts = [[]]; own = {}   # the line cut at the words that are out; each word's part and its place in it
    for i, (a, b) in enumerate(W):
        if i in out: parts.append([]); continue
        if parts[-1]: parts[-1] += y[W[i - 1][1]:a]   # (what stands between it and the word before: a space)
        own[i] = (len(parts) - 1, len(parts[-1]), len(parts[-1]) + b - a); parts[-1] += y[a:b]
    F = _chain(lp, parts, G); R = G[T] - G[::-1]; B = [q[::-1, ::-1] for q in _chain(lp[::-1], [p[::-1] for p in parts[::-1]], R)][::-1]   # B[p][t, k]: part p's units from k on and the parts after it, in the frames from t on
    full = float((F[-1][:, -1] + G[T] - G).max()); res = [None] * len(W); up = np.maximum.accumulate; Q = []
    for i, (p, a, b) in own.items():
        L = len(parts[p]); u = F[p][:, a] - G; v = B[p][:, b] + G
        if a: u = np.maximum(u, F[p][:, a - 1] - G)
        if b < L: v = np.maximum(v, B[p][:, b + 1] + G)
        z = up(u) + v; t2 = int(np.flatnonzero(z >= z.max() - 1e-6)[-1]); Q.append((i, u, v, float(z[t2]), t2, parts[p][a:b]))
    A = [q for q in Q if q[5]] if more else []; E = dict(zip([q[0] for q in A], _ends(lp, [q[5] for q in A], [G + up(q[1]) for q in A]))) if A else {}
    for i, u, v, free, t2, _ in Q:
        have = max(full, float((up(E[i] - G) + v).max())) if i in E else full; res[i] = (have - free, int(u[:t2 + 1].argmax()), t2)
    return full, res

PEEL = -2.0     # nats a unit: a word this far under what else could stand in its place is taken as not sung, and the others are asked again without it
def peel(lp, y, W, bar=PEEL, toll=TOLL):
    """place(), and then again without the word that fell furthest, as long as one is under the bar: in a line with a word left out the units of
       that word have to go somewhere, and its neighbours paid for it -> [(lr, from, to)] a word, each with the words that fell before it out"""
    out = []; res = [None] * len(W); n = [max(1, b - a) for a, b in W]
    while True:
        _, P = place(lp, y, W, set(out), toll); left = [i for i in range(len(W)) if P[i] is not None]
        for i in left: res[i] = P[i]
        low = min(left, key=lambda i: P[i][0] / n[i]) if left else None
        if low is None or P[low][0] / n[low] >= bar or 2 * len(out) + 1 >= len(W): return res, out   # (half of its words not there: another line, and no need to go on)
        out.append(low)

def drop_scores(lp, y, W, out=(), toll=TOLL, free=False):
    """what the line loses without each word, over every way of singing it (CTC's sum), any sound allowed at both ends and in the place of the
       words that are `out` -> [nats a word (None for those that are out)], the line's own. free: against any sound in the word's place, not nothing"""
    import torch, torch.nn.functional as TF
    lp = torch.as_tensor(np.asarray(lp), dtype=torch.float32); T, C = lp.shape; y = [int(u) for u in y]; star = C; sp = y[W[0][1]] if len(W) > 1 and W[0][1] < len(y) else None
    def line(gone, nothing=None):
        q = [star]
        for i, (a, b) in enumerate(W):
            if i == nothing: continue
            if i in gone: q += [] if q[-1] == star else [star]; continue
            if q[-1] != star: q.append(sp)
            q += y[a:b]
        return q if q[-1] == star else q + [star]
    left = [i for i in range(len(W)) if i not in out]; Y = [line(set(out))] + [line(set(out) | {i}) if free else line(set(out), i) for i in left]; pad = lp.new_full((1, C + 1), -30.0); pad[0, star] = 0.0
    X = torch.cat([pad, torch.cat([lp, (lp.max(1, keepdim=True).values if free else lp.new_zeros((T, 1))) - toll], 1), pad]); n = torch.tensor([len(q) for q in Y]); M = torch.zeros(len(Y), int(n.max()), dtype=torch.long)
    for i, q in enumerate(Y): M[i, :len(q)] = torch.tensor(q)
    with torch.inference_mode(): ll = -TF.ctc_loss(X[:, None].expand(-1, len(Y), -1), M, torch.full((len(Y),), T + 2), n, blank=0, reduction='none').numpy()
    D = [None] * len(W)
    for i, v in zip(left, ll[1:]): D[i] = float(ll[0] - v)
    return D, float(ll[0])

NEAR = 3        # frames beside a word's place that still count as its place
def wrote(lp, y, W, at, letters):
    """how much of each word the ear itself WROTE where the word should be: the share of the word's letters that stand there, in their order, in
       its free writing (its best symbol a frame, whatever the page says) -> [0..1 a word; None for a word with no letter to hear].
       A word half of whose letters stand there is never called missing (words.py, 'swrote')"""
    s = np.asarray(lp).argmax(1); new = np.concatenate([[True], s[1:] != s[:-1]]); out = []
    for (a, b), (u, v) in zip(W, at):
        w = [int(c) for c in y[a:b] if int(c) in letters]; g = [int(s[k]) for k in range(max(0, u - NEAR), min(len(s), v + NEAR)) if new[k] and int(s[k]) in letters]; L = [0] * (len(g) + 1)
        for c in w:
            d = 0
            for j, h in enumerate(g, 1): t = L[j]; L[j] = d + 1 if h == c else max(L[j], L[j - 1]); d = t
        out.append(round(L[-1] / len(w), 2) if w else None)
    return out

def facts(lp, y, W):
    """-> {'lr': [...], 'need': [...], 'at': [[from, to] frames of each word's place, the widest there is], 'line': the line's score a unit}, or None when the
       sound is too short for the line"""
    if not W or lp.shape[0] < len(y) + 2: return None
    P, out = peel(lp, y, W); D, ll = drop_scores(lp, y, W); n = [max(1, b - a) for a, b in W]
    if out: D = [d if e is None else e for d, e in zip(D, drop_scores(lp, y, W, set(out))[0])]   # (a word that is out: as it was with the others in; the others: with it out)
    each = lambda v: [round(max(-99.0, q) / k, 3) for q, k in zip(v, n)]
    return {'lr': each(p[0] for p in P), 'need': each(D), 'at': [[p[1], p[2]] for p in P], 'line': round(ll / len(y), 3)}

MATS = (('attention', 'q_proj'), ('attention', 'k_proj'), ('attention', 'v_proj'), ('attention', 'out_proj'), ('feed_forward', 'intermediate_dense'), ('feed_forward', 'output_dense'))
def units_of(pv, s2i):
    """a parsed pointed line (nikud.parse_verse) -> (its units: letters and vowels, a space between words, each word's place in them). As this ear was taught ('was')"""
    y, W = [], []
    for i, (_, _, us) in enumerate(pv):
        if i: y.append(s2i[' '])
        a = len(y); y += [s2i[c] for c in (u.get('was', u['c']) for u in us) if c in s2i]; W.append((a, len(y)))
    return y, W

class Ear:
    """sung_ear.pt beside the server's Arabic model: {'sym', 'layers', 'small': {'<layer>.<part>.<matrix>': (a, b)}, 'head', 'taught'}"""
    def __init__(self, path, model, head_class, sym, device='cpu'):
        import torch
        ck = torch.load(path, map_location='cpu', weights_only=False)
        if list(ck['sym']) != list(sym): raise ValueError('the sung ear speaks another alphabet than the vowel head')
        self.torch = torch; self.layers = model.encoder.layers[:ck['layers']]; self.n = ck['layers']; self.dev = device; kind = next(model.parameters()).dtype
        if len(self.layers) != self.n: raise ValueError('the model has too few layers')
        self.small = {k: tuple(v.to(device=device, dtype=kind) for v in ab) for k, ab in ck['small'].items()}
        if len(self.small) != self.n * len(MATS): raise ValueError('a matrix is missing')
        self.head = head_class(n=len(sym)); self.head.load_state_dict({k: v.float() for k, v in ck['head'].items()}); self.head.eval()
        self.s2i = {c: i for i, c in enumerate(sym)}; self.letters = {i for i, c in enumerate(sym) if 'ב' <= c <= 'ת'}   # (all but the alef, which has no sound of its own)
        self.meta = ck.get('taught') or {}; self.tag = hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]
    def _mat(self, i, part, name, x):
        F = self.torch.nn.functional; a, b = self.small[f'{i}.{part}.{name}']; return getattr(getattr(self.layers[i], part), name)(x) + F.linear(F.linear(x, a), b)
    def hear(self, h0):
        """h0: what goes into the Arabic model's first layer for a sound (its hidden_states[0], (1, T, 1024), on the model's device)
           -> the units' log-probs (T, units), numpy"""
        torch = self.torch; F = torch.nn.functional; h = h0
        with torch.inference_mode():
            for i, l in enumerate(self.layers):   # (Wav2Vec2EncoderLayerStableLayerNorm, with the small matrices beside its own)
                A = l.attention; z = l.layer_norm(h); B, T, D = z.shape; H = A.num_heads; cut = lambda v: v.view(B, T, H, D // H).transpose(1, 2)
                z = F.scaled_dot_product_attention(*(cut(self._mat(i, 'attention', m, z)) for m in ('q_proj', 'k_proj', 'v_proj'))).transpose(1, 2).reshape(B, T, D); h = h + self._mat(i, 'attention', 'out_proj', z)
                z = self._mat(i, 'feed_forward', 'intermediate_dense', l.final_layer_norm(h)); h = h + self._mat(i, 'feed_forward', 'output_dense', l.feed_forward.intermediate_act_fn(z))
            return torch.log_softmax(self.head(h.float().cpu()).float(), -1)[0].numpy()
    def units(self, pv): return units_of(pv, self.s2i)

AR_ID = 'jonatasgrosman/wav2vec2-large-xlsr-53-arabic'
def head_class():
    """the head's shape (app.LetterHead's own), for a program that does not load the server"""
    import torch.nn as nn
    class Head(nn.Module):
        def __init__(self, d_in=1024, h=384, n=29, k=5, layers=3):
            super().__init__(); self.inp = nn.Sequential(nn.LayerNorm(d_in), nn.Linear(d_in, h), nn.GELU(), nn.Dropout(0.15))
            self.convs = nn.ModuleList([nn.Sequential(nn.Conv1d(h, h, k, padding=k // 2), nn.GELU(), nn.Dropout(0.15)) for _ in range(layers)]); self.norms = nn.ModuleList([nn.LayerNorm(h) for _ in range(layers)]); self.out = nn.Linear(h, n)
        def forward(self, x):
            y = self.inp(x)
            for conv, norm in zip(self.convs, self.norms): y = norm(y + conv(y.transpose(1, 2)).transpose(1, 2))
            return self.out(y)
    return Head
class Alone:
    """(v6.9) the sung ear with no server around it: the Arabic model's sound part and its first twelve layers, and neither of the two other
       models. A program that runs it peaks at 1.6 GB of memory (the server and its three: 4 to 5). half: its numbers in the half-size format — 1.25 GB at the peak and 0.6 between recordings, the same answers (99.9% of the frames), and
       faster where the processor knows the format (one that does not is slower). For tools/autosync.py, and for a word check on a small machine"""
    def __init__(self, path=None, base=None, device='cpu', half=False):
        import torch
        from transformers import Wav2Vec2Model
        path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sung_ear.pt'); ck = torch.load(path, map_location='cpu', weights_only=False); m = Wav2Vec2Model.from_pretrained(base or os.environ.get('DK_ARABIC_MODEL') or AR_ID)
        m.encoder.layers = m.encoder.layers[:ck['layers']]; self.kind = torch.bfloat16 if half else torch.float32; self.m = m.to(device=device, dtype=self.kind).eval(); self.dev = device; self.torch = torch; self.ear = Ear(path, self.m, head_class(), ck['sym'], device); self.sym = list(ck['sym']); self.units = self.ear.units; self.letters = self.ear.letters
    def __call__(self, x):
        """a clip (16 kHz, mono) of up to half a minute -> its units' log-probs (frames, units)"""
        torch = self.torch; x = np.asarray(x, dtype=np.float32); x = (x - x.mean()) / np.sqrt(x.var() + 1e-7)
        with torch.inference_mode(): m = self.m; h = m.feature_projection(m.feature_extractor(torch.from_numpy(x)[None].to(device=self.dev, dtype=self.kind)).transpose(1, 2))[0]; h = h + m.encoder.pos_conv_embed(h)
        return self.ear.hear(h)
