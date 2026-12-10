#!/bin/bash
# Pulls the newest server code from GitHub and restarts the service (the pages update by themselves; this is for app.py,
# letters.py, the heads). Needs your password for the restart.
#   bash update.sh
set -euo pipefail
DIR="$HOME/dikduk"; APP="$DIR/app"
git -C "$APP" pull --ff-only
sudo launchctl kickstart -k system/com.pizmonim.dikduk
echo "restarting (the models take a minute to load) …"
up=0
for i in $(seq 1 60); do
  if curl -fs -m 3 http://127.0.0.1:7860/health >/dev/null 2>&1; then up=1; break; fi
  sleep 3
done
if [ "$up" != 1 ]; then echo "not up after 3 minutes — see $DIR/logs/server.log"; exit 1; fi
curl -s http://127.0.0.1:7860/health | head -c 60; echo
# Whisper, the ear for sung lines, loads beside the server's start (its first load fetches 1 GB): say whether it is
# there. It broke once on this Mac and nothing said so (Dec 9). ears.py only reads /health.
"$DIR/venv/bin/python" "$APP/mac/ears.py" 90 || true
