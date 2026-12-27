"""Is the verdict that the server keeps with a booth recording the rule's own, and does it say what was changed? Six pesukim of
Rabbi Alouf's (static/tehillim, at the times of /lyrics), each as he read it, with one word cut out and with two neighbours
swapped (at the server's own word times), are sent as the booth sends them (/submit). The stored summary's marks are held
against rule.py's on the stored numbers, so this checks the server's wiring — analyse -> summarize -> what is kept — not a
second copy of the rule. For a test server: the 18 takes stay in its folder (takes/test/tmarks). About 4 minutes on a CPU.
(v7.2) It fails when a take is not graded, a mark is another one, a word of an untouched pasuk is not ticked, a changed take
passes (its changed words all ticked), or fewer than four of the six of a kind get a red word (now five and five: 18:24 is
"not sure" both times). Before, it only printed, and it read recordings and times that are not in the repository.
usage: t_marks.py [server, default http://127.0.0.1:7861] [its DK_KEY]"""
import collections, io, json, os, random, subprocess, sys, time, wave
import numpy as np, requests
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..')); import rule
B = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:7861').rstrip('/'); KEY = {'key': sys.argv[2]} if len(sys.argv) > 2 else {}; bad = []
PER = [7, 12, 18, 21, 23, 32, 35, 40, 46, 94, 118, 123, 126, 140]; R = random.Random(11); SR = 16000; L = requests.get(B + '/lyrics', timeout=120).json()['s']
jobs = []
for n in PER:
    s = L[f't{n}']; ev = [tuple(map(int, x.split(','))) for x in s['t'][f'tehillim-{n:03d}.mp3'].split(';') if x]
    for (a, k), (b, _) in zip(ev, ev[1:]):
        if k >= 0 and 30 <= b - a <= 120 and 5 <= len(s['l'][k].split()) <= 12: jobs.append((n, k, a / 10, b / 10))
R.shuffle(jobs); jobs = jobs[:6]
def cut(n, t0, t1): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(HERE, '..', 'static', 'tehillim', f'tehillim-{n:03d}.mp3'), '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True, check=True).stdout, dtype='<i2')[int(t0 * SR):int(t1 * SR)]
def send(n, k, do, x):
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(x.tobytes()); w.close()
    r = requests.post(B + '/submit', params={'meta': json.dumps({'set': 'test', 'task': f'{n}-{k}-{do}', 'name': 'tmarks', 'who': 'tmarks', 'text': f't{n}:{k + 1}', 'do': do, 'mime': 'audio/wav', 'check': True}), **KEY}, data=b.getvalue(), timeout=120)
    if r.status_code != 202: sys.exit(f'/submit: {r.status_code} {r.text[:200]}')
    return r.json()['id']
def graded(ids):
    J = {}; t = time.time()
    while len(J) < len(ids) and time.time() - t < 1200:
        for i in ids:
            if i not in J:
                r = requests.get(B + f'/takes/full/{i}', params=KEY, timeout=60)
                if r.status_code != 200: sys.exit(f'/takes/full: {r.status_code} {r.text[:200]} (its DK_KEY is the second word of the call)')
                if r.json().get('graded'): J[i] = r.json()
        time.sleep(1)
    return [J.get(i) or {'error': 'not graded in 20 minutes'} for i in ids]
seen = collections.Counter(); same = 0
def look(job, do, want, j):
    """want: the words that were cut out or swapped, by place in the line (None: the untouched pasuk)"""
    global same; name = f'{job[0]}:{job[1] + 1} {do}'
    if not j.get('summary'): bad.append(f"{name}: no verdict: {j.get('error')}"); return
    S = j['summary']; off = [i for i, m in enumerate(S['marks']) if m == 'off']; here = rule.summarize(j['result'])['marks']; same += here == S['marks']; print(f"{name:14s} {' '.join(f'{w}={m}' for w, m in zip(j['result']['words'], S['marks']))}" + (f" (wanted: {want})" if want else ''))
    if here != S['marks']: bad.append(f"{name}: the server keeps {S['marks']}, rule.py says {here}")
    if want is None and (S['marks'] != ['ok'] * len(S['marks']) or S['line_wrong'] or S['cant_hear'] or S['no_speech']): bad.append(f"{name}: Rabbi Alouf's own reading: {S['marks']}, another line {S['line_wrong']}, not made out {S['cant_hear'] or S['no_speech']}")
    if want and all(S['marks'][i] == 'ok' for i in want): bad.append(f"{name}: it passed: {S['marks']}")
    if want: seen[do] += any(i in off for i in want)
X = [cut(n, a, b) for n, k, a, b in jobs]; J = graded([send(n, k, 'right', x) for (n, k, a, b), x in zip(jobs, X)]); todo = []
for job, x, j in zip(jobs, X, J):
    look(job, 'right', None, j); W = ((j.get('result') or {}).get('take') or {}).get('words') or []; at = lambda i, k: int(W[i][k] * SR)
    c = [i for i in range(1, len(W) - 1) if (W[i].get('n') or 0) >= 2]; p = [i for i in range(len(W) - 1) if min(W[i].get('n') or 0, W[i + 1].get('n') or 0) >= 2]
    if c: i = R.choice(c); todo.append((job, 'skip', [i], np.concatenate([x[:at(i, 't0')], x[at(i, 't1'):]])))
    if p: i = R.choice(p); todo.append((job, 'swap', [i, i + 1], np.concatenate([x[:at(i, 't0')], x[at(i + 1, 't0'):at(i + 1, 't1')], x[at(i, 't1'):at(i + 1, 't0')], x[at(i, 't0'):at(i, 't1')], x[at(i + 1, 't1'):]])))
for (job, do, want, x), j in zip(todo, graded([send(*job[:2], do, x) for job, do, want, x in todo])): look(job, do, want, j)
n = len(J) + len(todo); print(f'\nthe marks that are kept are the rule\'s on {same} of {n} takes; red where it was changed: ' + ', '.join(f'{seen[d]} of {sum(t[1] == d for t in todo)} {d}' for d in ('skip', 'swap')))
for d in ('skip', 'swap'):
    if seen[d] < 4: bad.append(f'only {seen[d]} of six takes with a {d} have a red word there')
S = requests.get(B + '/score', params={'set': 'test', 'who': 'tmarks', **KEY}, timeout=60); print('scoreboard:', S.status_code, S.json().get('totals') if S.status_code == 200 else S.text[:200])
if S.status_code != 200: bad.append(f'/score: {S.status_code}')
print('\nALL GOOD' if not bad else f'\n{len(bad)} BAD:\n  ' + '\n  '.join(bad)); sys.exit(1 if bad else 0)
