"""mac/update.sh, rehearsed (v7.2): the script itself, with bash and real git, on a made-up Mac. The Mac is a temporary home folder
with a checkout, and made-up sudo, launchctl, curl, sleep, date and server; its clock is only a number, so ten minutes of
waiting take a second. A version's file `how` says how its server behaves:
    LOAD  seconds from a start to the first answer (none: 99999)      DIES   it dies so many seconds after a start (0: never),
    MUTE  so many seconds after a start it takes the call and                and launchd starts it again ten seconds later
          never answers, nor ends when it is told to                  OLD    1: its /health names neither commit nor uptime
    CHECK what a check of a recording gives: ok (after TAKES seconds), err, 500, busy, die, freeze (nothing answers from then
          on), endless, stuck (nobody's check is taken any more), queue (14 people's go before it, 29 s each), deaf, five
          (one of the six words is not heard), empty (no words at all), noref (the hazzan's side fails), step (another
          step does), other (an answer of another form)
The server's process is this user's: it can be ended without a password, and launchd starts it again. It is not when m.root()
was said: then sudo is needed, which remembers a password for five minutes, and somebody types it once (m.env['TYPED']), in
a terminal (m.away: the script was started in the background, where nobody can).
Not rehearsed: a real launchd, macOS's own bash 3.2 (the last check reads the scripts for what it does not have).
No server, no models, nothing fetched: runs in the push checks. Other scripts than mac/'s: MAC_DIR=<their folder>."""
import json, os, pty, re, shutil, subprocess, sys, tempfile, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); MAC = os.path.abspath(os.environ.get('MAC_DIR') or os.path.join(ROOT, 'mac')); SH = os.path.join(MAC, 'update.sh'); TMP = tempfile.mkdtemp(prefix='t_update_')
def text(p): return open(p, encoding='utf-8').read()
NEXT = 'git -C ~/dikduk/app pull --ff-only; bash ~/dikduk/app/mac/update.sh'; GUIDE = text(os.path.join(ROOT, 'mac', 'README_MAC.md'))   # the line of the guide, and of the script when it did not end well

STUB = r'''#!/bin/sh
# one made-up command under eleven names. $SIM holds the clock (now), the server started last (svc), the one it replaced
# (old, until LINGER seconds later) and what was asked (calls). A bootout answers at once, though the service needs ENDS
# seconds to end, and no start is taken until then (as it seems to be on a real Mac: Homebrew waits for it too)
read -r now < "$SIM/now"; me=${0##*/}; app=$HOME/dikduk/app
if [ -e "$SIM/stop" ]; then read -r t w < "$SIM/stop"; case "$me $*" in *"$w"*) [ "$now" -lt "$t" ] || { mv "$SIM/stop" "$SIM/there"; /bin/sleep 9; };; esac; fi   # here somebody presses Ctrl-C
start() { echo "start" >> "$SIM/calls"; [ ! -e "$SIM/svc" ] || cp "$SIM/svc" "$SIM/old"; { cat "$app/how"; echo "T0=$((now + $1)); C=$(git -C "$app" rev-parse HEAD)"; } > "$SIM/svc"; echo $((now + LINGER)) > "$SIM/oldend"; }
age() { a=$((now - T0)); [ "$DIES" = 0 ] || { p=$((DIES + 10)); a=$((a % p)); [ $a -lt "$DIES" ] || a=-1; }; }
lives() {   # P: the number of the process that lives now (one that no machine has: nothing real can be hit)
  P=; [ ! -e "$SIM/unknown" ] || return 0; . "$SIM/svc"; age; if [ $a -lt 0 ] && [ -e "$SIM/old" ] && read -r end < "$SIM/oldend" && [ "$now" -lt "$end" ]; then . "$SIM/old"; age; fi
  [ $a -lt 0 ] || P=$((90000000 + now - a))
}
case $me in
sleep) case $1 in .*) f=0; [ ! -e "$SIM/tenths" ] || read -r f < "$SIM/tenths"; f=$((f + ${1#.})); echo $((f % 10)) > "$SIM/tenths"; set -- $((f / 10));; esac; echo $((now + $1)) > "$SIM/now";;
date) if [ "$1" = +%s ]; then echo "$now"; else exec /bin/date "$@"; fi;;
python) echo "python ${1##*/} at $(git -C "$app" log -1 --format=%s)" >> "$SIM/calls";;
git) case " $* " in *' pull '*) echo "git pull" >> "$SIM/calls"; [ ! -e "$SIM/slow" ] || echo $((now + 420)) > "$SIM/now"
    if [ -e "$SIM/full" ]; then   # the disk is full when git has written some of the files
      "$GIT" -C "$app" fetch -q origin; "$GIT" -C "$app" show FETCH_HEAD:how > "$app/how"; : > "$app/.git/index.lock"; echo 'error: unable to write file app.py' >&2; exit 1
    fi;; esac; exec "$GIT" "$@";;
sudo) echo "sudo $*" >> "$SIM/calls"; ok=0; [ ! -e "$SIM/ticket" ] || read -r ok < "$SIM/ticket"
  if [ "$now" -ge "$ok" ]; then
    [ "$1" != -n ] || exit 1
    [ ! -e "$SIM/hold" ] || /bin/sleep 1
    echo asked >> "$SIM/asked"; if [ "$(grep -c . "$SIM/asked")" -gt "$TYPED" ]; then echo $((now + 300)) > "$SIM/now"; echo 'sudo: timed out reading password' >&2; exit 1; fi
  fi
  echo $((now + 300)) > "$SIM/ticket"; case $1 in launchctl) exec "$@";; esac;;   # (what install.sh puts in /Library is not put there)
launchctl) [ $1 = print ] || echo "launchctl $*" >> "$SIM/calls"; if [ -e "$SIM/gone" ]; then read -r gone < "$SIM/gone"; [ "$now" -lt "$gone" ] || { rm "$SIM/gone"; : > "$SIM/unknown"; }; fi
  case $1 in
  kickstart) if [ -e "$SIM/unknown" ]; then echo 'Could not find service' >&2; exit 113; fi; start 0;;
  bootout) echo $((now + ENDS)) > "$SIM/gone";;
  print) [ ! -e "$SIM/unknown" ] || exit 113;;
  bootstrap) if [ -e "$SIM/gone" ]; then echo 'Bootstrap failed: 5: Input/output error' >&2; exit 5; fi; rm -f "$SIM/unknown"; start 0;;
  *) exit 64;; esac;;
pgrep) lives; [ -n "$P" ] || exit 1; echo "$P";;
kill|pkill) how=; case $1 in -[09]) how=$1; shift;; -f) lives; set -- "$P";; esac; lives; [ -n "$P" ] && [ "$P" = "$1" ] && [ ! -e "$SIM/root" ] || exit 1
  case $how in
  -0) ;;
  -9) echo 'kill -9' >> "$SIM/calls"; . "$SIM/svc"; if [ "$T0" -gt "$now" ]; then echo "T0=$now" >> "$SIM/svc"; else start 0; fi; echo "$now" > "$SIM/oldend";;
  '') if [ $a -ge "$MUTE" ] || { [ "$CHECK" = freeze ] && [ -n "$T1" ]; }; then exit 0; fi; start "$LINGER";;   # (one that hangs does not hear it)
  *) exit 64;; esac;;
df) echo 'Filesystem 1024-blocks Used Available Capacity Mounted on'; echo "/dev/x 494384795 1 ${DISK:-99999999} 1% /";;
curl) w=; m=99; p=; for a; do [ "$p" != -m ] || m=$a; p=$a; case $a in http*) url=$a;; *http_code*) w=1;; @*) [ -f "${a#@}" ] || exit 26;; esac; done
  say() { printf '%s' "$2"; if [ -n "$w" ]; then printf ' http=%s' "$1"; elif [ "$1" -ge 400 ]; then case $url in */health) exit 22;; esac; fi; exit 0; }
  mute() { echo $((now + m)) > "$SIM/now"; exit 28; }   # the caller's own limit ends it
  . "$SIM/svc"; age
  if [ $a -lt "$LOAD" ]; then   # it loads, or is dead: does the one before it still answer?
    [ -e "$SIM/old" ] && read -r end < "$SIM/oldend" && [ "$now" -lt "$end" ] || exit 7
    . "$SIM/old"; age; [ $a -ge "$LOAD" ] || exit 7
  fi
  [ $a -lt "$MUTE" ] || mute; [ "$CHECK" != freeze ] || [ -z "$T1" ] || mute
  case $url in
  */health) if [ "$OLD" = 1 ]; then say 200 "{\"ok\":true,\"version\":$V}"; fi
    say 200 "{\"ok\":true,\"version\":$V,\"build\":{\"commit\":\"$C\",\"commit_from\":\"git\"},\"device\":\"mps\",\"uptime_s\":$a,\"jobs\":{\"queued\":0}}";;
  */check*) echo "check $url" >> "$SIM/calls"; [ "$m" -ge 5 ] || mute; now=$((now + 5)); echo $now > "$SIM/now"; echo "T1=$now" >> "$SIM/svc"   # (5 s to take the recording in)
    case $CHECK in 500) say 500 'Internal Server Error';; busy) say 503 '{"err":"busy"}';; esac
    [ "$CHECK" != die ] || echo "T0=$((now + 10)); GONE=1" >> "$SIM/svc"; say 202 '{"job":"abcdef012345"}';;
  */job/*) if [ "$GONE" = 1 ]; then say 404 '{"err":"no such job","state":"gone"}'; fi
    p=$((now - T1)); one=.97; six=.97; more=
    case $CHECK in
    err) say 200 "{\"state\":\"error\",\"queued\":0,\"err\":\"name 'WHO' is not defined\"}";;
    endless) p=-1;; deaf) one=.01; six=.01;; five) one=.3;; noref) more=",\"ref_err\":\"name 'WHO' is not defined\"";; step) more=',"wh_err":"out of memory"';;
    stuck) say 200 "{\"state\":\"queued\",\"stage\":\"waiting for the server\",\"queued\":$((3 + p / 40))}";;   # (and more people come)
    queue) q=$((14 - p / 29)); [ $q -lt 1 ] || say 200 "{\"state\":\"queued\",\"stage\":\"waiting for the server\",\"queued\":$((q + p / 60))}"; p=$((p - 406));;
    esac
    [ $p -ge "$TAKES" ] || say 200 '{"state":"running","stage":"listening","queued":0}'
    [ "$CHECK" != other ] || say 200 '{"state":"done","queued":0,"result":{"lines":[{"heard":1}]}}'
    [ "$CHECK" != empty ] || say 200 '{"state":"done","queued":0,"result":{"words":["x"],"take":{"words":[]}}}'
    x="{\"w\":\"x\",\"n\":4,\"said\":$six}"; say 200 "{\"state\":\"done\",\"stage\":\"\",\"queued\":0,\"result\":{\"words\":[\"x\"],\"take\":{\"words\":[$x,$x,{\"w\":\"x\",\"said\":$one,\"n\":4},$x,$x,$x]}$more}}";;
  esac; exit 97;;
esac
'''
HOW = 'V=%s; LOAD=40; DIES=0; MUTE=9999999; CHECK=ok; TAKES=8; OLD=0; GONE=0; T1='
def git(at, *a): return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c', 'init.defaultBranch=main', '-C', at, *a], capture_output=True, text=True, check=True).stdout.strip()
def put(p, s, mode=0o644):
    with open(p, 'w', encoding='utf-8') as f: f.write(s)
    os.chmod(p, mode)

class Mac:
    """GitHub (hub, work) and a Mac whose checkout is at v2 and whose server has run it for two days"""
    def __init__(self, name, **v2):
        self.d = d = os.path.join(TMP, name); self.home = os.path.join(d, 'home'); dk = os.path.join(self.home, 'dikduk'); self.app = os.path.join(dk, 'app')
        self.work, self.sim, self.bin = (os.path.join(d, x) for x in ('work', 'sim', 'bin'))
        for p in (self.work, self.sim, self.bin, os.path.join(dk, 'logs'), os.path.join(dk, 'venv', 'bin')): os.makedirs(p)
        for n in ('sudo', 'launchctl', 'curl', 'sleep', 'date', 'git', 'pgrep', 'kill', 'pkill', 'df'): put(os.path.join(self.bin, n), STUB, 0o755)
        put(os.path.join(dk, 'venv', 'bin', 'python'), STUB, 0o755)
        put(os.path.join(dk, 'logs', 'server.log'), 'device: mps\nINFO: 1.2.3.4 - "GET /takes?key=sesame HTTP/1.1" 200 OK\nNameError: name \'WHO\' is not defined\n')
        self.env = {**os.environ, 'HOME': self.home, 'SIM': self.sim, 'PATH': self.bin + ':' + os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1', 'GIT': shutil.which('git'), 'LINGER': '0', 'ENDS': '0', 'TYPED': '1', 'BASH_FUNC_kill%%': '() { env kill "$@"; }'}; self.pw = 0; self.away = False   # (bash has a kill of its own: a function goes before it)
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', os.path.join(d, 'hub')], check=True); git(self.work, 'init', '-q', '-b', 'main'); git(self.work, 'remote', 'add', 'origin', 'file://' + os.path.join(d, 'hub'))
        for p in ('mac', 'tools'): os.makedirs(os.path.join(self.work, p))
        shutil.copy(SH, os.path.join(self.work, 'mac', 'update.sh')); put(os.path.join(self.work, 'mac', 'ears.py'), ''); put(os.path.join(self.work, 'tools', 'take_alouf_23_1.wav'), 'sound'); put(os.path.join(self.work, 'notes'), 'a\n')
        self.push('v1', V='6.4'); subprocess.run(['git', 'clone', '-q', '--depth', '1', 'file://' + os.path.join(d, 'hub'), self.app], check=True)
        self.push('v2', **{'V': '6.52', **v2}); git(self.app, 'pull', '-q', '--ff-only')
        put(os.path.join(self.sim, 'svc'), open(os.path.join(self.app, 'how')).read() + f'\nT0=0; C={self.at()}\n'); self.set('now', '200000'); self.set('calls', '')
    def set(self, name, s=''): put(os.path.join(self.sim, name), s)
    def root(self): self.set('root'); self.pw = 1; return self   # the server's process is not this user's: the restart needs the password
    def up(self, s): self.set('svc', re.sub(r'T0=\d+', f'T0={int(self.got("now")) - s}', self.got('svc')))   # it was started so many seconds ago
    def got(self, name): return open(os.path.join(self.sim, name)).read()
    def push(self, title, files=None, **how):
        """a new version on GitHub, whose server behaves so"""
        put(os.path.join(self.work, 'how'), '; '.join([HOW % how.get('V', '6.7')] + [f'{k}={v}' for k, v in how.items()]) + '\n')
        for p, s in (files or {}).items(): put(os.path.join(self.work, p), s) if s is not None else os.remove(os.path.join(self.work, p))
        git(self.work, 'add', '-A'); git(self.work, 'commit', '-q', '-m', title); git(self.work, 'push', '-q', 'origin', 'main')
    def at(self, what='HEAD'):
        r = subprocess.run(['git', '-C', self.app, 'rev-parse', '-q', '--verify', what], capture_output=True, text=True); return r.stdout.strip()
    def disk(self): return git(self.app, 'log', '-1', '--format=%s')
    def runs(self):
        """the version that answers now, by the made-up /health"""
        r = subprocess.run([os.path.join(self.bin, 'curl'), 'http://127.0.0.1:7860/health'], env=self.env, capture_output=True, text=True).stdout; return r and str(json.loads(r)['version'])
    def start(self, line=None):
        for n in ('calls', 'asked'): self.set(n)
        self.set('ticket', '0'); term, end = (None, subprocess.DEVNULL) if self.away else pty.openpty()
        p = subprocess.Popen(['bash', os.path.join(self.app, 'mac', 'update.sh')] if line is None else ['bash', '-c', line], env=self.env, stdin=end, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        if term is not None: os.close(end); p.term = term
        return p
    def update(self, p=None, line=None):
        t = int(self.got('now')); p = p or self.start(line)
        try: self.out = p.communicate(timeout=120)[0]
        except subprocess.TimeoutExpired: os.killpg(p.pid, 9); raise   # it has no end
        if hasattr(p, 'term'): os.close(p.term)
        self.rc = p.returncode; self.took = int(self.got('now')) - t; self.asked = len(self.got('asked').split())
        self.calls = self.got('calls').split('\n'); self.starts = self.calls.count('start'); return self
    def cut(self, what, after=0):
        """Ctrl-C (or the window is closed) at the first command that says this, so many seconds from now or later (that command waits for it: one that was cut off in its writing would leave the clock empty)"""
        self.set('stop', f'{int(self.got("now")) + after} {what}\n'); there = os.path.join(self.sim, 'there'); p = self.start()
        while not os.path.exists(there) and p.poll() is None: time.sleep(.01)
        if p.poll() is None: os.killpg(p.pid, 15); os.remove(there)
        return self.update(p)
    def said(self, start): return next((l.strip() for l in self.out.split('\n') if l.startswith('  ' + start)), 'false')   # a line it says to type

T = []
def case(f): T.append(f); return f
def well(m, disk, v): return [('ends well', m.rc == 0), ('the password is asked once' if m.pw else 'no password is asked', m.asked == m.pw), ('the new version is on the disk and runs', (m.disk(), m.runs()) == (disk, v)), ('it says which version runs', f'runs: {v}' in m.out), ('the ears are asked', any(c.startswith('python ears.py') for c in m.calls)), ('no lock is left', not os.path.lexists(os.path.join(m.home, 'dikduk', 'update.lock')))]
def back(m, disk='v2', v='6.52'): return [('ends with an error', m.rc == 1), ('the password is asked once' if m.pw else 'no password is asked', m.asked == m.pw), ('the version from before is on the disk and runs', (m.disk(), m.runs()) == (disk, v)), ('it says that the new one does not work', 'does NOT work' in m.out), ('... and that the old one is back', f'is back and runs: {v}' in m.out), ('... and how to update next time', m.said('git') == NEXT), ('no lock is left', not os.path.lexists(os.path.join(m.home, 'dikduk', 'update.lock')))]
def untouched(m, disk='v2'): return [('ends with an error', m.rc == 1), ('the disk is as it was', m.disk() == disk), ('nothing was restarted', m.starts == 0), ('it says so', 'Nothing was changed, the server runs on as it was' in m.out), ('... and how to go on', m.said('git') == NEXT)]

@case
def all_well():
    m = Mac('all_well'); m.push('v3'); m.update()
    return m, well(m, 'v3', '6.7') + [('one restart', m.starts == 1), ('the old one may end what it is at', 'kill -9' not in m.calls), ('the fetch comes after the look at the version that runs', [c.split(' http')[0] for c in m.calls[:3]] == ['check', 'git pull', 'start']), ('two recordings were checked: by the version that ran, and by the new one', sum(c.startswith('check ') for c in m.calls) == 2), ('it is not hasty: a minute of answers', m.took >= 100), ('and remembers the version, and the one before', [m.at('refs/dikduk/ran'), m.at('refs/dikduk/before')] == [m.at(), m.at('HEAD^')])]
@case
def all_well_with_the_password():
    m = Mac('all_well_root').root(); m.push('v3'); m.update(); return m, well(m, 'v3', '6.7') + [('one restart', m.starts == 1), ('the password comes first, before the fetch', [c.split(' http')[0] for c in m.calls[:3]] == ['sudo -v', 'check', 'git pull'])]
@case
def never_answers_and_the_password_is_needed():
    m = Mac('never_root').root(); m.push('v3', LOAD=99999); m.update(); return m, back(m) + [('two restarts', m.starts == 2)]
@case
def never_answers_then_a_mended_one():
    m = Mac('never'); m.push('v3', LOAD=99999); m.update(); r = back(m) + [('two restarts', m.starts == 2), ('back within nine minutes', m.took < 540), ('the end of the log is shown, without the requests and their keys', "NameError: name 'WHO'" in m.out and 'sesame' not in m.out)]
    m.push('v4', V='6.71'); m.update(); return m, r + well(m, 'v4', '6.71')
@case
def takes_the_call_and_never_answers():
    m = Mac('hang'); m.push('v3', MUTE=0); m.update(); return m, back(m) + [('back within nine minutes', m.took < 540)]
@case
def dies_at_its_start():
    m = Mac('dies1'); m.push('v3', DIES=1); m.update(); return m, back(m)   # (without a password too, though it is hardly ever there to be ended)
@case
def answers_after_four_minutes():
    m = Mac('late'); m.push('v3', LOAD=240); m.update(); return m, well(m, 'v3', '6.7') + [('one restart', m.starts == 1), ('it says that it waits', 'no answer yet after 3 min' in m.out)]
@case
def answers_after_five_and_a_half():
    m = Mac('later'); m.push('v3', LOAD=330); m.update(); return m, well(m, 'v3', '6.7') + [('one restart', m.starts == 1)]
@case
def answers_and_dies_again():
    m = Mac('dies'); m.push('v3', DIES=60); m.update(); return m, back(m) + [('it says that it died', 'it died and was started again' in m.out), ('back within six minutes', m.took < 360)]
@case
def dies_after_fifty_seconds():
    m = Mac('dies50'); m.push('v3', DIES=90); m.update(); return m, back(m)
@case
def stops_answering():
    m = Mac('stops'); m.push('v3', MUTE=70); m.update(); return m, back(m) + [('back within eleven minutes', m.took < 660)]
@case
def was_down_before_and_the_new_one_runs():
    m = Mac('down_ok'); m.push('v3'); m.set('svc', m.got('svc') + 'LOAD=999999\n'); m.update(); return m, well(m, 'v3', '6.7')
@case
def was_down_before_and_the_new_one_does_not_run():
    m = Mac('down_bad'); m.push('v3', LOAD=99999); m.set('svc', m.got('svc') + 'LOAD=999999\n'); m.update(); return m, back(m)
@case
def the_one_that_ran_hangs():
    m = Mac('hung', MUTE=100); m.push('v3'); m.update(); return m, well(m, 'v3', '6.7') + [('it is ended all the same', 'kill -9' in m.calls), ('... and soon', m.took < 200)]
@case
def nothing_newer():
    m = Mac('nothing'); m.update(); return m, well(m, 'v2', '6.52') + [('one restart all the same', m.starts == 1), ('it says so', 'Nothing newer' in m.out)]
@case
def nothing_newer_and_it_does_not_start():
    m = Mac('nothing_bad'); put(os.path.join(m.app, 'how'), HOW % '6.52' + '; LOAD=99999\n'); m.update()
    return m, [('ends with an error', m.rc == 1), ('one restart: no older version is tried', m.starts == 1), ('the disk is as it was', m.disk() == 'v2'), ('it says that the update is not the cause', 'the update is not the cause' in m.out)]
@case
def a_local_change_in_the_way():
    m = Mac('dirty'); m.push('v3', files={'notes': 'theirs\n'}); put(os.path.join(m.app, 'notes'), 'mine\n'); m.update(); r = untouched(m) + [('his change is kept', text(os.path.join(m.app, 'notes')) == 'mine\n'), ('git says which file', 'notes' in m.out), ('and what to do', 'puts them aside:  ' in m.out)]
    subprocess.run(['bash', '-c', m.out.split('puts them aside:  ')[-1].split('\n')[0]], env=m.env, capture_output=True); m.update(line=m.said('git')); return m, r + well(m, 'v3', '6.7') + [('his change was put aside, not lost', 'mine' in git(m.app, 'stash', 'show', '-p'))]
@case
def an_untracked_file_in_the_way():
    m = Mac('untracked'); m.push('v3', files={'new.txt': 'theirs\n'}); put(os.path.join(m.app, 'new.txt'), 'mine\n'); m.update(); return m, untouched(m) + [('his file is kept', open(os.path.join(m.app, 'new.txt')).read() == 'mine\n')]
@case
def a_local_change_elsewhere_lives_through_the_way_back():
    m = Mac('dirty_ok'); m.push('v3', LOAD=99999); put(os.path.join(m.app, 'notes'), 'mine\n'); m.update(); return m, back(m) + [('his change is kept', open(os.path.join(m.app, 'notes')).read() == 'mine\n')]
@case
def a_commit_made_on_the_mac():
    "a mend made on the Mac and committed there, and a newer version on GitHub: the pull is refused, and the commit was taken off the branch without a word. The line it says puts it aside, and works"
    r = []
    for runs in False, True:   # the server started again since that commit: then it runs it, and only "To try again" was said, which can never help
        m = Mac(f'own{runs:d}'); put(os.path.join(m.app, 'mine.txt'), 'mended here\n'); git(m.app, 'add', '-A'); git(m.app, 'commit', '-q', '-m', 'mended on the Mac'); own = m.at()
        if runs: m.update(); r += [('nothing newer: it starts with his commit', m.rc == 0 and m.disk() == 'mended on the Mac')]
        m.push('v3')
        for line in None, NEXT: m.update(line=line); r += [('ends with an error', m.rc == 1), ('nothing was restarted', m.starts == 0), ('the commit stays where it is', m.disk() == 'mended on the Mac' and os.path.exists(os.path.join(m.app, 'mine.txt'))), ('it is named', 'mended on the Mac' in m.out and 'Nothing was changed' in m.out)]
        m.update(line=m.said('git')); r += well(m, 'v3', '6.7') + [('his commit is kept, under the name that was said', m.at('mine-' + git(m.app, 'rev-parse', '--short', own)) == own)]
    return m, r
@case
def a_commit_made_on_the_mac_and_no_network():
    "nothing newer on GitHub, and GitHub out of reach: that was laid at the door of the commit, and the line it said took the mend out of use"
    m = Mac('own_nonet'); put(os.path.join(m.app, 'mine.txt'), 'mended here\n'); git(m.app, 'add', '-A'); git(m.app, 'commit', '-q', '-m', 'mended on the Mac'); os.rename(os.path.join(m.d, 'hub'), os.path.join(m.d, 'gone')); m.update()
    return m, untouched(m, 'mended on the Mac') + [('the commit is not blamed', 'mine-' not in m.out), ('git says why', 'fatal' in m.out)]
@case
def no_network():
    m = Mac('nonet'); m.push('v3'); os.rename(os.path.join(m.d, 'hub'), os.path.join(m.d, 'gone')); m.update(); return m, untouched(m)
@case
def no_password():
    m = Mac('nopass').root(); m.push('v3'); m.env['TYPED'] = '0'; m.update(); return m, untouched(m)
@case
def in_the_background_and_a_password_is_needed():
    "nobody can type it there: sudo would wait at the terminal for ever, without a word in the file. It says so, and its line works in a terminal"
    m = Mac('away').root(); m.push('v3'); m.away = True; m.update(); r = untouched(m) + [('nobody is asked', m.asked == 0), ('it says why', 'Without the password' in m.out)]
    m.away = False; m.update(line=m.said('git')); return m, r + well(m, 'v3', '6.7')
@case
def too_old_to_name_its_commit():
    m = Mac('old', OLD=1); m.push('v3', LOAD=99999); m.update(); return m, back(m)
@case
def the_pull_replaces_the_script():
    m = Mac('self'); m.push('v3', files={'mac/update.sh': '#!/bin/bash\n' + 'echo REPLACED; exit 9\n' * 900}); m.update(); return m, well(m, 'v3', '6.7') + [('the script that was started did it', 'REPLACED' not in m.out)]
@case
def pulled_by_hand_first():
    m = Mac('byhand'); m.push('v3', LOAD=99999); git(m.app, 'pull', '-q', '--ff-only'); m.update(); return m, back(m)
@case
def neither_runs():
    m = Mac('neither', LOAD=99999); m.push('v3', LOAD=99999); m.set('svc', m.got('svc') + 'LOAD=40\n'); m.update()
    return m, [('ends with an error', m.rc == 1), ('the version from before is on the disk', m.disk() == 'v2'), ('it says that the update is not the cause', 'does not work now either, though it did on this Mac: so the update is not the cause' in m.out), ('and claims nothing', 'is back' not in m.out)]
@case
def the_disk_is_nearly_full():
    m = Mac('room'); m.push('v3'); m.env['DISK'] = '3000000'; m.update(); r = well(m, 'v3', '6.7') + [('it says so', 'only 2 GB free' in m.out)]; m.env['DISK'] = '6000000'; m.update(); return m, r + [('and only then', 'GB free' not in m.out)]
@case
def two_at_once():
    m = Mac('two'); m.push('v3'); m.set('hold'); a = m.start(); lock = os.path.join(m.home, 'dikduk', 'update.lock'); t = time.time()
    while not os.path.lexists(lock) and a.poll() is None and time.time() - t < 20: time.sleep(.01)
    b = m.start(); out = b.communicate(timeout=60)[0]; m.update(a)
    return m, well(m, 'v3', '6.7') + [('the second is turned away', b.returncode == 1 and 'Another update is running' in out), ('one restart', m.starts == 1)]
@case
def a_lock_left_behind():
    m = Mac('stale'); m.push('v3'); os.symlink('999999', os.path.join(m.home, 'dikduk', 'update.lock')); m.update(); return m, well(m, 'v3', '6.7')
@case
def cut_off_then_another_bad_one():
    m = Mac('cut'); m.push('v3', LOAD=99999); m.cut('/health', 150)   # v3 is started, and does not come up
    r = [('the one that was cut off says what to do', 'Cut off in the middle' in m.out and m.said('git') == NEXT)]; m.push('v4', V='6.71', LOAD=99999); m.update(line=NEXT); return m, r + back(m)
@case
def every_check_fails():
    m = Mac('check_err'); m.push('v3', CHECK='err'); m.update(); return m, back(m) + [('it says why', "name 'WHO' is not defined" in m.out.split('does NOT work')[0])]
@case
def a_check_is_a_500():
    m = Mac('check_500'); m.push('v3', CHECK=500); m.update(); return m, back(m)
@case
def a_check_kills_it():
    m = Mac('check_die'); m.push('v3', CHECK='die'); m.update(); return m, back(m)
@case
def busy_with_people():
    m = Mac('busy'); m.push('v3', CHECK='busy'); m.update(); return m, well(m, 'v3', '6.7') + [('it does not claim a check', 'it checked it' not in m.out.split('restarting')[-1])]
@case
def fourteen_people_before_it():
    m = Mac('queue'); m.push('v3', CHECK='queue', TAKES=170); m.update(); return m, well(m, 'v3', '6.7') + [('its own check is waited for', m.took > 660)]
@case
def a_slow_check():
    m = Mac('slow'); m.push('v3', TAKES=150); m.update(); return m, well(m, 'v3', '6.7')
@case
def nobodys_check_is_taken():
    m = Mac('stuck'); m.push('v3', CHECK='stuck'); m.update(); return m, back(m) + [('back within nine minutes', m.took < 540)]
@case
def a_check_never_ends():
    m = Mac('endless'); m.push('v3', CHECK='endless'); m.update(); return m, back(m) + [('back within nine minutes', m.took < 540)]
@case
def a_check_freezes_the_server():
    m = Mac('freeze'); m.push('v3', CHECK='freeze'); m.update(); return m, back(m) + [('back within nine minutes', m.took < 540)]
@case
def it_hears_nothing():
    m = Mac('deaf'); m.push('v3', CHECK='deaf'); m.update(); return m, back(m) + [('it says so', 'heard only 0 of its 6 words' in m.out)]
@case
def it_does_not_hear_one_word():
    m = Mac('five'); m.push('v3', CHECK='five'); m.update(); return m, back(m) + [('it says so', 'heard only 5 of its 6 words' in m.out)]
@case
def the_hazzans_side_fails():
    m = Mac('noref'); m.push('v3', CHECK='noref'); m.update(); return m, back(m) + [('it says so', "hazzan's side of the check failed" in m.out and "name 'WHO' is not defined" in m.out.split('does NOT work')[0])]
@case
def another_step_fails():
    m = Mac('step'); m.push('v3', CHECK='step'); m.update(); return m, well(m, 'v3', '6.7') + [('it says so', 'a step failed: "wh_err":"out of memory"' in m.out)]
@case
def its_answer_has_no_words():
    m = Mac('empty'); m.push('v3', CHECK='empty'); m.update(); return m, back(m)
@case
def an_answer_of_another_form():
    m = Mac('other'); m.push('v3', CHECK='other'); m.update(); return m, well(m, 'v3', '6.7') + [('it does not call that well', 'in a form that this script does not know' in m.out)]
@case
def the_recording_is_gone():
    m = Mac('norec'); m.push('v3', files={'tools/take_alouf_23_1.wav': None}); m.update(); return m, well(m, 'v3', '6.7')
@case
def the_one_that_ran_checks_nothing_and_the_new_one_does():
    m = Mac('sick', CHECK='endless'); m.push('v3'); m.update(); return m, well(m, 'v3', '6.7')
@case
def none_is_known_to_work():
    m = Mac('sick2', CHECK='err'); m.push('v3', LOAD=99999); m.update()
    return m, [('ends with an error', m.rc == 1), ('the version that ran before is on the disk and answers', (m.disk(), m.runs()) == ('v2', '6.52')), ('it does not blame the Mac', 'no other is known to have worked' in m.out and 'something on this Mac is' not in m.out)]
@case
def back_by_hand_then_a_bad_one():
    """the guide's line for the version before goes there, also when it is typed twice; and at once that one is the one to go back to"""
    m = Mac('byhand2'); m.push('v3'); m.update(); r = well(m, 'v3', '6.7'); hand = re.search(r'`(git -C ~/dikduk/app reset --keep [^`]*)`', GUIDE).group(1); m.env['TYPED'] = '9'
    for n in ('once', 'twice'): m.update(line=hand); r += [(f'by hand to the version before ({n})', m.rc == 0 and m.disk() == 'v2')]
    m.env['TYPED'] = '1'; m.set('now', str(int(m.got('now')) + 60)); m.push('v4', V='6.8', LOAD=99999); m.update(); return m, r + back(m)
@case
def back_by_hand_after_the_way_back():
    """... and it does not go forward to the version that was just taken back"""
    m = Mac('byhand3'); m.push('v3'); m.update(); m.push('v4', V='6.8', LOAD=99999); m.update(); r = back(m, 'v3', '6.7'); m.update(line=re.search(r'`(git -C ~/dikduk/app reset --keep [^`]*)`', GUIDE).group(1))
    return m, r + [('not to v4', m.disk() == 'v2')]
@case
def cut_off_twice_on_one_day():
    m = Mac('day'); m.up(7200); m.push('v3', LOAD=99999); m.cut('/health', 150); m.push('v4', V='6.71', LOAD=99999); m.update(); return m, back(m)
@case
def cut_off_and_again_twenty_minutes_later():
    "by then v3 itself counts as a version seen well here, and the way back led nowhere: git did not know the name"
    m = Mac('cut_late'); m.push('v3'); m.cut('/health', 75); m.up(1200); m.update(line=NEXT); r = well(m, 'v3', '6.7'); m.update(line=re.search(r'`(git -C ~/dikduk/app reset --keep [^`]*)`', GUIDE).group(1))
    return m, r + [('the way back leads to v2', m.disk() == 'v2')]
@case
def cut_off_and_it_dies_later():
    """v3 answers and checks well, but does not live long; its watch was cut off, and the line this says is used at once"""
    m = Mac('later_dies'); m.push('v3', DIES=95); m.cut('/health', 75); r = [('v3 answers', m.runs() == '6.7')]; m.update(line=NEXT); return m, r + back(m)
@case
def cut_off_at_the_password():
    m = Mac('cut0').root(); m.push('v3'); m.cut('sudo -v'); return m, untouched(m)
@case
def cut_off_in_the_fetch():
    m = Mac('cut1'); m.push('v3', files={'.git-hook': ''}); put(os.path.join(m.app, '.git', 'hooks', 'post-merge'), '#!/bin/sh\nsleep 1\n', 0o755); m.cut('sleep 1'); return m, untouched(m)   # (the files are there when it is cut)
@case
def cut_off_at_the_ears():
    m = Mac('cut2'); m.push('v3'); m.cut('ears.py'); return m, [('ends well', m.rc == 0), ('it does not send him to do it again', 'Cut off' not in m.out and 'what stands above holds' in m.out), ('v3 runs', (m.disk(), m.runs()) == ('v3', '6.7')), ('and is remembered', m.at('refs/dikduk/ran') == m.at())]
@case
def the_fetch_takes_seven_minutes():
    """... and he went away after typing the password: what was fetched must not wait on the disk for the Mac's next start"""
    m = Mac('slowpull').root(); m.push('v3'); m.set('slow'); m.update(); r = untouched(m) + [('it does not blame the new one', 'does NOT work' not in m.out), ('one question is left unanswered, not two', m.took < 800)]
    os.remove(os.path.join(m.sim, 'slow')); m.update(line=m.said('git')); return m, r + well(m, 'v3', '6.7')
@case
def the_fetch_takes_seven_minutes_and_he_is_there():
    m = Mac('slowpull2').root(); m.push('v3'); m.set('slow'); m.env['TYPED'] = '2'; m.update(); return m, well(m, 'v3', '6.7')[2:]
@case
def pulled_by_hand_and_no_password():
    m = Mac('byhand_nopass').root(); m.push('v3'); m.env['TYPED'] = '0'; m.update(line=NEXT); return m, untouched(m)
@case
def the_disk_is_full_in_the_fetch():
    m = Mac('full'); m.push('v3'); m.set('full'); m.update()
    r = [('ends with an error', m.rc == 1), ('nothing was restarted', m.starts == 0), ('it says that the disk holds a mixture, not that all is as it was', 'parts of two versions' in m.out and 'Nothing was changed' not in m.out)]
    os.remove(os.path.join(m.sim, 'full')); subprocess.run(['bash', '-c', m.said('rm')], env=m.env, capture_output=True); r += [('its line puts that right', (m.disk(), git(m.app, 'status', '--porcelain')) == ('v2', ''))]
    m.update(line=m.said('git')); return m, r + well(m, 'v3', '6.7')
@case
def the_old_process_still_answers():
    m = Mac('linger').root(); m.env['LINGER'] = '100'; m.push('v3', LOAD=99999); m.update(); return m, back(m)
@case
def launchd_does_not_know_the_service():
    m = Mac('unknown'); m.push('v3'); m.set('unknown'); m.pw = 1; m.update(); return m, well(m, 'v3', '6.7') + [('it is loaded', any('bootstrap system /Library/LaunchDaemons/com.pizmonim.dikduk.plist' in c for c in m.calls))]
@case
def no_earlier_version():
    m = Mac('first'); shutil.rmtree(m.app); m.push('v3', LOAD=99999); subprocess.run(['git', 'clone', '-q', '--depth', '1', 'file://' + os.path.join(m.d, 'hub'), m.app], check=True); m.set('svc', HOW % '0' + '; LOAD=999999; T0=0\n'); m.update()
    return m, [('ends with an error', m.rc == 1), ('it says so', 'no earlier version' in m.out), ('one restart', m.starts == 1)]
@case
def installed_again_while_the_old_one_still_ends():
    """install.sh's and fix_tunnel.sh's own lines, from bootout to bootstrap"""
    m = Mac('again'); r = []
    for f in ('install.sh', 'fix_tunnel.sh'):
        s = open(os.path.join(MAC, f), encoding='utf-8').read(); k = s.index('sudo launchctl bootout system/"$LABEL"'); part = s[k:s.index('\n', s.index('launchctl bootstrap system "$PLIST"', k))]
        for ends in (0, 4, 25):
            m.env['ENDS'] = str(ends); t = int(m.got('now')); p = subprocess.run(['bash', '-c', 'set -euo pipefail; LABEL=x; PLIST=/x.plist\n' + part], env=m.env, capture_output=True, text=True); took = int(m.got('now')) - t
            r.append((f'{f}: the new service is started when the old one takes {ends} s to end ({p.stderr.strip()[:60]})', p.returncode == 0)); r.append((f'{f}: no longer than it takes ({took} s)', took <= ends + 1))
    return m, r
@case
def installed_again_and_for_the_first_time():
    """install.sh, whole: code that is there stays as it is (the newest one on GitHub does not start); without any it is fetched"""
    r = []
    for name, first in (('again', False), ('first', True)):
        m = Mac('install_' + name); hub = 'file://' + os.path.join(m.d, 'hub'); os.makedirs(os.path.join(m.sim, 'brew', 'bin')); put(os.path.join(m.sim, 'brew', 'bin', 'python3.12'), '#!/bin/sh\n', 0o755)
        for n, s in (('uname', 'case $1 in -s) echo Darwin;; *) echo arm64;; esac'), ('xcode-select', ''), ('security', ''), ('brew', 'echo "$SIM/brew"')): put(os.path.join(m.bin, n), '#!/bin/sh\n' + s + '\n', 0o755)
        m.env.update(USER='x', GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0=f'url.{hub}.insteadOf', GIT_CONFIG_VALUE_0='https://github.com/davidsitt810-ops/dikduk-space.git'); m.push('v3', **({} if first else {'LOAD': 99999}))
        if first: shutil.rmtree(m.app); m.set('svc', HOW % '0' + '; LOAD=999999; T0=0\n'); m.set('unknown')
        m.update(line=f"bash '{os.path.join(MAC, 'install.sh')}'"); r += [(f'{name}: ends well', m.rc == 0 and 'Done. The server runs' in m.out), (f'{name}: the right version is there and runs', (m.disk(), m.runs()) == (('v3', '6.7') if first else ('v2', '6.52'))), (f'{name}: it says how to get the newest', (NEXT in m.out) != first)]
    return m, r

def as_a_page_sends_it():
    """update.sh's own recording goes with the words, their nikud and the hazzan's line of Tehillim 23:1, as this repository has them; the guide has the script's own line"""
    L = json.load(open(os.path.join(ROOT, 'lyrics_tehillim.json'), encoding='utf-8'))['s']['t23']; ev = [int(e.split(',')[0]) / 10 for e in L['t']['tehillim-023.mp3'].split(';')]; m = Mac('sends'); m.push('v3'); m.update(); no = []
    for c in m.calls:
        if c.startswith('check '):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(c.partition('?')[2]).items()}; want = {'job': '1', 'words': L['l'][0], 'nikud': L['ln'][0], 'ref': 'tehillim-023.mp3', 't0': str(ev[0]), 't1': str(ev[1]), 'pid': 't23'}
            if q != want: no.append(f'it sends {q}, a page {want}')
    if not os.path.exists(os.path.join(ROOT, 'tools', 'take_alouf_23_1.wav')): no.append('tools/take_alouf_23_1.wav is not here')
    if f'`{NEXT}`' not in GUIDE: no.append(f'README_MAC.md does not have the line {NEXT}')
    return no

def parses():
    """bash reads every script that has no other test (a quote left open in install.sh was seen by nobody)"""
    return [r.stderr.strip()[:200] for d in (MAC, os.path.join(ROOT, 'tools', 'bench')) for f in sorted(os.listdir(d)) if f.endswith('.sh') for r in [subprocess.run(['bash', '-n', os.path.join(d, f)], capture_output=True, text=True)] if r.returncode]

def bash32():
    """what macOS's own bash (3.2) and BSD tools do not have, in the Mac's scripts; and a name that runs into a letter outside ASCII, which bash 3.2 can read as part of it"""
    no = r'declare -A|local -A|mapfile|readarray|\$\{\w+(\^|,,|@)|&>>|\|&|;;&|;&|coproc|\bwait -n|sed -i|date -d|grep -\w*P|readlink -f|(?<![-\w])timeout \d|\bflock\b|printf .%\(|head -n -|tail --|\bstat -c|\bsort -V|\bxargs -r|\\[|?+]|\$\w+[^\x00-\x7f]'; out = []
    for f in sorted(os.listdir(MAC)):
        if f.endswith('.sh'):
            for n, l in enumerate(open(os.path.join(MAC, f), encoding='utf-8'), 1):
                if re.search(no, l.split(' # ')[0] if not l.lstrip().startswith('#') else ''): out.append(f'{f}:{n}: {l.strip()[:100]}')
    return out

if __name__ == '__main__':
    t0 = time.time(); bad = 0; only = sys.argv[1:]
    def run(f):
        try: return f, *f()
        except Exception as e: return f, None, [(f'the rehearsal itself broke: {type(e).__name__}: {str(e)[:200]}', False)]
    with ThreadPoolExecutor(4) as ex:
        for f, m, r in ex.map(run, [f for f in T if not only or f.__name__ in only]):
            no = [n for n, ok in r if not ok]; bad += bool(no)
            print(('ok   ' if not no else 'FAIL ') + f.__name__.replace('_', ' ') + (f' ({m.took // 60} min {m.took % 60:02d} s on its clock)' if m is not None and hasattr(m, 'took') else '') + ('' if not no else ': NOT ' + '; NOT '.join(no)))
            if (no or only) and m is not None and hasattr(m, 'out'): print('\n'.join('       | ' + l for l in m.out.split('\n')))
    more = [(as_a_page_sends_it, "the script's own recording is sent as a page sends it, and the guide has the script's line"), (parses, 'bash reads mac/*.sh and tools/bench/*.sh'), (bash32, 'nothing in mac/*.sh that bash 3.2 or the BSD tools lack')]
    for f, what in more:
        if not only or f.__name__ in only: b = f(); bad += bool(b); print(f'ok   {what}' if not b else f'FAIL {what}: NOT\n  ' + '\n  '.join(b))
    shutil.rmtree(TMP, ignore_errors=True); n = len(T) + len(more)
    print(f'{n - bad} of {n} rehearsals ended as they should, in {time.time() - t0:.0f} s' if not only else ''); sys.exit(1 if bad else 0)
