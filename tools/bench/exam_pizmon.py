"""The sung case: a pizmon line sung by one hazzan, checked against another hazzan's recording of the same line — what
the site does with a student. The site's archive has pizmonim with two or more timed recordings; the main one (`b`)
is the hazzan, the other one's line is the take, and every word of it was sung (as far as the site's times and text
go: tools/LAB_NOTES §24 — a clip half as long as the hazzan's line or twice as long is left out).

Through the server over HTTP (/check with ref, t0, t1 and the pizmon's id for the rival lines, as the page), the whole
answer kept per take (exam_<name>.full.jsonl), so bench/wordmarks.py, wordfit.py and replay.py read it like any exam.

usage: exam_pizmon.py pairs <lyrics.json> <out pairs.json> [min lines=3]
           the pizmonim with a solo main recording and a second solo recording sharing timed lines
       exam_pizmon.py right <lyrics.json> <pairs.json> <mp3 dir> <name> [lines per pizmon=6]
           each shared line of the second recording as a take (every word sung)
       exam_pizmon.py skip <lyrics.json> <pairs.json> <mp3 dir> <name> <the right exam's name>
           the same takes with one word cut out (two letters or more, chosen at random, seeded by the take): its span
           from the server's own placement in the right run, a 10 ms crossfade at the join
       exam_pizmon.py rivalpage <lyrics.json> <pairs.json> <mp3 dir> <name> <the right exam's name> [gain over=-0.05]
           the bench checking its own labels: a "right" take for which the server found another line of the pizmon
           fitting as well or better (take.rival) is checked against THAT line as the page. Most of its words ticked
           there: the archive's line times are off for that recording, and the take is not the line it was filed as.
           Rows get 'rivalpage' (the line tried) — no planted word: what was sung is the question
       exam_pizmon.py repl <lyrics.json> <pairs.json> <mp3 dir> <name> <the right exam's name>
           (v6.3) the same takes with ANOTHER WORD sung in a word's place: the word's span (the server's own placement
           in the right run) replaced by the audio of another word of the same recording, from another of its takes
           (0.7 to 1.3 times as long, two consonants or more, other consonants; a 10 ms crossfade at each join) — as
           exam_voice.py PLANT=REPLACE does for a reader. Rows get 'planted' [the word] and 'repl' (the word sung
           instead, its take and span)
       exam_pizmon.py wline <lyrics.json> <pairs.json> <mp3 dir> <name> <the right exam's name>
           the same takes against ANOTHER line of the same pizmon (as many words, give or take two; seeded): its words,
           the hazzan's times for it — none of the page's words was sung. Rows get 'planted' (every word) and 'wline'
       exam_pizmon.py wclip <lyrics.json> <pairs.json> <mp3 dir> <name> <the right exam's name>
           (v6.5) the same takes, every word sung, against a hazzan clip that is NOT their line: the hazzan's times of
           the next timed line of his recording (the one before, for the last) — what the archive's scan finds on 1
           line in 18 (LAB_NOTES §49). The page's words are the take's own. Rows get 'wclip' (the line the clip holds)
env:   DK_URL (the server), DK_LAB_V (where exams are kept), DEGRADE=phone|noisy|<parts> (the take as a phone sends it)
       NOHAZ=1 (v6.5): the take is sent with NO hazzan — the line's words and the pizmon's id alone, as a line of a
       pizmon that has no timed recording. REVERSE=1: the take's audio turned back to front — a voice singing, and
       none of the page's words in it (what does a server with no hazzan tick there?)
The recordings (the second ones; the server fetches the hazzan's itself) are read from <mp3 dir>/<file name>: fetched
there beforehand, with David's leave — nothing here downloads."""
import sys, os, re, json, random, subprocess, struct, time
import requests
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
BASE = os.environ.get('DK_URL', 'http://127.0.0.1:7861'); OUT = os.environ.get('DK_LAB_V') or '.'
SOLO = re.compile(r'(Archives|Sayegh|Menaged|Shrem|MKairey|SSalem|Tawil|cabasso)', re.I)   # one voice, little or no accompaniment — the nearest the archive has to a student

def sync_lines(s, f):
    """a recording's timed lines {line: (t0, t1)} from the site's sync events (as tools/exam_archive.py)"""
    ev = [tuple(map(int, x.split(','))) for x in s['t'][f].split(';') if x]; out = {}
    for i, (t, k) in enumerate(ev):
        if k < 0 or k in out: continue
        t1 = ev[i + 1][0] / 10 if i + 1 < len(ev) else t / 10 + 8
        if 1.5 <= t1 - t / 10 <= 25: out[k] = (t / 10, t1)
    return out

def clip(path, a, b):
    return subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, a):.3f}', '-i', path, '-t', f'{b - a:.3f}', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True, timeout=120).stdout
def wav_of(pcm):
    return b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, 16000, 32000, 2, 16) + b'data' + struct.pack('<I', len(pcm)) + pcm
def cut_out(pcm, wa, wb):
    """the clip with [wa, wb] seconds gone, a 10 ms crossfade at the join (as exam_voice.cut_skip)"""
    import numpy as np
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32); i0 = max(0, int(round(wa * 16000))); i1 = min(len(x), max(i0, int(round(wb * 16000)))); f = 160
    head, tail = x[:i0], x[i1:]
    if len(head) >= f and len(tail) >= f:
        r = np.linspace(0, 1, f, dtype=np.float32); y = np.concatenate([head[:-f], head[-f:] * (1 - r) + tail[:f] * r, tail[f:]])
    else: y = np.concatenate([head, tail])
    return np.clip(y, -32768, 32767).astype(np.int16).tobytes()

def put_in(pcm, wa, wb, donor):
    """the clip with [wa, wb] seconds replaced by the donor's samples (int16 bytes), a 10 ms crossfade at each join"""
    import numpy as np
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32); d = np.frombuffer(donor, dtype=np.int16).astype(np.float32)
    i0 = max(0, int(round(wa * 16000))); i1 = min(len(x), max(i0, int(round(wb * 16000)))); f = 160
    head, tail = x[:i0], x[i1:]
    if len(head) >= f and len(tail) >= f and len(d) >= 2 * f:
        r = np.linspace(0, 1, f, dtype=np.float32)
        y = np.concatenate([head[:-f], head[-f:] * (1 - r) + d[:f] * r, d[f:-f], d[-f:] * (1 - r) + tail[:f] * r, tail[f:]])
    else: y = np.concatenate([head, d, tail])
    return np.clip(y, -32768, 32767).astype(np.int16).tobytes()
def agree_of(r, j):
    """a planted word is cut or replaced by the server's own span of it in the right run. Where that run has the take's
       likeness to the hazzan (v6.3: out.like), the path gives the word a place of its own: the share of the server's span
       that the path also gives the word. Low: one of the two placements is off, and the plant may have missed the word
       (rows get 'agree'; the fit and the counts can ask for it) -> 0..1, or None"""
    TW = r['out']['take']['words']; L = r['out'].get('like') or []
    if j >= len(L) or L[j].get('t0') is None or TW[j].get('t0') is None: return None
    a0, a1, b0, b1 = TW[j]['t0'], TW[j]['t1'], L[j]['t0'], L[j]['t1']
    return round(max(0.0, min(a1, b1) - max(a0, b0)) / max(1e-6, a1 - a0), 2)
FINALS = str.maketrans('ךםןףץ', 'כמנפצ')
def skel_of(w): return ''.join(c for c in (w or '').translate(FINALS) if c not in 'אעהוי')   # the consonants the ears can hold on to
def near(a, b):
    """consonants nearly the same: one's are the other's with a letter more or less, or one letter apart (as exam_voice.py)"""
    def sub(x, y):
        it = iter(y); return all(c in it for c in x)
    return sub(a, b) or sub(b, a) or (len(a) == len(b) and len(a) >= 3 and sum(x != y for x, y in zip(a, b)) <= 1)

if __name__ == '__main__':
    cmd = sys.argv[1]; S = json.load(open(sys.argv[2], encoding='utf-8'))['s']
    if cmd == 'pairs':
        need = int(sys.argv[4]) if len(sys.argv) > 4 else 3; pairs = []
        for pid, s in S.items():
            if pid.startswith('t') or not s.get('t') or s.get('b') not in s['t'] or not SOLO.search(s['b']): continue
            b = s['b']; lb = sync_lines(s, b)
            for o in s['t']:
                if o == b or not SOLO.search(o): continue
                common = sorted(set(lb) & set(sync_lines(s, o)))
                if len(common) >= need: pairs.append({'pid': pid, 'b': b, 'o': o, 'lines': common}); break
        json.dump(pairs, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False)
        print(f'{len(pairs)} pizmonim, {sum(len(p["lines"]) for p in pairs)} shared lines; second recordings to have at hand: {len({p["o"] for p in pairs})}')
        sys.exit(0)
    PAIRS = json.load(open(sys.argv[3], encoding='utf-8')); MP3, NAME = sys.argv[4], sys.argv[5]
    DG = None
    if os.environ.get('DEGRADE'):
        import degrade as DGM
        DG = DGM.parts(os.environ['DEGRADE'])
    P = os.path.join(OUT, f'exam_{NAME}.full.jsonl'); have = set()
    if os.path.exists(P):
        for l in open(P, encoding='utf-8'):
            try: r = json.loads(l); have.add((r['per'], r['ps']))
            except ValueError: pass
    jobs = []
    if cmd == 'right':
        per = int(sys.argv[6]) if len(sys.argv) > 6 else 6
        for p in PAIRS:
            s = S[p['pid']]; lb, lo = sync_lines(s, p['b']), sync_lines(s, p['o']); rnd = random.Random(int(re.sub(r'\D', '', p['pid']) or 0)); ks = list(p['lines']); rnd.shuffle(ks)
            for k in sorted(ks[:per]):
                if k >= len(s['l']) or not s['l'][k].strip(): continue
                da, db = lo[k][1] - lo[k][0], lb[k][1] - lb[k][0]
                if not (.5 <= da / db <= 2): continue   # the two recordings' times do not tell the same line
                jobs.append({'pid': p['pid'], 'k': k, 'b': p['b'], 'o': p['o'], 'tb': lb[k], 'to': lo[k], 'words': s['l'][k]})
    else:
        RIGHT = {}
        for l in open(os.path.join(OUT, f'exam_{sys.argv[6]}.full.jsonl'), encoding='utf-8'):
            try: r = json.loads(l); RIGHT[(r['per'], r['ps'])] = r
            except ValueError: pass
        BY = {p['pid']: p for p in PAIRS}
        for r in (RIGHT.values() if cmd == 'wline' else []):
            jb = r['job']; s = S[jb['pid']]; lb = sync_lines(s, jb['b']); nw = len(jb['words'].split())
            cand = [k for k in lb if k != jb['k'] and k < len(s['l']) and s['l'][k].strip() and s['l'][k].strip() != jb['words'].strip() and abs(len(s['l'][k].split()) - nw) <= 2]
            if not cand: continue
            k2 = random.Random(r['per'] * 1000 + r['ps']).choice(sorted(cand))
            jobs.append({**jb, 'words': s['l'][k2], 'tb': lb[k2], 'wline': k2})
        for r in (RIGHT.values() if cmd == 'wclip' else []):
            jb = r['job']; s = S[jb['pid']]; lb = sync_lines(s, jb['b']); other = lambda k: k < len(s['l']) and s['l'][k].strip() and s['l'][k].strip() != jb['words'].strip()
            nxt = [k for k in sorted(lb) if k > jb['k'] and other(k)]; prv = [k for k in sorted(lb, reverse=True) if k < jb['k'] and other(k)]
            if not (nxt or prv): continue
            k2 = (nxt or prv)[0]; jobs.append({**jb, 'tb': lb[k2], 'wclip': k2})
        norm = lambda x: ' '.join(re.sub(r'[^\u05d0-\u05ea ]', ' ', x).split())
        for r in (RIGHT.values() if cmd == 'rivalpage' else []):
            jb = r['job']; s = S[jb['pid']]; lb = sync_lines(s, jb['b']); rv = (r['out'].get('take') or {}).get('rival') or {}
            if rv.get('gain') is None or rv['gain'] <= float(sys.argv[7] if len(sys.argv) > 7 else -0.05) or not rv.get('line'): continue
            cand = [k for k in sorted(lb) if k != jb['k'] and k < len(s['l']) and norm(s['l'][k]) == norm(rv['line'])]
            if not cand: continue
            jobs.append({**jb, 'words': s['l'][cand[0]], 'tb': lb[cand[0]], 'rivalpage': cand[0]})
        if cmd == 'repl':
            # every word of the right run that could be sung in another's place: by recording, (take, word, letters, consonants, span, seconds)
            DON = {}
            for r in RIGHT.values():
                for t in r['out']['take']['words']:
                    if (t.get('n') or 0) >= 2 and t.get('t0') is not None and t['t1'] - t['t0'] >= .15:
                        DON.setdefault(r['job']['o'], []).append(((r['per'], r['ps']), r['job']['to'], t['w'], skel_of(t['w']), (t['t0'], t['t1']), t['t1'] - t['t0']))
            for r in RIGHT.values():
                TW = r['out']['take']['words']; rnd = random.Random(r['per'] * 1000 + r['ps'] + 7)
                cand = [j for j, t in enumerate(TW) if (t.get('n') or 0) >= 2 and t.get('t0') is not None and t['t1'] - t['t0'] >= .15]; rnd.shuffle(cand)
                for j in cand:
                    d = TW[j]['t1'] - TW[j]['t0']; sk = skel_of(TW[j]['w'])
                    pool = [v for v in DON.get(r['job']['o'], []) if v[0] != (r['per'], r['ps']) and .7 * d <= v[5] <= 1.3 * d and not near(sk, v[3])]
                    if not pool: continue
                    v = rnd.choice(sorted(pool, key=lambda v: (v[0], v[4])))
                    jobs.append({**r['job'], 'j': j, 'hole': [TW[j]['t0'], TW[j]['t1']], 'nw': len(TW), 'agree': agree_of(r, j), 'repl': {'w': v[2], 'take': list(v[0]), 'to': list(v[1]), 't': list(v[4])}}); break
        for r in (RIGHT.values() if cmd == 'skip' else []):
            TW = r['out']['take']['words']; cand = [j for j, t in enumerate(TW) if len(t.get('w') or '') >= 2 and t.get('t0') is not None and t['t1'] - t['t0'] >= .08]
            if len(TW) < 3 or not cand: continue
            j = random.Random(r['per'] * 1000 + r['ps']).choice(cand)
            jobs.append({**r['job'], 'j': j, 'skip_t': [TW[j]['t0'], TW[j]['t1']], 'nw': len(TW), 'agree': agree_of(r, j)})
    fl = open(P, 'a', encoding='utf-8'); t_start = time.time(); errs = 0
    print(f'{NAME}: {len(jobs)} takes ({len(have)} already there)', flush=True)
    for n, j in enumerate(jobs, 1):
        per, ps = int(re.sub(r'\D', '', j['pid']) or 0), j['k']
        if (per, ps) in have: continue
        path = os.path.join(MP3, j['o'])
        if not os.path.exists(path): errs += 1; print('  not at hand:', j['o'], flush=True); continue
        pcm = clip(path, j['to'][0] - .25, j['to'][1] + .25); extra = {}
        if cmd == 'skip': pcm = cut_out(pcm, *j['skip_t']); extra = {'planted': [j['j']], 'skip_t': j['skip_t'], 'agree': j.get('agree')}
        if cmd == 'repl':
            rp = j['repl']; base = max(0.0, rp['to'][0] - .25)   # (the donor take's clip began .25 s before its line, as this one's)
            don = clip(path, base + rp['t'][0], base + rp['t'][1])
            pcm = put_in(pcm, j['hole'][0], j['hole'][1], don); extra = {'planted': [j['j']], 'repl': {**rp, 'hole': j['hole']}, 'agree': j.get('agree')}
        if cmd == 'wline': extra = {'planted': list(range(len(j['words'].split()))), 'wline': j['wline']}
        if cmd == 'rivalpage': extra = {'rivalpage': j['rivalpage']}
        if cmd == 'wclip': extra = {'wclip': j['wclip']}
        if os.environ.get('REVERSE') == '1': pcm = b''.join(pcm[i:i + 2] for i in range(len(pcm) - 2, -1, -2)); extra = {**extra, 'planted': list(range(len(j['words'].split()))), 'reversed': 1}
        wav = wav_of(pcm)
        if DG: wav = DGM.degrade(wav, per * 1000 + ps, DG)
        hz = {} if os.environ.get('NOHAZ') == '1' else {'ref': j['b'], 't0': j['tb'][0], 't1': j['tb'][1]}
        try:
            r = requests.post(BASE + '/check', params={'words': j['words'], **hz, 'pid': j['pid']}, data=wav, headers={'Content-Type': 'application/octet-stream'}, timeout=900); out = r.json()
            if r.status_code != 200: errs += 1; print('  error', j['pid'], j['k'], str(out)[:120], flush=True); continue
        except Exception as e:
            errs += 1; print('  error', j['pid'], j['k'], str(e)[:120], flush=True); continue
        if cmd in ('skip', 'repl') and len(out['words']) != j['nw']: continue
        job = {k: j[k] for k in ('pid', 'k', 'b', 'o', 'tb', 'to', 'words')}
        fl.write(json.dumps({'per': per, 'ps': ps, 'pid': j['pid'], 'rec': j['o'], 'nikud': None, 'dur': round(j['to'][1] - j['to'][0] + .5, 2), 'job': job, **extra, 'out': out}, ensure_ascii=False) + '\n'); fl.flush()
        if n % 10 == 0: print(f'  {n}/{len(jobs)}  [{int(time.time() - t_start)} s]', flush=True)
    fl.close(); print(f'== {NAME}: done, {errs} errors [{int(time.time() - t_start)} s]')
