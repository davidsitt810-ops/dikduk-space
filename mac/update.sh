#!/bin/bash
# Pulls the newest server code from GitHub and restarts the service (the pages update by themselves; this is for app.py,
# letters.py, the heads). No password: the service runs as you, and macOS starts it again when it ends, so ending it is a
# restart. Only when that cannot be done is the old way used, which asks for your password.
#   bash update.sh
# (v7.2) It ends by saying in plain words whether the new version runs and what it runs without. A version that does not
# start, dies again, or cannot check a recording and hear every word of it is taken back, and the one that ran before is
# started: until then this script gave up after some minutes ("not up"), and the Mac went on starting the broken version
# over and over. tools/t_update.py rehearses it. macOS has bash 3.2 and BSD tools: nothing newer than those here.
set -euo pipefail
DIR="$HOME/dikduk"; APP="$DIR/app"; LOG="$DIR/logs/server.log"; URL=http://127.0.0.1:7860; JOB=com.pizmonim.dikduk
LOCK="$DIR/update.lock"; RAN=refs/dikduk/ran; WAS=refs/dikduk/before   # RAN: the last version seen well on this Mac, WAS: the one before it (refs of the checkout; no pull moves them)
PAT='uvicorn app:ap[p] .*--port 7860'         # the server's process, as run.sh starts it
TAKE="$APP/tools/take_alouf_23_1.wav"          # Tehillim 23:1, read right, and what a page sends with it: the words, their nikud, the hazzan's line
WORDS=%D7%9E%D7%96%D7%9E%D7%95%D7%A8%20%D7%9C%D7%93%D7%95%D7%93%20%D7%99%D7%99%20%D7%A8%D7%A2%D7%99%20%D7%9C%D7%90%20%D7%90%D7%97%D7%A1%D7%A8
NIKUD=%D7%9E%D6%B4%D7%96%D6%B0%D7%9E%D6%A5%D7%95%D6%B9%D7%A8%20%D7%9C%D6%B0%D7%93%D6%B8%D7%95%D6%B4%D6%91%D7%93%20%D7%99%D6%B0%D7%94%D6%B9%D7%95%D6%B8%D6%A5%D7%94%20%D7%A8%D6%B9%D6%9D%D7%A2%D6%B4%D6%97%D7%99%20%D7%9C%D6%B9%D6%A3%D7%90%20%D7%90%D6%B6%D7%97%D6%B0%D7%A1%D6%B8%D6%BD%D7%A8
HAZZAN='ref=tehillim-023.mp3&t0=0.2&t1=5.9&pid=t23'
# what to type by hand. NEXT fetches this script itself first: when an older version is put back, an older script is too
NEXT='git -C ~/dikduk/app pull --ff-only; bash ~/dikduk/app/mac/update.sh'
ASIDE='rm -f ~/dikduk/app/.git/index.lock; git -C ~/dikduk/app stash -u'
T0=0; MIN=0; AT=""; DIRTY=""; PID=""; ASKED=""

g() { git -C "$APP" "$@"; }
health() { curl -fs -m 5 "$URL/health" 2>/dev/null || true; }
val() { printf '%s\n' "$1" | LC_ALL=C sed -n 's/.*"'"$2"'": *"\{0,1\}\([0-9a-f.]*\).*/\1/p'; }   # a number, a commit or a job's id out of an answer
dirty() { g --no-optional-locks status --porcelain 2>/dev/null || echo '?'; }   # the files that are not as the version on the disk has them (git would write something down here too, and fail when the disk is full)
# the end, when the server was not restarted: the version that runs is put back on the disk, or the new one would start,
# unwatched, when the Mac restarts. $1: why, $2: what may help
stop() {
  local own=""
  if g rev-parse -q --verify '@{u}' >/dev/null && ! g merge-base --is-ancestor HEAD '@{u}'; then own="mine-$(g log -1 --format=%h)"; fi   # a commit made on this Mac: it stays
  if [ -n "$own" ] && ! g merge-base --is-ancestor '@{u}' HEAD; then   # ... and is in the way of a newer version
    echo "$1 Nothing was changed. This Mac's folder holds a commit of its own that GitHub does not have, and with it no newer version can be fetched: $(g log -1 --format='%h %s')"
    echo "To put it aside (it is kept, under the name $own) and go on with the newest version:"; echo "  git -C ~/dikduk/app branch -f $own && git -C ~/dikduk/app reset --keep '@{u}' && bash ~/dikduk/app/mac/update.sh"; exit 1
  fi
  [ -n "$own" ] || [ "$(g rev-parse HEAD)" = "$AT" ] || g reset -q --keep "$AT" || true
  if { [ -n "$own" ] || [ "$(g rev-parse HEAD)" = "$AT" ]; } && [ "$(dirty)" = "$DIRTY" ]; then
    echo "$1 Nothing was changed$([ -z "$(health)" ] || echo ', the server runs on as it was')."; [ -z "${2:-}" ] || echo "$2"
  else   # git was stopped in the middle of its writing (a full disk, a Ctrl-C)
    echo "$1 The server was not touched, but its folder now holds parts of two versions, and it would start from those when the Mac restarts."
    echo "Put it right before that (is the disk full? then make room first):"; echo "  $ASIDE; git -C ~/dikduk/app reset --keep $AT"
  fi
  echo "To try again:"; echo "  $NEXT"; exit 1
}
ears() {   # which ears are there, and Whisper, which loads beside the start (its first load fetches 1 GB). It only reads /health. $1: how this script ends
  local free
  trap $'echo "\nOnly this last look was cut off: what stands above holds."; exit '"$1" INT TERM HUP
  "$DIR/venv/bin/python" "$APP/mac/ears.py" 90 || true
  # under 1 GB free the server keeps no recordings and no hazzan lines (app.room_ok), and says nothing on the page
  free="$(df -k "$DIR" | awk 'NR==2 {print int($4 / 1048576)}' || true)"
  [ "${free:-99}" -ge 5 ] || echo "disk: only $free GB free on this Mac. Under 1 GB the checker stops keeping recordings."
  exit "$1"
}
# true when ending the server is a restart: launchd knows the service, and its process (PID) is this user's
ours() {
  local i
  for i in $(seq 1 75); do   # fifteen seconds: one that cannot even be read is there for half a second in every ten
    PID="$(pgrep -f "$PAT" | tr '\n' ' ' || true)"
    launchctl print "system/$JOB" >/dev/null 2>&1 || return 1
    [ -z "$PID" ] || { kill -0 $PID 2>/dev/null; return; }
    sleep .2
  done
  return 1
}
password() { ASKED=1; if [ -t 0 ]; then sudo -v; else sudo -n -v; fi; }   # started in the background nobody can type it: sudo would stand at the terminal without a word, and this with it
restart() {   # with the password a service that launchd does not know (a setup that was cut short) is loaded
  local i way=end; ours || way=sudo; [ $way = end ] || password || return 1   # (sudo asks again when the fetch took longer than it remembers: five minutes)
  trap $'echo "\nCut off in the middle. Go on with this line, the version that ran before is still known:\n  $NEXT"; exit 1' INT TERM HUP
  T0=$(date +%s); MIN=0; kill $PID 2>/dev/null || true   # (one that was started by hand too: it would keep the port)
  for i in $(seq 1 30); do   # one that hangs does not hear it: after twenty seconds it is ended the hard way, as launchd does
    kill -0 $PID 2>/dev/null || break
    [ "$i" != 20 ] || kill -9 $PID 2>/dev/null || true
    sleep 1
  done
  [ $way = end ] || sudo launchctl kickstart -k "system/$JOB" || sudo launchctl bootstrap system "/Library/LaunchDaemons/$JOB.plist"
}
minute() {   # true once a minute: a sign of life is due. And sudo, once it was asked, is kept awake for the way back
  local m=$((($(date +%s) - T0) / 60)); [ $m -gt $MIN ] || return 1
  MIN=$m; [ -z "$ASKED" ] || sudo -n -v 2>/dev/null || true
}
verdict() {   # what a finished check says of that recording; false when it cannot be
  local n e
  case "$1" in *'"take":'*) ;; *) echo "  it answered, in a form that this script does not know"; return 0;; esac   # another version's form: no reason to take it back
  n="$(printf '%s\n' "$1" | LC_ALL=C grep -o '"said": *[0-9.eE+-]*' | LC_ALL=C awk -F: '$2 >= .5 {n++} END {print n + 0}' || true)"
  e="$(printf '%s\n' "$1" | LC_ALL=C grep -o '"[a-z_]*err":"[^"]*"' | head -n 3 || true)"
  if [ "$n" -lt 6 ]; then echo "  it heard only $n of its 6 words, and all of them are said in it"; return 1; fi
  case "$e" in '') echo "  it checked it, and all is well";; *ref_err*) echo "  the hazzan's side of the check failed: $e"; return 1;; *) echo "  it checked it, but a step failed: $e";; esac
}
# /health can answer while every check fails, stands still or hears nothing: a known recording goes through the queue, as a
# page's does. $1: so many seconds may pass in which nothing moves: nobody's check is taken before it, or its own has no end
one_check() {
  local a id t n q=0
  [ -f "$TAKE" ] || return 0
  echo "  it is given a recording to check …"
  a="$(curl -s -m 60 -w ' http=%{http_code}' -H 'Content-Type: audio/wav' --data-binary @"$TAKE" "$URL/check?job=1&words=$WORDS&nikud=$NIKUD&$HAZZAN" || true)"
  case "$a" in *http=503|*http=429) echo "  it is busy with people's checks, and took no more"; return 0;; esac
  id="$(val "$a" job)"; t=$(date +%s)
  while [ -n "$id" ] && [ $(($(date +%s) - t)) -lt "$1" ]; do   # by the clock: 90 looks at a server that stands still took 21 minutes
    sleep 2; ! minute || echo "  no answer to it yet …"
    a="$(curl -s -m 5 "$URL/job/$id" || true)"
    case "$a" in
      *'"state":"done"'*) verdict "$a"; return;;
      *'"state":"error"'*|*'"state":"gone"'*) break;;
      *'"state":"queued"'*) n="$(val "$a" queued)";;
      *'"state":"running"'*) n=-1;;
      *) continue;;
    esac
    [ "${n:-0}" -ge "$q" ] || t=$(date +%s); q=${n:-0}   # fewer wait than before, or it is its turn: that is no standing still
  done
  a="${a:0:300}"; echo "  it could not check it: ${a:-no answer}"; return 1
}
# true when one process, started after T0, has answered for a minute on end and then checks a recording. One answer is
# not enough: the old process can still answer just after the restart, and a version that dies soon after its start
# answers in between, for launchd starts it each time again. /health's uptime_s tells the processes apart
well() {
  local h now u b born=0 first=0 died=0
  while :; do
    sleep 3; h="$(health)"; now=$(date +%s)
    if minute && [ $first = 0 ]; then echo "  no answer yet after $MIN min (a start takes 1 to 3) …"; fi
    u="$(val "$h" uptime_s)"; b=$T0; [ -z "$u" ] || b=$((now - u))   # when this process was started
    if [ -n "$h" ] && [ $b -ge $((T0 - 5)) ]; then
      if [ $first = 0 ]; then echo "  it answers; a minute of watching whether it stays up …"; first=$now; born=$b
      elif [ $((b - born)) -gt 5 ]; then echo "  it died and was started again …"; first=$now; born=$b; died=$((died + 1)); [ $died -lt 2 ] || return 1
      elif [ $((now - first)) -ge 60 ]; then one_check 180; return; fi
    fi
    [ $((now - T0)) -lt $((first > 0 ? 450 : 360)) ] || return 1   # twice the longest start seen here, for the first answer
  done
}
log_end() {   # what the server itself said last (not its list of requests: this script's own fill it, and a key can stand in one)
  echo "The end of $LOG:"; tail -n 400 "$LOG" 2>/dev/null | grep -vE '"(GET|POST|HEAD|OPTIONS) ' | tail -n 25 | sed 's/^/  | /' || true
}

main() {   # in one function: the pull can replace this very file, and bash has read all of it by then
  local h run was up new old="" c
  # one at a time: two would pull and restart across each other (a link is made in one step; it points to our number)
  if ! ln -s $$ "$LOCK" 2>/dev/null; then
    c="$(readlink "$LOCK" || true)"
    case "$(ps -p "${c:-0}" -o command= 2>/dev/null || true)" in
      *update.sh*) echo "Another update is running (process $c). Wait until it has ended."; exit 1;;
    esac
    rm -f "$LOCK"; ln -s $$ "$LOCK"   # left behind by one that was cut off
  fi
  trap 'rm -f "$LOCK"' EXIT
  h="$(health)"; run="$(val "$h" commit)"; was="$(val "$h" version)"; up="$(val "$h" uptime_s)"; DIRTY="$(dirty)"
  AT="$(g rev-parse -q --verify "${run:-HEAD}^{commit}" 2>/dev/null || g rev-parse HEAD)"   # the version that runs (after a pull by hand the disk holds the new one already)
  trap $'stop "\nCut off."' INT TERM HUP
  # a password that the restart needs is asked for first: without it the new code would lie on the disk and start, unwatched, at the next reboot
  ours || password || stop "Without the password this cannot go on."
  # the version to go back to: the last one seen well here (the one that runs, if it can check a recording now. Not in its first
  # ten minutes: that can be the one whose watch was cut off; unless it is an older one, for that was put back by hand), else
  # the one that runs, else the one before the last pull. Not "what is on the disk": after a pull by hand that is the new one already
  if [ -n "$run" ]; then
    echo "First the version that runs now ($was), so that there is one to go back to:"
    T0=$(date +%s)
    if one_check 90 && { [ "${up:-0}" -ge 600 ] || g merge-base --is-ancestor "$run" "$RAN" 2>/dev/null; }; then
      c="$(g rev-parse -q --verify "$RAN" || true)"   # its watch was cut off, and it ran on: the one before it stays the way back
      if [ -n "$c" ] && [ "$c" != "$run" ] && g merge-base --is-ancestor "$c" "$run" 2>/dev/null; then g update-ref "$WAS" "$c" || true; fi
      g update-ref "$RAN" "$run" 2>/dev/null || true
    fi
  fi
  g pull --ff-only || stop "The new code could not be fetched (git says why, above)." "If git names files on this Mac that are in the way, or index.lock, this puts them aside:  $ASIDE"
  new="$(g rev-parse HEAD)"
  for c in "$RAN" "${run:-none}" 'HEAD@{1}'; do old="$(g rev-parse -q --verify "$c^{commit}" 2>/dev/null)" && break; done
  [ "$run" != "$new" ] || echo "Nothing newer on GitHub: the same version is started again."
  echo "restarting (the models take a minute or more to load) …"
  restart || stop "The server could not be restarted (why stands above), so the newest version was never started."
  if well; then
    [ -z "$old" ] || [ "$old" = "$new" ] || g update-ref "$WAS" "$old" || true
    g update-ref "$RAN" "$new" || true
    echo "The newest version runs: $(val "$(health)" version), commit ${new:0:7} (before: ${was:-no answer})."
    ears 0
  fi
  echo "The newest version (commit ${new:0:7}) does NOT work."; log_end
  if [ -z "$old" ]; then echo "There is no earlier version on this Mac to go back to."; exit 1; fi
  if [ "$old" = "$new" ]; then echo "It is the one that ran here before, so the update is not the cause: something on this Mac is."; exit 1; fi
  echo "Going back to the version that ran before (commit ${old:0:7}) …"
  if ! g reset -q --keep "$old"; then
    echo "git would not go back (it says why, above), and the newest version is still there. By hand:"
    echo "  $ASIDE; git -C ~/dikduk/app reset --keep $old && sudo launchctl kickstart -k system/$JOB"; exit 1
  fi
  restart || { echo "The version from before is on the disk again, but the server could not be restarted (why stands above). By hand:"; echo "  sudo launchctl kickstart -k system/$JOB"; exit 1; }
  if well; then
    echo "The version from before is back and runs: $(val "$(health)" version), commit ${old:0:7}. The newest one is NOT in use:"
    echo "pass on what stands above. When a newer one is out, update with this line:"; echo "  $NEXT"
    ears 1
  fi
  log_end
  if [ "$old" = "$(g rev-parse -q --verify "$RAN" 2>/dev/null)" ]; then echo "That one does not work now either, though it did on this Mac: so the update is not the cause, something on this Mac is."
  else echo "That one does not work either, and no other is known to have worked on this Mac. Pass on what stands above."; fi
  exit 1
}
main "$@"
