"""An exam over a list of takes cut from recordings (a jobs file: bench/lt_jobs.py) — for a reader outside Tehillim,
where exam_voice.py's index of Rabbi Alouf does not reach. Each take goes to the server as a pointed line with its
rival lines and no hazzan; the server's whole answer is kept (exam_<name>.full.jsonl, as exam_voice.py FULLOUT=1), so
bench/replay.py reads it like any other exam: the correct reading, the five planted kinds, any rule.

usage: exam_items.py <jobs.json> <name>      env: DK_URL (the server), DK_LAB_V (where the exam is kept),
       DEGRADE=phone|noisy|<parts>, N=<the first N jobs only>. A stopped run goes on where it ended.
       GONE=1: a skipped word, planted in the TEXT — one word of another take's line (three letters or more, not a
       word of this line) written into the line at a random place (seeded by the take), with its nikud: the reader,
       who read the line as it is, "skipped" it. No splice in the audio, and with no hazzan nothing else knows the
       line (with a hazzan the cut of exam_voice.py PLANT=SKIP is the faithful one: he sang the word). Rows get
       'planted' [the word's place] and 'gone'.
       OTHER=1: another word said in a word's place, planted in the text the same way — one word of the line (three
       letters or more) rewritten as a foreign word with other consonants: the reader "said something else there".
       Rows get 'planted' and 'other'.
       WLINE=1: the wrong line — the take is checked against ANOTHER take's line (as many words, give or take one):
       none of the page's words was said. Rows get 'planted' (every word) and 'wline'.
       NONIKUD=1 (v6.5): the line is sent WITHOUT its nikud — a read line as free words, which a server with Whisper
       rates as it rates a sung line with no hazzan (words.MODEL['sungn']): does that logistic hold on READ speech?"""
import sys, os, json, subprocess, time, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
JOBS, NAME = sys.argv[1:3]; BASE = os.environ.get('DK_URL', 'http://127.0.0.1:7861'); OUT = os.environ.get('DK_LAB_V') or '.'
jobs = json.load(open(JOBS, encoding='utf-8'))['items']; ALL = list(jobs)   # (every take's line: a wrong line is drawn from all of them)
if os.environ.get('N'): jobs = jobs[:int(os.environ['N'])]
DG = None
if os.environ.get('DEGRADE'):
    import degrade as DGM
    DG = DGM.parts(os.environ['DEGRADE'])
P = os.path.join(OUT, f'exam_{NAME}.full.jsonl'); have = set()
if os.path.exists(P):
    for l in open(P, encoding='utf-8'):
        try: r = json.loads(l); have.add((r['per'], r['ps']))
        except ValueError: pass
GONE = bool(os.environ.get('GONE')); OTHER = bool(os.environ.get('OTHER')); WLINE = bool(os.environ.get('WLINE'))
SK = lambda w: ''.join(c for c in w.translate(str.maketrans('ךםןףץ', 'כמנפצ')) if c not in 'אעהוי')
if GONE or OTHER:
    import random
    pool = []   # (plain word, pointed word) of every job's line
    for j in jobs:
        ws, ns = j['words'].split(' '), j['nikud'].split(' ')
        if len(ws) == len(ns): pool += [(w, n) for w, n in zip(ws, ns) if len(w) >= 3]
def with_gone(j):
    """the job's line with a foreign word written in -> (words, nikud, its place) or None"""
    ws, ns = j['words'].split(' '), j['nikud'].split(' ')
    if len(ws) != len(ns): return None
    rnd = random.Random(j['per'] * 1000 + j['ps'])
    for _ in range(50):
        w, n = rnd.choice(pool)
        if w not in ws: break
    else: return None
    k = rnd.randrange(len(ws) + 1)
    return ' '.join(ws[:k] + [w] + ws[k:]), ' '.join(ns[:k] + [n] + ns[k:]), k
def with_other(j):
    """the job's line with one of its words rewritten as a foreign word of other consonants -> (words, nikud, its place) or None"""
    ws, ns = j['words'].split(' '), j['nikud'].split(' ')
    if len(ws) != len(ns): return None
    rnd = random.Random(j['per'] * 1000 + j['ps']); cand = [k for k, w in enumerate(ws) if len(w) >= 3 and len(SK(w)) >= 2]
    if not cand: return None
    k = rnd.choice(cand)
    for _ in range(80):
        w, n = rnd.choice(pool)
        if w not in ws and len(SK(w)) >= 2 and SK(w) != SK(ws[k]) and abs(len(w) - len(ws[k])) <= 1: break
    else: return None
    return ' '.join(ws[:k] + [w] + ws[k + 1:]), ' '.join(ns[:k] + [n] + ns[k + 1:]), k
def with_line(j):
    """another job's line (as many words, give or take one; seeded) for this job's take -> that job, or None"""
    import random
    nw = len(j['words'].split(' ')); cand = [o for o in ALL if o is not j and o['words'] != j['words'] and abs(len(o['words'].split(' ')) - nw) <= 1 and len(o['words'].split(' ')) == len(o['nikud'].split(' '))]
    return random.Random(j['per'] * 1000 + j['ps']).choice(cand) if cand else None
fl = open(P, 'a', encoding='utf-8'); t_start = time.time(); errs = 0
print(f'{NAME}: {len(jobs)} takes ({len(have)} already there)', flush=True)
for n, j in enumerate(jobs, 1):
    if (j['per'], j['ps']) in have: continue
    wav = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, j["t0"] - .25):.3f}', '-i', j['file'], '-t', f'{j["t1"] - j["t0"] + .5:.3f}', '-ac', '1', '-ar', '16000', '-f', 'wav', '-'], capture_output=True, timeout=120).stdout
    if DG: wav = DGM.degrade(wav, j['per'] * 1000 + j['ps'], DG)
    words, nik, extra = j['words'], j['nikud'], {}
    if GONE or OTHER:
        g = with_gone(j) if GONE else with_other(j)
        if g is None: continue
        words, nik, k = g; extra = {'planted': [k], 'gone' if GONE else 'other': 1}
    alts = j['alts']
    if WLINE:
        o = with_line(j)
        if o is None: continue
        words, nik, alts = o['words'], o['nikud'], o['alts']; extra = {'planted': list(range(len(words.split(' ')))), 'wline': o['id']}   # the page is another line; its rivals are its own (the line really read is not among them)
    try:
        r = requests.post(BASE + '/check', params={'words': words, **({} if os.environ.get('NONIKUD') == '1' else {'nikud': nik}), 'alts': alts}, data=wav, headers={'Content-Type': 'application/octet-stream'}, timeout=900); out = r.json()
        if r.status_code != 200: errs += 1; print('  error', j['id'], str(out)[:120], flush=True); continue
    except Exception as e:
        errs += 1; print('  error', j['id'], str(e)[:120], flush=True); continue
    if (GONE or OTHER) and len(out['words']) != len(words.split(' ')): continue   # the server split the line otherwise: the word's place is not known
    fl.write(json.dumps({'per': j['per'], 'ps': j['ps'], 'id': j['id'], 'nikud': nik, 'dur': round(j['t1'] - j['t0'] + .5, 2), **extra, 'out': out}, ensure_ascii=False) + '\n'); fl.flush()
    if n % 10 == 0: print(f'  {n}/{len(jobs)}  [{int(time.time() - t_start)} s]', flush=True)
fl.close(); print(f'== {NAME}: done, {errs} errors [{int(time.time() - t_start)} s]')
