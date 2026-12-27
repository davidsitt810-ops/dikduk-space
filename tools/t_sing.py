"""The whole pizmon in one recording (sing.py, v7.1), with no models: what is made of the lines the walk found, on made-up songs."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, sing as SI, linesync as LS, eartimes as EART
bad = 0
def need(ok, what):
    global bad; bad += not ok; print('ok ' if ok else 'BAD', what)
near = lambda a, b, e=.03: abs(a - b) <= e
L = [[5, 6, 7, 1, 8, 9, 10], [11, 12, 13, 1, 14, 15, 16], [17, 18, 1, 19, 20, 21], [22, 23, 24, 25, 5, 1, 26, 27, 28, 29, 6, 1, 22, 24, 26, 28, 7]]; W = [[(0, 3), (4, 7)], [(0, 3), (4, 7)], [(0, 2), (3, 6)], [(0, 5), (6, 11), (12, 17)]]
def song(parts, C=30, seed=0):
    """parts: ('q', frames) quiet | ('n', letters) somebody's letters that are no line's | (k, a, b) line k's units a..b -> log-probs like the ear's"""
    r = np.random.RandomState(seed); s = []
    for p in parts:
        if p[0] == 'q': s += [0] * p[1]
        elif p[0] == 'n': s += [x for i in range(p[1]) for x in ([2 + i % 3] * 6 + [0] * 20)]
        else: s += [x for u in L[p[0]][p[1]:p[2]] for x in ([u] * 6 + [0] * 8)]
    P = np.full((len(s), C), .002); P[np.arange(len(s)), s] = 1; P += r.rand(*P.shape) * 1e-4; P /= P.sum(1, keepdims=True); return np.log(P)
def walk(parts, **k): lp = song(parts, **k); return lp, SI.pieces(LS.track(lp, L, W), len(lp) * LS.SPF, L, W)
F = lambda n: (n, 0, len(L[n]))
# 1. the lines as they were sung
lp, P = walk([('q', 100), F(0), ('q', 60), F(1), ('q', 5), F(2), ('q', 60)]); need([(p['k'], p['kind']) for p in P] == [(0, 'line'), (1, 'line'), (2, 'line')], 'three lines, in their order')
need(all(p['a'] <= p['from'] < p['to'] <= p['b'] for p in P) and near(P[0]['a'], P[0]['from'] - SI.LEAD) and near(P[0]['b'], P[0]['to'] + SI.TAIL), 'each is cut a little before its first letter and after its last')
need(all(y['a'] >= x['to'] and x['b'] <= y['from'] for x, y in zip(P, P[1:])), "and never into its neighbour's letters"); need(SI.lost(lp, P) == [], 'nothing was lost')
# 2. a line sung twice, one broken off and begun again, the end of one sung again
lp, P = walk([F(0), ('q', 60), F(0), ('q', 60), F(1)]); need([(p['k'], p['kind']) for p in P] == [(0, 'line'), (0, 'line'), (1, 'line')], 'a line sung twice is checked twice')
lp, P = walk([F(0), ('q', 40), (3, 0, 11), ('q', 90), F(3), ('q', 60)]); need([(p['k'], p['kind']) for p in P] == [(0, 'line'), (3, 'begun'), (3, 'line')], 'a line broken off and begun again is judged once, the time it was sung')
lp, P = walk([F(3), ('q', 40), (3, 6, 17), ('q', 60)]); need([(p['k'], p['kind']) for p in P] == [(3, 'line'), (3, 'again')], 'its end, sung again, is not judged')
lp, P = walk([F(0), ('q', 40), (3, 0, 11), ('q', 150), F(1), ('q', 60)]); q = P[1]; need((q['k'], q['kind']) == (3, 'line') and q['b'] > q['to'] + 2 and q['b'] <= P[2]['from'], 'a line whose end was not heard is checked whole: its end is looked for until the next line begins')
lp, P = walk([F(0), ('q', 40), (3, 0, 11), ('q', 900)]); need(near(P[1]['b'], P[1]['to'] + SI.HOLD), 'for five seconds at the most')
lp, P = walk([F(0), ('q', 200), (3, 6, 17), ('q', 60), F(1)]); q = P[1]; need((q['k'], q['kind']) == (3, 'line') and P[0]['to'] < q['a'] < q['from'] - 2, 'the end of a line that was not just sung: a line whose beginning was not heard, and that is looked for before it'); need(q['in'] == [1, 2] and P[0]['in'] == [0, 1], 'and which of its words were found')
need([p['kind'] for p in SI.pieces([{'k': 3, 'at': (100, 300), 'u': [(100, 110), (290, 300)], 'cost': .1, 'whole': True}, {'k': 7, 'at': (350, 500), 'u': [None, (490, 500)], 'cost': .1, 'whole': False}], 20.0, {3: [5, 6], 7: [5, 6]})] == ['line', 'again'], 'two lines of the same words are one line in this')
# 3. what was sung and is no line of the pizmon
lp, P = walk([('q', 50), F(0), ('n', 14), F(1), ('q', 50)]); X = SI.lost(lp, P); need(len(P) == 2 and len(X) == 1 and P[0]['to'] <= X[0]['from'] < X[0]['to'] <= P[1]['from'], 'letters that are no line of it, for a while: "I could not follow you here"')
lp, P = walk([('q', 50), F(0), ('n', 4), F(1), ('q', 50)]); need(SI.lost(lp, P) == [], 'a few of them: nothing is said')
lp, P = walk([('n', 20)]); need(P == [] and len(SI.lost(lp, P)) == 1, 'another song altogether: no line, and one stretch that was not followed')
lp, P = walk([('q', 400)]); need(P == [] and SI.lost(lp, P) == [], 'silence: nothing at all')
# ... and the lines that were not found, between those that were
lp, P = walk([F(0), ('q', 60), F(2), ('q', 60)]); need(SI.unheard(P, L) == [1] and SI.unheard(P, [L[0], [], L[2], L[3]]) == [] and SI.unheard(P, [L[0], L[0], L[2], L[3]]) == [], 'a line between them that was not found is named; not one that cannot be followed, nor the refrain written out twice')
need(SI.unheard(walk([F(1), ('q', 60)])[1], L) == [] and SI.unheard([], L) == [], 'what comes before the first line, or after the last, is not')
# 4. a checked line, for the page
out = {'words': ['אחד', 'חי', 'ו', 'שלום', 'רב'], 'take': {'words': [{'t0': .3, 't1': .9, 'throat': [{'k': 1, 'c': 'ח', 'v': 'plain'}]}, {'t0': 1.0, 't1': 1.5, 'throat': [{'k': 0, 'c': 'ח', 'v': 'plain'}]}, {'t0': None, 't1': None}, {'t0': 2, 't1': 3}, {'t0': 3, 't1': 3.4}]},
       'ref': {'words': [{'t0': .1, 't1': .5, 'throat': [{'k': 1, 'c': 'ח', 'v': 'throat'}]}, {'t0': .6, 't1': .9, 'throat': [{'k': 0, 'c': 'ח', 'v': 'plain'}]}, {}, {'t0': 1, 't1': 2}, {'t0': 2, 't1': 2.2}]}}
sm = {'marks': ['ok', 'ok', '', 'off', 'unsure'], 'why': [None] * 5, 'cant_hear': False, 'no_speech': False, 'clean': True}; p = {'k': 4, 'kind': 'line', 'from': 10.25, 'to': 13.2, 'a': 10.0, 'b': 13.6}
l = SI.line(out, sm, p, 50.0); need(l['words'][0]['you'] == [10.3, 10.9] and l['words'][0]['him'] == [50.1, 50.5] and l['words'][2]['you'] is None, "a word's times count from the beginning of each recording")
need(l['words'][0].get('throat') == ['ח'] and 'throat' not in l['words'][1], "a throat letter that was not one is told, unless the hazzan's is not one either"); need([w['m'] for w in l['words']] == sm['marks'] and l['say'] is None and l['k'] == 4, 'the marks are the checker\'s own')
need('throat' not in SI.line(out, {**sm, 'clean': False}, p, 50.0)['words'][0] and SI.line(out, {**sm, 'cant_hear': True}, p, 50.0)['say'] == 'cant_hear' and all(w['him'] is None for w in SI.line(out, sm, p, None)['words']), 'nothing about letters on a take that is not clear; no hazzan, no times of his')
need(SI.line(out, {**sm, 'why': [None, None, None, 'swapped', 'swapped'], 'marks': ['ok', 'ok', '', 'off', 'off']}, p, 50.0)['swapped'] == [3], 'two words that changed places')
need(SI.count([l, SI.bare(p, ['אחד']), {**l, 'kind': 'again'}]) == {'lines': 1, 'words': 4, 'ok': 2, 'unsure': 1, 'off': 1}, 'the count: checked lines only, and only words with a letter that can be heard')
e = {**p, 'in': [3, 4]}; l = SI.line(out, {**sm, 'marks': ['off', 'unsure', '', 'ok', 'unsure']}, e, 50.0); need([w['m'] for w in l['words']] == [None, None, None, 'ok', 'unsure'] and l['part'] == 'end' and l['words'][0]['you'] is None, 'only the end of a line was found, and the check heard nothing of the rest: that is what was sung, and the rest is not judged')
l = SI.line(out, {**sm, 'marks': ['ok', 'off', '', 'ok', 'unsure']}, e, 50.0); need([w['m'] for w in l['words']] == ['ok', 'off', '', 'ok', 'unsure'] and l['part'] is None, 'the check heard its first word: the line has a hole in it, and the hole is told')
l = SI.line(out, {**sm, 'marks': ['ok', 'ok', '', 'off', 'off'], 'why': [None, None, None, 'swapped', 'swapped']}, {**p, 'in': [0, 1]}, 50.0); need([w['m'] for w in l['words']] == ['ok', 'ok', None, None, None] and l['part'] == 'start' and l['swapped'] == [], 'only its beginning: as much')
# 5. a recording's times as the pages read them
need(EART.places('20,0;60,1;90,-1;100,0;130,2') == {0: (2.0, 6.0), 1: (6.0, 9.0), 2: (13.0, 21.0)} and EART.places('') == {} and EART.places(None) == {}, "a line's place is its first one, to the next event")
print('\n' + ('FAILED' if bad else 'ALL GOOD')); sys.exit(1 if bad else 0)
