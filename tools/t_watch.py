"""The ear alert (Dec 10): mac/ears.py's reading of which ears are missing, and .github/watch_ears.sh opening and
closing its one issue — run here with a made-up `gh` that only writes down what it was asked (no GitHub, no server).
David's Mac ran v6.4 for a day without Whisper and nothing said so; this is what tells him next time."""
import sys, os, json, subprocess, tempfile, stat
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, os.path.join(ROOT, 'mac'))
import ears as EARS

bad = []
def check(name, ok, got=None):
    if not ok: bad.append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else f'   got {got}'))

GOOD = {'letter_head': True, 'vowel_head': True, 'student': True, 'fine_tuned': False, 'classifier_v2': True}
def H(whisper, up, **ears): return {'ok': True, 'version': 6.51, 'uptime_s': up, 'ears': {'whisper': whisper, **GOOD, **ears}}
LOADED = {'size': 'small', 'layer': 10, 'rev': 'r', 'tries': 1}
BROKEN = {'size': None, 'why': "ChunkedEncodingError: ('Connection broken: IncompleteRead(84578579 bytes read, 882416501 more expected)'"}   # the Mac, Dec 10

# 1. which ears are missing
check('all loaded: nothing missing', EARS.missing(H(LOADED, 80000)) == [])
m = EARS.missing(H(BROKEN, 72487))
check('the Mac as it was found on Dec 10 (v6.4, 20 hours up, the download broken): Whisper is missing', len(m) == 1 and m[0].startswith('Whisper (the ear for sung lines) is not loaded, 20 h 8 min after the checker started: ChunkedEncodingError') and 'rated without it' in m[0], m)
check('the same in the checker\'s first 45 minutes: not yet (it may still be fetching)', EARS.missing(H(BROKEN, 44 * 60)) == [] and EARS.missing(H({'size': None, 'why': 'loading', 'tries': 1, 'again': False}, 600)) == [])
check('still trying after 45 minutes: missing', len(EARS.missing(H({'size': None, 'why': 'E: x', 'tries': 22, 'again': True}, 46 * 60))) == 1 and len(EARS.missing(H({'size': None, 'why': 'loading', 'tries': 1}, 50 * 60))) == 1)
check('given up (30 tries): missing', len(EARS.missing(H({'size': None, 'why': 'E: x', 'tries': 30, 'again': False}, 3000))) == 1)
check('Whisper switched off on purpose is not missing', EARS.missing(H({'size': None, 'why': 'off', 'tries': 0, 'again': False}, 90000)) == [])
m = EARS.missing(H(LOADED, 90000, vowel_head=False, classifier_v2=False))
check('a head that did not load is missing too, each on its line', len(m) == 2 and m[0].startswith('The vowel head') and m[1].startswith('The throat-letter classifier'), m)
check('no fine-tuned encoder is how the Mac runs: not missing', EARS.missing(H(LOADED, 90000, fine_tuned=False)) == [])
check('a checker that does not report its ears, or nothing at all: nothing said', EARS.missing({'ok': True, 'uptime_s': 90000}) == [] and EARS.missing({}) == [] and EARS.missing(None) == [])
check('a checker before Whisper (no such ear): nothing said about it', EARS.missing({'ok': True, 'uptime_s': 90000, 'ears': dict(GOOD)}) == [])
r = subprocess.run([sys.executable, os.path.join(ROOT, 'mac', 'ears.py'), '--missing'], input=json.dumps(H(BROKEN, 72487)), capture_output=True, text=True)
check('ears.py --missing prints the lines and ends well', r.returncode == 0 and r.stdout.startswith('Whisper (the ear for sung lines) is not loaded') and r.stdout.count('\n') == 1, (r.returncode, r.stdout, r.stderr))
r = subprocess.run([sys.executable, os.path.join(ROOT, 'mac', 'ears.py'), '--missing'], input='<html>502</html>', capture_output=True, text=True)
check('... and says so when it is not handed a /health answer', r.returncode == 3 and r.stdout == '', (r.returncode, r.stdout))

# 2. the alert's one issue, with a made-up gh: it answers `issue list` from a file and writes every call down
def alert(health, open_issue):
    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, 'calls'); gh = os.path.join(d, 'gh')
        # (each call ends with a record mark, so a body of several lines stays one call)
        open(gh, 'w').write('#!/bin/bash\nprintf \'%s\\036\' "$*" >> "$GH_LOG"\nif [ "$1 $2" = "issue list" ]; then printf \'%s\' "$GH_OPEN"; fi\n'); os.chmod(gh, os.stat(gh).st_mode | stat.S_IEXEC)
        hp = os.path.join(d, 'health.json'); open(hp, 'w').write(health if isinstance(health, str) else json.dumps(health))
        env = {**os.environ, 'PATH': d + os.pathsep + os.environ['PATH'], 'GH_LOG': log, 'GH_OPEN': open_issue, 'EARS_TITLE': 'Mac checker: an ear is missing'}
        r = subprocess.run(['bash', os.path.join(ROOT, '.github', 'watch_ears.sh'), hp], capture_output=True, text=True, env=env, cwd=ROOT)
        calls = [c for c in open(log).read().split('\x1e') if c] if os.path.exists(log) else []
        return r.returncode, r.stdout, [c for c in calls if not c.startswith('issue list')], calls
rc, out, did, calls = alert(H(BROKEN, 72487), '')
check('an ear missing and no alert open: ONE issue is opened, saying which ear, why, and what to do', rc == 0 and len(did) == 1 and did[0].startswith('issue create --title Mac checker: an ear is missing --body The Mac\'s checker is up, but at ') and 'Whisper (the ear for sung lines) is not loaded, 20 h 8 min after the checker started: ChunkedEncodingError' in did[0] and '1. bash ~/dikduk/app/mac/update.sh' in did[0] and 'mac/ears.py' in did[0] and 'server.log' in did[0], (rc, out, did))
check('... the issue list is asked for by the alert\'s own title', any('in:title "Mac checker: an ear is missing"' in c for c in calls), calls)
rc, out, did, _ = alert(H(BROKEN, 72487), '17')
check('an ear missing and the alert already open: nothing more is sent', rc == 0 and did == [] and 'already open' in out, (rc, out, did))
rc, out, did, _ = alert(H(LOADED, 5000), '17')
check('every ear back and the alert open: a comment, and it is closed', rc == 0 and len(did) == 2 and did[0].startswith('issue comment 17 --body Every ear is loaded again') and did[1] == 'issue close 17', (rc, out, did))
rc, out, did, _ = alert(H(LOADED, 5000), '')
check('every ear there and no alert: nothing', rc == 0 and did == [], (rc, out, did))
rc, out, did, _ = alert(H(BROKEN, 600), '')
check('the checker just restarted (10 minutes): no alert yet', rc == 0 and did == [], (rc, out, did))
rc, out, did, _ = alert('<html>bad gateway</html>', '')
check('an answer that is not /health: nothing done, and the run does not fail', rc == 0 and did == [] and 'could not read' in out, (rc, out, did))

# 3. the workflow calls it, only when the Mac answered, with the answer it got
wf = open(os.path.join(ROOT, '.github', 'workflows', 'watch.yml'), encoding='utf-8').read()
check('watch.yml keeps the Mac\'s answer and hands it to watch_ears.sh when the Mac is up', 'echo "$body" > "$RUNNER_TEMP/health.json"' in wf and "if: steps.mac.outputs.up == '1'" in wf and 'bash .github/watch_ears.sh "$RUNNER_TEMP/health.json"' in wf and 'actions/checkout@v4' in wf)
check('the down alert is as it was', 'TITLE: Mac checker is down' in wf and 'gh issue create --title "$TITLE"' in wf and 'Back up at' in wf)

print('\nALL GOOD' if not bad else f'\nFAILED: {bad}'); sys.exit(1 if bad else 0)
