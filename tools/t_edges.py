"""Where the singing really begins (edges.py, v6.7): the hazzan's line found under a late tap, and a take that is cut at its
own edge. Made-up sounds and scores only: numpy, no models, a few seconds.    python -B tools/t_edges.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import edges as ED, words as WD, rule
fails = []; n = 0
def need(ok, *what):
    global n; n += 1
    if not ok: fails.append(' '.join(map(str, what)))
    print('  ' + ('ok  ' if ok else 'FAIL'), *what)

SPF = .02; V = 12   # a made-up ear: symbol 0 the blank, 1..11 letters
def ear(marks, T, noise=.02, seed=0, p=.9):
    """log-probabilities of an ear that hears the letters at the frames given ({frame: letter}), the blank elsewhere"""
    r = np.random.default_rng(seed); P = r.random((T, V)) * noise + 1e-4; P[:, 0] += 1.0
    for f, s in marks.items(): P[f] = r.random(V) * noise + 1e-4; P[f, s] += p; P[f, 0] += 1 - p
    return np.log(P / P.sum(1, keepdims=True)).astype(np.float32)
LINE = [[1, 2, 3], [4, 5], [6, 7, 8]]; LET = [[0, 1, 2], [0, 1], [0, 2, 3]]   # three words, and which letter of the word each token is
AT = [150, 158, 166, 180, 190, 210, 222, 240]; TOK = [t for w in LINE for t in w]
BEFORE = {20: 9, 32: 10, 47: 11, 60: 9, 75: 5, 90: 10}   # the line before it: other letters, and one of this line's own (5)

print("the line's words over a longer sound, the start left free (edges.path, place):")
lp = ear({**BEFORE, **dict(zip(AT, TOK))}, 300)
R = ED.place(lp, lp.max(1), LINE, LET, 0, SPF)
need(R and sorted(R['at']) == [(i, k) for i, w in enumerate(LET) for k in w], 'every letter has its place')
need(all(abs(R['at'][q][0] - f * SPF) < .021 for q, f in zip([(i, k) for i, w in enumerate(LET) for k in w], AT)), 'each letter is where it was sung, not among the letters of the line before')
need(90 * SPF < R['from'] <= AT[0] * SPF, 'the line begins after the last letter of the line before, and not after its own first', round(R['from'], 2))
late = ED.place(lp, lp.max(1), LINE, LET, 0, SPF, start=170 * SPF)
need(late['score'] < R['score'] - 10, 'cut after its first word the line fits far worse', round(R['score'] - late['score'], 1), 'nats')
need(late['at'][(0, 0)][0] >= 170 * SPF - 1e-6, 'and its first word is then put on sounds that are not it')
same = ED.place(lp, lp.max(1), LINE, LET, 0, SPF, start=140 * SPF)
need(abs(same['score'] - R['score']) < 2.5, 'cut in the quiet before it the line loses only the toll of the frames between', round(R['score'] - same['score'], 2))
tail = ear({**dict(zip(AT, TOK)), 262: 9, 275: 10, 288: 11}, 300); T2 = ED.place(tail, tail.max(1), LINE, LET, 0, SPF)
need(abs(T2['at'][(2, 3)][0] - AT[-1] * SPF) < .021, 'the first word of the line after it (his clip runs to the next tap) does not move its last letter')
need(ED.place(lp, lp.max(1), [[], []], [[], []], 0, SPF) is None, 'a line with no letters to hear: no answer')
sp = ear({**dict(zip(AT, TOK)), 173: 11, 200: 11}, 300); R3 = ED.place(sp, sp.max(1), LINE, LET, 0, SPF, space=11)
need(R3 and len(R3['at']) == 8 and abs(R3['at'][(1, 0)][0] - 180 * SPF) < .021, 'an ear with a sign between words (the letter head): the sign is not a letter')
rep = [[1, 1], [2, 2]]; lr = ear({50: 1, 56: 1, 70: 2, 78: 2}, 120); R4 = ED.place(lr, lr.max(1), rep, [[0, 1], [0, 1]], 0, SPF)
need([round(R4['at'][q][0] / SPF) for q in ((0, 0), (0, 1), (1, 0), (1, 1))] == [50, 56, 70, 78], 'a letter twice in a row is two letters')

print('the two ears together (edges.begin):')
ph = {'at': {(0, 0): (3.00, 3.02), (0, 2): (3.32, 3.34), (1, 0): (3.6, 3.62), (1, 1): (3.8, 3.82), (2, 0): (4.2, 4.22)}}
mk = lambda d: {'at': {**{q: (a + d, b + d) for q, (a, b) in ph['at'].items()}, (0, 1): (3.1 + d, 3.14 + d), (2, 1): (4.9 + d, 4.94 + d)}}
b = ED.begin(ph, mk(.06)); need(b['ok'] and b['okend'] and b['first'] == b['line'] == b['end'] == 1 and abs(b['on'] - 3.06) < 1e-9 and abs(b['last'] - 5.0) < 1e-9, 'the same moments: agreed; the first and the last letter are the letter head\'s', b)
need(not ED.begin(ph, mk(.4))['ok'], 'four tenths apart: not agreed')
half = mk(.02); half['at'][(0, 0)] = (1.0, 1.02); half['at'][(0, 2)] = (1.3, 1.32); need(not ED.begin(ph, half)['ok'], 'the first word at another place on one ear: not agreed, whatever the rest says', ED.begin(ph, half))
tl = mk(.02); tl['at'][(2, 0)] = (6.0, 6.02); tl['at'][(1, 0)] = (5.0, 5.02); b = ED.begin(ph, tl); need(b['ok'] and not b['okend'], 'the last words at other places: where it begins is known, where it ends is not', b)
need(ED.begin(None, mk(0)) is None and ED.begin(ph, {'at': {}}) is None and ED.begin({'at': {(5, 0): (1, 2)}}, mk(0)) is None, 'an ear with nothing to say: no answer')

print('where the cut falls (edges.cut_before):')
SR = 16000; t = np.arange(4 * SR) / SR; x = np.sin(2 * np.pi * 220 * t).astype(np.float32) * .3; x[int(2.30 * SR):int(2.42 * SR)] *= .001
c = ED.cut_before(x, SR, 2.6); need(2.30 <= c <= 2.42, 'in the breath before the first letter', round(c, 3))
need(2.1 - 1e-6 <= ED.cut_before(np.ones(4 * SR, np.float32) * .1, SR, 2.6) < 2.6, 'no breath there: still within the half second before it')
need(ED.cut_before(x, SR, 2.6, floor=2.35) >= 2.35, 'never before the sound that was listened to')
need(ED.cut_before(x, SR, .03) >= 0, 'a first letter at the very start: not under zero')
need(2.30 <= ED.cut_after(x, SR, 1.9, 3.5) <= 2.42, 'after the last letter: in the breath before the next line', round(ED.cut_after(x, SR, 1.9, 3.5), 3))
need(ED.cut_after(x, SR, 3.45, 3.5) <= 3.5 and ED.cut_after(x, SR, .5, 3.5) <= .5 + ED.TAIL, 'never past the site\'s end, nor over TAIL seconds after it')

print('the cut of his line (edges.span): moved only for a reason:')
def two(lp, p2=None): return [dict(lp=q, best=q.max(1), per_word=LINE, letters=LET, blank=0, spf=SPF) for q in (lp, lp if p2 is None else p2)]
snd = np.sin(2 * np.pi * 200 * np.arange(int(6 * SR)) / SR).astype(np.float32) * .2; snd[int(2.70 * SR):int(2.90 * SR)] *= .01; snd[int(4.95 * SR):int(5.10 * SR)] *= .01   # (a breath before the first letter, at 3.0 s, and after the last, at 4.82)
s1 = ED.span(two(lp), snd, SR, 3.5, 5.9); need(2.70 <= s1['a'] <= 2.90 and 4.95 <= s1['b'] <= 5.10, 'a tap half a second late: from the breath before his first letter to the breath after his last', s1['a'], s1['b'])
s2 = ED.span(two(lp), snd, SR, 2.6, 5.9); need(s2['a'] == 2.6 and 4.95 <= s2['b'] <= 5.10, 'a tap before he begins: his beginning is not cut, and is left as it is')
s3 = ED.span(two(lp), snd, SR, 4.0, 5.9); need('gain' in s3 and s3['gain'] >= ED.WORTH and s3['a'] <= 2.9, 'a whole second late, and the line without its first words is far worse: moved', s3['gain'])
weak = ear({40: 1, **dict(zip(AT[1:], TOK[1:]))}, 300, p=.9); s4 = ED.span(two(weak), snd, SR, 3.12, 5.9); need(s4.get('gain') is not None and s4['gain'] < ED.WORTH and (s4['a'], s4['b']) == (3.12, 5.9), 'one letter found alone, long before the rest: not believed, the site\'s times stand', s4.get('gain'))
other = ear({k + 60: v for k, v in zip(AT, TOK) if k + 60 < 300}, 300); s5 = ED.span(two(lp, other), snd, SR, 3.5, 5.9); need((s5['a'], s5['b']) == (3.5, 5.9) and not s5['ok'], 'the ears do not agree: the site\'s times stand')
need(ED.span([dict(e, per_word=[[], []], letters=[[], []]) for e in two(lp)], snd, SR, 3.5, 5.9) == {'a': 3.5, 'b': 5.9}, 'a line with no letters to hear: the site\'s times')

print('a take that begins or ends in the middle of the singing (edges.take_edges):')
voice = lambda s: (np.sin(2 * np.pi * 180 * np.arange(int(s * SR)) / SR) * (.01 + .2 * np.abs(np.cos(2 * np.pi * 1.5 * np.arange(int(s * SR)) / SR)) ** .5)).astype(np.float32)   # (syllables: soft between them)
hush = lambda s, r=np.random.default_rng(1), lev=.0004: (r.normal(size=int(s * SR)) * lev).astype(np.float32)
E = lambda *p: ED.take_edges(np.concatenate(p), SR)
e = E(hush(.4), voice(3), hush(.5)); need(e['hot'] is None and abs(e['lead'] - .4) < .05 and abs(e['tail'] - .5) < .05, 'quiet, singing, quiet', e)
need(E(voice(3), hush(.5))['hot'] == 'start', 'singing from the first moment'); need(E(hush(.4), voice(3))['hot'] == 'end', 'singing to the last'); need(E(voice(3))['hot'] == 'both', 'both')
need(E(hush(.05), voice(3), hush(.3))['hot'] == 'start', 'a phone\'s first 50 ms of nothing (its encoder\'s) do not hide it'); need(E(hush(.2), voice(3), hush(.3))['hot'] is None, 'two tenths of quiet are quiet (David\'s own takes begin so)')
nz = lambda *p: (lambda y: ED.take_edges(y + hush(len(y) / SR, lev=.045)[:len(y)], SR))(np.concatenate(p)); need(nz(hush(.4), voice(3), hush(.4))['hot'] is None, 'a noisy room before and after is not singing', nz(hush(.4), voice(3), hush(.4)))
need(nz(voice(3), hush(.4))['hot'] == 'start', 'and singing from the first moment is still seen in it')
click = hush(.4); click[:200] = .5; need(E(click, voice(3), hush(.3))['hot'] is None, 'the tap itself is not singing')
need(ED.take_edges(voice(.3), SR) is None and ED.take_edges(np.zeros(SR, np.float32), SR) is not None, 'too short to say; silence does not break it')

print('his line for the page (edges.page_ref), the site\'s events (edges.events):')
R = {'t0': 48.1, 'from': 45.9, 'words': [{'w': 'תשע', 't0': .1, 't1': 1.7, 'cons': [{'t0': .1, 't1': .2, 'p': .9}], 'vow': [{'t0': .3, 't1': .4}], 'throat': [], 'n': 2}, {'w': 'ושלשים', 't0': 1.7, 't1': 3.0, 'cons': [], 'n': 4}], 'phones': [{'p': 't', 't': .12, 'c': .9}]}
P = ED.page_ref(R); need(P['words'][0]['t0'] == -2.1 and P['words'][1]['t1'] == .8 and P['words'][0]['cons'][0] == {'t0': -2.1, 't1': -2.0, 'p': .9} and P['phones'][0]['t'] == -2.08, 'the words count from the site\'s time: LINE.t0 + word.t0 is where he sings it', P['words'][0]['t0'])
need(R['words'][0]['t0'] == .1 and R['phones'][0]['t'] == .12, 'the kept analysis itself is not touched')
need(ED.page_ref({**R, 'from': 48.1})['words'][0]['t0'] == .1 and ED.page_ref({'t0': 3, 'words': R['words']})['words'][0]['t0'] == .1, 'a line that was not moved, and an analysis from before v6.7: as they are')
ev = ED.events({'s': {'1': {'t': {'a.mp3': '10,0;55,1;90,-1;120,2', 'b.mp3': ''}}, '2': {'t': {'a.mp3': '200,0;bad'}}, '3': {}, '4': {'t': None}}}); need(ev == {'a.mp3': [(1.0, 0), (5.5, 1), (9.0, -1), (12.0, 2), (20.0, 0)]}, 'events by recording, in order', ev)

print('the words at a cut edge are never "missing" (words.edge_guard):')
def out_of(gone, said, hot, nn=None):
    TW = [{'w': 'x', 'n': (nn or [3] * len(said))[i], 'skel': None if (nn and not nn[i]) else .5, **({} if (nn and not nn[i]) else {'said': s, 'gone': g})} for i, (s, g) in enumerate(zip(said, gone))]
    return {'take': {'words': TW, 'edge': {'lead': 0, 'tail': 0, 'hot': hot}}}
g = lambda *a, **k: (lambda o: (WD.edge_guard(o), [(t.get('gone'), t.get('cut')) for t in o['take']['words']])[1])(out_of(*a, **k))
need(g([.99, 0, 0, .97], [.01, .9, .9, .02], 'start') == [(0.0, 'start'), (0, None), (0, None), (.97, None)], 'cut at the start: the first word is not missing, the last still can be')
need(g([.99, 0, 0, .97], [.01, .9, .9, .02], 'end') == [(.99, None), (0, None), (0, None), (0.0, 'end')], 'cut at the end: the other way round')
need(g([.99, .98, 0, .97], [.01, .02, .9, .02], 'both') == [(0.0, 'start'), (0.0, 'start'), (0, None), (0.0, 'end')], 'every word up to the first one heard')
need(g([.99, 0, .98, 0], [.01, .9, .02, .9], 'both') == [(0.0, 'start'), (0, None), (.98, None), (0, None)], 'a hole in the middle of the line is a hole')
need(g([.99, 0, 0, .97], [.01, .9, .9, .02], None) == [(.99, None), (0, None), (0, None), (.97, None)], 'quiet before and after: nothing changes')
need(g([None, .99, 0], [None, .01, .9], 'start', nn=[0, 3, 3]) == [(None, None), (0.0, 'start'), (0, None)], 'a word with no letters to hear (הוא) at the edge is passed over')
o = out_of([0, .99, .99, .99], [.9, .01, .01, .01], 'end'); [t.update(left='else') for t in o['take']['words'][1:3]]; WD.edge_guard(o); need([(t['gone'], t.get('cut')) for t in o['take']['words']] == [(0, None), (.99, None), (.99, None), (0.0, 'end')], 'words in whose place something else as long was said (order.said_instead) were not read, wherever the recording stops')
o = {'take': {'words': [{'n': 3, 'skel': .1, 'said': .01, 'gone': .99}]}}; WD.edge_guard(o); need(o['take']['words'][0]['gone'] == .99, 'an answer with no edge (a kept one, from before v6.7): as it was')
need(WD.HEARD == rule.RULE['said'], 'heard means the page\'s own tick')
m = lambda y: rule.rated_mark(y, 'off'); need(m({'said': .01, 'gone': .99, 'n': 3}) == 'off' and m({'said': .01, 'gone': 0.0, 'n': 3}) == 'unsure', 'and the page then says "couldn\'t hear"')
# (v7.2) the numbers as they were counted (LAB_NOTES §63, §64): one changed on purpose is counted again on sung lines, and then changed here
import sungear as SE
need({k: getattr(ED, k) for k in 'BACK TOLL SAME FIRST LINE NEAR ROOM TAIL UNDER HOT OVER'.split()} == dict(BACK=4.0, TOLL=.03, SAME=.15, FIRST=.6, LINE=.5, NEAR=.15, ROOM=.5, TAIL=1.2, UNDER=18.0, HOT=.16, OVER=5.0) and (SE.TOLL, SE.NEAR) == (.03, 3), 'the numbers of edges.py and sungear.py are as they were counted')
print(f'\n{n} checks'); print('\nFAILS:' if fails else 'ALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
