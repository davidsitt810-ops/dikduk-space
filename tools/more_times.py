"""Times for the recordings that nobody tapped, for the sing-along on the sites (v7.2; LAB_NOTES §72).

    python tools/more_times.py <folder of the recordings> [--out more_times.json] [--device mps] [--half] [--only 110,285] [--again 30] [--arabic] [--words words-2.json,words-3.json]

ear_times.py does the recordings that have taps on the site. This one does the others of the same pizmonim (110 has ten recordings, and one of them had times): the site's words (DK_LYRICS, DK_NIKUD), its list of
recordings (DK_DATA), and every recording that is in the folder, by its name or by its name and ".opus". It changes nothing: it reads the folder and writes two files of its own, --out and the same name with .tsv.

The recordings that sing the pizmon come first, then the prayers sung to its tune (many of them begin with the pizmon itself), by their labels; songs in Arabic are passed over (--arabic: not). Whether the pizmon's words
are really sung is for the ear to say, and not for the label: judge(). First of all it hears --again recordings that have the ear's times already (site_times.json): if it does not find them again, or if it takes them for another
pizmon too when it is given that one's words, it stops there and writes nothing.

In some recordings that begin with a voice the ear writes nothing for the first words. Where a recording does not begin with the pizmon's first word, its beginning is heard a second time (woken()), and that is kept when more of it is found. So the recordings that have
times already and lack their beginning come first of all: such a one stands in --out too, with the mark of its taps in "m", when its beginning is better now and its other lines are found where they were. Nothing but the beginning is new in it (front()).

--words: more pizmonim, whose words have no vowels ({"pizmonim": [{"number", "lines"}]}, as the site's repository has them). They are looked for by their strong letters alone: bare(), thin(), begins(). The same first recordings are tried that way too, and when that does not hold, only these are left out.

It can be stopped and started again: what stands in --out is not heard twice, unless it could not be read, or the pizmon's words or the ear have changed since. (--out with .lock at its end: so that two runs never write to one file.)

--out: {"v": 1, "made", "ear", "lines": {pid: [how many lines the words had, their mark]}, "s": {pid: {recording: {"m": null, "t", "w"}}}, "of": {pid: {recording: [what was made of it, numbers ...]}}}.
"s" is what site_times.json has (ear_times.py), and mostly nobody's mark in "m": there were no taps to stand beside."""
import argparse, bisect, fcntl, gzip, hashlib, json, os, re, shutil, sys, time, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import numpy as np, linesync as LS, eartimes as ET, autosync as AS, pznikud as PZ, sungear as SE
from nikud import parse_verse, clean_verse
from sing import _written

LINES, SOME, MOST = 3, .15, .6   # judge(): so many different lines (or all, where there are fewer) and this share of the letters that the ear wrote: he sings the words; from the third number on he sings little else, and one line fewer will do
LONGEST = 45 * 60                # seconds: a longer recording is not one pizmon
SAME, ENOUGH = 3, .8             # --again: a line is where it was within so many tenths of a second; and this share of them has to be
WRONG = .1                       # --again: more than this share of them taken with another pizmon's words: then judge() does not hold for singing (it was made on Tehillim)
ALONE, MISSED = 15, 2            # beside(): seconds; and so many words of a whole line may be missing
CLEAR = 2.0, 1.0                 # clear(): a line that is found at so many nats a unit, whole or a piece (linesync.SURE is 3.0 and 1.5). In a loud hall 15 in 200 other pizmonim had three lines at those, and none at these
NEAR, RIGHT = 10, .9             # --again, by the strong letters alone: of the lines found so this share has to stand where the line is known to be, within so many tenths
HELD = 150                       # spell(): so many frames away from the strong letter beside it a sound may stand, over a break (3 s: a syllable that is held)
LONG = 72                        # follow(): units
EARLY = 12                       # early(): seconds between a line's first word and its second one
FEW = 3                          # bare(): a line without vowels that has fewer strong letters is found where nobody sings it (one letter: 12 of 73 times, two: 1, three to nine: 1 of 511; §72)
STRONG = 'בגדזחטכלמנסעפצקרת'; LIKE = {**dict(zip('ךםןףץ', 'כמנפצ')), 'ש': 'ס'}; SOFTER = 'אהוי'   # (the vowels do not say themselves whether an alef, he, vav or yod is a letter, or a shin a sin)
ARABIC = re.compile(r'\barab|turkish|instrumental', re.I)
PRAYER = re.compile(r"qadd?ish|kadd?ish|nishmat|sha[vw]'?e?at|aniyim|\bse?me?c?h?h?im\b|mimi[tsz]*r|mimis|hahoda|n[aq]+dish|nakdish|[qk]edo?u?sha|\bkete?r\b|kether|hall?eluya|re?a?'?u? *banim|befi yesh|hashem mele[ck]h|l[ae]*el barukh|odekha|[ :-](sa|eh|hm|by|lb)\b", re.I)

def kind(label, file):
    """by its label: 'pizmon', 'prayer' (sung to the pizmon's tune, in a hazzan's short names too: "I Cabasso- SA"), or 'arabic'. Only for the order of the work"""
    return 'arabic' if ARABIC.search(label) or file.startswith('http') else 'prayer' if PRAYER.search(label) else 'pizmon'

def follow(lp, V):
    """linesync.track, as it is for the 1,121 recordings. Only where a text has lines longer than LONG, its premium for the next line (NEXT for each of that line's units) is held at what a piece of a line costs: it would pay for two words of such a line,
    and the walk went round and round in pieces (four recordings of three prayers and of pizmon 18, with paragraphs for lines, in made-up sound; §72). Not for the others: in the mixed recordings of §72 it was no better there, and 16 first lines began too early instead of 11"""
    y = [y for y, _ in V]; n = max(map(len, y), default=0)
    return LS.track(lp, y, [w for _, w in V], nxt=LS.PART / n if n > LONG else LS.NEXT)

def plain(line): return re.sub('[^א-ת ]', '', line).split()

def named(w): return re.sub('^([ושכלבמ]{0,2})(יי|יהוה)$', r'\1אדני', w)   # a word as it is said

def bare(line):
    """a line without vowels -> (units, words), as sungear.units_of: its strong letters, a space between words; ([], []) when it has fewer than FEW"""
    y, W = [], []
    for i, w in enumerate(plain(line)):
        if i: y.append(1)
        a = len(y); y += [2 + STRONG.index(LIKE.get(c, c)) for c in named(w) if LIKE.get(c, c) in STRONG]; W.append((a, len(y)))
    return (y, W) if sum(b - a for a, b in W) >= FEW else ([], [])

def thin(lp, sym):
    """the ear's writing for bare(): the strong letters, the space, and one blank for everything else"""
    p = np.exp(np.asarray(lp, dtype=np.float32)); q = np.zeros((len(p), 2 + len(STRONG)), np.float32)
    for i, c in enumerate(sym): c = LIKE.get(c, c); q[:, 1 if c == ' ' else 2 + STRONG.index(c) if c in STRONG else 0] += p[:, i]
    return np.log(np.maximum(q, 1e-9))

def spell(S, W, gap, lo, hi):
    """Between two strong letters that were heard, at the frames lo and hi: what the ear wrote there, S [(first frame, last, sign)], and what the words have there, W: [the end of the word before, the words that have no strong letter ..., the beginning of
    the next word], each only its alef, he, vav and yod. -> for each of W the frames of its first sound and of its last one, or None. The cheapest way to read the one as the other, at what the ear does in 51 perakim (nats): it leaves out one first letter
    in eight and the space before one word in three, and one word in thirty has a space inside, one in fifty such a letter too many. gap: from this word on after a break (another line, or a word that was not heard): what stands there belongs to nobody,
    and nothing is looked for further than HELD away from the two letters. None: no break"""
    L = []   # each letter: (its word, the signs that may stand for it, whether it is the first of a word, what it costs when it is not written)
    for w, x in enumerate(W):
        for i, c in enumerate(x): first = w > 0 and i == 0; mute = not first and c in 'אה' and i == len(x) - 1 and w < len(W) - 1; L.append((w, c + ('' if mute else (FIRST if first else INSIDE)[c]), first, 2.1 if first else 0 if mute else SILENT[c]))
    if gap is not None: S = [x for x in S if x[0] <= lo + HELD or x[0] >= hi - HELD]
    m = len(L); best = [(0.0, ())] + [None] * m; free = [gap is not None and (j == m or L[j][0] >= gap) and (j == 0 or L[j - 1][0] < gap) for j in range(m + 1)]   # best: after so many signs, for so many letters: (cost, which sign is which letter); free: where the break may stand
    near = lambda w, f: gap is None or (f <= lo + HELD if w < gap else f >= hi - HELD); less = lambda a, b: a if b is None or a[0] < b[0] else b
    for i in range(-1, len(S)):
        if i >= 0:
            (f, _, c), old, best = S[i], best, [None] * (m + 1); vowel = c in 'AEIOU'
            for j, x in enumerate(old):
                if x is None: continue
                best[j] = less((x[0] + (.1 if vowel else (0 if free[j] or j == m or L[j][2] else 3.4) if c == ' ' else .8 if free[j] else 4), x[1]), best[j])   # it is no letter of these words
                if j < m and c in L[j][1] and near(L[j][0], f):   # (of two that are as good, the one beside the strong letter)
                    best[j + 1] = less((x[0] + .8 * (L[j][2] and not (i and S[i - 1][2] == ' ')) + (1e-4 if L[j][0] < (gap or 1) else -1e-4) * min(i, 99), x[1] + ((i, j),)), best[j + 1])
        for j in range(m):
            if best[j]: best[j + 1] = less((best[j][0] + L[j][3], best[j][1]), best[j + 1])
    out = [None] * len(W)
    for i, j in best[m][1]: w = L[j][0]; out[w] = (out[w][0] if out[w] else S[i][0], S[i][1])
    return out
SILENT = {'א': .3, 'ה': 2, 'ו': 1, 'י': 1}; INSIDE = {'א': 'AEIOU', 'ה': 'AEO', 'ו': 'UO', 'י': 'IE'}; FIRST = {'א': 'AEIOU', 'ה': '', 'ו': 'U', 'י': 'I'}   # spell(): what a letter inside a word costs when it is not written (a last alef or he: nothing); the vowels that may stand for it

def begins(lp, sym, R, V, T):
    """the lines that were found by their strong letters, R; T: each line's words -> the lines with 'w': for each word its first and its last frame, or None. A word may begin before its first strong letter and end after its last one, and some have none
    at all (יה, הוא: one word in 35): those sounds are in the ear's own writing too, spell()"""
    g = lp.argmax(1); turn = np.flatnonzero(g[1:] != g[:-1]); on = _written(lp); S = [(int(f), int(l), sym[g[f]]) for f, l in zip(on, np.append(turn, len(g) - 1)[np.searchsorted(turn, on)])]; F = [x[0] for x in S]
    out = [{**r, 'w': [None] * len(T[r['k']])} for r in R]; last = None; wait = []; gap = 1   # last: the last strong word that was heard (line, word); wait: the words without a strong letter since then; gap: from this one of them on after a break
    word = lambda q: named(T[R[q[0]]['k']][q[1]]); end = lambda q, n: re.split(f'[^{SOFTER}]', word(q))[n] if q else ''
    def close(now, hi):
        """the stretch between two strong words that were heard, up to the frame hi"""
        lo = out[last[0]]['w'][last[1]][1] if last else -1; q = spell(S[bisect.bisect_right(F, lo):bisect.bisect_left(F, hi)], [end(last, -1)] + [word(x) for x in wait] + [end(now, 0)], gap, lo, hi)
        if q[0]: out[last[0]]['w'][last[1]] = (out[last[0]]['w'][last[1]][0], q[0][1])
        for (i, j), x in zip(wait, q[1:]): out[i]['w'][j] = x
        return q[-1]
    for i, r in enumerate(R):
        W = V[r['k']][1]; U = [[x for x in r['u'][a:b] if x] for a, b in W]; hard = [j for j, (a, b) in enumerate(W) if b > a]; gap = 1 + len(wait) if gap is None else gap; mine = []
        for j, u in enumerate(U):
            if j not in hard:   # it may be sung if the strong word before it or the one after it is; if both are, it is
                x = [h for h in hard if h < j][-1:], [h for h in hard if h > j][:1]
                if any(U[h] for h in x[0] + x[1]): wait.append((i, j)); mine += [(j, bool(x[0]))] * all(U[h] for h in x[0] + x[1])
            elif not u: gap = 1 + len(wait) if gap is None else gap
            else: x = close((i, j), u[0][0]); out[i]['w'][j] = (x[0] if x else u[0][0], u[-1][1]); last = (i, j); wait = []; gap = None
        out[i]['mine'] = mine
    gap = 1 + len(wait) if gap is None else gap; close(None, len(lp))
    for r in out:   # sung, and the ear wrote nothing for it: it begins where the word before it ends, or with the word after it
        w = r['w']
        for j, after in r.pop('mine'):
            if not w[j]: x = next(q[1] for q in w[:j][::-1] if q) if after else next(q[0] for q in w[j:] if q); w[j] = (x, x)
    return out

def loose(lp, sym, lines):
    """a recording's log-probs and a pizmon's lines without vowels -> what judge() and entry() take: the writing, the lines that were found, V and T"""
    V = [bare(s) for s in lines]; T = [plain(s) for s in lines]; t = thin(lp, sym); R = [r for r in follow(t, V) if clear(r, V)]
    return t, begins(lp, sym, R, V, T), V, T

def work(S, N, D, X=()):
    """the site's lyrics.json ('s'), nikud.json (pznikud.Lines) and data.json, the pizmonim whose words have no vowels -> [(pizmon, recording, label, kind)] that have words and no times, in the order of the work"""
    broken = {(str(h[0]), h[3]) for h in D.get('hid') or []}; J = []
    for p in D['p']:
        pid = str(p['i']); s = S.get(pid) or {}
        if pid not in X and (not s or pid.startswith('t') or not N.s.get(pid)): continue
        J += [(pid, r[2], r[1] or '', kind(r[1] or '', r[2])) for r in p.get('r') or [] if r[2] not in (s.get('t') or {}) and (pid, r[2]) not in broken]
    J = sorted(set(J), key=lambda j: (('pizmon', 'prayer', 'arabic').index(j[3]), number(j[0]), j[1], j[2])); had = set()
    return [j for j in J if not (j[:2] in had or had.add(j[:2]))]   # (a few stand there twice, under two labels)

def number(pid): return (0, float(pid), '') if re.fullmatch(r'\d+(\.\d+)?', pid) else (1, 0.0, pid)

def places(folder):
    """-> where(recording): its place in the folder, or None. By its exact name: a Mac opens 'Hadesh Sesoni.mp3' (68) also when it is asked for 'hadesh sesoni.mp3' (77)"""
    form = lambda f: unicodedata.normalize('NFC', f); here = {form(f): os.path.join(folder, f) for f in os.listdir(folder)}
    return lambda f: next((here[q] for q in (form(f), form(f) + '.opus') if q in here and os.path.isfile(here[q])), None)

def whole(r, V):
    """from its beginning to its end, and at the most MISSED words of it that nobody heard. (A beginning and an end that the walk has joined into one line are a piece: the one line of 120 was found so in other words)"""
    return r['whole'] and sum(b > a and not any(r['u'][a:b]) for a, b in V[r['k']][1]) <= MISSED

def clear(r, V): return r['cost'] <= CLEAR[not whole(r, V)]

def beside(R, V):
    """linesync.track's lines that the ear is sure of, without the scraps: a piece of a line (only its beginning, or its end), or a line that is not clear(), that no line stands beside in the pizmon's own order (the one before it, the one after it, or itself), ALONE seconds away at the most.
    Where he sings something else, two or three words of it are easily taken for such a piece. In the mixed recordings of §72 that were 9 of the 14 pieces that lit up wrongly, and none of the 262 lines that were right.
    V: the lines' (units, words)"""
    U = [tuple(y) for y, _ in V]; L = [k for k, y in enumerate(U) if y]; at = {k: j for j, k in enumerate(L)}
    S = [r for r in R if LS.sure(r) and (whole(r, V) or r['cost'] <= LS.SURE_PART)]; next_ = lambda i: U[L[at[i] + 1]] if at[i] + 1 < len(L) else None; last = lambda j: U[L[at[j] - 1]] if at[j] else None
    then = lambda a, b: U[a['k']] in (U[b['k']], last(b['k'])) or next_(a['k']) == U[b['k']]; gap = lambda a, b: (b['at'][0] - a['at'][1]) * LS.SPF
    return [r for i, r in enumerate(S) if whole(r, V) and clear(r, V) or any(then(q, r) for q in S[:i] if gap(q, r) <= ALONE) or any(then(r, q) for q in S[i + 1:] if gap(r, q) <= ALONE)]

def copies(K, U):
    """which of several lines with the very same words lights up. The ear cannot hear that; where two are as good the walk takes the first, and the page would go back to its top for a refrain that is written out again right there (110: line 3 for line 17).
    K: the lines in the order they were sung -> as many lines, the way through the page with the fewest and the shortest jumps: the next line costs nothing, the same one again .3, any other 1 and .05 for every line between it and the next one; where two ways are as good, the walk's own.
    In the 1,121 recordings that have taps it moves 63 lines, 42 of them by five lines or more; where a tap can tell, it is right in 23 and in 4 the tap had the walk's own copy (§72)"""
    same = {}; best = {-1: (0.0, ())}; cost = lambda j, k: 0 if k == j + 1 else .3 if k == j else 1 + .05 * abs(k - j - 1)
    for i, y in enumerate(U): same.setdefault(tuple(y), []).append(i)
    for k in K: best = {q: min((c + cost(j, q) + (q != k) * 1e-6, w + (q,)) for j, (c, w) in best.items()) for q in same[tuple(U[k])]}
    return list(min(best.values())[1])

def judge(lp, R, V):
    """lp: the ear's writing of a recording, R: linesync.track's lines, V: the pizmon's lines (units, words) -> ('taken' | 'in part' | 'other words' | 'nothing heard', the lines that are sure, how many different ones that are clear(), of how many, the share).
    The share: of all the letters that the ear wrote, those that stand inside a line it is sure of. Whole perakim of Tehillim (§72): thirty with their own words .987 to 1.0 and every line; with other words, 210 tries, .00 to .041 and one line at the most"""
    U = [y for y, _ in V]; good = beside(R, V); w = _written(lp); on = np.zeros(len(lp), bool)
    for r in good: on[r['at'][0]:r['at'][1] + 1] = True
    kinds = len({tuple(U[r['k']]) for r in good if clear(r, V)}); of = len({tuple(y) for y in U if len(y)}); share = float(on[w].mean()) if len(w) else 0.0
    v = 'nothing heard' if len(w) < SE_LEAST else 'other words' if not good or kinds < min(LINES - (share >= MOST), of) or share < SOME else 'in part' if share < MOST else 'taken'
    return v, len(good), kinds, of, round(share, 3)
SE_LEAST = 10   # letters

def entry(R, V, dur, T=None):
    """-> what the sites take (site_times.json): every line each time it is sung, and when each of its words begins. T (words without vowels): each line's words; R is from begins()"""
    R = beside(R, V)
    if T: R = [{**r, 'u': [x and (x[n],) * 2 for x in r['w'] for n in (0, 1)]} for r in R]; V = [([0] * 2 * len(t), [(2 * j, 2 * j + 2) for j in range(len(t))]) for t in T]   # (as if a word were two letters, its first sound and its last)
    q = AS.laid(R, V, dur); k = iter(copies([l['k'] for l in q['lines']], T or [y for y, _ in V])); c = [x.split(',') for x in q['t'].split(';') if x]
    return {'m': None, 't': ';'.join(f"{t},{j if j == '-1' else next(k)}" for t, j in c), 'w': [[round(10 * z[0]) if z else None for z in l['words']] for l in q['lines']]}

def odd(e, V):
    """what the sites could not read in an entry, or None: times that do not go forward, a line that does not exist, words that are not the line's"""
    c = [tuple(map(int, x.split(','))) for x in e['t'].split(';') if x]; w = iter(e['w'])
    if not c or c[0][1] < 0 or c[-1][1] != -1: return 'it does not begin with a line and end with none'
    if any(b <= a for (a, _), (b, _) in zip(c, c[1:])): return 'its times do not go forward'
    if sum(k >= 0 for _, k in c) != len(e['w']): return 'its lines and its words are not as many'
    for a, k in c:
        if k < 0: continue
        z = next(w); t = [x for x in z if x is not None]
        if k >= len(V) or len(z) != len(V[k][1]) or not t or t != sorted(t) or t[0] < a: return f'the words of line {k}'
    return None

def early(e):
    """the lines of an entry that somebody should listen to -> [(line, tenths at which it begins, tenths at which its second word does)]: the first word stands more than EARLY seconds, and three usual steps, before the second.
    In the recordings that have taps the tap stood beside the second word in 13 such places and between the two in 10 (the ear had taken an earlier sound for the first word), and beside the first in 8 (§72)"""
    w = iter(e['w']); out = []
    for k in (int(x.split(',')[1]) for x in e['t'].split(';') if x):
        if k < 0: continue
        t = [x for x in next(w) if x is not None]; step = sorted(b - a for a, b in zip(t[1:], t[2:])) or [0]
        if len(t) > 1 and t[1] - t[0] > max(10 * EARLY, 3 * step[len(step) // 2]): out.append((k, t[0], t[1]))
    return out

def head(e):
    """an entry -> (the line it begins with, how many of that line's first words have no time); (0, 0): it begins as the pizmon does"""
    return int(e['t'].split(';')[0].split(',')[1]), next((i for i, x in enumerate((e['w'] or [()])[0]) if x is not None), 0)

def sooner(e, o):
    """e begins nearer to the pizmon's first word than o does, and earlier (not the same sound in another copy of a refrain, and not a scrap that is gone)"""
    return head(e) < head(o) and int(e['t'].split(',')[0]) <= int(o['t'].split(',')[0]) - SAME

def front(e, o):
    """o, with the beginning that e has, when that is sooner(); None when it is not. Everything from o's second line on stays as it was, to the letter (from its first line on, where only the lines before it were missing), and e must have that line in the same place.
    And no line is lost: where e has nobody singing at the place of o's first line, that one stays too"""
    def cues(x): w = iter(x['w']); return [(t, k, next(w) if k >= 0 else None) for t, k in (map(int, c.split(',')) for c in x['t'].split(';') if c)]
    A, B = cues(e), cues(o); at = [j for j, c in enumerate(B) if c[1] >= 0] + [len(B)]; lacks = head(o)[1] > 0; out = None
    for j in at[lacks:2]:
        i = len(A) if j == len(B) else next((i for i, c in enumerate(A) if c[1] == B[j][1] and abs(c[0] - B[j][0]) <= SAME), None)
        if not i or j < len(B) and A[i - 1][0] >= B[j][0]: continue
        q = [c for c in A[:i] if c[1] >= 0][-1]; t = B[at[0]][0]   # e's last line before that place; where o's first one begins
        stays = j > at[0] and max(x for x in q[2] if x is not None) < t and not (q[1] == B[at[0]][1] and (lacks or t - q[0] <= 20))   # (the very line, found whole now, or a little earlier: not twice)
        out = [c for c in A[:i] if c[0] < t] + B[at[0]:] if stays else A[:i] + B[j:]; break
    out = out and {'m': o['m'], 't': ';'.join(f'{t},{k}' for t, k, _ in out), 'w': [w for _, k, w in out if k >= 0]}
    return out if out and sooner(out, o) else None

def woken(ear, x, lp):
    """a recording and what the ear wrote of it -> the same, its beginning heard once more behind two seconds of the recording's own sound and a short pause. In some recordings that begin with a voice the ear writes nothing for the first words: in 15 of 48 perakim
    the first line lacked some of them, and in none after this. Not for every recording: where a reader says the perek's number first, one line in 48 became worse (§72)"""
    before = np.concatenate([x[4 * 16000:6 * 16000], np.zeros(4800, np.float32)]); before = before[len(before) % 320:]; _, j, _, v = LS.windows(len(x))[0]; new = np.asarray(ear(np.concatenate([before, x[:j]])))[len(before) // 320:]
    return new if v is None else np.concatenate([new[:v], lp[v:]])

def again(old, new, within=SAME):
    """two strings of the site's format -> (lines of the first that the second has too, so many tenths away at the most; the lines of the first)"""
    a, b = ([tuple(map(int, x.split(','))) for x in t.split(';') if x and not x.endswith(',-1')] for t in (old, new))
    return sum(any(k == j and abs(s - t) <= within for s, j in b) for t, k in a), len(a)

def write(path, O):
    """both files, each at once: a run that is stopped leaves the last ones whole"""
    with open(path + '.part', 'w', encoding='utf-8') as f: json.dump(O, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(path + '.part', path); tsv = os.path.splitext(path)[0] + '.tsv'
    with open(tsv + '.part', 'w', encoding='utf-8') as f:
        f.write('pizmon\trecording\tlabel\tby its label\tverdict\tseconds\tlines sung\tdifferent lines, clearly heard\tof\tshare of what is sung\tlisten: does the line begin here, or at the second time?\n'); ms = lambda t: f'{t // 600}:{t % 600 / 10:04.1f}'
        for p in sorted(O['of'], key=number):
            for r, v in sorted(O['of'][p].items()): f.write('\t'.join(str(x).replace('\t', ' ').replace('\n', ' ') for x in (p, r, v[1], v[2], v[0], *v[3:], '; '.join(f'line {k + 1}: {ms(x)} or {ms(y)}' for k, x, y in early(O['s'].get(p, {}).get(r) or {'t': '', 'w': []})))) + '\n')
    os.replace(tsv + '.part', tsv)

def main(argv=None, sym=None, hear=None):
    """sym, hear(path) -> log-probs: for the test, which has no model"""
    A = argparse.ArgumentParser(); A.add_argument('folder'); A.add_argument('--out', default='more_times.json'); A.add_argument('--device', default='cpu'); A.add_argument('--half', action='store_true'); A.add_argument('--only'); A.add_argument('--again', type=int, default=30); A.add_argument('--arabic', action='store_true'); A.add_argument('--words')
    a = A.parse_args(argv); t0 = time.time(); un = lambda b: json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b); folder = os.path.expanduser(a.folder); a.out = os.path.expanduser(a.out)
    if not os.path.isdir(folder): raise SystemExit(f'no such folder: {folder}')
    if not os.path.isdir(os.path.dirname(os.path.abspath(a.out))): raise SystemExit(f'no such folder: {os.path.dirname(os.path.abspath(a.out))}')
    if a.out.endswith('.tsv'): raise SystemExit('--out has to end in something else than .tsv: that is the list for people, beside it')
    if hear is None and not shutil.which('ffmpeg'): raise SystemExit('ffmpeg is not here (on a Mac: brew install ffmpeg), and nothing can be read without it')
    S = un(AS.fetch(os.environ.get('DK_LYRICS') or AS.SITE + 'lyrics.json'))['s']; N = PZ.Lines(AS.fetch(os.environ.get('DK_NIKUD') or AS.SITE + 'nikud.json')); D = un(AS.fetch(os.environ.get('DK_DATA') or AS.SITE + 'data.json')); only = {x.strip() for x in a.only.split(',')} if a.only else None; X = {}
    for f in (a.words or '').split(','):
        if f.strip():
            with open(os.path.expanduser(f.strip()), 'rb') as g: X.update({str(p['number']): p['lines'] for p in un(g.read())['pizmonim'] if not N.s.get(str(p['number']))})
    where = places(folder); ear_pt = os.path.join(os.path.dirname(HERE), 'sung_ear.pt'); tag = hashlib.sha256(open(ear_pt, 'rb').read()).hexdigest()[:12]
    if sym is None: import torch; sym = torch.load(ear_pt, map_location='cpu', weights_only=False)['sym']
    s2i = {q: i for i, q in enumerate(sym)}; ear = []
    def heard(path, lp=None):
        """lp: what the ear wrote of it, for woken()"""
        if hear: return hear(path) if lp is None else hear(path, lp)
        x = AS.sound(path)
        if len(x) > LONGEST * 16000: raise ValueError(f'{len(x) / 960000:.0f} minutes long')
        if not ear: ear.append(SE.Alone(device=a.device, half=a.half))
        return LS.hear(ear[0], x) if lp is None else woken(ear[0], x, lp)
    def walk(lp, p, lines=None):
        """lines: to be found by their strong letters alone, as those of --words always are"""
        if lines or p in X: t, R, V, T = loose(lp, sym, lines or X[p])
        else: V = [SE.units_of(parse_verse(clean_verse(s)), s2i) if s else ([], []) for s in (N.line(p, k) for k in range(len(N.s[p])))]; t = lp; T = None; R = follow(lp, V)
        return judge(t, R, V), R, V, T
    def timed(path, p):
        """-> judge()'s answer, the recording's length, its entry or None, what the sites could not read in it"""
        lp = heard(path); dur = len(lp) * LS.SPF; out = None
        while True:
            v, R, V, T = walk(lp, p); e = entry(R, V, dur, T) if v[0] in ('taken', 'in part') else None; bad = e and odd(e, V)
            if out: e = front(e, out[2]) if e and not bad else None; return (v, dur, e, None) if e and not odd(e, V) else out
            out = v, dur, e, bad
            if not e or bad or head(e) == (0, 0): return out
            try: lp = heard(path, lp)   # it does not begin with the pizmon's first word: perhaps the ear was not awake yet
            except (Exception, SystemExit): return out
    J = [j for j in work(S, N, D, X) if (not only or j[0] in only) and (a.arabic or j[3] != 'arabic')]; here = [j for j in J if where(j[1])]
    print(f'{len(S)} pizmonim have words' + (f', and {len(X)} more have words without vowels' if X else '') + f'; {len(J)} of their recordings have no times ({sum(j[3] == "prayer" for j in J)} of them are prayers, by their labels); {len(here)} are in the folder', flush=True)
    for x in sorted((only or set()) - {j[0] for j in J}, key=number): print(f'  (--only: {x} has no words here, or no recording without times)')
    lock = open(a.out + '.lock', 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: raise SystemExit(f'it is running already, and writes to {a.out}')
    O = {'v': 1, 'made': 'tools/more_times.py', 'ear': tag, 'lines': {}, 's': {}, 'of': {}}
    if os.path.exists(a.out):   # (before anything is heard: that takes an hour)
        try:
            with open(a.out, encoding='utf-8') as f: was = json.load(f)
            mine = was.get('made') == O['made']
        except (OSError, ValueError, AttributeError) as x: raise SystemExit(f'{a.out} cannot be read ({type(x).__name__}): give another --out')
        if not mine: raise SystemExit(f'{a.out} is another program\'s file: give another --out')
        if was.get('ear') == tag: O = was
    # the same ear, and the same words, as on the day when the first ones were made? A few that are known, from all over the book
    with open(os.path.join(HERE, 'site_times.json'), encoding='utf-8') as f: old = json.load(f)['s']
    K = [(p, r) for p in sorted(old, key=number) if p in S and N.s.get(p) for r in sorted(old[p]) if ET.mark((S[p].get('t') or {}).get(r) or '') == old[p][r]['m'] and where(r)]; n = min(a.again, len(K)); listed = {(str(q['i']), r[2]): r[1] or '' for q in D['p'] for r in q.get('r') or []}
    H = [(p, r, listed[p, r], 'has times') for p, r in K if (not only or p in only) and (p, r) in listed and head(old[p][r]) > (0, 0)]; here = H + here
    if H: print(f'{len(H)} recordings that have times already do not begin with the first word of the pizmon: they are heard once more, before the others', flush=True)
    if not here: raise SystemExit('none of them is in this folder: nothing to do')
    Z = sorted({j[0] for j in here if j[0] in X}, key=number)
    P = sorted({p for p, _ in K} | {j[0] for j in here if j[0] not in X}, key=number); G = {soft: {'took': 0, 'right': 0, 'of': 0, 'fooled': []} for soft in ((False, True) if Z else (False,))}; tried = 0   # soft: as if the known ones had no vowels either
    for i in range(n):
        p, r = K[i * len(K) // n]
        try: lp = heard(where(r))
        except (Exception, SystemExit) as x: print(f'  {p} {r} has times already, and cannot be read now: {str(x)[:120]}', flush=True); continue
        tried += 1
        for soft, g in G.items():
            v, R, V, T = walk(lp, p, S[p]['l'] if soft else None); dur = len(lp) * LS.SPF; x, y = again(entry(R, V, dur, T)['t'] if v[0] in ('taken', 'in part') else '', old[p][r]['t'], NEAR) if soft else again(old[p][r]['t'], AS.laid(R, V, dur)['t']); g['right'] += x; g['of'] += y; g['took'] += v[0] in ('taken', 'in part')
            o = Z[i * len(Z) // n] if soft else P[(P.index(p) + 1 + i % 7) % len(P)]; z = walk(lp, o)[0] if o != p else ('',)   # another one's words: one of the next seven, or one of those without vowels
            if z[0] in ('taken', 'in part'): g['fooled'].append(f'{p} {r} with the words of {o}: {z[2]} lines, {z[4]}')
    if n and tried < n / 2: raise SystemExit(f'{n - tried} of {n} recordings that have times already cannot be read: it stops here, and nothing was written')
    for soft, g in G.items() if n else ():
        print(f"{tried} recordings that have times already, heard again{' for their strong letters alone' if soft else ''}: {g['took']} taken, {g['right']} of {g['of']} lines where they were; with the words of another pizmon {len(g['fooled'])} taken [{int(time.time() - t0)} s]", flush=True)
        for x in g['fooled']: print('  taken with the wrong words:', x, flush=True)
        why = 'that is not what this ear found before' if not soft and g['took'] < ENOUGH * tried or not g['of'] or g['right'] < (RIGHT if soft else ENOUGH) * g['of'] else 'it takes too many of them with the wrong words' if len(g['fooled']) > max(1, WRONG * tried) else None
        if why and not soft: raise SystemExit(why + ': it stops here, and nothing was written')
        if why: print(f'  {why}: the {len(Z)} pizmonim whose words have no vowels are left out', flush=True); here = [j for j in here if j[0] not in X]
    if not here: raise SystemExit('and nothing else is to be heard')
    if a.again and not n: print('(no recording that has times already is in the folder: this could not be tried)', flush=True)
    for Q in (O['s'], O['of']):   # (what the site no longer has under a pizmon is of no use to it)
        for p, r in [(p, r) for p in Q for r in Q[p] if (p, r) not in listed]: del Q[p][r]
    mark = lambda p: (lambda L: [len(L), hashlib.sha1('\n'.join(L).encode()).hexdigest()[:8]])(X.get(p) or N.s[p]); c = {}
    for p in {j[0] for j in here}:
        if O['lines'].get(p) != mark(p): O['lines'][p] = mark(p); O['s'].pop(p, None); O['of'].pop(p, None)
    todo = [j for j in here if O['of'].get(j[0], {}).get(j[1], ['not read'])[0].startswith('not read')]; t1 = time.time()
    if len(todo) < len(here): print(f'{len(here) - len(todo)} of them were heard before; {len(todo)} to go', flush=True)
    for n, (p, r, label, k) in enumerate(todo, 1):
        try: v, dur, e, bad = timed(where(r), p)
        except (Exception, SystemExit) as x: v, dur, e, bad = ('not read: ' + re.sub(r'\[[^]]*\] ?', '', str(x).replace(os.path.join(folder, ''), '').replace(os.path.expanduser('~'), '~'))[:120], 0, 0, 0, 0.0), 0, None, None   # (without ffmpeg's own addresses in memory: they are others every time; and without the folder: both files are shown to others)
        if bad: v = ('left out: ' + bad, *v[1:]); e = None
        if k == 'has times' and dur:   # nothing but a better beginning, and only where the ear finds the rest where it was
            x, y = again(old[p][r]['t'], e['t']) if e else (0, 1); e = front(e, old[p][r]) if e and x >= ENOUGH * (y - 1) else None; v = v if e else ('as before', *v[1:])
        O['of'].setdefault(p, {})[r] = [v[0], label, k, round(dur), *v[1:]]
        if e: O['s'].setdefault(p, {})[r] = e
        write(a.out, O)
        if n % 25 == 0: print(f'  {n} of {len(todo)} heard; at this pace {(time.time() - t1) / n * (len(todo) - n) / 3600:.1f} hours to go', flush=True)
    write(a.out, O)
    for p, r, _, k in here: z = O['of'][p][r][0].split(':')[0]; c[(k, z)] = c.get((k, z), 0) + 1
    for k in ('has times', 'pizmon', 'prayer', 'arabic'):
        if any(q[0] == k for q in c): print((k + ' by the label: ' if k in ('pizmon', 'prayer', 'arabic') else 'have times, and began too late: ') + ', '.join(f'{m} {z}' for (q, z), m in sorted(c.items(), key=lambda x: -x[1]) if q == k))
    print(f"{sum(len(R) for R in O['s'].values())} recordings of {len(O['s'])} pizmonim have times now, {sum(len(e['w']) for R in O['s'].values() for e in R.values())} lines -> {a.out}, and the list of all that were heard beside it (.tsv) [{int(time.time() - t0)} s]")
    return O
if __name__ == '__main__': main()
