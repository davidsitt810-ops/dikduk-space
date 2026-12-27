"""One vowel hint on a SUNG line (v6.6): "the hazzan sings 'oh' here; yours sounded like 'ah'".

Vowel notes on sung lines were turned off in v6.5: held against the hazzan's slots they were wrong three times in
four (LAB_NOTES §52). This is another check, built and measured on the bench (§54-§59), and it says far less:

  the page   the site's pointed copy of the line (pznikud.py) says which vowel stands after which letter.
  four ears  each gives every vowel of the line five scores (A E I O U), for the take and for the hazzan's own line:
               head   a vowel head TAUGHT ON SINGING (sung_head.pt: the shipped head's shape, raised on 2,800 lines of
                      the archive's recordings with the site's vowels), asked by SUBSTITUTION — the line is scored five
                      times, with each vowel in that place, over every alignment (CTC);
               a9, h18, w6   small classifiers (sung_ears.npz) on the frames of the vowel itself, where the shipped
                      vowel head's best path through the pointed line places it: the Arabic model's layer 9, the phone
                      model's layer 18, Whisper's layer 6.
  families   ah (A) · eh-ee (E, I) · oh-oo (O, U): within a family a sung vowel is not told apart well enough.
  the rule   a hint only where the HAZZAN is heard in the page's family and the TAKE in another, and
               - both vowels are placed for 0.06 s or more,
               - every ear alone hears it so, on both sides,
               - the margin (the lesser of: the hazzan's family over his next, the take's heard family over the page's)
                 is BAR or more,
               - the word was ticked, the take was heard, the hazzan's clip is his line,
             and a take with more than one such vowel gets none (two are more often the ear's doing than the singer's).

Measured on 656 right takes of 99 pizmonim nobody tuned on, each singer left out of the teaching (§59; the numbers
are §61's, where the bench's own placing was put right): 7 false hints in 2,318 ticked right words (one in 330) and
47% of a SIMULATED mistake told; without the bar 1.55 per 100 and 66%. A real mistake has not been measured yet. It
is a hint — never a red mark, never in the score. And it has a grain: the models' frames are 20 ms wide, so a vowel
near the bar's edge can pass or not with a thousandth of a second in where a recording is cut (§61).

The rule (decide) and the placing (viterbi) need numpy only: tools/t_sunghint.py. The ears need torch and the two
files; when either file is missing the server answers without a hint, as v6.5 did."""
import os, json, hashlib
import numpy as np

VOW = 'AEIOU'; FAM = {'A': 0, 'E': 1, 'I': 1, 'O': 2, 'U': 2}; FAM_NAME = ('ah', 'eh-ee', 'oh-oo')
EARS = ('head', 'a9', 'h18', 'w6'); LAYERS = {'a9': 9, 'h18': 18, 'w6': 6}   # the ear -> its model's layer
DUR = 0.06      # a vowel placed for less is not judged (seconds)
BAR = float(os.environ.get('DK_HINT_BAR') or 4.0)   # the margin a hint needs (nats); fixed before the test of §59
BAR_SUNG = float(os.environ.get('DK_HINT_BAR') or 3.0)   # (v6.9) ... with the sung ear in the head's place, whose scores are flatter: the lowest whole bar that lets no more false hints through than v6.61's (§65)
TOLL = 0.03     # nats a frame for a sound beside the line (sungear.TOLL)
SPAN_MAX = 150  # a vowel's frames, at most (a held note is its first three seconds)
W_SPF = 0.02    # Whisper's frames

def lsm(a):
    a = np.asarray(a, dtype=np.float64); a = a - a.max(-1, keepdims=True); return a - np.log(np.exp(a).sum(-1, keepdims=True))
def fam(q):
    """five log-posteriors (A E I O U) -> three (ah, eh-ee, oh-oo)"""
    e = np.exp(np.asarray(q, dtype=np.float64)); return np.log(np.stack([e[..., 0], e[..., 1] + e[..., 2], e[..., 3] + e[..., 4]], -1) + 1e-12)

def seq_of(pv, s2i):
    """a parsed pointed line (nikud.parse_verse) -> (the head's target ids, [(position in it, word, letter, vowel class)]):
       each word's units in order, a space between words — as app.pron_of writes a line for the vowel head"""
    y = []; V = []
    for i, (_, _, us) in enumerate(pv):
        if i: y.append(s2i[' '])
        for u in us:
            c = u.get('was', u['c'])   # (as the hint was measured: nikud.parse_word)
            if c not in s2i: continue
            if u['kind'] == 'vowel': V.append((len(y), i, u['k'], c))
            y.append(s2i[c])
    return y, V

def viterbi(lp, y):
    """lp (T, C) log-probs, y the target -> {index in y: [first frame, last frame]} along the best CTC path; {} when the
       clip is too short for its target"""
    lp = np.asarray(lp, dtype=np.float64); T = lp.shape[0]; ext = [0]
    for s in y: ext += [int(s), 0]
    n = len(ext)
    if T < len(y) or n < 3: return {}
    NEG = -1e30; e = np.array(ext); dp = np.full((T, n), NEG); bp = np.zeros((T, n), dtype=np.int8)
    dp[0, 0] = lp[0, e[0]]; dp[0, 1] = lp[0, e[1]]
    skip = np.array([s >= 2 and e[s] != 0 and e[s] != e[s - 2] for s in range(n)])
    for t in range(1, T):
        a = dp[t - 1]; b = np.concatenate(([NEG], a[:-1])); c = np.where(skip, np.concatenate(([NEG, NEG], a[:-2])), NEG)
        st = np.stack([a, b, c]); k = st.argmax(0); dp[t] = st.max(0) + lp[t, e]; bp[t] = k
    s = n - 1 if dp[T - 1, n - 1] >= dp[T - 1, n - 2] else n - 2
    if dp[T - 1, s] <= NEG / 2: return {}
    path = np.zeros(T, dtype=np.int32)
    for t in range(T - 1, -1, -1): path[t] = s; s = int(s) - int(bp[t, s])
    spans = {}
    for t, s in enumerate(path):
        if s % 2 == 1: spans.setdefault(int(s) // 2, [t, t])[1] = t
    return spans

def spans_of(lp, y, V):
    """each vowel's frames on the path: from where it starts to the frame before the next symbol starts (SPAN_MAX at
       most) -> [(a, b)] per vowel, or None when a vowel has no place"""
    sp = viterbi(lp, y); T = np.asarray(lp).shape[0]; out = []
    for pos, _, _, _ in V:
        if pos not in sp: return None
        a = sp[pos][0]; nxt = [sp[q][0] for q in range(pos + 1, len(y)) if q in sp][:1]
        out.append((a, max(a, min((nxt[0] - 1) if nxt else T - 1, a + SPAN_MAX))))
    return out

def gop(lp, y, V, vi, toll=None):
    """lp (T, C) log-probs of a vowel head (torch or numpy); y the target; V its vowels; vi the five vowels' ids
       -> (len(V), 5) log-posteriors: the line scored with each vowel in each vowel's place (CTC's sum over every
       alignment), or None when the clip is too short for the line. toll (the sung ear, v6.9): any sound may stand before the
       line and after it, at so many nats a frame"""
    import torch, torch.nn.functional as F
    lp = torch.as_tensor(np.asarray(lp), dtype=torch.float32) if not hasattr(lp, 'shape') or isinstance(lp, np.ndarray) else lp.float()
    T = lp.shape[0]; L = len(y)
    if not V or T < L: return None
    Y = [list(y)]
    for pos, _, _, c in V:
        for v in VOW:
            if v != c: z = list(y); z[pos] = vi[VOW.index(v)]; Y.append(z)
    if toll is not None:   # one symbol more, that is any sound: before the line, after it, and on a frame of its own at either end
        C = lp.shape[1]; pad = lp.new_full((1, C + 1), -30.0); pad[0, C] = 0.0; lp = torch.cat([pad, torch.cat([lp, lp.new_full((T, 1), -toll)], 1), pad]); T += 2; L += 2; Y = [[C] + z + [C] for z in Y]
    B = len(Y)
    with torch.inference_mode():
        ll = -F.ctc_loss(lp[:, None, :].expand(T, B, lp.shape[1]), torch.tensor(Y), torch.full((B,), T), torch.full((B,), L), blank=0, reduction='none', zero_infinity=False)
    ll = ll.numpy().astype(np.float64); out = []; b = 1
    for pos, _, _, c in V:
        z = np.zeros(5)
        for n, v in enumerate(VOW):
            if v == c: z[n] = ll[0]
            else: z[n] = ll[b]; b += 1
        out.append(z - (z.max() + np.log(np.exp(z - z.max()).sum())))
    return np.array(out)

class Ears:
    """the two files: the vowel head taught on singing, and the three classifiers"""
    def __init__(self, head_path, ears_path, head_class, sym):
        import torch
        ck = torch.load(head_path, map_location='cpu'); assert list(ck['sym']) == list(sym), 'the sung head speaks another alphabet than the vowel head'
        self.head = head_class(d_in=ck.get('d_in', 1024), n=len(sym)); self.head.load_state_dict(ck['state']); self.head.eval()
        self.layer = int(str(ck.get('layer', 'h12')).replace('h', ''))   # the Arabic model's layer the head reads (the vowel head's own)
        self.s2i = {c: i for i, c in enumerate(sym)}; self.vi = [self.s2i[v] for v in VOW]
        with np.load(ears_path) as z:
            self.clf = {l: {k: z[f'{l}_{k}'].astype(np.float64) for k in ('mu', 'sd', 'W', 'b')} for l in ('a9', 'h18', 'w6')}
            try: self.meta = json.loads(str(z['meta']))
            except Exception: self.meta = {}
        self.whisper = self.meta.get('whisper') or 'small'   # the Whisper whose 6th layer the 'w6' ear was taught on
        self.tag = hashlib.sha256(open(head_path, 'rb').read() + open(ears_path, 'rb').read()).hexdigest()[:12]
    def head_lp(self, a12):
        import torch
        with torch.inference_mode(): return torch.log_softmax(self.head(torch.from_numpy(np.asarray(a12, dtype=np.float32))[None]), -1)[0]
    def side(self, pv, lp_ship, a9, a12, h18, w6, spf, sung=None):
        """one audio's side of the check. pv: the pointed line, parsed; lp_ship: the SHIPPED vowel head's log-probs over
           the audio (it places the vowels); a9, a12: the Arabic model's layers 9 and 12 (T, 1024); h18: the phone
           model's layer 18; w6: Whisper's layer 6 (its own 20 ms frames); spf: seconds per frame of the Arabic model
           sung (v6.9): the sung ear's log-probs over the audio (sungear.Ear.hear): it takes the place of the sung head on a12
           -> {'P': (4 ears, V, 5) log-posteriors, 'dur': (V,) seconds each vowel is placed for, 'V': [(word, letter, class)]},
           or None when the line cannot be laid over the audio"""
        y, V = seq_of(pv, self.s2i)
        if not V or a12 is None or a9 is None or h18 is None or w6 is None: return None
        lp_ship = np.asarray(lp_ship); T = lp_ship.shape[0]
        if T < len(y) or np.asarray(a12).shape[0] != T: return None
        sp = spans_of(lp_ship, y, V)
        if sp is None: return None
        g = gop(self.head_lp(a12), y, V, self.vi) if sung is None else gop(np.asarray(sung), y, V, self.vi, toll=TOLL)
        if g is None: return None
        a9 = np.asarray(a9); h18 = np.asarray(h18); w6 = np.asarray(w6); X = {'a9': [], 'h18': [], 'w6': []}
        for a, b in sp:
            X['a9'].append(a9[a:b + 1].astype(np.float32).mean(0))
            X['h18'].append(h18[a:min(b, h18.shape[0] - 1) + 1].astype(np.float32).mean(0) if a < h18.shape[0] else h18[-1].astype(np.float32))
            fa = min(int(round(a * spf / W_SPF)), w6.shape[0] - 1); fb = max(fa, min(int(round(b * spf / W_SPF)), w6.shape[0] - 1)); X['w6'].append(w6[fa:fb + 1].astype(np.float32).mean(0))
        P = [lsm(g)]
        for l in ('a9', 'h18', 'w6'):
            c = self.clf[l]; P.append(lsm(((np.array(X[l], dtype=np.float64) - c['mu']) / c['sd']) @ c['W'] + c['b']))
        return {'P': np.stack(P), 'dur': np.array([(b - a + 1) * spf for a, b in sp]), 'V': [(i, k, c) for _, i, k, c in V]}

def decide(take, haz, marks, bar=None):
    """the rule. take, haz: what Ears.side gave for the take and for the hazzan's line (the same pointed line, so the
       same vowels in the same order); marks: the page's mark per word ('ok' = ticked)
       -> (the hint or None, every vowel that passed the guards as [{'i','k','page','haz','you','margin'}])"""
    bar = BAR if bar is None else bar
    if take is None or haz is None or take['V'] != haz['V']: return None, []
    Pt, Ph = np.asarray(take['P']), np.asarray(haz['P']); found = []
    Q5t = lsm(Pt.mean(0)); Q5h = lsm(Ph.mean(0)); Qt = fam(Q5t); Qh = fam(Q5h); Et = fam(Pt).argmax(-1); Eh = fam(Ph).argmax(-1)   # (ears, V)
    for j, (i, k, c) in enumerate(take['V']):
        if i >= len(marks) or marks[i] != 'ok': continue
        ch = int(Qh[j].argmax())
        if ch != FAM[c]: continue                       # the hazzan is not heard to sing the page's vowel here: nothing to hold the take against
        x = int(Qt[j].argmax())
        if x == ch or take['dur'][j] < DUR or haz['dur'][j] < DUR: continue
        if not (Eh[:, j] == ch).all() or not (Et[:, j] == x).all(): continue   # every ear alone, on both sides
        hs = np.sort(Qh[j]); mg = float(min(hs[-1] - hs[-2], Qt[j][x] - Qt[j][ch]))
        found.append({'i': int(i), 'k': int(k), 'page': c, 'haz': VOW[int(Q5h[j].argmax())], 'you': VOW[int(Q5t[j].argmax())], 'fam': [FAM_NAME[ch], FAM_NAME[x]], 'margin': round(mg, 2), 'over': bool(mg >= bar)})   # (the bar is held against the margin itself, not its two decimals)
    over = [f for f in found if f['over']]
    return (over[0] if len(over) == 1 else None), found
