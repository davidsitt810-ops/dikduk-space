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
  need  what the line loses when the word is taken out of it, per unit: a word nobody sang is a burden to the line.

numpy only, but for the ear itself (torch)."""
import os, json, hashlib
import numpy as np

TOLL = 0.03     # nats a frame for a frame that is not the line's (edges.py's own)
NEG = -1e30

def _forward(lp, y, G):
    """best scores of having said exactly the first k units of y in the first t frames, any sound before them (at G's price): F (T + 1, len(y) + 1)"""
    T = lp.shape[0]; L = len(y); S = 2 * L + 1; ext = np.zeros(S, dtype=int); ext[1::2] = y; E = lp[:, ext]; skip = np.zeros(S, bool); skip[3::2] = ext[3::2] != ext[1:-2:2]
    F = np.full((T + 1, L + 1), NEG); F[0, 0] = G[0]; v = np.full(S, NEG)
    for t in range(T):
        a = np.empty(S); a[0] = NEG; a[1:] = v[:-1]; b = np.empty(S); b[:2] = NEG; b[2:] = v[:-2]; b[~skip] = NEG
        v = np.maximum(np.maximum(v, a), b); v[:2] = np.maximum(v[:2], G[t])   # the line may begin here
        v = v + E[t]; F[t + 1, 0] = max(G[t + 1], v[0]); F[t + 1, 1:] = np.maximum(v[1::2], v[2::2])
    return F

def place(lp, y, W, toll=TOLL):
    """lp (T, C) log-probs, y the line's units, W [(first, last + 1)] each word's units in y (a space unit between two words)
       -> (the line's best score, [(lr, from frame, to frame)] a word: how much worse the page's word is than a free place, and where
       that place is)"""
    lp = np.asarray(lp, dtype=np.float64); T = lp.shape[0]; L = len(y); G = np.concatenate([[0.0], np.cumsum(lp.max(1) - toll)])
    F = _forward(lp, np.asarray(y), G); R = G[T] - G[::-1]; B = _forward(lp[::-1], np.asarray(y)[::-1], R)[::-1, ::-1]   # B[t, k]: the units from k on, in the frames from t on, any sound after them
    full = float((F[:, L] + G[T] - G).max()); out = []
    for a, b in W:
        best = (NEG, 0, 0)
        for k0 in ({a, a - 1} if a else {a}):
            u = F[:, k0] - G; m = np.maximum.accumulate(u)
            for k1 in ({b, b + 1} if b < L else {b}):
                z = m + G + B[:, k1]; t2 = int(z.argmax())
                if z[t2] > best[0]: best = (float(z[t2]), int(u[:t2 + 1].argmax()), t2)
        out.append((full - best[0], best[1], best[2]))
    return full, out

def drop_scores(lp, y, W, toll=TOLL):
    """what the line loses without each word, over every alignment (CTC's sum), any sound allowed at both ends -> [nats]"""
    import torch, torch.nn.functional as TF
    lp = torch.as_tensor(np.asarray(lp), dtype=torch.float32); T, C = lp.shape; y = list(y); star = C
    Y = [y] + [y[:max(0, a - 1)] + y[b:] if a else y[b + 1:] for a, b in W]; pad = lp.new_full((1, C + 1), -30.0); pad[0, star] = 0.0
    X = torch.cat([pad, torch.cat([lp, lp.new_full((T, 1), -toll)], 1), pad]); n = torch.tensor([len(q) + 2 for q in Y]); M = torch.zeros(len(Y), int(n.max()), dtype=torch.long)
    for i, q in enumerate(Y): M[i, :len(q) + 2] = torch.tensor([star] + q + [star])
    with torch.inference_mode(): ll = -TF.ctc_loss(X[:, None].expand(-1, len(Y), -1), M, torch.full((len(Y),), T + 2), n, blank=0, reduction='none').numpy()
    return [float(ll[0] - v) for v in ll[1:]], float(ll[0])

def facts(lp, y, W):
    """-> {'lr': [...], 'need': [...], 'at': [[from, to] frames of each word's place], 'line': the line's score a unit}, or None when the
       sound is too short for the line"""
    if not W or lp.shape[0] < len(y) + 2: return None
    full, P = place(lp, y, W); D, ll = drop_scores(lp, y, W); n = [max(1, b - a) for a, b in W]
    return {'lr': [round(p[0] / k, 3) for p, k in zip(P, n)], 'need': [round(d / k, 3) for d, k in zip(D, n)], 'at': [[p[1], p[2]] for p in P], 'line': round(ll / len(y), 3)}

MATS = (('attention', 'q_proj'), ('attention', 'k_proj'), ('attention', 'v_proj'), ('attention', 'out_proj'), ('feed_forward', 'intermediate_dense'), ('feed_forward', 'output_dense'))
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
        self.s2i = {c: i for i, c in enumerate(sym)}; self.meta = ck.get('taught') or {}; self.tag = hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]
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
            return torch.log_softmax(self.head(h.float().cpu()), -1)[0].numpy()
    def units(self, pv):
        """a parsed pointed line (nikud.parse_verse) -> (its units: letters and vowels, a space between words, each word's place in them)"""
        y, W = [], []
        for i, (_, _, us) in enumerate(pv):
            if i: y.append(self.s2i[' '])
            a = len(y); y += [self.s2i[u['c']] for u in us if u['c'] in self.s2i]; W.append((a, len(y)))
        return y, W
