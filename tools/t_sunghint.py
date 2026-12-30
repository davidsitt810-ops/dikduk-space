"""The one vowel hint of a sung line (sunghint.py, v6.6): its rule and its placing, without models (numpy only).

  the placing   a pointed line becomes the head's target with its vowels marked; the best path gives every symbol its
                frames; a vowel's frames run to the frame before the next symbol, a held note's first three seconds
  the rule      a hint only where the hazzan is heard in the page's family and the take in another, every ear alone
                agreeing on both sides, both vowels placed long enough, the margin over the bar, the word ticked — and
                a take with two such vowels gets none. Held against the bench's own arithmetic (set3.py's report, which
                made the numbers of LAB_NOTES §59) on random scores: the same vowels, the same margins.
With torch at hand (not in the repo's automatic checks): the substitution score against a sum done by hand."""
import os, sys, random
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
import numpy as np
import nikud as NK, sunghint as SG
fails = []
def need(ok, *what):
    if not ok: fails.append(what)
    print('  ', 'ok ' if ok else 'BAD', *what)

print('the scores')
q = SG.lsm(np.log(np.array([[.5, .2, .1, .15, .05], [.1, .1, .1, .1, .6]])) + 7.0)
need(np.allclose(np.exp(q).sum(1), 1) and np.allclose(np.exp(q[0]), [.5, .2, .1, .15, .05]), 'lsm gives log-posteriors that sum to one, whatever was added to the row')
f = SG.fam(q); need(np.allclose(np.exp(f[0]), [.5, .3, .2], atol=1e-6) and np.allclose(np.exp(f[1]), [.1, .2, .7], atol=1e-6), 'the three families: ah, eh+ee, oh+oo', np.exp(f).round(3).tolist())
need(SG.FAM == {'A': 0, 'E': 1, 'I': 1, 'O': 2, 'U': 2} and SG.BAR == 4.0 and SG.DUR == 0.06, 'the families, the bar (4.0) and the shortest vowel (0.06 s) are those of the test')

print('the placing')
SYM = ['<b>', ' '] + list('אבגדהוזחטיכלמנסעפצקרשת') + list('AEIOU'); S2I = {c: i for i, c in enumerate(SYM)}
pv = NK.parse_verse(NK.clean_verse('שִׁיר חָדָשׁ')); y, V = SG.seq_of(pv, S2I)
need([SYM[i] for i in y] == list('שIר חAדAש') and [(i, c) for _, i, _, c in V] == [(0, 'I'), (1, 'A'), (1, 'A')] and all(SYM[y[p]] == c for p, _, _, c in V), 'a pointed line is the letters with their vowels, a space between words; the vowels marked', ''.join(SYM[i] for i in y), V)
odd = [''.join(SYM[i] for i in SG.seq_of(NK.parse_verse(NK.clean_verse(w)), S2I)[0]) for w in ('עָוֹן', 'יְקַוּוּ', 'טוֹב')]
need(odd == ['עAOנ', 'יקAUU', 'טOב'], '(v7.2) a vav that nikud.parse_word reads as a letter since v7.2: the hint asks for the word as it was measured, without it', odd)
def lp_of(frames, n=len(SYM), hi=0.0, lo=-12.0):
    """frames: a list of symbol ids (0 = blank), one a frame -> log-probs that say exactly that"""
    a = np.full((len(frames), n), lo); a[np.arange(len(frames)), frames] = hi; return a
seq = [0, 0] + [y[0]] * 2 + [y[1]] * 5 + [0] + [y[2]] * 2 + [y[3]] * 3 + [y[4]] * 2 + [y[5]] * 4 + [y[6]] * 2 + [y[7]] * 6 + [0] * 2 + [y[8]] * 2 + [0]
lp = lp_of(seq); sp = SG.viterbi(lp, y)
want = {}
for t, sid in enumerate(seq):
    pass
pos = 0; t = 0; runs = []
for k, sid in enumerate(y):
    while seq[t] != sid: t += 1
    a = t
    while t < len(seq) and seq[t] == sid: t += 1
    runs.append([a, t - 1])
need(all(sp[k] == runs[k] for k in range(len(y))), 'the best path gives every symbol the frames that say it', [sp[k] for k in range(len(y))])
vs = SG.spans_of(lp, y, V)
need(vs == [(runs[1][0], runs[2][0] - 1), (runs[5][0], runs[6][0] - 1), (runs[7][0], runs[8][0] - 1)], "a vowel's frames: from where it starts to the frame before the next symbol starts (the silence after it too)", vs)
need(SG.viterbi(lp[:5], y) == {} and SG.spans_of(lp[:5], y, V) is None, 'a clip shorter than its line is not placed')
long = [y[0]] * 2 + [y[1]] * 400 + [y[2]] * 2 + [y[3]] * 2 + [y[4]] * 2 + [y[5]] * 2 + [y[6]] * 2 + [y[7]] * 2 + [y[8]] * 2
vl = SG.spans_of(lp_of(long), y, V); need(vl[0] == (2, 2 + SG.SPAN_MAX), 'a held note is its first three seconds', vl[0])
same = NK.parse_verse(NK.clean_verse('מַמְלָכָה')); y2, V2 = SG.seq_of(same, S2I); s2 = []
for sid in y2: s2 += [sid] * 3 + [0]
sp2 = SG.viterbi(lp_of(s2), y2); need(len(sp2) == len(y2) and all(sp2[k][0] == 4 * k for k in range(len(y2))), 'a letter said twice in a row is two places (the blank between them)', [SYM[i] for i in y2])

print('the rule')
def side(Vn, heard, conf=6.0, dur=0.2, ears=4):
    """a side whose every ear hears vowel heard[j] (A E I O U) with `conf` nats over the rest"""
    P = np.zeros((ears, len(Vn), 5))
    for j, h in enumerate(heard): P[:, j, SG.VOW.index(h)] = conf
    return {'P': SG.lsm(P), 'dur': np.full(len(Vn), dur), 'V': list(Vn)}
Vn = [(0, 0, 'I'), (1, 0, 'A'), (1, 1, 'O'), (2, 0, 'E')]; ok3 = ['ok', 'ok', 'ok']
haz = side(Vn, 'IAOE'); right = side(Vn, 'IAOE'); wrong = side(Vn, 'IAAE')
one, found = SG.decide(right, haz, ok3); need(one is None and found == [], 'the take sings what the hazzan sings: nothing')
one, found = SG.decide(wrong, haz, ok3)
need(one is not None and (one['i'], one['k'], one['page'], one['haz'], one['you'], one['fam']) == (1, 1, 'O', 'O', 'A', ['oh-oo', 'ah']) and one['margin'] >= SG.BAR and len(found) == 1, '"ah" where the hazzan sings "oh", every ear sure: the hint', one)
need(SG.decide(wrong, haz, ['ok', 'unsure', 'ok'])[0] is None and SG.decide(wrong, haz, ['ok', '', 'ok'])[0] is None and SG.decide(wrong, haz, ['ok', 'off', 'ok'])[0] is None and SG.decide(wrong, haz, ['ok'])[0] is None, '... only on a ticked word')
one, found = SG.decide(side(Vn, 'IAAE', conf=2.5), haz, ok3); need(one is None and len(found) == 1 and found[0]['margin'] < SG.BAR, '... not under the bar (the vowel is among those found, for the bench)', found[0]['margin'] if found else None)
need(SG.decide(side(Vn, 'IAAE', conf=2.5), haz, ok3, bar=1.0)[0] is not None, '... the bar is the caller\'s to set (the bench\'s curve)')
one, found = SG.decide(wrong, side(Vn, 'IAAE'), ok3); need(one is None and found == [], 'the hazzan is not heard to sing the page\'s vowel there: nothing to hold the take against')
need(SG.decide(side(Vn, 'IAUE'), haz, ok3)[0] is None and SG.decide(side(Vn, 'EAOI'), haz, ok3)[0] is None, 'within a family (oh/oo, eh/ee): nothing')
w1 = side(Vn, 'IAAE'); w1['P'][3, 2] = SG.lsm(np.array([0, 0, 0, 3.0, 0])); need(SG.decide(w1, haz, ok3)[0] is None, 'one ear of the four hears the take right: nothing')
h1 = side(Vn, 'IAOE'); h1['P'][0, 2] = SG.lsm(np.array([3.0, 0, 0, 0, 0])); need(SG.decide(wrong, h1, ok3)[0] is None, 'one ear of the four hears the hazzan otherwise: nothing')
w2 = side(Vn, 'IAAE'); w2['dur'][2] = 0.04; need(SG.decide(w2, haz, ok3)[0] is None, 'the take\'s vowel placed for under 0.06 s: nothing')
h2 = side(Vn, 'IAOE'); h2['dur'][2] = 0.04; need(SG.decide(wrong, h2, ok3)[0] is None, '... or the hazzan\'s')
one, found = SG.decide(side(Vn, 'AAAE'), haz, ok3); need(one is None and len(found) == 2, 'two such vowels on a take: none is shown (two are more often the ear\'s doing)', [f['i'] for f in found])
two = side(Vn, 'AAAE'); two['P'][:, 0] = SG.lsm(np.array([2.5, 0, 0, 0, 0])); one, found = SG.decide(two, haz, ok3)
need(one is not None and one['i'] == 1 and len(found) == 2, '... a second one under the bar does not hide the one over it (as the test counted)', [(f['i'], f['margin']) for f in found])
need(SG.decide(wrong, {**haz, 'V': Vn[:3]}, ok3) == (None, []) and SG.decide(None, haz, ok3) == (None, []) and SG.decide(wrong, None, ok3) == (None, []), 'sides that are not of the same pointed line (or are not there): nothing')

print("the rule against the bench's arithmetic (set3.py report)")
def bench(take, haz, marks, bar):
    """set3.py's note() and at(): the vowels with a note, their margins, and the one shown at the bar"""
    EARS = range(take['P'].shape[0]); lsm = lambda a: a - a.max(1, keepdims=True) - np.log(np.exp(a - a.max(1, keepdims=True)).sum(1, keepdims=True))
    fam = lambda q: np.log(np.stack([np.exp(q)[:, 0], np.exp(q)[:, 1] + np.exp(q)[:, 2], np.exp(q)[:, 3] + np.exp(q)[:, 4]], 1) + 1e-12)
    out = []
    for j, (i, k, c) in enumerate(take['V']):
        if not (i < len(marks) and marks[i] == 'ok'): continue
        Qt = fam(lsm(np.mean([take['P'][n] for n in EARS], 0)))[j]; Qh = fam(lsm(np.mean([haz['P'][n] for n in EARS], 0)))[j]
        QEt = np.array([fam(take['P'][n]).argmax(1)[j] for n in EARS]); QEh = np.array([fam(haz['P'][n]).argmax(1)[j] for n in EARS])
        ch = int(Qh.argmax())
        if ch != SG.FAM[c]: continue
        x = int(Qt.argmax())
        if x == ch or take['dur'][j] < .06 or haz['dur'][j] < .06 or not (QEh == ch).all() or not (QEt == x).all(): continue
        hs = np.sort(Qh); out.append((j, float(min(hs[-1] - hs[-2], Qt[x] - Qt[ch]))))
    over = [j for j, m in out if m >= bar]
    return out, (over[0] if len(over) == 1 else None)
rng = np.random.default_rng(11); rnd = random.Random(11); cases = notes = shown = bad = 0
for _ in range(3000):
    nv = rnd.randint(1, 9); Vn = [(rnd.randint(0, 3), n, rnd.choice('AEIOU')) for n in range(nv)]; marks = [rnd.choice(['ok', 'ok', 'ok', 'unsure', 'off', '']) for _ in range(4)]
    def rs():
        P = rng.normal(0, 1.0, (4, nv, 5))
        for j in range(nv):
            if rnd.random() < .8: P[:, j, rnd.randrange(5)] += rnd.choice([3.0, 6.0, 9.0])   # the ears mostly agree, as real ears do
        return {'P': SG.lsm(P), 'dur': np.array([rnd.choice([.04, .08, .2, .5]) for _ in range(nv)]), 'V': Vn}
    t, h = rs(), rs()
    for j, (i, k, c) in enumerate(Vn):
        if rnd.random() < .7: h['P'][:, j, SG.VOW.index(c)] += 8.0; h['P'] = SG.lsm(h['P'])   # the hazzan mostly sings the page
    bar = rnd.choice([0.0, 2.0, 4.0]); want, want1 = bench(t, h, marks, bar); one, found = SG.decide(t, h, marks, bar=bar); cases += 1; notes += len(want); shown += want1 is not None
    got = [(next(j for j, v in enumerate(Vn) if v[0] == f['i'] and v[1] == f['k']), f['margin']) for f in found]
    if [j for j, _ in got] != [j for j, _ in want] or any(abs(a - b) > .006 for (_, a), (_, b) in zip(got, want)) or (one is None) != (want1 is None) or (one is not None and (one['i'], one['k']) != Vn[want1][:2]): bad += 1
need(bad == 0 and notes > 300 and shown > 100, f'{cases} random takes: the same vowels found, the same margins, the same one shown ({notes} found, {shown} shown)', bad)

print('the substitution score')
try:
    import torch
except Exception:
    torch = None; print('   (no torch here: skipped — the bench holds the server\'s path against its own numbers, tools/bench/hint_parity.py)')
if torch is not None:
    seq3 = [0] + [y[0]] * 2 + [y[1]] * 4 + [y[2]] * 2 + [0] + [y[3]] + [y[4]] * 2 + [y[5]] * 3 + [y[6]] * 2 + [y[7]] * 3 + [y[8]] * 2
    lp3 = lp_of(seq3, lo=-9.0); vi = [S2I[v] for v in 'AEIOU']
    lp3[3:7, :] = -9.0; lp3[3:7, S2I['E']] = np.log(.55); lp3[3:7, S2I['I']] = np.log(.40)   # the first vowel (page I) sounds mostly "eh"
    lp3 = lp3 - np.log(np.exp(lp3).sum(1, keepdims=True)); G = SG.gop(lp3, y, V, vi)
    need(G.shape == (3, 5) and np.allclose(np.exp(G).sum(1), 1) and G[0].argmax() == 1 and G[1].argmax() == 0 and G[2].argmax() == 0, 'five scores a vowel, summing to one; the vowel that is sung wins', np.exp(G).round(2).tolist())
    r = np.log(.55 / .40) * 4; need(abs((G[0][1] - G[0][2]) - r) < .05, 'against a sum done by hand: four frames of .55 against .40', round(float(G[0][1] - G[0][2]), 3), round(float(r), 3))
    need(SG.gop(lp3[:4], y, V, vi) is None, 'a clip shorter than its line has no score')
    # (v6.9) the sung ear's score: any sound may stand before the line and after it
    junk = np.log(np.full((6, lp3.shape[1]), 1e-3)); junk[np.arange(6), [S2I['O'], S2I['O'], 0, S2I['U'], S2I['U'], 0]] = np.log(.9); junk = junk - np.log(np.exp(junk).sum(1, keepdims=True))
    wide = np.concatenate([junk, lp3, junk]); A, B, Cc = SG.gop(lp3, y, V, vi, toll=.03), SG.gop(wide, y, V, vi, toll=.03), SG.gop(wide, y, V, vi)
    need(np.abs(np.exp(A) - np.exp(G)).max() < .02 and np.abs(np.exp(A) - np.exp(B)).max() < .02 and [int(v) for v in B.argmax(1)] == [1, 0, 0], 'with a toll, other sounds before and after the line change nothing (and none there: the same scores)', np.abs(np.exp(A) - np.exp(B)).max().round(4))
    # the two files and one audio's side, end to end, on made-up frames (the shapes the server hands over)
    import tempfile, json, torch.nn as nn
    class Head(nn.Module):   # app.LetterHead's shape, small
        def __init__(self, d_in=1024, n=24): super().__init__(); self.out = nn.Linear(d_in, n)
        def forward(self, x): return self.out(x)
    torch.manual_seed(3); rs = np.random.default_rng(3); d = tempfile.mkdtemp(); hd = Head(1024, len(SYM))
    torch.save({'state': hd.state_dict(), 'sym': SYM, 'layer': 'h12', 'd_in': 1024}, d + '/sung_head.pt')
    E = {}
    for l, w in (('a9', 1024), ('h18', 1024), ('w6', 768)): E.update({f'{l}_mu': np.zeros(w, np.float32), f'{l}_sd': np.ones(w, np.float32), f'{l}_W': rs.normal(0, .05, (w, 5)).astype(np.float32), f'{l}_b': np.zeros(5, np.float32)})
    np.savez(d + '/sung_ears.npz', meta=json.dumps({'whisper': 'small', 'clips': 7}), **E)
    ears = SG.Ears(d + '/sung_head.pt', d + '/sung_ears.npz', Head, SYM)
    need(ears.layer == 12 and ears.whisper == 'small' and ears.meta.get('clips') == 7 and len(ears.tag) == 12 and set(ears.clf) == {'a9', 'h18', 'w6'}, 'the two files are read: the head, the three classifiers, what they were taught on', ears.tag)
    try:
        SG.Ears(d + '/sung_head.pt', d + '/sung_ears.npz', Head, SYM[:-1] + ['?']); other = False
    except AssertionError: other = True
    need(other, 'a head that speaks another alphabet than the vowel head is refused')
    T = len(seq3); a9 = rs.normal(0, 1, (T, 1024)).astype(np.float32); a12 = rs.normal(0, 1, (T, 1024)).astype(np.float32); h18 = rs.normal(0, 1, (T, 1024)).astype(np.float32); w6 = rs.normal(0, 1, (T, 768)).astype(np.float32)
    sd = ears.side(pv, lp3, a9, a12, h18, w6, 0.02)
    need(sd is not None and sd['P'].shape == (4, 3, 5) and np.allclose(np.exp(sd['P']).sum(-1), 1, atol=1e-5) and sd['V'] == [(0, V[0][2], 'I'), (1, V[1][2], 'A'), (1, V[2][2], 'A')] and np.allclose(sd['dur'], [(b - a + 1) * .02 for a, b in SG.spans_of(lp3, y, V)]),
         "one audio's side: four ears' scores for each vowel of the line, and how long each is placed", sd and sd['P'].shape)
    need(ears.side(pv, lp3[:4], a9[:4], a12[:4], h18[:4], w6[:4], 0.02) is None and ears.side(pv, lp3, a9, a12[:-1], h18, w6, 0.02) is None and ears.side(pv, lp3, a9, a12, h18, None, 0.02) is None, '... none when the line cannot be laid over the audio, or an ear is not there')
    one, found = SG.decide(sd, sd, ['ok', 'ok']); need(one is None and found == [], 'a clip held against itself: nothing')
    s2 = ears.side(pv, lp3, a9, a12, h18, w6, 0.02, sung=lp3); need(np.allclose(s2['P'][0], SG.lsm(SG.gop(lp3, y, V, vi, toll=SG.TOLL))) and np.allclose(s2['P'][1:], sd['P'][1:]) and s2['V'] == sd['V'], '(v6.9) with the sung ear: it stands in the head\'s place, the three others as they were')
    need(ears.side(pv, lp3, a9, a12, h18[:-1], w6[: T // 2], 0.02)['P'].shape == (4, 3, 5), 'an ear with a frame fewer (or Whisper\'s own frame rate) is read to its end')
print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
