"""Sing the whole pizmon (v7.1; LAB_NOTES §69): one recording of as much of a pizmon as somebody sang. The sung ear follows it line by line (linesync.track), each line that is found is
cut out of the recording and checked as a line is checked (app.run_check), and the page shows the pizmon with every word that was sung.

What it says, and what it does not:
  a line that was found is checked, each time it was sung, in the order in which it was sung;
  the end of a line sung again by itself, and a line begun and broken off to be begun again, are shown and not judged;
  a line that was not found is NOT called left out: many people sing a few of a pizmon's stanzas, and the ear loses 4 lines in 100. The page names those between the first line sung and the last ('unheard'), as lines it did not find;
  a stretch in which something was sung and no line was found ("lost") is said as what it is: "I could not follow you here".

numpy only: app.py's /sing runs it, tools/t_sing.py checks it."""
import numpy as np, linesync as LS, sungear as SE

LEAD, TAIL = 0.25, 0.45     # seconds before a line's first letter and after its last one that go with it into the check
HOLD = 5.0                  # seconds after the last letter that was heard of a line whose end was not, or before the first of one whose beginning was not: what is missing is looked for there
LONGEST = 60.0              # seconds of a line that are checked
THERE, HALF, LEAST, SPAN = -1.5, .5, 3, 40.0   # holes(): a word is there at so many nats a unit (sungear.peel); a line is, when this share of its words are; the fewest letters that are looked into; and the longest stretch, seconds
LOST_S, LOST_N = 4.0, 8     # a stretch between two lines is "lost" when it is this long and the ear wrote this many letters in it
SPF = LS.SPF

def pieces(R, dur, U=None, W=None):
    """linesync.track's lines -> what was sung, in its order: [{'k': the line, 'kind': 'line' (to be checked) | 'again' (the end of the line that was just sung, once more) | 'begun' (broken off, and begun again), 'from', 'to': seconds, from
       its first letter to its last, 'a', 'b': where it is cut out of the recording (never into a neighbour's letters), 'cost', 'in': the first and the last word that the walk found}]. U: the lines' units (two lines of the same words are one line here); W: their words' places in them.
       The end of a line that was NOT just sung is a line whose beginning was not heard (its second word left out, and the walk finds the rest easier alone): it is checked whole, and its beginning looked for before it"""
    same = lambda i, j: i == j or (U is not None and len(U[i]) > 0 and list(U[i]) == list(U[j]))
    R = [r for r in R if LS.sure(r)]; at = [(r['at'][0] * SPF, (r['at'][1] + 1) * SPF) for r in R]; out = []
    for i, r in enumerate(R):
        a, b = at[i]; nx = R[i + 1] if i + 1 < len(R) else None; late = r['u'][0] is None; pv = R[i - 1] if i else None; end = at[i + 1][0] - .02 if nx else dur; before = at[i - 1][1] + .02 if i else 0.0; open_ = r['u'][-1] is None
        kind = 'again' if late and pv and same(pv['k'], r['k']) else 'begun' if open_ and nx and same(nx['k'], r['k']) and nx['u'][0] is not None else 'line'
        A = max(0.0, before, a - (HOLD if late and kind == 'line' else LEAD)); B = min(end, dur, b + (HOLD if open_ and kind == 'line' else TAIL), A + LONGEST)
        w = [j for j, (g, h) in enumerate(W[r['k']] if W else []) if any(r['u'][g:h])]
        out.append({'k': r['k'], 'kind': kind, 'in': [w[0], w[-1]] if w else None, 'from': round(a, 2), 'to': round(b, 2), 'a': round(min(A, a), 2), 'b': round(max(B, min(b, A + LONGEST)), 2), 'cost': r['cost']})
    return out

def _written(lp):
    """the frames at which the ear writes a letter (its free writing: its best symbol a frame, whatever the page says)"""
    g = np.asarray(lp).argmax(1); return np.flatnonzero((g != 0) & np.concatenate([[True], g[1:] != g[:-1]]))

def holes(lp, P, U, W, spf=SPF):
    """A line sung with a word left out can be lost by the walk altogether (a short line, and what is left of it explains too little). But its place is known: between its neighbours. So where something is written between two lines, and the
    line that comes after the first, or before the second, is not one of the two, that line is looked for there (sungear.peel: which of its words stand in the sound); it is taken when half of its words do -> P with those lines in it"""
    new = _written(lp); T = len(lp); out = []; E = [None] + list(P) + [None]
    for p, q in zip(E, E[1:]):
        if p: out.append(p)
        near = {x['k'] for x in (p, q) if x}; C = {k for k in ((p['k'] + 1) if p else -1, (q['k'] - 1) if q else -1) if 0 <= k < len(U) and len(U[k])} - near; C = [k for k in sorted(C) if not any(list(U[k]) == list(U[j]) for j in near)]
        n = new[(new > (p['to'] / spf if p else -1)) & (new < (q['from'] / spf if q else T))]
        if not C or len(n) < LEAST or (n[-1] - n[0]) * spf > SPAN: continue
        lo, hi = p['to'] + .02 if p else 0.0, q['from'] - .02 if q else T * spf; a, b = float(n[0]) * spf, float(n[-1] + 1) * spf; A, B = max(lo, a - LEAD), min(hi, b + TAIL); seg = lp[int(A / spf):int(np.ceil(B / spf))]; best = None
        for k in C:
            if len(seg) < len(U[k]) + 2: continue
            z, _ = SE.peel(seg, U[k], W[k]); s = np.mean([r[0] / max(1, h - g) >= THERE for r, (g, h) in zip(z, W[k])])
            if s >= HALF and (best is None or s > best[0]): best = (s, k)
        if best: out.append({'k': best[1], 'kind': 'line', 'in': None, 'from': round(a, 2), 'to': round(b, 2), 'a': round(A, 2), 'b': round(B, 2), 'cost': None})
    return out

def lost(lp, P, spf=SPF):
    """the stretches between the pieces (before the first and after the last too) in which the ear wrote letters and no line was found -> [{'from', 'to'}] in seconds, from the first letter to the last"""
    new = _written(lp); T = len(lp); out = []
    edges = [0.0] + [x for p in P for x in (p['from'], p['to'])] + [T * spf]
    for a, b in zip(edges[::2], edges[1::2]):
        n = new[(new >= a / spf + 5) & (new <= b / spf - 5)]
        if len(n) >= LOST_N and (n[-1] - n[0]) * spf >= LOST_S: out.append({'from': round(float(n[0]) * spf, 2), 'to': round(float(n[-1] + 1) * spf, 2)})
    return out

def unheard(P, U):
    """the lines between the first one that was sung and the last (by their numbers) that were not found; U: each line's units ([]: it cannot be followed). Not a line whose very words were found under another number (a refrain written out twice)"""
    got = {p['k'] for p in P}; said = {tuple(U[k]) for k in got}
    return [k for k in range(min(got) + 1, max(got)) if k not in got and len(U[k]) and tuple(U[k]) not in said] if got else []

def line(out, sm, p, t0=None):
    """a checked line for the page. out: run_check's answer, sm: rule.summarize of it, p: its piece, t0: where the hazzan's line begins in his recording (None: no hazzan)
       -> {'k', 'kind', 'from', 'to', 'say': None | 'cant_hear' | 'no_speech', 'words': [{'w', 'm': 'ok' | 'unsure' | 'off' | '' (no letter that can be heard), 'you': [from, to] in the singer's recording, 'him': [from, to] in the hazzan's or None,
       'throat': the letters ע ח that were not from the throat (and the hazzan's are)}], 'swapped': [the first of two words that changed places], 'part': None | 'end' | 'start'}. part: the walk found only the end of the line (or its beginning), and
       the check heard no word of the rest either: then that is what was sung, a refrain is often half a line, and the words of the rest are not judged (m: None). Where the check did hear one of them, the line was sung with a hole in it, and the hole is told"""
    TW = out['take']['words']; RW = (out.get('ref') or {}).get('words') if t0 is not None else None; W = []; bad = {}; quiet = sm['cant_hear'] or sm['no_speech']; clean = sm['clean']
    for i, t in enumerate(TW):
        for th in t.get('throat') or []:
            h = next((x.get('v') for x in (RW[i].get('throat') or []) if x.get('k') == th['k']), None) if RW and i < len(RW) else None
            if clean and not quiet and sm['marks'][i] == 'ok' and th.get('v') == 'plain' and h != 'plain': bad.setdefault(i, []).append(th['c'])
    M = list(sm['marks']); n = len(M); lo, hi = p.get('in') or (0, n - 1); part = None
    if lo > 0 and 'ok' not in M[:lo]: M[:lo] = [None] * lo; part = 'end'
    if hi < n - 1 and 'ok' not in M[hi + 1:]: M[hi + 1:] = [None] * (n - 1 - hi); part = 'start'
    for i, w in enumerate(out['words']):
        t = TW[i]; r = RW[i] if RW and i < len(RW) else None; has = lambda o: o and isinstance(o.get('t0'), (int, float)) and isinstance(o.get('t1'), (int, float))
        W.append({'w': str(w), 'm': M[i], 'you': [round(p['a'] + t['t0'], 2), round(p['a'] + t['t1'], 2)] if has(t) and M[i] is not None else None, 'him': [round(t0 + r['t0'], 2), round(t0 + r['t1'], 2)] if has(r) else None, **({'throat': bad[i]} if i in bad else {})})
    return {'k': p['k'], 'kind': p['kind'], 'from': p['from'], 'to': p['to'], 'say': 'no_speech' if sm['no_speech'] else 'cant_hear' if sm['cant_hear'] else None, 'words': W, 'part': part,
            'swapped': [i for i in range(len(W) - 1) if M[i] is not None and M[i + 1] is not None and sm['why'][i] == 'swapped' and sm['why'][i + 1] == 'swapped' and (i == 0 or sm['why'][i - 1] != 'swapped')]}

def bare(p, words): return {'k': p['k'], 'kind': p['kind'], 'from': p['from'], 'to': p['to'], 'say': None, 'words': [{'w': str(w), 'm': None, 'you': None, 'him': None} for w in words], 'swapped': []}

def count(L):
    """the lines as line() gives them -> {'lines': how many were checked, 'words': their words, 'ok', 'unsure', 'off'}"""
    c = {'lines': 0, 'words': 0, 'ok': 0, 'unsure': 0, 'off': 0}
    for l in L:
        if l['kind'] != 'line' or not any(w['m'] is not None for w in l['words']): continue
        c['lines'] += 1
        for w in l['words']:
            if w['m'] in ('ok', 'unsure', 'off'): c['words'] += 1; c[w['m']] += 1
    return c
