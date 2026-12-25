"""(v6.7) Where the singing really begins: the hazzan's line in his recording, and the take in its own. numpy only.

Two ways a word that WAS sung came out as "missing" or "couldn't hear", both at a line's edge:

1. THE HAZZAN'S LINE WAS CUT LATE. The site's line times are taps: a hand hears the line begin, and taps. The server cut
   his line exactly at the tap, so on about half the lines the beginning of his first word was cut off, and on one in five
   0.3 s of it or more, often the whole word (tools/LAB_NOTES.md §63). A student who sang that word was held against a
   hazzan who, as far as the server knew, had not. Now the server listens from up to BACK seconds before the tap and lays
   the line's words over the sound with the start left free (place): before the first word the sound may be anything, for
   the best symbol of each frame less a small toll, so what is left of the line before it need not be explained by this
   one. Two ears do it apart, the phone ear (consonants) and the letter head (letters), and his line is taken to begin
   earlier only where they put its first words' letters at the same moments (begin). Else the site's time stands.

2. THE TAKE ITSELF BEGINS (OR ENDS) IN THE MIDDLE OF THE SINGING: the person sang before the microphone was open, or
   tapped Stop on the last word. What is not in the recording cannot be called missing: take_edges says so, and the
   words of that edge that no ear heard are "couldn't hear" at most (words.rate_words)."""
import numpy as np

# ---------------------------------------------------------------- 1. the hazzan's line
BACK = 4.0     # seconds before the site's time that are listened to
TOLL = 0.03    # nats a frame for a frame that is not the line's: a tie-breaker, no more
SAME = 0.15    # seconds: the two ears put a letter at the same moment
FIRST = 0.6    # the share of the first two words' consonants on which they must
LINE = 0.5     # ... and of the whole line's
NEAR = 0.15    # his first letter begins this soon after the site's time, or before it: the cut takes from it, and is moved
ROOM = 0.5     # how far before his first letter the cut may fall (at the quietest moment there)
FAR, WORTH = 0.6, 20.0   # a cut moved by more than FAR seconds must be worth WORTH nats on the two ears together: a letter found alone, long before the line, is not its beginning
TAIL = 1.2     # ... and how far after his last one: the site's end of a line is the next line's tap, so a clip runs into the next line's first word
NEG = -1e30

def path(lp, best, toks, blank, start=None, toll=TOLL):
    """the best way through lp (T, V: log-probabilities) for the tokens, blank-interleaved, with anything allowed before
       it and after it: a frame outside the line costs its best symbol (best, (T,)) less the toll. start: the line is
       made to begin at that frame (the site's own cut). -> (score, the frame the line begins at, [(first frame, last + 1)] a token)"""
    T = lp.shape[0]; S = 2 * len(toks) + 1; ext = np.array([blank if s % 2 == 0 else toks[(s - 1) // 2] for s in range(S)])
    b = np.asarray(best, dtype=np.float64) - toll; F = np.concatenate([[0.0], np.cumsum(b)]); R = F[T] - F
    skip_ok = np.array([s > 1 and s % 2 == 1 and ext[s] != ext[s - 2] for s in range(S)]); E = lp[:, ext].astype(np.float64)
    prev = np.full(S, NEG); bp = np.zeros((T, S), dtype=np.int8); fin = (NEG, -1, -1); nn = np.array([NEG]); n2 = np.array([NEG, NEG])
    for t in range(T):
        if t:
            step = np.concatenate((nn, prev[:-1])); skip = np.where(skip_ok, np.concatenate((n2, prev[:-2])), NEG)
            cur = prev; c = np.zeros(S, dtype=np.int8); m = step > cur; cur = np.where(m, step, cur); c[m] = 1; m = skip > cur; cur = np.where(m, skip, cur); c[m] = 2
        else: cur = np.full(S, NEG); c = np.zeros(S, dtype=np.int8)
        if start is None or t == start:
            for s in (0, 1):
                if s < S and F[t] > cur[s]: cur = cur.copy(); cur[s] = F[t]; c[s] = 3   # the line begins here
        bp[t] = c; prev = np.where(cur > NEG / 2, cur + E[t], NEG)
        for s in ((S - 1, S - 2) if S > 1 else (0,)):
            v = prev[s] + R[t + 1]
            if v > fin[0]: fin = (v, t, s)
    score, t, s = fin
    if t < 0: return NEG, 0, [(-1, -1)] * len(toks)
    sp = [[-1, -1] for _ in toks]
    while True:
        if s % 2 == 1:
            k = (s - 1) // 2; sp[k][0] = t; sp[k][1] = max(sp[k][1], t + 1)
        c = bp[t, s]
        if c == 3: break
        s -= int(c); t -= 1
    return float(score), t, [tuple(x) for x in sp]

def place(lp, best, per_word, letters, blank, spf, space=None, start=None):
    """per_word: the tokens of each word; letters: which letter of the word each is (the same shape); space: the token
       between two words, if the ear has one -> {'from': where the line begins (s), 'score', 'at': {(word, letter): (s, s)}}, or None"""
    toks, own = [], []
    for i, t in enumerate(per_word):
        toks += list(t); own += [(i, k) for k in letters[i]]
        if space is not None and i + 1 < len(per_word): toks.append(space); own.append(None)
    if not any(own) or lp.shape[0] < 2: return None
    score, t0, sp = path(lp, best, toks, blank, None if start is None else int(round(start / spf)))
    return {'from': t0 * spf, 'score': score, 'at': {o: (a * spf, b * spf) for o, (a, b) in zip(own, sp) if o is not None and a >= 0}}

def begin(ph, hd):
    """the two ears' places for one line (place) -> {'on': where its first letter begins (s, the letter head's), 'last':
       where its last letter ends, 'first', 'line', 'end': the shares of consonants on which the ears agree (of the first two
       words, the line, the last two), 'ok': enough of them to say where it begins, 'okend': and where it ends}"""
    if not ph or not hd or not hd['at']: return None
    com = sorted(set(ph['at']) & set(hd['at']))
    if not com: return None
    near = {q: abs(ph['at'][q][0] - hd['at'][q][0]) <= SAME for q in com}
    W = sorted({q[0] for q in com}); share = lambda two: (lambda f: sum(f) / len(f))([near[q] for q in com if q[0] in two])
    first, line, end = share(W[:2]), sum(near.values()) / len(near), share(W[-2:])
    return {'on': min(a for a, _ in hd['at'].values()), 'last': max(b for _, b in hd['at'].values()), 'first': round(first, 3), 'line': round(line, 3), 'end': round(end, 3),
            'ok': first >= FIRST and line >= LINE, 'okend': end >= FIRST and line >= LINE}

def span(ears, x, sr, t0, t1):
    """where a line is cut in x, a sound that holds it with room before it and runs on past its end. t0, t1: the site's times,
       in seconds of x; ears: the phone ear's and the letter head's arguments for place(). -> what begin() says, with 'a', 'b':
       the cut. They are t0 and t1 unless both ears agree on something better: a begins earlier when his first letter does
       (or is within NEAR of t0: a cut there takes from it), b ends earlier when his last letter does"""
    P = [place(**e) for e in ears]; b = begin(*P); cut = {'a': t0, 'b': t1}
    if not b: return cut
    cut.update({k: b[k] for k in ('on', 'last', 'first', 'line', 'end', 'ok', 'okend')})
    if not b['ok']: return cut
    a = min(t0, cut_before(x, sr, b['on'])) if b['on'] <= t0 + NEAR else t0
    if t0 - a > FAR:
        cut['gain'] = round(sum(p['score'] - place(**{**e, 'start': t0})['score'] for p, e in zip(P, ears)), 1)
        if cut['gain'] < WORTH: return cut
    e = min(t1, cut_after(x, sr, b['last'], t1)) if b['okend'] else t1
    if e - a >= 1.0: cut['a'], cut['b'] = a, e   # (nothing sung is shorter than that)
    return cut

def quietest(x, sr, a, b, win=.06, hop=.01):
    """the middle of the quietest `win` seconds of x between a and b (s)"""
    w, h = int(win * sr), max(1, int(hop * sr)); i0, i1 = max(0, int(a * sr)), min(len(x), int(b * sr))
    if i1 - i0 <= w: return max(0.0, a)
    c = np.concatenate([[0.0], np.cumsum(np.asarray(x[i0:i1], dtype=np.float64) ** 2)]); s = np.arange(0, i1 - i0 - w + 1, h)
    return (i0 + int(s[int(np.argmin(c[s + w] - c[s]))]) + w // 2) / sr

def cut_before(x, sr, on, floor=0.0):
    """where to cut before a first letter that begins at `on` (s): the quietest moment of the half second before it"""
    a = max(floor, on - ROOM)
    return quietest(x, sr, a, max(a, on - .02)) if on - a > .1 else max(floor, on - .05)

def cut_after(x, sr, last, end):
    """where to cut after a last letter that ends at `last` (s), not past `end`: the quietest moment of the TAIL seconds after it"""
    a, b = last + .1, min(end, last + TAIL)
    return quietest(x, sr, a, b) if b - a > .1 else max(last, min(end, b))

def events(lyrics):
    """the site's sync events by recording: {file: [(second, line)]}, each in order ("t,k;t,k;...": tenths of a second and
       the line's index, -1 where no line is sung)"""
    by = {}
    for s in ((lyrics or {}).get('s') or {}).values():
        for f, ev in (s.get('t') if isinstance(s.get('t'), dict) else {}).items():
            for q in str(ev).split(';'):
                try: t, k = q.split(','); by.setdefault(f, []).append((int(t) / 10, int(k)))
                except ValueError: pass
    return {f: sorted(v) for f, v in by.items()}

def page_ref(R):
    """his line's analysis as a page reads it: a word's times count from the site's time of the line (the page plays
       LINE.t0 + word.t0), so where the line was cut earlier ('from' before 't0') they are moved back by that much — his
       first word can begin under 0. What is not moved comes back as it was"""
    d = round((R.get('t0') or 0) - R.get('from', R.get('t0') or 0), 3)
    if d <= 0: return R
    mv = lambda o: {**o, **{k: round(o[k] - d, 3) for k in ('t0', 't1', 't') if isinstance(o.get(k), (int, float))}}
    W = [{**mv(w), **{k: [mv(o) for o in w[k]] for k in ('cons', 'vow', 'throat') if isinstance(w.get(k), list)}} for w in R['words']]
    return {**R, 'words': W, **({'phones': [mv(o) for o in R['phones']]} if isinstance(R.get('phones'), list) else {})}

# ---------------------------------------------------------------- 2. the take
UNDER = 18.0   # dB under the take's own singing: from there up it is singing
HOT = 0.16     # seconds: the singing is there this soon after the start (or this late before the end). A phone's own first
               # 50 ms are empty (its encoder's), and nobody who waits for "Sing now" is this quick
OVER = 5.0     # dB: and it stands this far over the take's own quiet (else what is heard there is the room's noise)

def take_edges(x, sr):
    """does the take begin, or end, in the middle of the singing? 20 ms frames; the singing's level is their 90th
       percentile, the take's own quiet their 5th; three in a row within UNDER dB of the singing are singing -> {'lead':
       seconds before the singing, 'tail': after it, 'hot': 'start' | 'end' | 'both' | None}; None for a take under half a second"""
    f = int(sr * .02); n = len(x) // f
    if n < 25: return None
    d = 10 * np.log10((np.asarray(x[:n * f], dtype=np.float64).reshape(n, f) ** 2).mean(1) + 1e-10); quiet = np.percentile(d, 5)
    on = d >= np.percentile(d, 90) - UNDER; run = np.nonzero(on[:-2] & on[1:-1] & on[2:])[0]
    if not len(run): return None
    i, j = int(run[0]), int(run[-1] + 3); lead, tail = i * .02, (n - j) * .02
    a = lead < HOT and float(np.median(d[i:i + 8])) >= quiet + OVER; b = tail < HOT and float(np.median(d[max(0, j - 8):j])) >= quiet + OVER
    return {'lead': round(lead, 2), 'tail': round(tail, 2), 'hot': 'both' if a and b else 'start' if a else 'end' if b else None}
