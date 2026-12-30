"""The watch (.github/workflows/watch.yml), rehearsed (v7.2): its own steps, run as GitHub runs them (bash -e, outputs passed on),
with a made-up curl, gh and sleep, against /health answers of servers in every state it should tell apart. Each run may
say only what stands here: an alert too many teaches David to delete them, one too few is how a Mac ran a day without
Whisper with every run green (Dec 9). Needs bash, jq (both on GitHub's machines) and pyyaml; asks no server.
Another workflow file than ours: WATCH_YML=<file>."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import yaml
YML = os.environ.get('WATCH_YML') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.github', 'workflows', 'watch.yml')
DOC = yaml.safe_load(open(YML, encoding='utf-8')); JOB = DOC['jobs']['health']; TMP = tempfile.mkdtemp(prefix='t_watch_'); bad = []

STUB = r'''#!/bin/bash
# $W: mac, space (an answer a line, the last one stays; DOWN: none), clock (seconds since the run began), log, issues (number, open or closed, title), text<number> (what the issue says and each comment on it)
case ${0##*/} in
sleep) echo $(($(cat "$W/clock") + $1)) > "$W/clock";;
curl) url=""; m=0; while [ $# -gt 0 ]; do case $1 in -m) m=$2; shift;; http*) url=$1;; esac; shift; done
  case $url in "$MAC") k=mac;; "$SPACE") k=space;; "${MAC%health}"*) echo "page ${url##*/}" >> "$W/log"; exit 0;; *) echo "asked $url" >> "$W/log"; exit 97;; esac
  echo "ask $k at $(cat "$W/clock")" >> "$W/log"; a="$(head -1 "$W/$k")"; [ "$(wc -l < "$W/$k")" -le 1 ] || sed -i 1d "$W/$k"
  if [ "$a" = DOWN ]; then echo $(($(cat "$W/clock") + m)) > "$W/clock"; exit 22; fi; printf '%s' "$a";;
gh) [ "$1" = issue ] || exit 98; do=$2; shift 2; n=""; case $1 in --*) ;; *) n=$1; shift;; esac
  while [ $# -gt 0 ]; do case $1 in --title) t=$2;; --body) b=$2;; --jq) q=$2;; esac; shift 2>/dev/null; shift 2>/dev/null; done
  case $do in
  list) jq -Rn '[inputs | split("\t") | select(.[1] == "open") | {number: (.[0] | tonumber), title: .[2]}]' "$W/issues" | jq -r "$q";;
  create) n=$(($(wc -l < "$W/issues") + 1)); printf '%s\topen\t%s\n' $n "$t" >> "$W/issues"; printf 'open at %s: %s | %s\n' "$(cat "$W/clock")" "$t" "$(echo "$b" | tr '\n' ' ')" >> "$W/log"; printf '%s' "$b" | jq -Rs . > "$W/text$n";;
  view) jq -s '{body: .[0], comments: (.[1:] | map({body: .}))}' "$W/text$n" | jq -r "$q";;
  comment) printf 'word: %s | %s\n' "$(awk -F'\t' -v n="$n" '$1 == n {print $3}' "$W/issues")" "$b" >> "$W/log"; printf '%s' "$b" | jq -Rs . >> "$W/text$n";;
  close) t="$(awk -F'\t' -v n="$n" '$1 == n {print $3}' "$W/issues")"; tail -n 1 "$W/log" | grep -q "^word: $t |" || echo "no word with the closing" >> "$W/log"; echo "close: $t" >> "$W/log"
    awk -F'\t' -v OFS='\t' -v n="$n" '$1 == n {$2 = "closed"} {print}' "$W/issues" > "$W/i" && mv "$W/i" "$W/issues";;
  *) exit 98;; esac;;
esac
'''
BIN = os.path.join(TMP, 'bin'); os.makedirs(BIN)
for n in ('curl', 'gh', 'sleep'):
    with open(os.path.join(BIN, n), 'w') as f: f.write(STUB)
    os.chmod(os.path.join(BIN, n), 0o755)

def run(d, mac, space):
    """one run of the workflow -> (its log's lines, seconds it took by the made-up clock, what it printed)"""
    for k, L in (('mac', mac), ('space', space)):
        with open(os.path.join(d, k), 'w', encoding='utf-8') as f: f.write(''.join((x if isinstance(x, str) else json.dumps(x, separators=(',', ':'))) + '\n' for x in L))
    for k, s in (('clock', '0\n'), ('log', ''), ('out', '')): open(os.path.join(d, k), 'w').write(s)
    open(os.path.join(d, 'issues'), 'a').close()
    env = {**os.environ, 'PATH': BIN + os.pathsep + os.environ['PATH'], 'W': d, 'GITHUB_OUTPUT': os.path.join(d, 'out'), **{k: str(v) for k, v in JOB['env'].items() if '${{' not in str(v)}}; text = ''
    for s in JOB['steps']:
        got = dict(l.split('=', 1) for l in open(os.path.join(d, 'out'), encoding='utf-8').read().splitlines() if '=' in l)
        e = {**env, **{k: re.sub(r'\$\{\{\s*steps\.\w+\.outputs\.(\w+)\s*\}\}', lambda m: got.get(m.group(1), ''), str(v)) for k, v in (s.get('env') or {}).items()}}
        r = subprocess.run(['bash', '-e', '-c', s['run']], env=e, capture_output=True, text=True); text += r.stdout + r.stderr
        if r.returncode: text += f"\n[the step \"{s.get('name')}\" ended with {r.returncode}]"; bad.append(f"{os.path.basename(d)}: a step fails: {text[-300:]}"); break
    return open(os.path.join(d, 'log'), encoding='utf-8').read().splitlines(), int(open(os.path.join(d, 'clock')).read()), text

H = {'ok': True, 'version': 6.7, 'build': {'commit': 'c' * 40}, 'storage': {'takes': 'persistent', 'mirror': False, 'durable': True}, 'device': 'mps', 'uptime_s': 80000, 'pages_fetched': {'index.html': 1}, 'pages_failed': {},
     'lyrics': {'url': 'https://site/app/lyrics.json', 'err': None, 'read': 1, 'pizmonim': 445}, 'jobs': {'queued': 0, 'running': 0, 'plain': 0, 'ref': 0, 'training': 0}, 'sung_hint': {'on': True}, 'ears': {'whisper': {'size': 'small', 'tries': 1}, 'letter_head': True, 'vowel_head': True, 'student': True, 'fine_tuned': False, 'classifier_v2': True}}
SP = {**H, 'device': 'cpu', 'storage': {'takes': 'temporary', 'mirror': False, 'durable': False}}
def h(**k):
    J = copy.deepcopy(H)
    for a, v in k.items():
        *p, l = a.split('__'); d = J
        for x in p: d = d[x]
        d[l] = v
    return J
Q = lambda n, r=1: h(jobs__queued=n, jobs__running=r); QT = lambda n, k, r=1: {**Q(n, r), 'jobs_taken': k}; WH = lambda up=80000, **k: h(ears__whisper={'size': None, **k}, uptime_s=up)
DOWN, WHISPER, WHOLE, SPACE = 'Mac checker is down', 'Mac checker runs without Whisper', 'Mac checker is up but not whole', 'Space checker is down'
ok = ([H], [SP]); quiet = (); NOWORDS = {'url': None, 'err': 'site: ConnectionError', 'read': None, 'pizmonim': 0}
# name, then run after run: (the Mac's answers, the Space's), what is said: +title | words its text must have, *title | words of a comment on the open one, or -title | words of the comment it is closed with
S = [
 ('all well', (*ok, quiet)),
 ('the Mac is down, still down, back', (['DOWN'], [SP], ('+' + DOWN + ' | hf.space/try | server.log | no rebuild',)), (['DOWN'], [SP], quiet), (*ok, ('-' + DOWN,))),
 ('a restart: three tries missed', (['DOWN'] * 3 + [h(uptime_s=20, ears__whisper={'size': None, 'why': 'loading', 'tries': 1, 'again': False})], [SP], quiet)),
 ('a web page in the place of /health', (['<html>502</html>'], [SP], ('+' + DOWN,))),
 ('Whisper failed for good, then loaded', ([WH(why='ChunkedEncodingError: x', tries=30, again=False)], [SP], ('+' + WHISPER + ' | ChunkedEncodingError',)), ([WH(why='ChunkedEncodingError: x', tries=30, again=False)], [SP], quiet), (*ok, ('-' + WHISPER,))),
 ('Whisper: its first load, tried again, switched off', ([WH(300, why='loading', tries=1, again=False)], [SP], quiet), ([WH(1500, why='E: x', tries=9, again=True)], [SP], quiet), ([WH(why='off', tries=0, again=False)], [SP], quiet)),
 ('Whisper failed for good, then David switched it off', ([WH(why='E: x', tries=30, again=False)], [SP], ('+' + WHISPER,)), ([WH(300, why='loading', tries=1, again=False)], [SP], quiet), ([WH(why='off', tries=0, again=False)], [SP], ('-' + WHISPER + ' | switched off',))),
 ('Whisper still loading two days after the start', ([WH(172800, why='loading', tries=1, again=False)], [SP], ('+' + WHOLE + ' | still loading 48 h',)), (*ok, ('-' + WHOLE,))),
 ('no letter ear and no vowel ear, then mended', ([h(ears__letter_head=False, ears__vowel_head=False)], [SP], ('+' + WHOLE + ' | the letter ear did not load; the vowel ear did not load. | ears.py',)), ([h(ears__letter_head=False, ears__vowel_head=False)], [SP], quiet), (*ok, ('-' + WHOLE,))),
 ('no second throat ear', ([h(ears__classifier_v2=False)], [SP], ('+' + WHOLE + ' | second throat ear',))),
 ('no ear for students, no vowel hint, no sung ear', ([h(ears__student=False)], [SP], ('+' + WHOLE + " | the students' own voices did not load.",)), (*ok, ('-' + WHOLE,)), ([h(sung_hint={'on': False, 'why': "FileNotFoundError: 'sung_head.pt'"})], [SP], ('+' + WHOLE + " | the vowel hint of sung lines did not load (FileNotFoundError: 'sung_head.pt')",)), (*ok, ('-' + WHOLE,)),
   ([h(ears__sung_ear={'why': 'RuntimeError: x'})], [SP], ('+' + WHOLE + ' | the ear for sung words did not load (RuntimeError: x)',))),
 ('the hint and the sung ear switched off, or there', ([h(sung_hint={'on': False, 'why': 'off'}, ears__sung_ear={'why': 'off'})], [SP], quiet), ([h(ears__sung_ear='s1 0123abcd')], [SP], quiet)),
 ('on the slow processor', ([h(device='cpu')], [SP], ('+' + WHOLE + ' | it runs on the cpu',))),
 ('recordings in a temporary folder; copies that fail', ([h(storage={'takes': 'temporary', 'mirror': False, 'durable': False})], [SP], ('+' + WHOLE + ' | temporary folder',)), (*ok, ('-' + WHOLE,)), ([h(storage__mirror=True, storage__mirror_err='HTTPError: 401')], [SP], ('+' + WHOLE + ' | HTTPError: 401',))),
 ('its pages: one fetch that failed, then a good one', ([h(pages_failed={'index.html': 'ConnectionError'}), H], [SP], quiet)),
 ('its pages cannot be fetched', ([h(pages_failed={'index.html': 'ConnectionError'})], [SP], ('+' + WHOLE + ' | cannot fetch its pages | index.html: ConnectionError',))),
 ('the site\'s words: one read that failed, then a good one', ([h(lyrics=NOWORDS), H], [SP], quiet)),
 ('the site\'s words cannot be read, then can', ([h(lyrics=NOWORDS)], [SP], ('+' + WHOLE + ' | cannot read the site\'s words | site: ConnectionError | only Tehillim',)), (*ok, ('-' + WHOLE,))),
 ('the words are there, from the site\'s old address', ([h(lyrics={**NOWORDS, 'read': 1, 'pizmonim': 445})], [SP], quiet)),
 # how many checks were taken up (jobs_taken) tells a check that hangs from many people; without it, a server before v7.2, it stays a "may"
 ('a check hangs, one person waits', ([QT(1, 7)], [SP], ('+' + WHOLE + ' | its checks stand still: 2 not done | server.log | kickstart',)), ([QT(4, 7)], [SP], quiet), (*ok, ('-' + WHOLE,))),
 ('a check hangs, more and more wait', ([QT(3, 7), QT(5, 7), QT(8, 7), QT(12, 7)], [SP], ('+' + WHOLE + ' | its checks stand still: 13 not done',))),
 ('a check hangs and nobody waits', ([QT(0, 7)], [SP], ('+' + WHOLE + ' | its checks stand still: 1 not done',))),
 ('a busy evening: each place in the line is taken again', ([QT(3, 7), QT(3, 90), QT(4, 170), QT(4, 260)], [SP], quiet), ([QT(1, 300), QT(1, 300), QT(1, 300), QT(1, 301)], [SP], quiet), ([QT(0, 400), QT(0, 460), QT(0, 500), QT(0, 540)], [SP], quiet), ([QT(0, 0, 0)], [SP], quiet)),
 ('the older server: a check hangs, or many people', ([Q(1)], [SP], ('+' + WHOLE + ' | its checks may stand still: 1 waiting | /try',)), ([Q(4)], [SP], quiet), (*ok, ('-' + WHOLE,)), ([Q(3), Q(5), Q(8), Q(12)], [SP], ('+' + WHOLE + ' | may stand still: 12 waiting',))),
 ('a busy evening: the queue moves', ([Q(12), Q(12), Q(13), Q(11)], [SP], quiet), ([Q(2), Q(3), Q(1), Q(4)], [SP], quiet), ([Q(3), Q(0, 0), Q(5)], [SP], quiet), ([Q(0)], [SP], quiet)),
 ('people wait, and David updates', ([Q(3), 'DOWN', H], [SP], quiet)),
 ('a graver trouble comes while the alert of a small one is open', ([h(ears__classifier_v2=False)], [SP], ('+' + WHOLE + ' | second throat ear',)), ([h(ears__classifier_v2=False, storage={'takes': 'temporary', 'mirror': False, 'durable': False})], [SP], ('*' + WHOLE + ' | second throat ear | temporary folder',)),
   ([h(ears__classifier_v2=False, storage={'takes': 'temporary', 'mirror': False, 'durable': False})], [SP], quiet), ([{**QT(5, 9), 'storage': {'takes': 'temporary'}}], [SP], ('*' + WHOLE + ' | temporary folder | its checks stand still: 6',)), ([{**QT(7, 9), 'storage': {'takes': 'temporary'}}], [SP], quiet), (*ok, ('-' + WHOLE,))),
 ('the same trouble in other numbers and words is no news', ([h(storage__mirror_err='2026-12-26 03:00: 401', pages_failed={'index.html': 'E: a; b (1)'}, ears__whisper={'size': None, 'why': 'loading'}, uptime_s=7300)], [SP], ('+' + WHOLE + ' | GitHub fail (2026-12-26 03:00: 401) | index.html: E: a, b (1) | loading 2 h',)), ([h(storage__mirror_err='2026-12-26 09:15: ConnectionError; it is tried again', pages_failed={'embed.js': 'E: c; d (2)', 'index.html': 'E: a; e'}, ears__whisper={'size': None, 'why': 'loading'}, uptime_s=30000)], [SP], quiet)),
 ('long errors do not push the rest out', ([{**h(pages_failed={k: 'answered 503, not a whole ' + k + ' ' + 'x' * 90 for k in ('index.html', 'record.html', 'letters.html', 'hazzan.html', 'scripts.json', 'letters.json', 'embed.js')}, lyrics={**NOWORDS, 'err': ' · '.join(['site: ConnectionError: ' + 'y' * 120] * 3)}, jobs__queued=2, jobs__running=1), 'jobs_taken': 5}], [SP], ('+' + WHOLE + ' | fetch its pages | only Tehillim | its checks stand still: 3',))),
 ('two troubles at once', ([h(device='cpu', ears__whisper={'size': None, 'why': 'E: x', 'tries': 30, 'again': False})], [SP], ('+' + WHISPER, '+' + WHOLE + ' | it runs on the cpu'))),
 ('not whole, then down, then well', ([h(device='cpu')], [SP], ('+' + WHOLE,)), (['DOWN'], [SP], ('+' + DOWN,)), (*ok, ('-' + DOWN, '-' + WHOLE))),
 ('the Space is down, still down, back', ([H], ['DOWN'], ('+' + SPACE + ' | nobody is without a checker | SPACE_SETUP',)), ([H], ['DOWN'], quiet), (*ok, ('-' + SPACE,))),
 ('the Space slept; it is being rebuilt', ([H], ['DOWN'] * 2 + [SP], quiet), ([H], ['DOWN', '<html>building</html>', 'DOWN', 'DOWN', 'DOWN', SP], quiet)),
 ('both down, both back', (['DOWN'], ['DOWN'], ('+' + DOWN, '+' + SPACE)), (*ok, ('-' + DOWN, '-' + SPACE))),
 ('older servers: 5.5, 6.4 while it loads, 6.5.2', ([{'ok': True, 'version': 5.5, 'uptime_s': 99999, 'ears': {'letter_head': True, 'vowel_head': True}}], [SP], quiet), ([{'ok': True, 'version': 6.4, 'uptime_s': 60, 'ears': {'whisper': {'size': None, 'why': 'loading'}}}], [SP], quiet), ([{'ok': True, 'version': 6.52}], [{'ok': True}], quiet)),
]
def rehearse(k):
    name, *runs = S[k]; d = os.path.join(TMP, re.sub(r'\W+', '_', name)); os.makedirs(d); out = []
    for i, (mac, space, want) in enumerate(runs, 1):
        log, took, text = run(d, mac, space); said = []; faults = []
        for l in log:
            if l.startswith('close: ') and said and said[-1].startswith('word: ' + l[7:] + ' | '): said[-1] = l + said[-1][6 + len(l) - 7:]   # (its last word goes with the closing)
            elif l.startswith(('open at', 'word: ', 'close: ', 'no word', 'asked ')): said.append(l)
        if len(said) != len(want): faults.append(f'{len(said)} things said, not {len(want)}')
        for s, w in zip(said, want):
            t, *words = w[1:].split(' | ')
            if not re.match({'+': r'open at \d+', '*': 'word', '-': 'close'}[w[0]] + f': {re.escape(t)} \\| ', s): faults.append(f'not "{w[:60]}"')
            faults += [f'not a word of "{x}"' for x in words if x not in s]
        if took > JOB['timeout-minutes'] * 60 - 120: faults.append(f"{took} s: longer than the job may take")
        late = [s for s in said if s.startswith('open at') and 'Space' not in s.split('|')[0] and int(s.split()[2][:-1]) > 600]
        if late: faults.append('the Mac\'s alert waits longer than ten minutes')
        if i == 1 and ('pages' in name or 's words' in name) and (no := [p for p in ('lyrics', *PAGES.values()) if 'page ' + p not in log]): faults.append(f'not opened again before it is called a fault: {no}')
        out.append((f'{name}: run {i}, {took // 60} min', faults, said, text))
    return out
PAGES = {'index.html': 'try', 'record.html': 'record', 'letters.html': 'letters', 'hazzan.html': 'hazzan', 'scripts.json': 'scripts', 'letters.json': 'letters.json', 'embed.js': 'embed.js'}   # each file the server fetches (app.py STATIC_OK), and the address that makes it fetch it again
app = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app.py'), encoding='utf-8').read(); files = set(re.findall(r"'([\w.]+)':", re.search(r'^STATIC_OK = \{(.*)\}', app, re.M).group(1)))
if files != set(PAGES): bad.append(f'app.py fetches other files than the watch opens again: {sorted(files ^ set(PAGES))}')
P = DOC['permissions']
if P != {'issues': 'write', 'contents': 'read'}: bad.append(f'permissions: {P}')
with ThreadPoolExecutor(4) as pool:
    for L in pool.map(rehearse, range(len(S))):
        for what, faults, said, text in L:
            print(('ok   ' if not faults else 'FAIL ') + what + ': ' + (' // '.join(x[:110] for x in said) or 'nothing said'))
            if faults: bad.append(what); print('     ' + '; '.join(faults)); print('     | ' + text[-700:].replace('\n', '\n     | '))
shutil.rmtree(TMP, ignore_errors=True)
print('\nALL GOOD' if not bad else f'\n{len(bad)} BAD: ' + '; '.join(bad)); sys.exit(1 if bad else 0)
