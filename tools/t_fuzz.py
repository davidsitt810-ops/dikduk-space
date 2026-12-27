"""Odd inputs through the local server's /check: silence, a very short take, a long take, noise, a single word, words
with maqaf/punctuation, a pasuk with nikud, an unknown reference file, an empty body, a bad mime. The server must
answer (a result or a clear error), never a 500 or a hang. (v7.2) Each case says which: a result with so many words, or a
4xx with its reason; the test fails on any other answer. Before, it only printed, and it ran from tools/ alone.
usage: t_fuzz.py [server, default http://127.0.0.1:7861]"""
import json, io, os, wave, sys, time, requests, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..')); import rule; bad = []
B = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else 'http://127.0.0.1:7861'; SR = 16000
def wav(y):
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()); w.close(); return b.getvalue()
rng = np.random.default_rng(0)
take = open(os.path.join(HERE, 'take_alouf_23_1.wav'), 'rb').read(); ERR = 'a 4xx with its reason'
cases = [   # what, the call, the body, and what must come: so many words, or ERR
    ('silence 3 s', {'words': 'מזמור לדוד יי רעי לא אחסר'}, wav(np.zeros(3 * SR)), 6),
    ('0.2 s', {'words': 'מזמור לדוד יי רעי לא אחסר'}, wav(np.zeros(int(.2 * SR))), ERR),
    ('noise 4 s', {'words': 'מזמור לדוד יי רעי לא אחסר'}, wav(rng.normal(0, .1, 4 * SR)), 6),
    ('long 70 s quiet noise', {'words': 'מזמור לדוד יי רעי לא אחסר'}, wav(rng.normal(0, .01, 70 * SR)), 6),
    ('one word', {'words': 'מזמור'}, take, 1),
    ('maqaf and punctuation', {'words': 'מזמור לְדָוִד, יי־רֹעִי לֹא אֶחְסָר׃'}, take, 6),
    ('latin letters', {'words': 'hello world'}, take, ERR),
    ('empty words', {'words': ''}, take, ERR),
    ('many words', {'words': ' '.join(['מזמור'] * 40)}, take, 40),
    ('with nikud param', {'words': 'מזמור לדוד יי רעי לא אחסר', 'nikud': 'מִזְמ֥וֹר לְדָוִ֑ד יְהֹוָ֥ה רֹ֝עִ֗י לֹ֣א אֶחְסָֽר'}, take, 6),
    ('unknown ref file', {'words': 'מזמור לדוד יי רעי לא אחסר', 'ref': 'tehillim-999.mp3', 't0': 0, 't1': 5}, take, 6),   # (a Tehillim name: any other one the server would ask the site for)
    ('tehillim ref', {'words': 'מזמור לדוד יי רעי לא אחסר', 'ref': 'tehillim-023.mp3', 't0': 0.2, 't1': 5.9}, take, 6),
    ('ref with t1 < t0', {'words': 'מזמור לדוד יי רעי לא אחסר', 'ref': 'tehillim-023.mp3', 't0': 5, 't1': 2}, take, 6),
    ('empty body', {'words': 'מזמור לדוד יי רעי לא אחסר'}, b'', ERR),
    ('garbage bytes', {'words': 'מזמור לדוד יי רעי לא אחסר'}, b'\x00\x01\x02garbage' * 100, ERR),
    ('more words than a line', {'words': ' '.join(['מזמור'] * 61)}, take, ERR),
]
for name, params, body, want in cases:
    t = time.time()
    try:
        r = requests.post(B + '/check', params=params, data=body, headers={'Content-Type': 'audio/wav'}, timeout=300)
        try: j = r.json()
        except Exception: j = {'raw': r.text[:100]}
        words = j.get('take', {}).get('words') if isinstance(j, dict) else None
        if want == ERR: good = 400 <= r.status_code < 500 and isinstance(j, dict) and j.get('err')
        else: good = r.status_code == 200 and words is not None and len(words) == want and bool(rule.summarize(j)['marks']) and not (('silence' in name or 'noise' in name) and 'off' in rule.summarize(j)['marks'])   # and no word of a silence is blamed
        if name == 'tehillim ref': good = good and bool(j.get('ref')) and not j.get('ref_err')
        if name == 'unknown ref file': good = good and not j.get('ref') and j.get('ref_err')
        if not good: bad.append(f'{name}: {r.status_code}, wanted {want}: {str(j)[:200]}')
        print(f"{name:26s} HTTP {r.status_code} {time.time() - t:5.1f}s  " + (f"words {len(words)} marks-ready err={j.get('err')!r} ref_err={str(j.get('ref_err'))[:60]!r}" if words is not None else f"-> {str(j)[:140]}"))
    except Exception as e:
        print(f"{name:26s} EXC {e}"); bad.append(f'{name}: {e!r}')
# the job path
r = requests.post(B + '/check', params={'words': 'מזמור לדוד יי רעי לא אחסר', 'job': 1}, data=take, headers={'Content-Type': 'audio/wav'}, timeout=60).json(); print('job:', r)
for _ in range(150):
    s = requests.get(B + '/job/' + r['job']).json()
    if s.get('state') in ('done', 'error'): break
    time.sleep(2)
n = len((s.get('result') or {}).get('take', {}).get('words', [])); print('job state', s.get('state'), 'stage', s.get('stage'), 'words', n)
if (s.get('state'), n) != ('done', 6): bad.append(f'the job path: {str(s)[:200]}')
n = requests.get(B + '/job/nope').status_code; print('unknown job:', n)
if n != 404: bad.append(f'an unknown job: {n}')
print('\nALL GOOD' if not bad else f'\n{len(bad)} BAD:\n  ' + '\n  '.join(bad)); sys.exit(1 if bad else 0)
