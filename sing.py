"""Sing the whole pizmon (v7.1; LAB_NOTES §69): one recording of as much of a pizmon as somebody sang. The sung ear follows it line by line (linesync.track), each line that is found is
cut out of the recording and checked as a line is checked (app.run_check), and the page shows the pizmon with every word that was sung.

What it says, and what it does not:
  a line that was found is checked, each time it was sung, in the order in which it was sung;
  the end of a line sung again by itself, and a line begun and broken off to be begun again, are shown and not judged;
  a line that was not found is NOT called left out: many people sing a few of a pizmon's stanzas, and the ear loses 4 lines in 100. The page names those between the first line sung and the last ('unheard'), as lines it did not find;
  a stretch in which something was sung and no line was found ("lost") is said as what it is: "I could not follow you here".

numpy only: app.py's /sing runs it, tools/t_sing.py checks it."""
import numpy as np, linesync as LS

LEAD, TAIL = 0.25, 0.45     # seconds before a line's first letter and after its last one that go with it into the check
HOLD = 5.0                  # seconds after the last letter that was heard of a line whose end was not: its end is looked for there
LONGEST = 60.0              # seconds of a line that are checked
LOST_S, LOST_N = 4.0, 8     # a stretch between two lines is "lost" when it is this long and the ear wrote this many letters in it
SPF = LS.SPF

def pieces(R, dur):
    """linesync.track's lines -> what was sung, in its order: [{'k': the line, 'kind': 'line' (to be checked) | 'again' (the end of a line alone) | 'begun' (broken off, and begun again), 'from', 'to': seconds, from its first letter
       to its last, 'a', 'b': where it is cut out of the recording (never into a neighbour's letters), 'cost'}]"""
    R = [r for r in R if LS.sure(r)]; at = [(r['at'][0] * SPF, (r['at'][1] + 1) * SPF) for r in R]; out = []
    for i, r in enumerate(R):
        a, b = at[i]; nx = R[i + 1] if i + 1 < len(R) else None; end = at[i + 1][0] - .02 if nx else dur; before = at[i - 1][1] + .02 if i else 0.0; open_ = r['u'][-1] is None
        kind = 'again' if r['u'][0] is None else 'begun' if open_ and nx and nx['k'] == r['k'] and nx['u'][0] is not None else 'line'
        A = max(0.0, before, a - LEAD); B = min(end, dur, b + (HOLD if open_ and kind == 'line' else TAIL), A + LONGEST)
        out.append({'k': r['k'], 'kind': kind, 'from': round(a, 2), 'to': round(b, 2), 'a': round(min(A, a), 2), 'b': round(max(B, min(b, A + LONGEST)), 2), 'cost': r['cost']})
    return out

def lost(lp, P, spf=SPF):
    """the stretches between the pieces (before the first and after the last too) in which the ear wrote letters and no line was found -> [{'from', 'to'}] in seconds, from the first letter to the last"""
    g = np.asarray(lp).argmax(1); new = np.flatnonzero((g != 0) & np.concatenate([[True], g[1:] != g[:-1]])); T = len(g); out = []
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
       'throat': the letters ע ח that were not from the throat (and the hazzan's are)}], 'swapped': [the first of two words that changed places]}"""
    TW = out['take']['words']; RW = (out.get('ref') or {}).get('words') if t0 is not None else None; W = []; bad = {}; quiet = sm['cant_hear'] or sm['no_speech']; clean = sm['clean']
    for i, t in enumerate(TW):
        for th in t.get('throat') or []:
            h = next((x.get('v') for x in (RW[i].get('throat') or []) if x.get('k') == th['k']), None) if RW and i < len(RW) else None
            if clean and not quiet and sm['marks'][i] == 'ok' and th.get('v') == 'plain' and h != 'plain': bad.setdefault(i, []).append(th['c'])
    for i, w in enumerate(out['words']):
        t = TW[i]; r = RW[i] if RW and i < len(RW) else None; has = lambda o: o and isinstance(o.get('t0'), (int, float)) and isinstance(o.get('t1'), (int, float))
        W.append({'w': str(w), 'm': sm['marks'][i], 'you': [round(p['a'] + t['t0'], 2), round(p['a'] + t['t1'], 2)] if has(t) else None, 'him': [round(t0 + r['t0'], 2), round(t0 + r['t1'], 2)] if has(r) else None, **({'throat': bad[i]} if i in bad else {})})
    return {'k': p['k'], 'kind': p['kind'], 'from': p['from'], 'to': p['to'], 'say': 'no_speech' if sm['no_speech'] else 'cant_hear' if sm['cant_hear'] else None, 'words': W,
            'swapped': [i for i in range(len(W) - 1) if sm['why'][i] == 'swapped' and sm['why'][i + 1] == 'swapped' and (i == 0 or sm['why'][i - 1] != 'swapped')]}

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
