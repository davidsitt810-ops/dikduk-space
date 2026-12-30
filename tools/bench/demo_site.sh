#!/bin/bash
# The demo site the embed's page tests open (http://127.0.0.1:8099): a site page of its own with this checkout's
# embed.js on it, talking to the dev server on 7861. Built fresh in <dir> on every call (so the embed is the current
# one), then served unless something already answers on 8099.
# usage: demo_site.sh <dir> [server = http://127.0.0.1:7861] [port = 8099]
#        pages: demo_th23.html (Tehillim 23, line 1), demo_th23_2.html (line 2), demo_follow.html
#               demo_fallback.html (the first of its two servers is dead), demo_primary.html (the second is), demo_alldead.html (both are)
D=${1:?a folder for the demo site}; API=${2:-http://127.0.0.1:7861}; PORT=${3:-8099}; R=$(cd "$(dirname "$0")/../.." && pwd); mkdir -p "$D"; D=$(cd "$D" && pwd)   # (v7.2) absolute: with a folder named from here ("../site") it did not come up
cp "$R/static/embed.js" "$D/embed.js"
for f in demo_th23_2.html demo_follow.html; do sed "s#http://127.0.0.1:7861#$API#g" "$R/tools/$f" > "$D/$f"; done
sed 's/data-th="23" data-line="2"/data-th="23" data-line="1"/' "$D/demo_th23_2.html" > "$D/demo_th23.html"
grep -q 'data-line="1"' "$D/demo_th23.html" || { echo "demo_th23.html: the line was not set"; exit 1; }
DEAD=http://127.0.0.1:1   # nothing answers there
two() { sed "s#data-api=\"[^\"]*\"#data-api=\"$2\"#" "$D/demo_th23_2.html" > "$D/$1"; grep -q "data-api=\"$2\"" "$D/$1" || { echo "$1: the servers were not set"; exit 1; }; }
two demo_fallback.html "$DEAD,$API"; two demo_primary.html "$API,$DEAD"; two demo_alldead.html "$DEAD,http://127.0.0.1:2"
if curl -s -m 3 -o /dev/null http://127.0.0.1:$PORT/embed.js; then echo "demo site refreshed in $D (already served on $PORT)"; exit 0; fi
( cd "$D" && exec setsid python3 -m http.server $PORT --bind 127.0.0.1 > "$D/http.log" 2>&1 < /dev/null & ) > /dev/null 2>&1
for i in $(seq 1 20); do sleep 0.5; curl -s -m 3 -o /dev/null http://127.0.0.1:$PORT/embed.js && { echo "demo site up on $PORT from $D, talking to $API"; exit 0; }; done
echo "the demo site did not come up"; exit 1
