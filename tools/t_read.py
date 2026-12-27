"""(v7.2) What a singer did beside reading the line - started again, ran on, said a word twice, left some out, said the
word of a nearly equal pasuk: order.heard_line, read_as, put_back and twin_words, on letter probabilities made up here
(numpy only: no model, no recording).
  1. heard_line gives in one pass forward and one back what a pass of its own for every possible line gives.
  2. read_as finds each thing done to a line, in the right place - and says nothing of a line read as it is written.
  3. put_back: every time of the shortened recording lands where that sound is in the whole one.
  4. twin_words: the other pasuk's word where it was said; nothing where it was not, where any other word was said, or
     where only the spelling differs.
  5. app.name_said: the Name said "Hashem" is heard so, each time and with its prefix; where it was read as it is written, left
     out, or another word was said for it, it is not. name_again: nor is it lost where he stops at it or begins with it.
  6. app.this_or_other: a line begun late or stopped early is that line, whatever other line is like the whole of it.
Exit code 1 when anything is wrong."""
import ast, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
from order import NEG, ctc_best, line_score, line_tokens, joined, heard_line, said_instead, amid, put_back, twin_words, out_of_place
import order, rule

AB = 'אבגדהוזחטיכלמנסעפצקרשת'; S2I = {c: i + 1 for i, c in enumerate(AB)}; S2I[' '] = len(AB) + 1; FIN = dict(zip('ךםןףץ', 'כמנפצ'))
read = lambda w: ''.join(FIN.get(c, c) for c in w)
SPF = 0.04; bad = 0
def fail(*a):
    global bad
    bad += 1; print('  WRONG:', *a)

# (app.py's own functions are cut out of it: it cannot be imported without its models)
want = 'ctc_align NIK FIN he_letters NAME_RE name_prefix ReadAs he_read head_place name_said ALT skeleton how_read name_again this_or_other'.split(); G = {'np': np, 're': re, 'line_score': line_score, 'HEAD_S2I': S2I, 'read_as': order.read_as, 'head_median': rule.head_median, 'RULE': rule.RULE, 'VOCAB': type('', (), {'__contains__': lambda *a: True})()}
cut = [n for n in ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app.py'), encoding='utf-8').read()).body if (getattr(n, 'name', None) or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None))) in want]
exec(compile(ast.Module(cut, []), 'app.py', 'exec'), G); name_said, he_read, how_read, name_again, this_or_other = (G[k] for k in 'name_said he_read how_read name_again this_or_other'.split())
read_as = lambda *a: order.read_as(*a, place=G['head_place'])   # (as app.how_read asks it)

def said(words, rng, sure=.99, slow=3):
    """a recording's letter log-probabilities in which these words are heard, and each word's first and last frame.
       A word may be a pair (word, how sure its letters are)"""
    F = []; at = []
    def frame(tok):   # (as the letter ear writes: what is not the letter there is the blank, sooner than another letter)
        p = rng.random(len(S2I) + 1); p[[0, tok]] = 0; p *= (1 - sure) / 5 / p.sum(); p[0] = (1 - sure) * .8; p[tok] = sure; F.append(np.log(p / p.sum()))
    all_ = sure
    for w in words:
        w, sure = w if isinstance(w, tuple) else (w, all_)
        for _ in range(rng.integers(0, 3)): frame(0)
        a = len(F)
        for c in read(w):
            for _ in range(rng.integers(1, slow + 1)): frame(S2I[c])
            for _ in range(rng.integers(1, 3)): frame(0)
        at.append((a, len(F))); sure = all_; frame(S2I[' '])
    return np.array(F), at

rng = np.random.default_rng(67)
word = lambda: ''.join(rng.choice(list(AB), rng.integers(2, 5)))
def line(n, least=2):
    L = []
    while len(L) < n:
        w = word()
        if w not in L and len(w) >= least: L.append(w)
    return L

# 1. against the slow way, on small lines: said as written, with things done to them, and unsure
n_ex = 0
for k in range(16):
    W = line(3 + (k % 8 == 7)); say = [W, W[:2], W + W[1:], [W[0]] + line(1) + W[1:], line(3), W[1:], W[:1] + line(1) + W[2:], W[:1] + W[3:]][k % 8]; lp, _ = said(say, rng, sure=[.9, .5][k % 2], slow=2)
    r = heard_line(lp, W, S2I, read); lp2, pw, sp = line_tokens(lp, W, S2I, read); n = len(pw); T = len(lp2); o = ctc_best(lp2, joined(pw, sp), 0); g = np.concatenate(([0.0], np.cumsum(lp2.max(1) - .05)))
    if r is None: fail('heard_line gave nothing for', W); continue
    n_ex += 1
    v, a, b, f = amid(lp, W, S2I, read); one = lambda a, b: g[a] + ctc_best(lp2[a:b], joined(pw, sp), 0) + g[T] - g[b]   # (the whole line in the frames a to b, anything beside them)
    if abs(v - max((one(a_, b_) for a_ in range(T) for b_ in range(a_ + 1, T + 1) if b_ - a_ >= sum(map(len, pw)) + n - 1), default=NEG)) > 1e-6 or abs(one(a, b) - v) > 1e-6 or abs(f.sum() - g[T]) > 1e-6: fail('amid', W, v, (a, b))
    out = {(p, q): ctc_best(lp2, joined(pw[:p] + pw[q:], sp), 0) - o for p in range(n) for q in range(p + 1, n + 1) if q - p < n}
    twice = {(q, p): ctc_best(lp2, joined(pw[:p] + pw[q:], sp), 0) - o for q in range(n) for p in range(q + 1, n + 1)}
    seg = lambda ws, a, b: 0.0 if not ws and a == b else NEG if not ws or b - a < sum(map(len, ws)) + len(ws) - 1 else ctc_best(lp2[a:b], joined(ws, sp), 0)
    free = {}; val = {}   # the words before p in the frames up to a, anything from a to b, the words from q on after it
    for p in range(n + 1):
        A = [seg(pw[:p], 0, a) for a in range(T + 1)]
        for q in range(p, n + 1):
            if q - p == n: continue
            B = [seg(pw[q:], b, T) for b in range(T + 1)]
            free[p, q] = max((A[a] + g[b] - g[a] + B[b] for a in range(T + 1) if A[a] > NEG for b in range(a, T + 1) if B[b] > NEG), default=NEG) - o; val[p, q] = lambda a, b, A=A, B=B: A[a] + g[b] - g[a] + B[b] - o
    top = max(out.values()); near = lambda x, y: abs(x - y) < 1e-6; p, q = r['out'][1:]
    short = lambda D: (lambda P, Q: min((j - i, -D[i, j], i, j) for i in range(P, Q) for j in range(i + 1, Q + 1) if D[i, j] >= D[P, Q] - 12)[2:])(*max((k for k in D if k[0] < k[1]), key=D.get))   # the shortest run inside the best one that is nearly as good
    if not near(r['orig'], o): fail('orig', W, r['orig'], o)
    if not near(r['out'][0], out[p, q]) or (p, q) != short(out): fail('out', W, r['out'], top, short(out))
    if any(not near(r['without'][k], v) for k, v in out.items() if v > NEG / 2) or r['without'][0, n] > NEG / 2: fail('without', W)
    for (p_, q_), (v, a, b) in r['instead'].items():
        if free[p_, q_] > NEG / 2 and (not near(v, free[p_, q_]) or not near(val[p_, q_](a, b), v)): fail('the frames of a free stretch', W, (p_, q_), (v, a, b), free[p_, q_])
    if max(twice.values()) > NEG / 2 and (not near(r['twice'][0], max(twice.values())) or not near(twice.get(r['twice'][1:], NEG), r['twice'][0])): fail('twice', W, r['twice'], max(twice.values()))
    if not near(r['more'][0], max(v for (p, q), v in free.items() if p == q)): fail('more', W, r['more'], max(v for (p, q), v in free.items() if p == q))
    p, q = r['jump'][1:3]; top = max(v for (p_, q_), v in free.items() if p_ < q_)
    if not near(r['rest'], top) or not near(r['jump'][0], free[p, q]) or (p, q) != short(free): fail('jump', W, r['jump'], r['rest'], top)
print(n_ex, 'small lines: heard_line against a pass of its own for every line that could have been said')

# 2. what was done to a line of eight words. Each: the words said; what read_as must say: runs left out; pieces (how many of the line's words before it, the words said twice)
rng = np.random.default_rng(68); n_done = 0
short = 0; silent = {}   # (two things done to one line are not always told apart: then nothing may be said - but nothing wrong either)
def one(W, say, left, more, name, where=None, least=-.45):
    """where: which of the words said make each piece: its frames must be theirs. least: how well the frames that stay must read the words"""
    global n_done
    n_done += 1; lp, at = said(say, rng); r = read_as(lp, W, S2I, read, SPF)
    if not left and not more:
        if r is not None: fail(name, 'read as written, but:', r['left'], r['more'])
        return
    if r is None:
        silent[name] = silent.get(name, 0) + 1
        return
    got = [(m['at'], m['twice']) for m in r['more']]
    if r['left'] != left or got != more: fail(name, 'left', r['left'], 'for', left, '| more', got, 'for', more)
    if r['read'] != [i for i in range(len(W)) if not any(a <= i < b for a, b in left)]: fail(name, 'read', r['read'])
    if len(r['keep']) != len(lp) or (~r['keep']).sum() != sum(m['f1'] - m['f0'] for m in r['more']): fail(name, 'the frames taken out are not the pieces')
    # the frames that stay hold the words that were read, all but a word's edge
    back = ctc_best(lp[r['keep']], joined(line_tokens(lp, [W[i] for i in r['read']], S2I, read, ())[1], S2I[' ']), 0) / r['keep'].sum()
    if back < least: fail(name, 'what stays does not read the line', round(back, 2))
    for m, (a, b) in zip(r['more'], where or ()):
        if not at[a][0] - 5 <= m['f0'] <= at[a][0] + 2 or not at[b - 1][1] - 2 <= m['f1'] <= at[b - 1][1] + 5: fail(name, 'the piece has the frames', (m['f0'], m['f1']), 'for', (at[a][0], at[b - 1][1]))
        if a == 0 and m['f0'] or b == len(say) and m['f1'] != len(lp): fail(name, 'a frame of the piece stays', (m['f0'], m['f1']), len(lp))
for k in range(12):
    W = line(8, 3); X = [w for w in line(20) if w not in W]   # (a word of two letters left out costs less than read_as' bar: it may stay)
    for name, say, left, more in [
            ('as written', W, [], []),
            ('stopped half-way', W[:5], [(5, 8)], []), ('began late', W[3:], [(0, 3)], []), ('two words skipped', W[:3] + W[5:], [(3, 5)], []),
            ('something before', X[:3] + W, [], [(0, None)]), ('ran on', W + X[:3], [], [(8, None)]), ('words added inside', W[:4] + X[:3] + W[4:], [], [(4, None)]),
            ('something before and after', X[:3] + W + X[3:7], [], [(0, None), (8, None)]), ('two places skipped', W[:2] + W[4:5] + W[7:], [(2, 4), (5, 7)], []), ('something before, and stopped', X[:3] + W[:5], [(5, 8)], [(0, None)]), ('another pasuk', X[:8], None, None)]:
        if left is None:
            r = read_as(said(say, rng)[0], W, S2I, read, SPF)
            if r is not None and len(r['read']) > 5: fail(name, r['left'], r['more'])
        else: one(W, say, left, more, name)
    # more of it: words out of their place are no words left out; a word heard poorly, a word of two letters that is missing, a
    # short or unsure sound, and three words of eight behind something else are nothing sure; a longer piece goes out first, and the next one's frames are still the whole
    # recording's; a stop before the line's last word, which is the last one read too
    for name, say, left, more, where in [
            ('two words swapped', W[:3] + [W[4], W[3]] + W[5:], [], [], None), ('a word moved', W[:2] + W[3:6] + [W[2]] + W[6:], [], [], None),
            ('a word heard poorly', W[:3] + [(W[3], .35)] + W[4:], [], [], None), ('something before, and three words of eight', X[:4] + [W[0], W[3], W[7]], [], [], None),
            ('three words of eight', [W[0], W[3], W[7]], [(1, 3), (4, 7)], [], None),
            ('a longer piece first', X[:5] + W + X[5:7], [], [(0, None), (8, None)], [(0, 5), (13, 15)]), ('a longer piece last', X[:2] + W + X[2:7], [], [(0, None), (8, None)], [(0, 2), (10, 15)]),
            ('something before, two words skipped, and ran on', X[:3] + W[:3] + W[5:] + X[3:6], [(3, 5)], [(0, None), (8, None)], [(0, 3), (9, 12)])]: one(W, say, left, more, name, where)
    # (a word that was skipped may pass for the unsure one beside it: told or not, but no word that was read is blamed)
    r = read_as(said(W[:2] + [(W[2], .3)] + W[5:], rng)[0], W, S2I, read, SPF); n_done += 1
    if r is not None and r['left'] not in ([(3, 5)], [(3, 4)], [(4, 5)]) or r is not None and r['more']: fail('two words skipped after one heard poorly', r['left'], r['more'])
    V = W[:6] + [W[2]]; one(V, V[:3], [(3, 7)], [], 'stopped at a word that is the last one too')
    V = W[:3] + [W[3][:2]] + W[4:]; r = read_as(said(W[:3] + W[4:], rng)[0], V, S2I, read, SPF); n_done += 1; short += r is not None
    if r is not None and r['left'] != [(3, 4)]: fail('a word of two letters left out', r['left'])
    # a sound put between two words, or where two words were left out: a quarter of a second of another letter; half a second
    # of one that is hardly surer than nothing; in the gap one that is heard, though not clearly, and one that hardly is
    for name, gap, frames, p, rest, want in (('a short sound between two words', 0, 6, .99, .0001, None), ('an unsure sound between two words', 0, 13, .6, .39, None), ('a short sound for two words', 2, 5, .9, .09, 1), ('hardly a sound for two words', 2, 5, .6, .39, 0)):
        lp, at = said(W[:4 - gap // 2] + W[4 + gap // 2:], rng); e = at[3 - gap // 2][1]; f = np.full((frames, lp.shape[1]), np.log((1 - p - rest) / (lp.shape[1] - 2))); f[:, S2I[next(c for c in AB if c not in read(''.join(W[2:6])))]] = np.log(p); f[:, 0] = np.log(rest); n_done += 1
        r = read_as(np.concatenate([lp[:e], f, lp[e:]]), W, S2I, read, SPF); got = r and (r['left'], [(m['at'], m['f0'] - e, m['f1'] - e) for m in r['more']])
        if want is None: ok = r is None
        else: ok = r is not None and r['left'] == [(3, 5)] and len(r['more']) == want and all(m['at'] in (3, 5) and abs(m['f0'] - e) < 3 and abs(m['f1'] - e - frames) < 3 for m in r['more'])
        if not ok: silent[name] = silent.get(name, 0) + 1; print('  (once:', name, got, ')')
    # of two things of which one is a repeat, only that one is called so
    r = read_as(said(W[:2] + W + X[:5], rng)[0], W, S2I, read, SPF); n_done += 1
    if r is None or r['left'] or sorted((m['twice'] is None, m['at'] >= 8) for m in r['more']) != [(False, False), (True, True)]: fail('started again, and ran on', r and (r['left'], r['more']))
    long = [''.join(rng.choice(list(AB), 7)) for _ in range(4)]; L = W[:3] + long[:2] + W[5:]
    one(L, W[:3] + long[2:] + W[5:], [(3, 5)], [(3, None)], 'other words said for two', [(3, 5)]); one(W[:3] + long[:1] + W[4:], W[:3] + long[2:3] + W[4:], [(3, 4)], [(3, None)], 'another word said for one', [(3, 4)])
    one(W[:3] + long[:1] + W[4:], W[:3] + long[2:3] + [(W[4], .3)] + W[5:], [(3, 4)], [(3, None)], 'another word said for one, and the next one not clear')
    a = long[1][:3] + next(c for c in AB if c not in long[1]) + long[1][4:]; one(L, W[:3] + [long[2], a] + W[5:], [(3, 4)], [(3, None)], 'another word said for one, and the next one, a long one, with a letter wrong', least=-1)   # (it was read)
    V = W[:4]; heard = [V[0], V[1][0] + next(c for c in AB if c not in read(W[0] + W[1] + W[2])) + V[1][2:], *V[2:]]; one(V, X[:3] + heard, [], [(0, None)], 'something before four words, a letter wrong', least=-1)
    # several pesukim read on end that share half of their words, as in perek 136: none of the picked one's is missing
    R = [W[:5] + X[a:a + 3] for a in (0, 3, 6)]; R = [[*r[5:], *r[:5]] if k % 2 else r for r in R]
    one(R[1], [w for r in R for w in r], [], [(0, None), (8, None)], 'the one before and the one after read too, with a refrain', [(0, 8), (16, 24)])
    # said twice: which of the two is taken out is open, so the place is checked loosely and the words exactly
    for name, say, i, j in [('the line twice', W + W, 0, 8), ('started again', W[:4] + W, 0, 4), ('went back two words', W[:5] + W[3:], 3, 5)]:
        r = read_as(said(say, rng)[0], W, S2I, read, SPF); n_done += 1
        if r is None or r['left'] or len(r['more']) != 1 or r['more'][0]['twice'] != (i, j) or not i <= r['more'][0]['at'] <= j: fail(name, r and (r['left'], r['more']), 'for', (i, j))
    r = read_as(said(W[:4] + W[:2] + W[2:6], rng)[0], W, S2I, read, SPF)   # two things at once: started again, and stopped before the end
    if r is None: silent['started again, and stopped'] = silent.get('started again, and stopped', 0) + 1
    elif r['left'] != [(6, 8)] or len(r['more']) != 1 or r['more'][0]['twice'] != (0, 4): fail('started again, and stopped', r['left'], r['more'])
# was something else as long said for the words that are missing at the end, or does the recording only stop there? (half a word may pass for the word)
rng = np.random.default_rng(71)
for k in range(12):
    W = line(8, 3); X = [w for w in line(20) if w not in W]
    for name, say, want in (('another pasuk from the sixth word on', W[:5] + X[:7], True), ('stopped in the middle of the next word', W[:5] + [W[5][:2]], False), ('stopped', W[:5], False), ('went back two words, and stopped', W[:5] + W[3:5], False)):
        lp, _ = said(say, rng); r = read_as(lp, W, S2I, read, SPF); n_done += 1
        if r is None or not r['left'] or r['left'][-1][1] != 8: silent[name] = silent.get(name, 0) + 1
        elif said_instead(lp, W, r, S2I, read) != (r['left'][-1:] if want else []): fail(name, r['left'], r['more'], said_instead(lp, W, r, S2I, read))
# three words, or four, in whose place "something else was said": were they said after all, one of them before or after the others?
rng = np.random.default_rng(73)
for k in range(6):
    W = line(9, 3); X = [w for w in line(8) if w not in W]
    for run in (W[4:5] + W[5:6] + W[3:4], W[5:6] + W[3:5], W[4:5] + W[3:4] + W[5:6], W[4:7] + W[3:4], W[3:4] + W[5:7] + W[4:5], X[:3], X[:4], W[3:4] + X[:2], X[:2] + W[5:6]):
        lp, _ = said(W[:3] + run + W[3 + len(run):], rng, sure=.9); r = out_of_place(lp, W, 3, 3 + len(run), S2I, read); n_done += 1
        if r != (set(run) <= set(W)): fail('out_of_place', W, run, r)
# a word of five letters left out beside one of three whose middle letter was read wrong: only the first was left out
rng = np.random.default_rng(74)
for k in range(24):
    W = line(8, 3); a = ''.join(rng.choice(list(AB), 5)); b = ''.join(rng.choice(list(AB), 3)); W[3:5] = [a, b] if k % 2 else [b, a]; w = b[0] + next(c for c in rng.permutation(list(AB)) if c not in read(a + b)) + b[2]
    lp = said(W[:3] + [w] + W[5:], rng)[0]; r = read_as(lp, W, S2I, read, SPF); n_done += 1; g = [(3, 4)] if k % 2 else [(4, 5)]; r2 = how_read(lp, W, SPF)
    if r2 is not None and (r is None or r2['left'] != r['left']): fail('app.how_read asks read_as something else than this test', r2['left'], r and r['left'])
    if r is None or r['left'] != g: fail('a word left out beside one that was read with a letter wrong', r and r['left'], 'for', g)
# a word left out, the next one read well, and right after it a slip (or the slip first): the word between them was read (the rule before: 18 of these 60 took it along)
rng = np.random.default_rng(77); told = 0
for k in range(30):
    W = line(9, 4); X = next(w for w in line(14, 4) if w not in W)
    for say, g in ((W[:3] + W[4:5] + [X] + W[5:], [(3, 4)]), (W[:4] + [X] + W[4:5] + W[6:], [(5, 6)])):
        r = read_as(said(say, rng, .985)[0], W, S2I, read, SPF); n_done += 1; told += r is not None and r['left'] == g
        if r is not None and r['left'] not in (g, []): fail('a word read between one left out and a slip', r['left'], 'for', g)
if told < 36: fail('a word left out near a slip: told in', told, 'of 60')
# a slip put right, with no pause around it, before a last word of two letters that is hardly heard: that word stays
rng = np.random.default_rng(75)
for k in range(40):
    W = line(8, 3); W[7] = ''.join(rng.choice(list(AB), 2, replace=False)); X = next(w for w in line(9, 4) if w not in W); n_done += 1
    r = read_as(np.concatenate([said(W[:6], rng)[0][:-1], said([X], rng)[0][:-1], said([W[6], (W[7], .005)], rng)[0]]), W, S2I, read, SPF)
    if r is not None and (r['left'] or [m['at'] for m in r['more']] != [6]): fail('a slip put right before the last words', r['left'], r['more'])
# two pesukim on end that close with the same words (136:1-2, "כי לעולם חסדו"), the second time heard more clearly: the first one is the line, and the second stands after it (not: the line with a piece inside)
rng = np.random.default_rng(76)
for k in range(12):
    X = line(10, 3); f = [said(X[:4], rng)[0][:-1], said(X[7:], rng, .85)[0][:-1], said(X[:1] + X[4:7], rng)[0][:-1], said(X[7:], rng)[0]]; W = X[:4] + X[7:]; n_done += 1
    r = read_as(np.concatenate(f), W, S2I, read, SPF); mid = len(f[0]) + len(f[1])
    if r is None or r['left'] or [m['at'] for m in r['more']] != [7] or np.where(r['keep'])[0].max() > mid + 5: fail('the first of two pesukim with one ending', r and (r['left'], r['more']), 'it ends at', mid)
rng = np.random.default_rng(72)
# a long line heard with a letter wrong here and there leaves more over than a short one, and is still that line
for k in range(6):
    W = line(30, 3); X = [w for w in line(8) if w not in W]; heard = list(W)
    for i in (4, 9, 13, 21, 26): c = heard[i]; heard[i] = c[0] + next(x for x in rng.permutation(list(AB)) if x not in read(W[i - 1] + c + W[i + 1])) + c[2:]
    one(W, heard, [], [], 'thirty words, five letters wrong'); one(W, X[:4] + heard, [], [(0, None)], 'something before thirty words, five letters wrong', [(0, 4)]); one(W, heard[:20], [(20, 30)], [], 'stopped after twenty of thirty words, three letters wrong')
if short > 4: fail('a word of two letters left out was told in', short, 'of 12: too little to be sure of')
for name, n in silent.items():
    if n > {'a short sound between two words': 0, 'an unsure sound between two words': 0, 'a short sound for two words': 4, 'hardly a sound for two words': 1, 'three words of eight': 4, 'something before, and stopped': 6, 'started again, and stopped': 5, 'two places skipped': 4, 'another word said for one, and the next one not clear': 5}.get(name, 2): fail(name, 'not found, or not right, in', n, 'of 12')
print(n_done, 'things done to 12 lines of eight words and 6 of thirty; not told:', silent or 'none')

# 3. the times: a line with something before it, inside it and after it; each word's time is taken from the shortened recording and put back
for k in range(20):
    W = line(6); X = line(9); say = X[:3] + W[:2] + X[3:6] + W[2:] + X[6:9]; lp, at = said(say, rng); true = [at[i] for i in (3, 4, 8, 9, 10, 11)]
    more = [{'at': 0, 't0': 0.0, 't1': at[3][0] * SPF}, {'at': 2, 't0': at[4][1] * SPF, 't1': at[8][0] * SPF}, {'at': 6, 't0': at[11][1] * SPF, 't1': len(lp) * SPF}]
    short = lambda f: (f - sum(max(0, min(f, round(m['t1'] / SPF)) - round(m['t0'] / SPF)) for m in more)) * SPF
    fr = lambda f: round(short(f) / SPF); inside = lambda a, b: {'t0': short(a + 1), 't1': short(b)}; whole = lambda a, b: {'t0': short(a), 't1': short(b)}
    out = {'take': {'words': [{**whole(a, b), 'vow': [inside(a, b)], 'cons': [inside(a, b)], 'throat': [inside(a, b)], 'left': None} for a, b in true], 'phones': ['short'], 'spf': SPF}, 'fit': [whole(a, b) for a, b in true], 'like': [whole(a, b) for a, b in true],
           'shva_heard': {str(i): [{'f0': fr(a + 1), 'f1': fr(b), 'g0': -1, 'g1': fr(a + 1)}] for i, (a, b) in enumerate(true)}}
    put_back(out, more, ['whole'])
    for i, (a, b) in enumerate(true):
        w = out['take']['words'][i]
        for d, x, y in ((w, a, b), (w['vow'][0], a + 1, b), (w['cons'][0], a + 1, b), (w['throat'][0], a + 1, b), (out['fit'][i], a, b), (out['like'][i], a, b)):
            if abs(d['t0'] - x * SPF) > .002 or abs(d['t1'] - y * SPF) > .002: fail('put_back: word', i, (d['t0'], d['t1']), 'for', (round(x * SPF, 3), round(y * SPF, 3)))
        if out['shva_heard'][str(i)] != [{'f0': a + 1, 'f1': b, 'g0': -1, 'g1': a + 1}]: fail('put_back: the frames of a shva in word', i, out['shva_heard'][str(i)], 'for', (a, b))
    if out['take']['phones'] != ['whole']: fail('put_back: phones')
# a word placed a frame over the edge does not reach into the piece
out = {'take': {'words': [{'t0': .1, 't1': 1.04}, {'t0': .96, 't1': 2.0}], 'phones': [], 'spf': SPF}}; put_back(out, [{'at': 1, 't0': 1.0, 't1': 3.0}], [])
if [(w['t0'], w['t1']) for w in out['take']['words']] != [(.1, 1.0), (3.0, 4.0)]: fail('put_back: over the edge', out['take']['words'])
gone = {'take': {'words': [{'t0': None, 't1': None}], 'phones': []}}; put_back(gone, [{'at': 0, 't0': 0.0, 't1': 1.0}], [])
if gone['take']['words'][0]['t0'] is not None: fail('put_back: a word that was left out has no time')
print('20 lines with three pieces beside them: the times put back')

# 4. מבצר / מצור
A = 'מי יבלני עיר מבצר מי נחני עד אדום'.split(); B = 'מי יבלני עיר מצור מי נחני עד אדום'.split(); C = 'מי יובלני עיר מבצר מי נחני עד אדום'.split()
D = 'מי יבלני עיר מבצר מי נחנו עד אדום'.split(); E = 'מי יבלני עיר גדולה זאת הלכתי עד אדום'.split()   # (made up: one letter other; three words other)
snd = lambda ws: [read(w).replace('ו', '') for w in ws]   # (made up: a vav is only a way to write a vowel)
for k in range(12):
    twins = [('t60:11', B, snd(B)), ('t0:0', C, snd(C))]
    r = twin_words(said(A, rng)[0], A, snd(A), twins + [('t0:1', D, snd(D))], S2I, read)
    if r: fail('twin_words: read as written, but', r)
    r = twin_words(said(E, rng)[0], A, snd(A), [('t0:2', E, snd(E))], S2I, read)
    if r: fail('twin_words: three words in a row are no slip of a word, but', r)
    r = twin_words(said(B, rng)[0], A, snd(A), twins, S2I, read)
    if [(d['i'], d['j'], d['w'], d['at']) for d in r] != [(3, 4, 'מצור', 't60:11')]: fail('twin_words: the twin was read, but', r)
    # some other word said there, nothing said there, or something said for another word: no name is right
    odd = ''.join(rng.choice(list('גדהזטכלנספקשת'), 4))
    near = 'מ' + ''.join(rng.choice(list('גדהזטכלנספקשת'), 4)) + 'ור'   # (nearer to the twin's word than to the line's, and neither)
    for say, what in ((A[:3] + [odd] + A[4:], 'some other word was said'), (A[:3] + [near] + A[4:], 'a word a little like the twin\'s was said'), (A[:3] + A[4:], 'the word was left out'), (A[:5] + [odd] + A[6:], 'something was said for the next word but one')):
        r = twin_words(said(say, rng)[0], A, snd(A), twins, S2I, read)
        if r: fail('twin_words:', what, ', but', r)
if twin_words(said(A, rng)[0], A, snd(A), [('t0:0', C, snd(C))], S2I, read) or twin_words(said(C, rng)[0], A, snd(A), [('t0:0', C, snd(C))], S2I, read): fail('twin_words: another spelling is no other word')
# two pasuks that differ from this one in the same place: only the one that was read is told
A, B, C = ('למנצח על ידותון מזמור לדוד'.split(), 'למנצח על השמינית מזמור לדוד'.split(), 'למנצח אל הנחילות מזמור לדוד'.split())
for k in range(6):
    r = twin_words(said(B, rng)[0], A, snd(A), [('t5:1', C, snd(C)), ('t12:1', B, snd(B))], S2I, read)
    if [(d['i'], d['j'], d['w'], d['at']) for d in r] != [(2, 3, 'השמינית', 't12:1')]: fail('twin_words: two twins for one place', r)
    F, G = 'למנצח אל השמינית מזמור לדוד'.split(), 'למנצח על השמיני מזמור לדוד'.split()   # (made up: nearly the one that was read, in one word more, and in the same place)
    r = twin_words(said(B, rng)[0], A, snd(A), [('t12:1', B, snd(B)), ('t0:3', F, snd(F)), ('t0:4', G, snd(G))], S2I, read)
    if [(d['i'], d['j'], d['w'], d['at']) for d in r] != [(2, 3, 'השמינית', 't12:1')]: fail('twin_words: the best of three, once', r)
# one word for two (39:1 and 62:1), and a pasuk with a word more, which is no other word
A, B, C = ('למנצח על ידותון מזמור לדוד'.split(), 'למנצח לידיתון מזמור לדוד'.split(), 'למנצח על ידותון מזמור שיר לדוד'.split())
for k in range(6):
    r = twin_words(said(B, rng)[0], A, snd(A), [('t0:0', C, snd(C)), ('t39:1', B, snd(B))], S2I, read)
    if [(d['i'], d['j'], d['w'], d['at']) for d in r] != [(1, 3, 'לידיתון', 't39:1')]: fail('twin_words: one word for two', r)
    r = twin_words(said(C, rng)[0], A, snd(A), [('t0:0', C, snd(C)), ('t39:1', B, snd(B))], S2I, read)
    if r: fail('twin_words: a word more', r)
print('12 times each: the pasuk and its twin')

# 5. the Name
for A, at in (('מזמור לדוד יהוה רעי לא אחסר', [2]), ('ליהוה הארץ ומלואה תבל וישבי בה', [0]), ('קול יהוה שבר ארזים וישבר יהוה את ארזי הלבנון', [1, 5]), ('הודו ליי כי טוב', [1])):
    A = A.split(); so = lambda which: [he_read(w).replace('אדני', 'השמ') if i in which else he_read(w) for i, w in enumerate(A)]
    for k in range(8):
        for say, true in ((so(at), at), (so(at[:1]), at[:1]), (so(at[1:]), at[1:]), (so(at)[:2] + so(at), at), ([w for i, w in enumerate(so([])) if i not in at], []), ([''.join(rng.choice(list('גדזטכלנספקת'), 4)) if i in at else w for i, w in enumerate(so([]))], [])):
            W, got = name_said(said(say, rng, .9)[0], A)
            if got != true or list(W) != A or [he_read(w) for w in W] != so(true): fail('name_said:', ' '.join(A), 'said', ' '.join(say), 'got', got)
print('8 times each: the Name in four pesukim, said "Hashem", as it is written, not at all, and another word for it')
# ... and where he stops at it, or begins with it: known, and what he did not read is told; the same said as it is written, or another word there: not
still = lambda n: np.tile(np.log([.96] + [.04 / len(S2I)] * len(S2I)), (n, 1)); lost = {}
for A, i in (('מזמור לדוד יהוה רעי לא אחסר בנאות דשא ירביצני', 2), ('קול דודי יהוה שבר ארזים וישבר קול חצב להבות', 2), ('ברכו עמים אלהינו והשמיעו קול ליהוה תהלתו השם נפשנו', 5)):
    A = A.split(); L_ = [he_read(w) for w in A]; H_ = L_[i].replace('אדני', 'השמ'); odd = ''.join(rng.choice(list('גדזטכלנספקת'), 4))
    for k in range(6):
        for what, say, left, want in (('stopped at "Hashem"', L_[:i] + [H_], (i + 1, len(A)), [i]), ('began with "Hashem"', [H_] + L_[i + 1:], (0, i), [i]), ('stopped at the Name', L_[:i + 1], (i + 1, len(A)), []), ('began with the Name', L_[i:], (0, i), []), ('another word for it, and stopped', L_[:i] + [odd], None, []), ('another word for it', L_[:i] + [odd] + L_[i + 1:], None, [])):
            y = np.concatenate([still(20), said(say, rng, .8)[0], still(20)]); W, got = name_said(y, A); W, got, R = name_again(y, W, got, how_read(y, W, SPF), SPF)
            if got != want or left and R and R['left'] != [left]: fail('name_again:', what, ' '.join(A), 'known', got, 'left', R and R['left'])
            if left and not R: lost[what] = lost.get(what, 0) + 1
    if i == 5:   # (a word with some of the same letters, and the line read on to its end: no "Hashem")
        for odd in ['המלוכה', 'משמים'] * 6:
            y = said(L_[:i] + [odd] + L_[i + 1:], rng)[0]; W, got = name_said(y, A); W, got, R = name_again(y, W, got, how_read(y, W, SPF), SPF)
            if got: fail('name_again:', odd, 'said for the Name is taken for "Hashem"', R and (R['left'], R['more']))
if any(n > 3 for n in lost.values()): fail('name_again: nothing was told in', lost, 'of 18 each')
print('18 times each: he stops at "Hashem" or begins with it; not told:', lost or 'none')
# ... and a line that is too long for how_read is not asked at all: nothing could come of it, and a text of 60 Names took 47 s
asked = []; its = name_again.__globals__; its['name_said'] = lambda hlp, ws: (asked.append(len(ws)), (ws, []))[1]
name_again(y, A * 5, [], None, SPF); its['name_said'] = name_said
if asked: fail('name_again: in a line of', len(A * 5), 'words it asks', len(asked), 'times, though how_read takes none of more than 30')

# 6. this line in part, or another line?
near, far = {'gain': .55, 'gap': .19, 'head': .72}, {'gain': -.2, 'gap': .4, 'head': .2}; P = lambda left, more=(): {'left': left, 'more': list(more)}
for R, rv, want in ((P([(7, 14)]), near, 'this'), (P([(0, 7)]), near, 'this'), (P([(3, 5)]), near, 'other'), (P([(7, 14)], [1]), near, 'other'), (P([(0, 2), (9, 14)]), near, 'other'), (P([(3, 5)]), far, 'this'), (P([], [1]), far, 'this')):
    got = this_or_other(R, rv, 14)
    if got != ((R, None) if want == 'this' else (None, rv)): fail('this_or_other', R, rv, got)
if this_or_other(None, near, 14) != (None, near) or this_or_other(P([(3, 5)]), None, 14) != (P([(3, 5)]), None): fail('this_or_other: with one of the two there is nothing to choose')
# the numbers as they were counted (LAB_NOTES §71): a small one changed by mistake is felt by no made-up take. One changed on purpose is counted again on read takes, and then changed here
if order.READ != {'out': 40.0, 'more': 20.0, 'more_s': 0.35, 'twice': 3.0, 'gap': 40.0, 'rest': 30.0, 'rest_w': 3.0, 'share': 0.5, 'moved': 0.7, 'rest_moved': 40.0, 'letter': 5.0, 'instead': 5.0, 'stands': 0.5, 'well': 0.7, 'beside': 25.0}: fail('order.READ is not as it was counted', order.READ)
print('WRONG:' if bad else 'ok', bad or ''); sys.exit(1 if bad else 0)
