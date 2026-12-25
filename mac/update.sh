#!/bin/bash
# Pulls the newest server code from GitHub and restarts the service (the pages update by themselves; this is for app.py,
# letters.py, the heads). No password (v6.7): the service runs as you and macOS starts it again when it ends, so ending
# it is a restart. Only if that cannot be done is the old way used, which asks for your password.
#   bash update.sh
set -euo pipefail
DIR="$HOME/dikduk"; APP="$DIR/app"; SERVICE=system/com.pizmonim.dikduk; PAT='uvicorn app:ap[p] .*--port 7860'
git -C "$APP" pull --ff-only
OLD="$(pgrep -f "$PAT" || true)"
if [ -n "$OLD" ] && launchctl print "$SERVICE" >/dev/null 2>&1 && pkill -f "$PAT"; then
  # wait for the old one to be gone, so that what answers below is the new one
  for i in $(seq 1 30); do pgrep -f "$PAT" | grep -qxF "$OLD" || break; sleep 1; done
else
  sudo launchctl kickstart -k "$SERVICE"
fi
echo "restarting (the models take a minute to load) …"
up=0
for i in $(seq 1 80); do
  if curl -fs -m 3 http://127.0.0.1:7860/health >/dev/null 2>&1; then up=1; break; fi
  sleep 3
done
if [ "$up" != 1 ]; then echo "not up after 4 minutes — see $DIR/logs/server.log"; exit 1; fi
curl -s http://127.0.0.1:7860/health | head -c 60; echo
# Whisper, the ear for sung lines, loads beside the server's start (its first load fetches 1 GB): say whether it is
# there. It broke once on this Mac and nothing said so (Dec 9). ears.py only reads /health.
"$DIR/venv/bin/python" "$APP/mac/ears.py" 90 || true
# under 1 GB free the server keeps no recordings and no hazzan lines (app.room_ok), and says nothing on the page
FREE="$(df -k "$DIR" | awk 'NR==2 {print int($4 / 1048576)}')"
if [ "${FREE:-99}" -lt 5 ]; then echo "disk: only $FREE GB free on this Mac. Under 1 GB the checker stops keeping recordings."; fi
