# The dikduk server on the Mac mini

Three scripts, run in Terminal on the Mac, in this order. Each one can be run again safely.

1. **Install** — `bash ~/dikduk/app/mac/install.sh`
   Installs ffmpeg, cloudflared and Python 3.12 with Homebrew, clones the GitHub repo to `~/dikduk/app`, makes a
   Python environment (torch 2.4.1 and transformers 4.44.2 pinned, as in the repo's Dockerfile; the rest current),
   downloads the three models (about 3.6 GB, once: the two wav2vec2 ears and Whisper small, into `~/dikduk/hf`), and
   installs the server as a system service (`com.pizmonim.dikduk`) that starts at boot and restarts if it dies, on
   the Mac's GPU (`DK_DEVICE=mps` in `~/dikduk/env`). It asks for your Mac password for the service and to stop the
   Mac from sleeping. At the end it prints the running version (`up: version 6.52 · device mps …`).
   If Homebrew or the command-line tools are missing it stops and says what to install first.
2. **Public address** — `bash ~/dikduk/app/mac/tunnel.sh dikduk.thepizmonim.com`
   A Cloudflare Tunnel: the Mac dials out, nothing is opened on the router. Step 1 opens the browser for the
   Cloudflare login (your account; pick the domain). It adds one DNS record for that name and nothing else, and
   installs the tunnel as a service. Use another name if you prefer (`checker.thepizmonim.com`); it must be in a
   domain that is in your Cloudflare account.
3. **Speed** (optional) — `~/dikduk/venv/bin/python ~/dikduk/app/mac/bench.py --mps`
   Times a pasuk check and six letter takes on the CPU, then the same on the Mac's GPU (MPS), and says whether the
   numbers came out the same. install.sh already sets `DK_DEVICE=mps`; if the numbers ever differ, set
   `DK_DEVICE=cpu` in `~/dikduk/env` and `sudo launchctl kickstart -k system/com.pizmonim.dikduk`.

Afterwards:
- `bash ~/dikduk/app/mac/update.sh` — pulls the newest server code and restarts, with no password (v6.7: the service runs
  as you and macOS starts it again when it ends, so the script ends it; only if macOS does not mind the service does it
  ask for the password, as before). (The pages, the booth and embed.js update by themselves from GitHub, like the
  Space, when `~/dikduk/env` has `DK_PAGE_BASE`, which install.sh writes.) It does not fetch a model a new version
  adds: the server does that itself at its start. It says how much disk is left when that is under 5 GB (under 1 GB
  the checker keeps no recordings).
  It ends with one line on Whisper, the ear for sung lines: `Whisper: loaded (small)` is what you want. The first
  load fetches 1 GB and can break on a home line; the server tries again by itself (v6.5.1), and
  `~/dikduk/venv/bin/python ~/dikduk/app/mac/ears.py` says at any time where it stands.
- Log: `tail -f ~/dikduk/logs/server.log`. Tunnel log: `sudo tail -50 /Library/Logs/com.cloudflare.cloudflared.err.log`.
- Stop / start: `sudo launchctl bootout system/com.pizmonim.dikduk` / `sudo launchctl bootstrap system /Library/LaunchDaemons/com.pizmonim.dikduk.plist`.
- Settings: `~/dikduk/env` (the booth key `DK_KEY` is in it: the Mac answers the public internet, so the booth's
  recordings need it; `/takes?key=…`). `DK_THREADS=4` limits torch to the four performance cores if the Mac feels
  sluggish while checking.
- The site: load `embed.js` from a place that is up even when a server is not —
  `<script src="https://cdn.jsdelivr.net/gh/davidsitt810-ops/dikduk-space@main/static/embed.js"></script>` — and give
  it the Mac first: `data-api="https://dikduk.thepizmonim.com https://davidsitt-pizmonim-dikduk.hf.space"`.
  The embed (v6.5.2) uses the first server listed (the Mac) when its `/health` answers within 1.5 s, another one only
  after that or once the first has failed (before, whichever answered first: from some networks the Space won), and
  asks the other one if a check cannot reach the chosen one. The Space is a backup that is behind: on Dec 11 it still
  runs v5.5 with temporary storage, until it is rebuilt with the repo's Dockerfile (`tools/SPACE_SETUP.md`). jsDelivr keeps a copy for up to 12 hours; after a
  push, `https://purge.jsdelivr.net/gh/davidsitt810-ops/dikduk-space@main/static/embed.js` refreshes it.

What can go wrong: a macOS update that reboots the Mac — the service comes back by itself after the reboot, but the
Mac must reach the login screen (FileVault asks for a password before anything starts; if the Mac has FileVault on and
is rebooted remotely, nothing runs until someone types it). Power or internet at home: an embed that lists the Space
second falls back to it (an older checker until it is rebuilt); the checker's own pages (`/try`, `/letters`) are down
with the Mac.

## What setting it up on David's mini taught us (Oct 2026)
- **Homebrew's python 3.12 was "broken"** (`platform.mac_ver()` empty → pip and uv refuse it): its `pyexpat` needs a newer
  expat than macOS ships. install.sh installs Homebrew's `expat` and points `DYLD_LIBRARY_PATH` at it (also in `~/dikduk/env`).
- **A content filter (Canopy) re-signs HTTPS**: macOS trusts its certificate, python does not. install.sh exports the Mac's
  trusted certificates to `~/dikduk/ca.pem` and sets `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE`. Rust-based downloaders (uv,
  Hugging Face's Xet) still timed out behind it, so the script uses pip and sets `HF_HUB_DISABLE_XET=1`.
- **Error 1033** (DNS fine, tunnel not connected): `cloudflared service install` on macOS starts cloudflared without
  `tunnel run`. tunnel.sh now hands over to `fix_tunnel.sh`, which installs its own LaunchDaemon (`com.pizmonim.tunnel`,
  log `/Library/Logs/dikduk-tunnel.log`, `--protocol http2`).
- **mps**: same verdicts as cpu (within .02), 0.4 s a pasuk instead of 8–14 s — the default now.
- **Down alert**: `.github/workflows/watch.yml` asks `/health` and opens one GitHub issue ("Mac checker is down") when
  the Mac does not answer 4 times, 45 s apart (the last try 2¼ minutes or more after the first, so update.sh's 1–3
  minute restart seldom raises it); it closes it when the Mac is back. Since v6.5.2 it also opens "Mac checker runs
  without Whisper" when the Mac answers but its Whisper load failed (Dec 9–10 it ran a day so, and the watch said
  success). It is scheduled every 15 minutes, but GitHub starts scheduled runs late and drops most: from Nov 7 to
  Dec 10 they came a median 7.5 hours apart, with gaps up to 25 hours — so it can miss an outage for most of a day.
  For a real alert, point an outside monitor (UptimeRobot or the like, free) at `https://dikduk.thepizmonim.com/health`.
- The scripts live in `~/dikduk/app/mac/` (the repo clone) — a nightly folder cleanup moved the Downloads copy.
