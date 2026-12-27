"""A whole song checked word by word with ONE ear (the sung ear: sungear.Alone) — no hazzan, no taps, no server: for a machine that cannot hold the checker's three models. A run peaks at 1.6 GB of memory; with --half at 1.25, the same marks
(faster where the processor knows the half-size format, slower where it does not).

    python tools/one_ear.py <recording> --text song.txt     the song's POINTED lines, one a row          --pid 285     a pizmon of the site          --out marks.json

It lays the recording over the song's words (linesync.py), and asks of every word of each line it found the same questions as the server (sungear.facts), rated by a rule of its own that was fitted on this ear's facts alone.
Marks: "ok" (sung), "missing" (sure that it was not), "unsure" (could not hear: that is the ear's trouble, not the singer's). A word of one consonant is never missing.

Measured (LAB_NOTES §67) on 656 lines sung right by singers it had not heard in those recordings, 2,117 words: ok 94%, called missing 3; a word cut out of a line: told 39%, ok all the same 1.8%;
another word in its place: ok 3.9%, seldom told (2%). As a phone in a room sends it: ok 92%, called missing 1 of 680; in much noise 85% and 1; through a telephone line 93% and 1 of 674. The server with its three ears: ok 96%, told 61%.
Grown singers all: no child's voice was in it."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import numpy as np, linesync as LS, sungear as SE, words as WD
NAMES = ['bias', 'n', 'sl', 'm_sl', 'sn', 'm_sn', 'sl2', 'sw', 'm_sw']
RULE = {'tick': [2.1314, 1.11, 5.1252, -0.095, 1.4564, 1.323, 0.1544, 2.1086, -0.5198], 'missing': [5.0431, 2.0991, 4.6521, 0.091, 0.6698, 1.1847, 1.2843, 1.7515, -0.3803], 'line': -1.5, 'wrote': 0.5}
CONS = set('בגדזחטכלמנספצקרשת')
def rate(F, wrote, n, sung=None):
    """one line: sungear.facts and sungear.wrote of it, and how many consonants each word has (sung: which words the walk found; a word is held beside those) -> [(mark, how sure that it was sung, how sure that it was not)] a word"""
    out = []; ok = [i for i in range(len(n)) if n[i] >= 2 and (not sung or sung[i])]
    for i in range(len(n)):
        oth = [j for j in ok if j != i] or [j for j in range(len(n)) if j != i]; md = lambda v: WD.med([v[j] for j in oth])
        x = {'n': n[i], 'sl': F['lr'][i], 'm_sl': md(F['lr']), 'sn': F['need'][i], 'm_sn': md(F['need']), 'sw': wrote[i], 'm_sw': md(wrote)}
        said = WD.logit(x, {'names': NAMES, 'w': RULE['tick']}); gone = 1 - WD.logit(x, {'names': NAMES, 'w': RULE['missing']}); sure = n[i] >= 2 and x['m_sl'] is not None and x['m_sl'] >= RULE['line'] and (wrote[i] or 0) < RULE['wrote']
        out.append((None if n[i] < 1 else 'ok' if said >= .5 else 'missing' if gone >= .9 and sure else 'unsure', round(said, 3), round(gone if sure else 0.0, 3)))
    return out
def check(ear, x, lines, show=None):
    """the recording, the song's pointed lines -> [{'k', 'from', 'to', 'cost', 'words': [{'w', 'mark', 'said', 'gone', 'from', 'to'}]}] for every line that was found and is to be trusted. Where only the end of a line is sung (sung again),
    only those words are asked about; where only its beginning, all of them, up to the next line. show: the lines as they are to be printed (the site writes the Name as it does)"""
    from nikud import parse_verse, clean_verse
    pv = [parse_verse(clean_verse(s)) if s else [] for s in lines]; U = [ear.units(p) if p else ([], []) for p in pv]; lp = LS.hear(ear, x); out = []; R = LS.track(lp, [y for y, _ in U], [w for _, w in U])
    for i, r in enumerate(R):
        if not LS.sure(r): continue
        y, W = U[r['k']]; p, u = [z[0] for z in pv[r['k']]], r['u']; q = (show[r['k']] or '').split() if show else p; p = q if len(q) == len(p) else p; i0 = next(j for j, z in enumerate(u) if z)
        if i0: c = next(j for j, (a, _) in enumerate(W) if a >= i0); y, u, p, W = y[i0:], u[i0:], p[c:], [(a - i0, b - i0) for a, b in W[c:]]
        a, b = max(0, r['at'][0] - 15), min(len(lp), r['at'][1] + 20)
        if u[-1] is None: b = max(b, min(R[i + 1]['at'][0] if i + 1 < len(R) else len(lp), r['at'][1] + 250))   # (its end was not heard: it is looked for until the next line begins, five seconds at the most)
        seg = lp[a:b]; F = SE.facts(seg, y, W); at = LS.words({'u': u}, W)
        if F is None: continue
        w = SE.wrote(seg, y, W, F['at'], ear.letters); n = [sum(ear.sym[c] in CONS for c in y[g:h]) for g, h in W]
        out.append({'k': r['k'], 'from': round(r['at'][0] * LS.SPF, 2), 'to': round((r['at'][1] + 1) * LS.SPF, 2), 'cost': r['cost'], 'words': [{'w': z, 'mark': m, 'said': s, 'gone': g, 'from': t[0] if t else None, 'to': t[1] if t else None} for z, (m, s, g), t in zip(p, rate(F, w, n, [t is not None for t in at]), at)]})
    return out
if __name__ == '__main__':
    import autosync as AS, pznikud as PZ
    A = argparse.ArgumentParser(); A.add_argument('recording'); A.add_argument('--pid'); A.add_argument('--text'); A.add_argument('--out'); A.add_argument('--device', default='cpu'); A.add_argument('--half', action='store_true'); a = A.parse_args()
    if bool(a.pid) == bool(a.text): raise SystemExit('one of --pid and --text')
    show = AS.site_lines(a.pid, raw=True) if a.pid else [s.strip() for s in open(a.text, encoding='utf-8').read().splitlines()]; lines = AS.site_lines(a.pid) if a.pid else [PZ.mend(s) for s in show]; x = AS.sound(a.recording); ear = SE.Alone(device=a.device, half=a.half); t0 = time.time(); R = check(ear, x, lines, show); sign = {'ok': '', 'missing': ' [MISSING]', 'unsure': ' (?)', None: ''}
    for r in R: print(f"{r['from']:6.1f} s  line {r['k'] + 1}: " + ' '.join(w['w'] + sign[w['mark']] for w in r['words']))
    c = [w['mark'] for r in R for w in r['words'] if w['mark']]; have = {r['k'] for r in R}; print(f"{len(x) / 16000:.0f} s of sound in {time.time() - t0:.0f} s: {len(R)} lines, {len(c)} words: {c.count('ok')} sung, {c.count('missing')} missing, {c.count('unsure')} not heard; lines never found: {[k + 1 for k, s in enumerate(lines) if s and k not in have]}")
    if a.out: json.dump(R, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
