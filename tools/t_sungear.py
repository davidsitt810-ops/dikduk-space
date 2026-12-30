"""The sung ear's arithmetic (sungear.py, v6.8), with no model: small sounds made by hand, whose right answers can be found by trying
every way of saying a line (place), and a line in which a word is there, is left out, or has another in its place.

    python -B tools/t_sungear.py"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import sungear as SE
bad = 0
def need(ok, what):
    global bad
    print(('ok   ' if ok else 'WRONG ') + what); bad += not ok

# ---- (v7.2) a vav that nikud.parse_word reads as a letter since v7.2: this ear was taught without it, and so were the bars its numbers are held to
import nikud as NK
s2i = {c: i for i, c in enumerate(' אבגדהוזחטיכלמנסעפצקרשתAEIOU')}; back = {i: c for c, i in s2i.items()}
for w, now, taught in (('עָוֹן', 'עAוOנ', 'עAOנ'), ('מִצְוֹת', 'מIצוOת', 'מIצOת'), ('יְקַוּוּ', 'יקAוU', 'יקAUU'), ('וְצִוָּה', 'וצIוA', 'וצIוA'), ('טוֹב', 'טOב', 'טOב'), ('עָשֹוּ', 'עAשOU', 'עAשOU')):
    pv = NK.parse_verse(NK.clean_verse(w)); y, W = SE.units_of(pv, s2i); got = ''.join(u['c'] for u in pv[0][2]), ''.join(back[i] for i in y)
    need(got == (now, taught) and W == [(0, len(y))], f'{w}: read {got[0]}, and this ear is asked for {got[1]}')

# ---- place() against every path there is. A sound of 5 frames and 3 symbols (0: silence); the line's units; what is free costs the frame's best symbol and the toll
def says(seq, y):
    o = []; p = 0
    for s in seq:
        if s != 0 and s != p: o.append(s)
        p = s
    return o == list(y)
def best_full(lp, y, toll):
    T, C = lp.shape; b = lp.max(1) - toll; best = -1e30
    for a in range(T + 1):
        for z in range(a, T + 1):
            for seq in itertools.product(range(C), repeat=z - a):
                if says(seq, y): best = max(best, b[:a].sum() + b[z:].sum() + sum(lp[a + i, s] for i, s in enumerate(seq)))
    return best
def best_part(lp, y, toll, start):   # the units at one end of a line: any sound before them (start) or after them
    T, C = lp.shape; b = lp.max(1) - toll; best = -1e30
    for a in range(T + 1):
        for seq in itertools.product(range(C), repeat=T - a):
            if says(seq, y): best = max(best, (b[:a].sum() + sum(lp[a + i, s] for i, s in enumerate(seq))) if start else (b[T - a:].sum() + sum(lp[i, s] for i, s in enumerate(seq))))
    return best
def best_free(lp, y, a, b, toll):
    T = lp.shape[0]; c = np.concatenate([[0], np.cumsum(lp.max(1) - toll)]); best = -1e30
    for k0 in ({a, a - 1} if a else {a}):
        for k1 in ({b, b + 1} if b < len(y) else {b}):
            for t1 in range(T + 1):
                for t2 in range(t1, T + 1): best = max(best, best_part(lp[:t1], y[:k0], toll, True) + c[t2] - c[t1] + best_part(lp[t2:], y[k1:], toll, False))
    return best
r = np.random.default_rng(0); off = 0
for it in range(16):
    lp = r.normal(size=(5, 3)) * 2; lp -= np.log(np.exp(lp).sum(1, keepdims=True)); y = [[1, 2, 1], [1, 2], [2, 2, 1], [1, 2, 2]][it % 4]; W = {3: [(0, 1), (2, 3)], 2: [(0, 1), (1, 2)]}[len(y)]
    full, P = SE.place(lp, y, W, toll=.1, more=False); off += abs(full - best_full(lp, y, .1)) > 1e-6; off += any(abs(p[0] - (full - best_free(lp, y, a, b, .1))) > 1e-6 for p, (a, b) in zip(P, W))
need(off == 0, 'the fast way gives what trying every path gives (16 small sounds)')

# ---- a line of four words, sung: each unit 3 frames, silences between; and the same with a word left out, and with another word in its place
Y = [2, 3, 4, 1, 5, 6, 7, 1, 8, 9, 10, 1, 11, 12]; WS = [(0, 3), (4, 7), (8, 11), (12, 14)]; C = 20
def sound(units, sure=.9):
    F = [0, 0]
    for u in units: F += [u] * 3 + [0]
    F += [0, 0]; lp = np.full((len(F), C), (1 - sure) / (C - 1)); lp[np.arange(len(F)), F] = sure; return np.log(lp)
fell = lambda P: [round(p[0], 1) for p in P]; only = lambda P, i: P[i][0] < -6 and all(p[0] > -1 for j, p in enumerate(P) if j != i)
def ask(units, pad=0): x = sound(units); return SE.peel(x, Y, WS)
P, out = ask(Y); need(not out and all(p[0] > -.6 for p in P), f'every word sung: nothing explains its place better {fell(P)}')
P, out = ask(Y[:4] + Y[8:]); need(out == [1] and only(P, 1), f'the second word left out: it alone falls {fell(P)}')
P, out = ask(Y[4:]); need(out == [0] and only(P, 0), f'the first word left out {fell(P)}')
P, out = ask(Y[:4] + [13, 14, 15] + Y[7:]); need(out == [1] and only(P, 1), f'another word in its place: it alone falls {fell(P)}'); a, b = P[1][1:]; need(12 <= a <= 18 and 26 <= b <= 32, f'... and the free place is where the other word was sung (frames {a} to {b}; it was 14 to 30)')
one = SE.place(sound(Y[:4] + [13, 14, 15] + Y[7:]), Y, WS, more=False)[1]; need(one[0][0] < -6 and one[2][0] < -6, f'(asked the plain way, with no other sound allowed beside a word, its neighbours would pay for it: {fell(one)})')
P, out = ask(Y[:4] + Y[12:]); need(sorted(out) == [1, 2] and P[0][0] > -1 and P[3][0] > -1, f'two words left out {fell(P)}')
P, out = ask(Y[:4] + [16, 17, 18, 1] + Y[4:]); need(not out and all(p[0] > -1 for p in P), f'a sound more between two words that is not the line\'s: no word pays for it {fell(P)}')
P, out = ask(Y[:4] + Y[4:7] + [1] + Y[4:]); need(not out and all(p[0] > -1 for p in P), f'the second word sung twice: no word pays for it {fell(P)}')
P = SE.peel(np.concatenate([sound([16, 17, 18, 19]), sound(Y), sound([17, 16])]), Y, WS)[0]; need(all(p[0] > -1 for p in P), f'the end of another line before it and the beginning of the next one after it: no word pays for them {fell(P)}')
P, out = ask([13, 14, 15, 1, 16, 17, 1, 18, 19, 13]); need(len(out) == 2 and all(p[0] < -5 for p in P), f'another line altogether: every word falls {fell(P)}')

# ---- what the ear itself wrote at each word's place (the letters 2..12; 13 and on: sounds that are not letters)
L = set(range(2, 13)); w = lambda units: (lambda x: SE.wrote(x, Y, WS, [p[1:] for p in SE.peel(x, Y, WS)[0]], L))(sound(units))
need(w(Y) == [1.0] * 4, 'every word sung: all of its letters are written in its place'); q = w(Y[:4] + Y[8:]); need(q == [1.0, 0.0, 1.0, 1.0], f'the second word left out: none of its letters is {q}')
q = w(Y[:4] + [5, 6, 13] + Y[7:]); need(q[1] == .67 and q[0] == q[2] == 1.0, f'the second word begun and cut off: two of its three letters {q}'); need(w(Y[:4] + [7, 6, 5] + Y[7:])[1] == .33, 'its letters the other way round: one in order')
need(SE.wrote(sound(Y), [2, 3, 4, 1, 15], [(0, 3), (4, 5)], [(2, 14), (14, 20)], L)[1] is None, 'a word with no letter to hear: nothing to say')

# ---- the same questions summed over every way of singing it (torch): what the line loses without each word
try: import torch
except ImportError: torch = None; print('(no torch here: the sums are not checked)')
if torch is not None:
    D, ll = SE.drop_scores(sound(Y), Y, WS); need(all(d > -1.5 for d in D), 'every word sung: the line does not gain by leaving one out (' + ' '.join(f'{d:.1f}' for d in D) + ')')
    F = SE.facts(sound(Y[:4] + Y[8:]), Y, WS); need(F['need'][1] < -2 and all(d > -.7 for i, d in enumerate(F['need']) if i != 1), f"the second word left out: the line gains by leaving it out, and only it (a unit: {F['need']})")
    F = SE.facts(sound(Y), Y, WS); need(set(F) == {'lr', 'need', 'at', 'line'} and len(F['lr']) == 4 == len(F['need']), 'the facts of a line'); need(SE.facts(sound([2]), Y, WS) is None, 'a sound too short for the line: no facts')
print('ALL GOOD' if not bad else f'{bad} WRONG'); sys.exit(bool(bad))
