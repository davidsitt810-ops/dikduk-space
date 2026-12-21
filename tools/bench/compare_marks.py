"""compare_marks.py <exam A> <exam B>: the SAME takes in two exams — as recorded and through a phone line, say
(DEGRADE=tel; LAB_NOTES §60) — and what the server said of the words in each: the takes it could not use, the words
ticked, "couldn't hear", marked wrong; word by word, where a mark changed; the medians of what it heard.
   DK_LAB_V=<exam folder> python3 compare_marks.py pz9_right pz9tel_right"""
import sys, os, copy, collections
os.environ['PZ_ALL'] = '1'; os.environ['GUARD'] = 'off'
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import replay as RP
rule = RP.rule

def read(name):
    out = {}
    for r in RP.load(name):
        o = RP.opinion(copy.deepcopy(r['out'])); sm = rule.summarize(o); kind = 'cant_hear' if sm['cant_hear'] else 'no_speech' if sm['no_speech'] else 'line_wrong' if sm['line_wrong'] else None
        tw = o['take']['words']; wh = o.get('wh') or {}; sc = o.get('score')
        out[(r['per'], r['ps'])] = {'marks': sm['marks'], 'bad': kind, 'score': sc.get('score') if isinstance(sc, dict) else sc, 'snr': o['take'].get('snr'), 'doubt': bool(o.get('ref_doubt')),
                                    'said': [t.get('said') for t in tw], 'g': wh.get('g'), 'hm': rule.head_median(tw)}
    return out

def tally(R, keys):
    c = collections.Counter()
    for k in keys:
        r = R[k]; c['hazzan clip set aside'] += r['doubt']
        if r['bad']: c['unusable: ' + r['bad']] += 1
        for m in r['marks']: c['word ' + (m or 'not marked')] += 1
    return c

def main(a, b):
    A, B = read(a), read(b); keys = sorted(set(A) & set(B)); width = max(len(a), len(b))
    print(f'{len(keys)} takes in both ({a}: {len(A)}, {b}: {len(B)})')
    for name, R in ((a, A), (b, B)):
        c = tally(R, keys); mk = c['word ok'] + c['word unsure'] + c['word off']
        print(f"   {name:{width}s} unusable takes {sum(v for k, v in c.items() if k.startswith('unusable'))} ({', '.join(f'{k[10:]} {v}' for k, v in c.items() if k.startswith('unusable')) or 'none'}); hazzan set aside {c['hazzan clip set aside']}; "
              f"words: ticked {c['word ok']} ({100 * c['word ok'] / max(1, mk):.1f}% of {mk} marked), couldn't hear {c['word unsure']} ({100 * c['word unsure'] / max(1, mk):.1f}%), marked wrong {c['word off']} ({100 * c['word off'] / max(1, mk):.2f}%), not marked {c['word not marked']}")
    T = collections.Counter()
    for k in keys:
        for x, y in zip(A[k]['marks'], B[k]['marks']): T[(x or '-', y or '-')] += 1
    print(f'   word by word ({a} -> {b}): ' + ' · '.join(f'{x}->{y} {n}' for (x, y), n in sorted(T.items(), key=lambda z: -z[1])))
    med = lambda v: float(np.median([x for x in v if x is not None])) if any(x is not None for x in v) else float('nan')
    for name, R in ((a, A), (b, B)):
        print(f"   {name:{width}s} medians: the letter head over the line {med([R[k]['hm'] for k in keys]):.2f} · the singing over the background {med([R[k]['snr'] for k in keys]):.1f} dB · score {med([R[k]['score'] for k in keys]):.0f} · "
              f"a word's 'said' {med([s for k in keys for s in R[k]['said']]):.2f} · Whisper, what the sound adds to a word {med([g for k in keys for g in (R[k]['g'] or [])]):.2f} nats")
    new = [(k, i) for k in keys for i, (x, y) in enumerate(zip(A[k]['marks'], B[k]['marks'])) if y == 'off' and x != 'off']
    print(f'   words marked wrong in {b} only: {len(new)}' + (': ' + ', '.join(f'{k[0]}:{k[1]} word {i}' for k, i in new[:20]) if new else ''))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
