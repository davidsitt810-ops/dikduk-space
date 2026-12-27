"""Direct /check against a server, each check twice (the second finds the hazzan's line kept): Tehillim 23:1 with Rabbi Alouf's
own cut (ref = tehillim-023.mp3), and pizmon 200 line 3 with the Shrem take (ref = the site's best recording, sync times from
/lyrics) where tools/take_shrem_l2.m4a is (it is no part of the repository). Prints status, seconds, body. Saves nothing.
(v7.2) It fails when an answer is no answer, misses a word or the hazzan, or his own reading does not pass; before, it only
printed, and it read the line's times from a file that is not in the repository.
usage: t_space_check.py <base_url> [pz|th|both]"""
import sys, os, json, time, requests
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..')); import rule
B = sys.argv[1].rstrip('/'); what = sys.argv[2] if len(sys.argv) > 2 else 'both'; SHREM = os.path.join(HERE, 'take_shrem_l2.m4a'); bad = []
def sync_lines(s, f):
    ev = [tuple(map(int, x.split(','))) for x in s['t'][f].split(';') if x]; out = {}
    for i, (t, k) in enumerate(ev):
        if k < 0 or k in out: continue
        out[k] = (t / 10, ev[i + 1][0] / 10 if i + 1 < len(ev) else t / 10 + 8)
    return out
def post(params, path):
    t = time.time(); r = requests.post(B + '/check', params=params, data=open(path, 'rb').read(), timeout=900)
    dt = time.time() - t; print(f'  -> {r.status_code} in {dt:.0f} s; {r.headers.get("content-type")}; body: {r.text[:160]!r}')
    try: return r.json()
    except Exception: return None
def show(name, j, own):
    n = len(name.split())
    if not isinstance(j, dict) or len((j.get('take') or {}).get('words') or []) != n: bad.append(f'{name}: no answer with its {n} words: {str(j)[:200]}'); return
    print('  words:', ' '.join(f"{w}[skel {tw.get('skel')} hskel {tw.get('hskel')} pw {tw.get('pw')}]" for w, tw in zip(j['words'], j['take']['words'])))
    print('  throat:', [(t['c'], t.get('v')) for tw in j['take']['words'] for t in tw.get('throat', [])], '| fit:', [f.get('fit') for f in (j.get('fit') or [])][:12], '| ref:', bool(j.get('ref')), j.get('ref_err', '')[:80] if j.get('ref_err') else '')
    if j.get('vowels_nikud') is not None: print('  vowels vs nikud:', {k: [(d['you'], d['ref']) for d in v] for k, v in (j.get('vowels_nikud') or {}).items()})
    S = rule.summarize(j); print('  marks:', S['marks'], '| score', j.get('score')); err = {k: v for k, v in j.items() if k.endswith('err') and v}
    if err or not j.get('ref') or not j.get('fit'): bad.append(f'{name}: not compared with the hazzan: {err}')
    if S['line_wrong'] or S['cant_hear'] or 'off' in S['marks'] or (own and S['marks'] != ['ok'] * n): bad.append(f"{name}: {S['marks']}, another line {S['line_wrong']}, not made out {S['cant_hear']}")
L = requests.get(B + '/lyrics', timeout=120).json()['s']
if what in ('th', 'both'):
    s = L['t23']; words = s['l'][0]; t0, t1 = sync_lines(s, 'tehillim-023.mp3')[0]; print(f'Tehillim 23:1: "{words}" ref tehillim-023.mp3 {t0}-{t1}')
    for rep in (1, 2): show(words, post({'words': words, 'nikud': s['ln'][0], 'ref': 'tehillim-023.mp3', 't0': t0, 't1': t1}, os.path.join(HERE, 'take_alouf_23_1.wav')), True)
if what in ('pz', 'both'):
    if '200' not in L or not os.path.exists(SHREM):
        print('pizmon 200 is left out:', 'no tools/take_shrem_l2.m4a here' if '200' in L else 'the server has no pizmonim'); bad += ['the pizmon was asked for'] if what == 'pz' else []
    else:
        s = L['200']; b = s['b'] if s['b'] in s['t'] else list(s['t'])[0]; words = s['l'][2]; t0, t1 = sync_lines(s, b)[2]; print(f'pizmon 200 line 3: "{words}" ref {b} {t0}-{t1}')
        for rep in (1, 2): show(words, post({'words': words, 'pid': '200', 'ref': b, 't0': t0, 't1': t1}, SHREM), False)
print('\nALL GOOD' if not bad else f'\n{len(bad)} BAD:\n  ' + '\n  '.join(bad)); sys.exit(1 if bad else 0)
