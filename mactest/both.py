"""The real server (app.py) on this Mac's graphics chip and on its processor: a line sung by another singer of the archive (the take) against the hazzan's, for some pizmonim.
What must be the same: the marks, the sung ear's numbers, the hint. Recordings are read from pizmonim.org as the server reads them, and stay on this machine."""
import os, sys, json, time, subprocess, random, signal, urllib.request, urllib.parse
sys.path.insert(0, '.'); sys.path.insert(0, 'tools')
import numpy as np, requests, rule, ear_times as T
UA = {'User-Agent': 'Mozilla/5.0 (pizmonim dikduk checker)', 'Accept': '*/*'}; PORT = 7861; U = f'http://127.0.0.1:{PORT}'; N = int(os.environ.get('MT_LINES', '10'))

def lines():
    E = json.load(open('ear_times.json', encoding='utf-8'))['s']; C = []
    for p, R in E.items():
        if len(R) < 2: continue
        H = {f: {k: w for k, *w in v[2]} for f, v in R.items()}; t = {f: T.taps(v[1]) for f, v in R.items()}; fs = list(R)
        for f in fs:
            for g in fs:
                if f == g: continue
                for k in H[f].keys() & H[g].keys() & t[f].keys() & t[g].keys():
                    a, b = t[f][k], t[g][k]
                    if a[0] > 0 and all(3.5 <= x[1] - x[0] <= 14 for x in (a, b)): C.append((p, f, g, k, a, b))
    random.Random(26).shuffle(C); out, seen = [], set()
    for c in C:
        if c[0] in seen: continue
        seen.add(c[0]); out.append(c)
        if len(out) == N: break
    return out

SND = {}
def sound(f):
    if f not in SND:
        d = requests.get('https://www.pizmonim.org/MP3/' + requests.utils.quote(f), headers=UA, timeout=120); d.raise_for_status()
        q = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 's16le', 'pipe:1'], input=d.content, capture_output=True); SND[f] = np.frombuffer(q.stdout, dtype=np.int16)
    return SND[f]
def wav(x):
    import io, wave
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(x.tobytes()); w.close(); return b.getvalue()

def serve(dev, whisper):
    env = {**os.environ, 'DK_DEVICE': dev, 'DK_CACHE': f'/tmp/dk_{dev}', 'DK_WHISPER': whisper, 'DK_WHISPER_WAIT': '1'}; log = open(f'/tmp/server_{dev}.log', 'w')
    p = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app:app', '--host', '127.0.0.1', '--port', str(PORT)], env=env, stdout=log, stderr=subprocess.STDOUT); t = time.time(); h = None
    while time.time() - t < 1500:
        if p.poll() is not None: break
        try: h = requests.get(U + '/health', timeout=10).json()
        except Exception: time.sleep(5); continue
        w = (h.get('ears') or {}).get('whisper') or {}
        if whisper == 'off' or w.get('size') or str(w.get('why')) not in ('loading', 'None'): break
        time.sleep(5)
    print(f'SERVER {dev}: up after {time.time() - t:.0f} s;', h and {k: h.get(k) for k in ('version', 'device', 'threads', 'ear_times')}, h and h.get('ears', {}).get('whisper'), 'sung ear', h and h.get('ears', {}).get('sung_ear'), 'hint', h and (h.get('sung_hint') or {}).get('on'), flush=True)
    if h is None: print(open(f'/tmp/server_{dev}.log').read()[-3000:], flush=True)
    return p, h

def run(dev, L, whisper='small'):
    p, h = serve(dev, whisper); out = []
    if h is None: return out
    try:
        S = requests.get(U + '/lyrics', timeout=120).json()['s']
        subprocess.run([sys.executable, 'mac/ears.py', '5', U])
        for i, (pid, f, g, k, a, b) in enumerate(L):
            for kind in ('right', 'cut'):
                try:
                    x = sound(g)[int(16000 * max(0, b[0] - .1)):int(16000 * (b[1] + .1))]
                    if kind == 'cut':   # its middle word taken out, by the ear's own word times
                        E = json.load(open('ear_times.json', encoding='utf-8'))['s'][pid][g][2]; w = next(z[1] for z in E if z[0] == k); q = [v for v in w if v is not None]; m = len(q) // 2
                        if len(q) < 3: continue
                        z = int(16000 * (q[m] / 10 - max(0, b[0] - .1))), int(16000 * ((q[m + 1] if m + 1 < len(q) else 10 * b[1]) / 10 - max(0, b[0] - .1))); x = np.concatenate([x[:z[0]], x[z[1]:]])
                    t = time.time(); r = requests.post(U + '/check', params={'words': S[pid]['l'][k], 'ref': f, 't0': a[0], 't1': a[1], 'pid': pid, 'hint': 1}, data=wav(x), headers={'Content-Type': 'application/octet-stream'}, timeout=900); first = time.time() - t; o = r.json()
                    t = time.time(); requests.post(U + '/check', params={'words': S[pid]['l'][k], 'ref': f, 't0': a[0], 't1': a[1], 'pid': pid, 'hint': 1}, data=wav(x), headers={'Content-Type': 'application/octet-stream'}, timeout=900); again = time.time() - t
                    se = o.get('se') or {}; row = dict(pid=pid, k=k, kind=kind, marks=rule.summarize(o)['marks'], se_off=o.get('se_off'), lr=se.get('lr'), need=se.get('need'), lrh=se.get('lrh'), line=se.get('line'), hint=(o.get('vowel_hint') or {}).get('hint'), hint_off=o.get('vowel_hint_off'), err=o.get('err'), wh_off=o.get('wh_off'), first=round(first, 1), again=round(again, 1))
                    out.append(row); print(dev, pid, k, kind, row['marks'], 'se_off' if row['se_off'] else 'se', row['se_off'] or '', 'hint', (row['hint'] or {}).get('i') if row['hint'] else row['hint_off'], row['err'] or '', row['first'], row['again'], 's', flush=True)
                except Exception as e: print(dev, pid, k, kind, 'failed:', type(e).__name__, str(e)[:200], flush=True)
        txt = open(f'/tmp/server_{dev}.log').read(); print('LOG', dev, 'Traceback:', txt.count('Traceback'), '| lines with "error" or "refused":', [l[:200] for l in txt.splitlines() if 'refused' in l.lower() or 'error' in l.lower() or 'mps' in l.lower()][:12], flush=True)
    finally:
        p.send_signal(signal.SIGTERM)
        try: p.wait(60)
        except Exception: p.kill()
    return out

if __name__ == '__main__':
    L = lines(); print(len(L), 'lines:', [(p, k) for p, f, g, k, a, b in L], flush=True)
    A = run('mps', L); B = run('cpu', L); D = {(r['pid'], r['k'], r['kind']): r for r in B}; same = n = words = diff = 0; far = {'lr': 0.0, 'need': 0.0, 'lrh': 0.0, 'line': 0.0}
    for r in A:
        o = D.get((r['pid'], r['k'], r['kind']))
        if not o: continue
        n += 1; same += r['marks'] == o['marks']; words += len(r['marks']); diff += sum(x != y for x, y in zip(r['marks'], o['marks']))
        if r['marks'] != o['marks']: print('OTHER MARKS', r['pid'], r['k'], r['kind'], r['marks'], o['marks'], flush=True)
        for q in far:
            u, v = r.get(q), o.get(q)
            if u is None or v is None: continue
            u, v = np.atleast_1d(np.array(u, float)), np.atleast_1d(np.array(v, float)); far[q] = max(far[q], float(np.abs(u - v).max()))
    print('BOTH', n, 'takes: the same marks on', same, '| words', words, 'other marks', diff, '| the sung ear\'s numbers differ at most by', {k: round(v, 4) for k, v in far.items()}, '| hints the same:', sum((r['hint'] or {}).get('i') == (D[(r['pid'], r['k'], r['kind'])]['hint'] or {}).get('i') for r in A if (r['pid'], r['k'], r['kind']) in D), flush=True)
    for d, R in (('mps', A), ('cpu', B)):
        if R: print('SECONDS', d, 'first check of a line', round(float(np.median([r['first'] for r in R if r['kind'] == 'right'])), 1), 'again', round(float(np.median([r['again'] for r in R])), 1), flush=True)
