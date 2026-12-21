"""hint_parity.py: the SERVER's vowel hint against the bench's numbers (LAB_NOTES §61).

The hint was measured on the bench (§59): clips cut by a script, the four ears' scores kept in tables, the rule run
over the tables. The server makes the same hint by its own path — the take as it is uploaded, the hazzan's line cut
from his file, the pointed line read from the site's file, the ears run inside a check. This holds one against the
other on the same takes with the same ears: a server started with ONE FOLD's ears (the test's judge keeps them:
SET3_SAVE) and asked for every vowel that passes the guards (DK_SUNG_HINT=all DK_HINT_ALL=1), the exam's takes of that
fold's singers sent to it (exam_pizmon.py right), and then

   DK_LAB_V=<exam folder> hint_parity.py <exam name> <the bench's table .npz> <the bench's scores .npz> <singer> [<singer> ...]

-> the takes the server made the hint for (and why not, for the others); the vowels found by the bench and by the
   server (the same? their margins?); the one shown at the bar by each; the server's own count of false hints.
With DK_HINT_ALL=2 the server's answers carry both sides' scores (vowel_hint.sides), and they are held against the
bench's tables ear by ear: that is how a bench that placed its vowels with the head's dropout left on was found
(Dec 20: the take's side must agree to the last digit — it is the same audio)."""
import sys, os, json, collections, copy
import numpy as np
os.environ['PZ_ALL'] = '1'; os.environ['GUARD'] = 'off'
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import replay as RP, sunghint as SG
rule = RP.rule; V = 'AEIOU'; EARS = ('gop', 'a9', 'h18', 'w6')

def bench_notes(M, P):
    """set3.py's report, per take: {take key: [(word, letter, margin)]} over the vowels of ticked words — and the takes' ticked words"""
    lsm = lambda a: a - a.max(1, keepdims=True) - np.log(np.exp(a - a.max(1, keepdims=True)).sum(1, keepdims=True))
    fam = lambda q: np.log(np.stack([np.exp(q)[:, 0], np.exp(q)[:, 1] + np.exp(q)[:, 2], np.exp(q)[:, 3] + np.exp(q)[:, 4]], 1) + 1e-12)
    cls = np.array([SG.FAM[m['cl']] for m in M]); dur = np.array([(m['b'] - m['a'] + 1) * m['spf'] for m in M])
    Q = fam(lsm(np.mean([P[n] for n in EARS], 0))); QE = np.stack([fam(P[n]).argmax(1) for n in EARS], 1)
    T = {(m['key'], m['j']): n for n, m in enumerate(M) if m['side'] == 'take'}; H = {(m['key'], m['j']): n for n, m in enumerate(M) if m['side'] == 'haz'}
    out = collections.defaultdict(list); words = collections.defaultdict(set)
    for k in T:
        if k not in H or not M[T[k]]['tick']: continue
        t, h = T[k], H[k]; c = int(cls[t]); words[k[0]].add(M[t]['i']); ch = int(Q[h].argmax())
        if ch != c: continue
        x = int(Q[t].argmax())
        if x == ch or dur[t] < SG.DUR or dur[h] < SG.DUR or not (QE[h] == ch).all() or not (QE[t] == x).all(): continue
        hs = np.sort(Q[h]); out[k[0]].append((M[t]['i'], M[t]['k'], float(min(hs[-1] - hs[-2], Q[t][x] - Q[t][ch]))))
    return out, words

def sides(rows, M, P):
    """the server's own scores for each vowel (DK_HINT_ALL=2) against the bench's tables, ear by ear and side by side"""
    idx = collections.defaultdict(dict)
    for n, m in enumerate(M): idx[(m['key'], m['side'])][m['j']] = n
    D = {(s, e): [] for s in ('take', 'haz') for e in EARS}; DD = {'take': [], 'haz': []}; flips = collections.Counter(); n_takes = 0
    for r in rows:
        key = f"{r['per']}:{r['ps']}"; sd = (r['out'].get('vowel_hint') or {}).get('sides')
        if not sd: continue
        n_takes += 1
        for side in ('take', 'haz'):
            Ps = np.array(sd[side]['P']); dur = np.array(sd[side]['dur'])
            for j, n in idx.get((key, side), {}).items():
                if j >= Ps.shape[1]: continue
                for e, ear in enumerate(EARS):
                    D[(side, ear)].append(float(np.abs(Ps[e, j] - P[ear][n]).max())); flips[(side, ear)] += int(Ps[e, j].argmax() != P[ear][n].argmax())
                DD[side].append(abs(dur[j] - (M[n]['b'] - M[n]['a'] + 1) * M[n]['spf']))
    if not n_takes: return
    print(f"   the scores themselves, on the {n_takes} takes that carry them (the largest difference among a vowel's five log-scores; the best vowel another):")
    for side, name in (('take', "the take's side  "), ('haz', "the hazzan's side")):
        print(f'      {name} ' + ' · '.join(f"{ear}: median {np.median(D[(side, ear)]):.3f}, 95th {np.quantile(D[(side, ear)], .95):.2f}, best differs {flips[(side, ear)]}/{len(D[(side, ear)])}" for ear in EARS)
              + f" · placed a frame or more otherwise: {int((np.array(DD[side]) > .019).sum())}/{len(DD[side])}")

def main(name, table, post, singers):
    Z = np.load(table); M = json.loads(str(Z['meta'])); PZ = np.load(post); P = {n: PZ[n] for n in EARS}; BN, BW = bench_notes(M, P)
    sg = {m['key']: m['singer'] for m in M}; rows = [r for r in RP.load(name) if sg.get(f"{r['per']}:{r['ps']}") in singers]
    c = collections.Counter(); off = collections.Counter(); both = []; only_b = []; only_s = []; shown_b = {}; shown_s = {}; ticked = 0; bar = SG.BAR
    for r in rows:
        key = f"{r['per']}:{r['ps']}"; out = r['out']; vh = out.get('vowel_hint'); c['takes'] += 1
        bn = {(i, k): mg for i, k, mg in BN.get(key, [])}; ob = [ik for ik, mg in bn.items() if mg >= bar]
        if len(ob) == 1: shown_b[key] = ob[0]
        if vh is None:
            why = out.get('vowel_hint_off') or 'no answer about the hint'; off[why + (': ' + out['hint_err'] if out.get('hint_err') else '')] += 1
            for ik, mg in bn.items(): only_b.append((key, ik, round(mg, 2), 'the server made no hint: ' + why))
            continue
        c['takes the server made the hint for'] += 1; sm = rule.summarize(RP.opinion(copy.deepcopy(out))); ticked += sum(1 for m in sm['marks'] if m == 'ok')
        sn = {(f['i'], f['k']): f['margin'] for f in vh.get('all') or []}
        if vh.get('hint'): shown_s[key] = (vh['hint']['i'], vh['hint']['k'])
        for ik in sorted(set(bn) | set(sn)):
            if ik in bn and ik in sn: both.append((key, ik, bn[ik], sn[ik]))
            elif ik in bn: only_b.append((key, ik, round(bn[ik], 2), 'not found by the server'))
            else: only_s.append((key, ik, sn[ik]))
    print(f"{name}: {c['takes']} takes of {', '.join(singers)}; the server made the hint for {c['takes the server made the hint for']}" + (''.join(f"\n   not made ({n}): {w}" for w, n in off.most_common()) if off else ''))
    d = np.array([abs(a - b) for _, _, a, b in both]) if both else np.zeros(0)
    print(f"   vowels that pass the guards (any margin): the bench {len(both) + len(only_b)}, the server {len(both) + len(only_s)}; the same vowel in both {len(both)}"
          + (f" — their margins differ by {np.median(d):.2f} at the median, {d.max():.2f} at most" if len(d) else ''))
    for key, ik, mg, why in only_b: print(f'      only the bench: take {key} word {ik[0]} letter {ik[1]} margin {mg} ({why})')
    for key, ik, mg in only_s: print(f'      only the server: take {key} word {ik[0]} letter {ik[1]} margin {mg}')
    sb = {k: v for k, v in shown_b.items()}; same = sum(1 for k in sb if shown_s.get(k) == sb[k])
    print(f"   the one shown at the bar of {bar:g}: the bench {len(sb)}, the server {len(shown_s)}, the same hint {same}")
    for k in sorted(set(sb) | set(shown_s)):
        if sb.get(k) != shown_s.get(k): print(f"      take {k}: the bench {sb.get(k)}, the server {shown_s.get(k)}")
    bw = sum(len(BW[f"{r['per']}:{r['ps']}"]) for r in rows)
    sides(rows, M, P)
    print(f"   by the server's own path: {len(shown_s)} hints on {ticked} ticked right words = {100 * len(shown_s) / max(1, ticked):.2f} per 100 (the bench on these takes: {len(sb)} on {bw} ticked words with a vowel to judge)")

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
