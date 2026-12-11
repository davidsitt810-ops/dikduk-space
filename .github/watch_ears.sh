#!/bin/bash
# "Up, but an ear is missing" (David asked for it on Dec 10: his Mac ran a day without Whisper and nothing said so).
# The Mac's checker answered /health; mac/ears.py reads which ears should be there and are not. An ear still missing
# 45 minutes after the checker's start opens ONE issue — GitHub then emails David — and when every ear is loaded
# again the issue gets a comment and is closed (another email). It only reads; nothing here can change the server.
#   watch_ears.sh <the /health answer, a file>        env: EARS_TITLE, and gh's own (GH_TOKEN, GH_REPO)
set -uo pipefail
TITLE="${EARS_TITLE:-Mac checker: an ear is missing}"
if ! missing="$(python3 mac/ears.py --missing < "$1")"; then echo "could not read the ears from /health; nothing done"; exit 0; fi
open="$(gh issue list --state open --search "in:title \"$TITLE\"" --json number,title --jq "map(select(.title == \"$TITLE\"))[0].number // empty")" || { echo "could not list the issues; nothing done"; exit 0; }
if [ -z "$missing" ]; then
  echo "every ear is loaded (or the checker started less than 45 minutes ago)"
  if [ -n "$open" ]; then gh issue comment "$open" --body "Every ear is loaded again at $(date -u '+%Y-%m-%d %H:%M UTC')."; gh issue close "$open"; fi
elif [ -z "$open" ]; then
  gh issue create --title "$TITLE" --body "$(printf '%s\n\n%s\n\n%s\n%s\n%s\n%s' \
    "The Mac's checker is up, but at $(date -u '+%Y-%m-%d %H:%M UTC'):" \
    "$missing" \
    "What to do on the Mac mini:" \
    "1. bash ~/dikduk/app/mac/update.sh — it restarts the checker; a download that broke goes on where it stopped." \
    "2. ~/dikduk/venv/bin/python ~/dikduk/app/mac/ears.py — says where Whisper stands." \
    "3. tail -30 ~/dikduk/logs/server.log — the lines that start with whisper: say why a load failed.")"
else echo "still missing; alert #$open is already open:"; echo "$missing"; fi
