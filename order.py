"""Word-order and word-presence evidence from forced alignment scores.

The checker's other signals look at each word on its own (its consonants found, its letters kept). These compare
WHOLE LINES: the best-path log-probability of the line as written, against the same line with
  - two neighbouring words swapped        -> swap gain  (positive: the audio prefers the swapped order)
  - one word left out                      -> drop gain  (positive: the audio prefers the line without that word)
  - nothing forced at all (the free path)  -> line gap   (nats per frame the written line costs; large = another text)
All on one log-prob matrix (the letter head's, or the phone recognizer's with the skeleton's virtual columns), so a
dozen extra Viterbi passes cost well under a second. Gains are in nats; a swapped pair of short words gains a few,
a swapped pair of long words tens; the per-token versions divide by the letters involved."""
import numpy as np

NEG = -1e30

def ctc_best(lp, toks, blank):
    """log-probability of the best blank-interleaved path for toks on lp (plain Viterbi, no optional tokens)"""
    T = lp.shape[0]; S = 2 * len(toks) + 1
    if S == 1: return float(lp[:, blank].sum())
    ext = np.array([blank if s % 2 == 0 else toks[(s - 1) // 2] for s in range(S)])
    skip_ok = np.array([s > 1 and ext[s] != blank and ext[s] != ext[s - 2] for s in range(S)])
    prev = np.full(S, NEG); prev[0] = lp[0, ext[0]]; prev[1] = lp[0, ext[1]]
    col = lp[:, ext]
    for t in range(1, T):
        step = np.concatenate(([NEG], prev[:-1]))
        skip = np.where(skip_ok, np.concatenate(([NEG, NEG], prev[:-2])), NEG)
        prev = np.maximum(np.maximum(prev, step), skip) + col[t]
    return float(max(prev[S - 1], prev[S - 2]))

def line_tokens(lp, words, s2i, he_read, pairs=(('ע', 'א'), ('ח', 'כ'))):
    """the letters of each word as tokens on the head (ע/א and ח/כ merged into a virtual 'either' column, as the
       other letter signals do) -> (lp2 with the extra columns, [tokens per word], space token or None)"""
    cols, extra, per_word = {}, [], []
    for w in words:
        toks = []
        for c in he_read(w):
            if c not in s2i: continue
            pair = next((p for p in pairs if c in p), None)
            if pair:
                key = ''.join(pair)
                if key not in cols: cols[key] = lp.shape[1] + len(extra); extra.append(np.logaddexp.reduce(lp[:, [s2i[m] for m in pair]], axis=1))
                toks.append(cols[key])
            else: toks.append(s2i[c])
        per_word.append(toks)
    lp2 = np.concatenate([lp] + ([np.stack(extra, 1)] if extra else []), 1)
    return lp2, per_word, s2i.get(' ')

def joined(per_word, space):
    out = []
    for i, t in enumerate(per_word):
        out += t
        if space is not None and i + 1 < len(per_word): out.append(space)
    return out

def order_from_tokens(lp2, per_word, space=None, blank=0):
    """the scores for a tokenized line (see order_evidence for the shape of the answer)"""
    n = len(per_word)
    if n == 0 or not any(per_word): return {'gap': None, 'orig': None, 'drop': [0.0] * n, 'swap': [0.0] * max(0, n - 1), 'drop_tok': [0.0] * n, 'swap_tok': [0.0] * max(0, n - 1)}
    orig = ctc_best(lp2, joined(per_word, space), blank)
    free = float(lp2.max(1).sum())
    drop, drop_tok = [], []
    for j in range(n):
        if not per_word[j]: drop.append(0.0); drop_tok.append(0.0); continue
        sc = ctc_best(lp2, joined(per_word[:j] + per_word[j + 1:], space), blank)
        drop.append(round(sc - orig, 2)); drop_tok.append(round((sc - orig) / len(per_word[j]), 3))
    swap, swap_tok = [], []
    for j in range(n - 1):
        if not per_word[j] or not per_word[j + 1]: swap.append(0.0); swap_tok.append(0.0); continue
        pw = per_word[:j] + [per_word[j + 1], per_word[j]] + per_word[j + 2:]
        sc = ctc_best(lp2, joined(pw, space), blank)
        swap.append(round(sc - orig, 2)); swap_tok.append(round((sc - orig) / (len(per_word[j]) + len(per_word[j + 1])), 3))
    return {'gap': round((free - orig) / lp2.shape[0], 4), 'orig': round(orig, 1), 'drop': drop, 'swap': swap, 'drop_tok': drop_tok, 'swap_tok': swap_tok}

def order_evidence(lp, words, s2i, he_read, blank=0, pairs=(('ע', 'א'), ('ח', 'כ'))):
    """on the letter head: -> {'gap': nats/frame the written line costs over the free path, 'orig': its score,
           'drop': [gain of leaving word j out], 'swap': [gain of swapping j and j+1], 'drop_tok', 'swap_tok': per letter}"""
    lp2, per_word, space = line_tokens(lp, words, s2i, he_read, pairs)
    return order_from_tokens(lp2, per_word, space, blank)

def heard_line(lp, words, s2i, he_read, blank=0, pairs=(('ע', 'א'), ('ח', 'כ')), off=0.05):
    """(v7.2) what was really read, asked of the whole line at once. order_from_tokens asks for one word left out and for
       two neighbours swapped; a singer also stops half-way, skips two words, starts again, says a word twice, runs on
       into the next line. One pass forward and one back over the line give the best path that says the words before p up
       to some frame and the words from q on after it, for EVERY p and q: p < q, the words p..q-1 were left out; p > q,
       the words q..p-1 were said once more. And with a stretch between the two where anything may be said (each frame's
       best symbol, less `off`), what was said there that is not the line's.
       -> {'orig', 'out': (gain, p, q), 'twice': (gain, q, p), 'more': (gain, p, a, b) something said beside the line,
           'jump': (gain, p, q, a, b) something else said in the place of the words p..q-1, 'rest': the best that any
           'jump' gains} - gains in nats over the line as written, a and b frames - or None (no letters, no space symbol)"""
    lp2, pw, space = line_tokens(lp, words, s2i, he_read, pairs); n = len(pw); T = lp2.shape[0]
    if space is None or n < 2 or not all(pw): return None   # (a word the head has no letter for: nothing to hold on to)
    toks = []; end = []; sp = []; start = []
    for t in pw: start.append(len(toks)); toks += t; end.append(len(toks) - 1); toks.append(space); sp.append(len(toks) - 1)
    S = 2 * len(toks) + 1
    if T < 2 or S > 2 * T: return None
    def run(X, tk, marks):
        """the best path's score at every frame at each marked token, or in the blank after it"""
        E = np.array([blank if s % 2 == 0 else tk[(s - 1) // 2] for s in range(2 * len(tk) + 1)]); ok = np.array([s > 1 and E[s] != blank and E[s] != E[s - 2] for s in range(len(E))])
        col = X[:, E]; M = 2 * np.array(marks) + 1; A = np.full((T + 1, len(marks)), NEG); prev = np.full(len(E), NEG); prev[0] = col[0, 0]; prev[1] = col[0, 1]; A[1] = np.maximum(prev[M], prev[M + 1])
        for t in range(1, T):
            prev = np.maximum(np.maximum(prev, np.concatenate(([NEG], prev[:-1]))), np.where(ok, np.concatenate(([NEG, NEG], prev[:-2])), NEG)) + col[t]; A[t + 1] = np.maximum(prev[M], prev[M + 1])
        return A
    fw = run(lp2, toks, end + sp); L = len(toks) - 1; bw = run(lp2[::-1], toks[:-1][::-1], [L - 1 - s for s in start])[::-1]
    # Fw[t, p]: the words before p said in the frames before t (Fs: and the space after them); B[t, q]: the words from q on, from frame t to the end
    z = np.full((T + 1, 1), NEG); z0 = z.copy(); z0[0] = 0.0; cb = np.concatenate(([0.0], np.cumsum(lp2[:, blank]))); zT = (cb[-1] - cb)[:, None]   # (no words before: from the first frame; none after: blank to the end)
    Fw = np.concatenate([z0, fw[:, :n]], 1); Fs = np.concatenate([z0, fw[:, n:]], 1); B = np.concatenate([bw, zT], 1)
    orig = float(np.max(fw[T, n - 1]))
    G = np.stack([(Fs[:, [p]] + B).max(0) for p in range(n + 1)]) - orig; G[:, n] = Fw[T] - orig   # (nothing after: the line ends with its last letter, no space)
    I, J = np.indices(G.shape); lo = np.where((I < J) & (J - I < n), G, NEG); hi = np.where(I > J, G, NEG)
    p, q = np.unravel_index(int(lo.argmax()), G.shape)
    # (of the runs inside the best one that are nearly as good, the shortest: a short word beside the gap costs little
    # to leave out too, and it was read. Two readers' pesukim with words cut out: the very words 433 of 480 times by the
    # best run alone, 474 with 12 nats)
    def short(p, q, gain): return min(((j - i, -gain(i, j), i, j) for i in range(p, q) for j in range(i + 1, q + 1) if gain(i, j) >= gain(p, q) - 12))[2:]
    p, q = short(p, q, lambda i, j: lo[i, j])
    out = (float(lo[p, q]), int(p), int(q)); p, q = np.unravel_index(int(hi.argmax()), G.shape); twice = (float(hi[p, q]), int(q), int(p))
    g = np.concatenate(([0.0], np.cumsum(lp2.max(1) - off))); Z = B.copy(); Z[:, n] = np.where(np.arange(T + 1) == T, 0.0, NEG)
    H = {}
    for p in range(n + 1):
        h = Fw[:, p] - g; V = np.maximum.accumulate(h)[:, None] + g[:, None] + Z; b = V.argmax(0); v = V[b, np.arange(n + 1)] - orig
        for q in range(p, n + 1):
            if q - p < n: H[p, q] = (float(v[q]), int(np.argmax(h[:b[q] + 1])), int(b[q]))
    p = max(range(n + 1), key=lambda p: H[p, p][0]); more = (H[p, p][0], p, *H[p, p][1:])
    p, q = max((k for k in H if k[0] < k[1]), key=lambda k: H[k][0]); rest = H[p, q][0]; p, q = short(p, q, lambda i, j: H[i, j][0])
    return {'orig': orig, 'out': out, 'twice': twice, 'more': more, 'jump': (H[p, q][0], p, q, *H[p, q][1:]), 'rest': rest, 'without': lo, 'instead': H}

# How sure the answers of heard_line must be before anything is done about them (read_as), in nats (and seconds). Two
# readers of whole perakim the letter ear never heard, 629 pesukim as they read them: nothing is claimed but for one line
# where he does say three words twice, and one with the perek's number said before it. (LAB_NOTES §71 has the counts.)
READ = {'out': 40.0, 'more': 20.0, 'more_s': 0.35, 'twice': 3.0, 'gap': 40.0, 'rest': 30.0, 'rest_w': 3.0, 'share': 0.5, 'moved': 0.7, 'rest_moved': 40.0, 'letter': 5.0, 'instead': 5.0, 'stands': 0.5, 'well': 0.7, 'beside': 25.0}

def out_of_place(lp, words, i, j, s2i, he_read, blank=0):
    """were the words i..j-1 said after all, elsewhere in the line? Then the line with them in the best other place wins
       back what leaving them out gains, and explains the whole recording: 125 of 125 swapped or moved words, none of 69
       runs that were left out, 2 of 182 where more was said beside the line (any speech gives a few words some room:
       by the first test alone it was 112 of 337)"""
    lp2, pw, space = line_tokens(lp, words, s2i, he_read); n = len(pw); run, rest = [*range(i, j)], [*range(i), *range(j, n)]; best = lambda ks: ctc_best(lp2, joined([pw[k] for k in ks], space), blank)
    ways = [rest[:p] + run + rest[p:] for p in range(len(rest) + 1) if p != i]; here = best(range(n))
    if len(run) < 5: ways += [rest[:i] + w + rest[i:] for w in {tuple([*run[:x], *run[x + 1:]][:y] + [run[x]] + [*run[:x], *run[x + 1:]][y:]) for x in range(len(run)) for y in range(len(run))} - {tuple(run)} for w in [list(w)]]   # (or one word of them said before or after the others)
    at = [best(w) for w in ways]
    if max(at) - here < READ['moved'] * (best(rest) - here): return False
    r = heard_line(lp, [words[k] for k in ways[int(np.argmax(at))]], s2i, he_read, blank); return r is not None and r['rest'] <= READ['rest_moved']

def settle(lp, words, W, i, j, s2i, he_read, blank=0):
    """of the words W (places in the line) the run W[i:j] was not read, as one gap: which words exactly? From the line
       without it, one change at a time while it helps: a word of the gap comes back, or takes the place of the word
       beside the gap. A word that is not there costs 5 nats a letter or more (3,815 words), most of them 7 to 17; one
       that was read costs next to nothing, nearly always (4 of 4,772 words 5 or more; in a voice as high as a child's more often)"""
    lp2, pw, space = line_tokens(lp, words, s2i, he_read)
    seen = {}
    def worth(V):
        if tuple(V) not in seen: seen[tuple(V)] = ctc_best(lp2, joined([pw[k] for k in V], space), blank) + READ['letter'] * sum(len(pw[k]) for k in V)
        return seen[tuple(V)]
    V = W[:i] + W[j:]; best = worth(V); gap = set(W[i:j])
    while True:
        near = [k for k in V if any(k < g and not any(k < x < g for x in V) or g < k and not any(g < x < k for x in V) for g in gap)]
        ends = gap if len(gap) <= 12 else [g for g in gap if g - 1 not in gap or g + 1 not in gap]   # (every word of a gap of 20 tried in turn: 1300 passes, 14 s, and the same answer)
        c = max((sorted(set(V) - {a} | {g}) for g in ends for a in [None, *near]), key=worth, default=None)
        if len(seen) > 600: return W   # (39 words, and other speech after the first five: 3,000 tries, half a minute, and no answer. Of 2,880 altered takes one needs 531, the next 296)
        if c is None or len(c) < 2 or worth(c) <= best: return V
        gap = gap - set(c) | set(V) - set(c); V = c; best = worth(c)

def read_as(lp, words, s2i, he_read, spf, blank=0, place=None):
    """(v7.2) what a singer did with the line beside reading it, from heard_line's answers, one at a time and the clearest
       first: a piece that is not the line's or is said once more is taken out of the recording, a run of words that was
       left out is taken out of the line, and the question is asked again of what is left. It is believed only as far as
       it explains the recording: what a free stretch anywhere would still gain ('rest') must be small (in another pasuk
       altogether it never is; from 10 words on the bar grows with the line, for so does what any reading leaves over),
       and after two such steps half of the line's words or more must be left. Words said out of their place are no words
       left out: those are for the swap test (order_from_tokens). place (app.head_place): how well each word of a line
       stands in a recording.
       -> {'keep': the frames that stay (bool), 'read': the words that were read (their places), 'left': [(i, j)] runs
           left out, 'more': [{'at': how many of the line's words come before it, 'f0', 'f1', 'twice': (i, j) or None}]}
          or None: the line was read as it is written, or nothing can be said for sure"""
    T = lp.shape[0]; n = len(words)
    ask = lambda F, V: heard_line(lp[F], [words[i] for i in V], s2i, he_read, blank); with_ = lambda F, m: np.sort(np.concatenate([F, np.arange(m['f0'], m['f1'])]))
    whole = ask(np.arange(T), range(n)); lp2, pw, space = line_tokens(lp, words, s2i, he_read); lets = lambda ks: READ['letter'] * sum(len(pw[k]) for k in ks)
    def search(long):
        def stands(run): V = W[:run[0]] + W[run[1]:]; st = place(lp[at], [words[x] for x in V])[0]; return lambda k: st.get(k if k < run[0] else k - (run[1] - run[0])) or 0   # how well does the k-th word of W stand in its place when that run is not in the line?
        at = np.arange(T); W = list(range(n)); more = []; best = None
        for step in range(6):
            r = ask(at, W) if step else whole
            if r is None: break
            if step and r['rest'] <= max(READ['rest'], READ['rest_w'] * len(W)) and (step == 1 or len(W) >= READ['share'] * len(words)): best = at, list(W), [dict(m) for m in more]
            H = r['instead']; g, p, a, b = r['more']; o, i, j = r['out']; t, ti, tj = r['twice']; can = []
            # something else said for a word, or for two (the second must win 12 nats more; of 2,880 altered takes 30 got 119
            # fewer exactly right, and blamed 6 read words fewer), or nothing at all: over what a piece beside them gains.
            # 401 lines of two readers, each: as read, with more before, after or inside, started again: 23 nats at most; a word or two replaced: READ['gap'] in 161; a word or two left out: in 319
            won = lambda k: (H[k][0] - max(0, *(H[x, x][0] for x in (range(k[0], k[1] + 1) if k[1] - k[0] > 2 else k))) - 12 * (k[1] - k[0] - 1), k); c = max((won(k) for k in H if 1 <= k[1] - k[0] <= max(2, long * len(W) // 2)), default=(0, None))
            # (and the word at either end of such a run must cost 5 nats a letter too: one that costs less was read, only not
            # clearly. ונשמחה of 118:24 after another word for נגילה, 2.6: without this it was called left out. 3,374 takes with a word
            # or two cut out or replaced: a read word blamed in 13, it was 31, and 11 fewer told exactly)
            # (what was said right beside that word is not to the wider run's credit, if the word stands well in its place and those just
            # outside the run in theirs: whoever left out בעזך of 21:14, read נשירה and then slipped was told that both were missing. 453
            # such takes of two readers: a read word blamed in 28, it was 54. (At .5, as beside a gap: 23, but of 151 runs of three words
            # that were replaced by three others 87 were told to the word in place of 92, of 93 without it)
            while c[1] and 1 < c[1][1] - c[1][0] < 4:
                p_, q_ = c[1]; near = []
                for x, y, e in (((p_ + 1, q_), p_, p_), ((p_, q_ - 1), q_ - 1, q_)):
                    m = H[p_, q_][0] - H[x][0] - lets([W[y]]); s, f0, f1 = H[e, e]
                    if place and 0 < p_ and q_ < len(W) and 0 <= m < s and (f1 - f0) * spf >= READ['more_s'] and (st := stands(x))(y) >= READ['well'] and min(st(p_ - 1), st(q_)) >= READ['stands']: m -= s
                    near.append((m, x))
                m, k = min(near)
                if m >= 0: break
                c = won(k)
            if o >= READ['out'] and len(W) - (j - i) >= 2: can.append((o, 1, i, j))
            extra = (b - a) * spf >= READ['more_s'] and (g >= READ['more'] or t >= READ['twice']); again = extra and t >= READ['twice'] and t >= g / 2
            # (what is said once more goes out first; and a run left out that wins as much needs no foreign word: any gap gains
            # a little by a free stretch, and much where it reaches into a piece that stands elsewhere: that one goes out first)
            # (a word beside the gap that stands in its place without it has not gone with it, though the wider run wins up to 25 nats: whoever
            # left out קדמוני of 18:6 was told that מוקשי was missing too. 577 takes with one word left out: a read word blamed in 1, it was 6.
            # Where a line goes over into another one some word stands in its place by chance, but there the wider run wins 58)
            if c[0] >= READ['gap'] and len(W) - (c[1][1] - c[1][0]) >= 2 and not again and not (can and o >= H[c[1]][0] - (g if extra and not c[1][0] <= p <= c[1][1] else READ['beside'] if place and c[1][0] <= i and j <= c[1][1] and j - i < c[1][1] - c[1][0] and min(map(stands((i, j)), [k for k in range(*c[1]) if not i <= k < j])) >= READ['stands'] else 15)): can = [(H[c[1]][0], 2, *c[1])]
            if extra: can.append((g, 0, p, p))   # (right beside the word that another one was said for it never wins: 'gap' is over it)
            if not can: break
            _, what, i, j = max(can)
            if not what:   # (.7: the next pasuk with the same refrain wins .51 to .86 of what anything wins there, a line said again .94)
                more.append({'at': W[p - 1] + 1 if p else 0, 'f0': int(at[a]), 'f1': int(at[b - 1]) + 1, 'twice': (W[ti], W[tj - 1] + 1) if again and (tj - ti < 4 or t >= .7 * g) else None}); at = np.delete(at, np.s_[a:b]); continue
            F = at
            for m in more: F = F if m['twice'] else with_(F, m)   # (a moved word may be in a piece that was taken out)
            if out_of_place(lp[F], [words[x] for x in W], i, j, s2i, he_read, blank): break
            V = settle(lp[at], words, W, i, j, s2i, he_read, blank) if what == 1 else W[:i] + W[j:]
            if len(V) == len(W): break
            W = V
        return best
    line_in, a, b, free = amid(lp, words, s2i, he_read, blank); worth = lambda keep, W: ctc_best(lp2[keep], joined([pw[i] for i in W], space), blank) + float(free[~keep].sum()) + lets(W)
    # asked twice: something else said for one word or two at a time, and for as much as half of the line: a jump into another pasuk
    best = max((b for b in (search(0), search(1)) if b), key=lambda b: worth(np.isin(np.arange(T), b[0]), b[1]), default=None)
    beside = [m for m in ({'at': 0, 'f0': 0, 'f1': a, 'twice': None}, {'at': n, 'f0': b, 'f1': T, 'twice': None}) if (m['f1'] - m['f0']) * spf >= READ['more_s']]
    if best is None:
        r = ask(np.arange(T), W := list(range(n))) if beside else None; r2 = ask(np.arange(a, b), W) if r and line_in - r['orig'] >= READ['more'] else None
        if r2 is None or r2['rest'] > max(READ['rest'], READ['rest_w'] * n): return None
        best = np.arange(a, b), W, beside
    at, W, more = best
    # (the best piece and the best repeat were each asked of the whole line: of two pieces that got the same words, one that
    # stands more than a word away from them is something else)
    far = lambda m, t: t and sum(t[1] <= w < m['at'] or m['at'] <= w < t[0] for w in W) > 1
    for m in [m for m in more if far(m, m['twice']) and any(x is not m and x['twice'] == m['twice'] for x in more)]: m['twice'] = None
    gaps = lambda: [(i, next(j for j in range(i, len(words) + 1) if j == len(words) or j in W)) for i in range(len(words)) if i not in W and (not i or i - 1 in W)]
    for i, j in gaps():   # (the same word stands before the gap's end and at the line's: then the singer stopped)
        if j < len(words) and all(he_read(words[i + k]) == he_read(words[j + k]) for k in range(len(words) - j)): W = [w for w in W if w < i] + list(range(i, i + len(words) - j))
    for i, j in gaps():
        # was something else said for them? Asked of the line with these words in it, and of the frames with the piece that
        # was found at this place: for which of them (12 nats a word, as in heard_line), from when to when. Left in, that
        # sound went to the word beside it, with a false vowel note (כרם for בקהל: "oo" on רב). Never for a word beside the
        # gap: tried, and 3 of 62 clean gaps then took a word with them that was read, only not clearly
        ms = [m for m in more if not m['twice'] and i <= m['at'] <= j]; F = at
        for m in ms: F = with_(F, m)
        V = sorted(W + list(range(i, j))); r = ask(F, V); a = V.index(i); b = a + j - i
        if r is None: continue
        p, q = max(((p, q) for p in range(a, b) for q in range(p + 1, b + 1) if (p, q) in r['instead']), key=lambda s: r['instead'][s][0] - 12 * (s[1] - s[0]))
        g, f, t = r['instead'][p, q]
        if g - r['without'][p, q] < READ['instead'] or (t - f) * spf < .15 or F[t - 1] - F[f] != t - 1 - f: continue
        W = V[:p] + V[q:]; at = np.delete(F, np.s_[f:t]); more = [m for m in more if m not in ms] + [{'at': V[p], 'f0': int(F[f]), 'f1': int(F[t - 1]) + 1, 'twice': None}]
    size = lambda m: m['f1'] - m['f0']; said = lambda m: m['twice'][1] - m['twice'][0] if m['twice'] else 0; one = []
    for m in sorted(more, key=lambda m: m['f0']):   # a piece around another, or a small one beside it, is one piece: put_back counts its time once
        a = one[-1] if one else None
        if a and (m['f0'] < a['f1'] or (m['f0'] - a['f1']) * spf < .1 and min(size(a), size(m)) * spf < 1):
            w = max(a, m, key=lambda x: (said(x), size(x))); one[-1] = {**w, 'f0': a['f0'], 'f1': max(a['f1'], m['f1'])}
        else: one.append(m)
    keep = np.ones(T, bool)
    for m in one: keep[m['f0']:m['f1']] = False
    # words that were read can be "left out" where they went with a piece: several pesukim read on end that share words with
    # this one (136; 118:1-4: a part of the line was found in the next one), or a line begun again, or gone back in, and
    # not finished. So the plain stories are asked too: the line up to some word, with anything before it and after it, or
    # in one place of it; a word counts as in settle
    if one and (gaps() or any(0 < m['at'] < n and not m['twice'] for m in one)):
        c = []; first = next((i for i, _ in gaps() if i), 1)
        for p in {0, W[0]}:
            for q in range(max(p + 2, first + 1), n + 1):
                v, a, b, _ = amid(lp, words[p:q], s2i, he_read, blank); c.append((v + lets(range(p, q)), p, q, [(p, 0, a, None), (q, b, T, None)])); r = ask(np.arange(T), range(p, q)) if p or q < n else None   # (all of it with one piece in it was asked at the start: another word in one's place would pass for something more)
                if r: g, k, a, b = r['more']; t, x, y = r['twice']; c.append((r['orig'] + g + lets(range(p, q)), p, q, [(p + k, a, b, (p + x, p + y) if t >= READ['twice'] and t >= g * (.5 if y - x < 4 else .7) else None)]))
        v, p, q, c = max(c, key=lambda x: x[0], default=(NEG, 0, 0, None))
        # (where no word was left out so far, a story with fewer words must beat the line in full with its best piece in it too: 135:21
        # with a word put right in it lost its last word, יה. 29 of 500 such slips, now none, and as many told)
        if v > max(worth(keep, W), whole['orig'] + whole['more'][0] + lets(range(n)) if whole and len(W) == n > q - p else NEG):
            t = [m['twice'] for m in one if m['twice']]; W = list(range(p, q)); one = [{'at': x, 'f0': int(y), 'f1': int(z), 'twice': w} for x, y, z, w in c if (z - y) * spf >= READ['more_s']]
            if len(one) == len(t) == 1: one[0]['twice'] = one[0]['twice'] or t[0]
            keep[:] = True
            for m in one: keep[m['f0']:m['f1']] = False
            if not one and not gaps(): return None
    return {'keep': keep, 'read': W, 'left': gaps(), 'more': one}

def amid(lp, words, s2i, he_read, blank=0, off=0.05):
    """(v7.2) the line as it is written, with anything said before it and after it -> (what that scores, the line's first
       frame, the frame after its last one, what each frame of "anything" scores)"""
    lp2, pw, space = line_tokens(lp, words, s2i, he_read); tk = joined(pw, space); N = 2 * len(tk) + 1; T = len(lp2); g = lp2.max(1) - off; G = np.concatenate(([0.0], np.cumsum(g)))
    E = np.array([blank if s % 2 == 0 else tk[(s - 1) // 2] for s in range(N)]); ok = np.array([s > 1 and E[s] != blank and E[s] != E[s - 2] for s in range(N)]); i = np.arange(N)
    prev = np.full(N, NEG); first = np.zeros(N, int); best = (NEG, 0, T)
    for t in range(T):
        m = np.stack([prev, np.concatenate(([NEG], prev[:-1])), np.where(ok, np.concatenate(([NEG, NEG], prev[:-2])), NEG)]); w = m.argmax(0); new = m[w, i]; first = first[np.maximum(i - w, 0)]
        for s in (0, 1):
            if G[t] > new[s]: new[s] = G[t]; first[s] = t
        prev = new + lp2[t, E]; s = N - 2 + int(prev[-2:].argmax()); v = prev[s] + G[-1] - G[t + 1]
        if v > best[0]: best = (float(v), int(first[s]), t + 1)
    return (*best, g)

def said_instead(lp, words, R, s2i, he_read, blank=0):
    """(v7.2) the runs of R['left'] (read_as) in whose place something else was said that is at least as long: as many
       letters were heard in the pieces that stand there as the run has. Those words were not read even where the
       recording ends in the middle of the singing (words.edge_guard); half a word before a tapped Stop is shorter"""
    top = lp.argmax(1); out = []
    for i, j in R['left']:
        S = [top[m['f0']:m['f1']] for m in R['more'] if not m['twice'] and i <= m['at'] <= j]
        n = sum(int(((s != blank) & (s != s2i.get(' ')) & (np.diff(s, prepend=-1) != 0)).sum()) for s in S)
        if n >= sum(len(he_read(w)) for w in words[i:j]): out.append((i, j))
    return out

def put_back(out, more, phones):
    """(v7.2) the times of an answer made without the pieces that are not the line's -> the recording's own times. A
       piece has its place among the words ('at'): a word before it ends where it begins, a word after it begins where
       it ends. phones: the whole recording's"""
    def back(t, i):
        for m in more:
            if m['at'] <= i: t = max(t + m['t1'] - m['t0'], m['t1'])
        return round(min([t] + [m['t0'] for m in more if m['at'] > i]), 3)
    for i, w in enumerate(out['take']['words']):
        for d in [w, *w.get('cons', []), *w.get('vow', []), *w.get('throat', []), *[F[i] for F in (out.get('fit'), out.get('like')) if F and i < len(F)]]:
            for k in ('t0', 't1'):
                if d.get(k) is not None: d[k] = back(d[k], i)
    for i, S in (out.get('shva_heard') or {}).items():   # (these are frames; -1: none)
        for d in S:
            for k in ('f0', 'f1', 'g0', 'g1'):
                if d.get(k, -1) >= 0: d[k] = round(back(d[k] * out['take']['spf'], int(i)) / out['take']['spf'])
    out['take']['phones'] = phones
    return out

def twin_words(lp, words, sounds, twins, s2i, he_read, blank=0, least=5.0, rest=14.0):
    """(v7.2) the word a reader's memory slips in from a pasuk that is nearly this one (מצור of 60:11 for מבצר of 108:11).
       Each word's own score says little there: the two words share most of their sounds. So the whole line is asked twice
       - as written, and with the twin's words in that one place. words: the line's, sounds: what each is said like (a
       word only spelled otherwise is no other word); twins: [(its name, its words, their sounds)]
       -> [{'i', 'j': the line's words i..j-1, 'w': the twin's words there, 'at': the twin's name, 'gain': nats}], one a
          place, where the twin's words fit better by `least` and leave little unexplained: where any other word was said,
          most words fit it a little better than the line's own, so a stretch where anything may be said (heard_line) may
          gain no more than `rest` over them. Three readers: 131 readings of the twin, 100 names right and 2 nearly (without
          `rest` 27 wrong ones too); 150 times another word said there, 2 names; 362 right readings, none (LAB_NOTES §71)"""
    from difflib import SequenceMatcher
    ask = {}
    for name, tw, ts in twins:
        for op, i, j, a, b in SequenceMatcher(None, sounds, ts, autojunk=False).get_opcodes():
            if op == 'replace' and j - i <= 2 and b - a <= 2 and j - i < len(words): ask.setdefault((i, j, tuple(ts[a:b])), (name, tw[a:b]))
    if not ask: return []
    lp2, pw, space = line_tokens(lp, list(words) + [w for _, t in ask.values() for w in t], s2i, he_read); n = k = len(words); o = ctc_best(lp2, joined(pw[:n], space), blank); out = {}
    for (i, j, _), (name, t) in ask.items():
        toks = pw[k:k + len(t)]; k += len(t)
        if not all(toks) or toks == pw[i:j]: continue   # (the letter ear knows no vowels: nothing to tell them apart by)
        g = ctc_best(lp2, joined(pw[:i] + toks + pw[j:n], space), blank) - o
        if g >= max(least, out.get((i, j), {'gain': 0})['gain']): out[(i, j)] = {'i': i, 'j': j, 'w': ' '.join(str(w) for w in t), 'at': name, 'gain': round(g, 1)}
    H = heard_line(lp, words, s2i, he_read, blank) if out else None; best = []; out = {} if H is None else {k: d for k, d in out.items() if H['instead'][k][0] - d['gain'] <= rest}
    for d in sorted(out.values(), key=lambda d: -d['gain']):   # (two answers for one word: the better one. על השמינית read for על ידותון is told as השמינית of 12:1, not as אל הנחילות of 5:1 too)
        if all(d['j'] <= e['i'] or d['i'] >= e['j'] for e in best): best.append(d)
    return sorted(best, key=lambda d: d['i'])

def line_score(lp, words, s2i, he_read, blank=0, pairs=(('ע', 'א'), ('ח', 'כ'))):
    """the best-path log-probability of one line (words) on the head, per frame; None when the line has no letters"""
    lp2, per_word, space = line_tokens(lp, words, s2i, he_read, pairs)
    toks = joined(per_word, space)
    if not toks: return None
    return ctc_best(lp2, toks, blank) / lp2.shape[0]

def rival_evidence(lp, words, alts, s2i, he_read, blank=0):
    """does another line of the same text fit the audio better than the line that was picked? -> {'gain': nats per
       frame by which the best other line beats the written one (negative: the written line wins), 'best': its
       index in alts, 'n': how many were tried, 'gap' (v7.2): what it costs itself over the free path, a frame} or None
       when there is nothing to compare with. A wrong pick of a line
       shows as a large positive gain whoever is singing; a voice the head reads poorly does not (both lines suffer
       alike), which is what the free-path gap cannot tell apart."""
    orig = line_score(lp, words, s2i, he_read, blank)
    if orig is None: return None
    best = None
    for i, alt in enumerate(alts or []):
        if not alt or list(alt) == list(words): continue
        sc = line_score(lp, alt, s2i, he_read, blank)
        if sc is None: continue
        if best is None or sc > best[0]: best = (sc, i)
    if best is None: return None
    lp2, _, _ = line_tokens(lp, alts[best[1]], s2i, he_read)
    return {'gain': round(best[0] - orig, 4), 'best': best[1], 'n': len(alts), 'gap': round(float(lp2.max(1).mean()) - best[0], 4)}
