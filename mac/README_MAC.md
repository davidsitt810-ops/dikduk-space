# The dikduk server on the Mac mini

Three scripts, run in Terminal on the Mac, in this order. Each one can be run again safely.

1. **Install** — `bash ~/dikduk/app/mac/install.sh`
   Installs ffmpeg, cloudflared and Python 3.12 with Homebrew, clones the GitHub repo to `~/dikduk/app`, makes a
   Python environment with the same package versions as the Space, downloads the two models (2.6 GB, once), and
   installs the server as a system service (`com.pizmonim.dikduk`) that starts at boot and restarts if it dies. It
   asks for your Mac password for the service and to stop the Mac from sleeping. At the end it prints `up: version 4.7`.
   If Homebrew or the command-line tools are missing it stops and says what to install first.
2. **Public address** — `bash ~/dikduk/app/mac/tunnel.sh dikduk.thepizmonim.com`
   A Cloudflare Tunnel: the Mac dials out, nothing is opened on the router. Step 1 opens the browser for the
   Cloudflare login (your account; pick the domain). It adds one DNS record for that name and nothing else, and
   installs the tunnel as a service. Use another name if you prefer (`checker.thepizmonim.com`); it must be in a
   domain that is in your Cloudflare account.
3. **Speed** — `~/dikduk/venv/bin/python ~/dikduk/app/mac/bench.py --mps`
   Times a pasuk check and six letter takes on the CPU, then the same on the Mac's GPU (MPS), and says whether the
   numbers came out the same. If MPS is faster and the same, set `DK_DEVICE=mps` in `~/dikduk/env` and
   `sudo launchctl kickstart -k system/com.pizmonim.dikduk`.

Afterwards:
- `bash ~/dikduk/app/mac/update.sh` — pulls the newest server code and restarts (the pages, the booth and
  embed.js update by themselves from GitHub, like the Space).
  It ends with one line on Whisper, the ear for sung lines: `Whisper: loaded (small)` is what you want. The first
  load fetches 1 GB and can break on a home line; the server tries again by itself (v6.5.1), and
  `~/dikduk/venv/bin/python ~/dikduk/app/mac/ears.py` says at any time where it stands.
- Alerts (GitHub emails you; `.github/workflows/watch.yml`): an issue "Mac checker is down" when the Mac does not
  answer, and "Mac checker: an ear is missing" when it answers but Whisper or a head is still not loaded 45 minutes
  after the checker started. Each is closed by itself when things are right again. GitHub runs this watch about
  three times a day, not every 15 minutes as its schedule says, so an alert can be hours late.
- Log: `tail -f ~/dikduk/logs/server.log`. Tunnel log: `sudo tail -50 /Library/Logs/com.cloudflare.cloudflared.err.log`.
- Stop / start: `sudo launchctl bootout system/com.pizmonim.dikduk` / `sudo launchctl bootstrap system /Library/LaunchDaemons/com.pizmonim.dikduk.plist`.
- Settings: `~/dikduk/env` (the booth key `DK_KEY` is in it: the Mac answers the public internet, so the booth's
  recordings need it; `/takes?key=…`). `DK_THREADS=4` limits torch to the four performance cores if the Mac feels
  sluggish while checking.
- The site: load `embed.js` from a place that is up even when a server is not —
  `<script src="https://cdn.jsdelivr.net/gh/davidsitt810-ops/dikduk-space@main/static/embed.js"></script>` — and give
  it both servers, the Mac first: `data-api="https://dikduk.thepizmonim.com https://davidsitt-pizmonim-dikduk.hf.space"`.
  The embed uses whichever answers `/health` first (a dead tunnel fails in a second; the sleeping Space answers late)
  and asks the other one if a check cannot reach the chosen one. jsDelivr keeps a copy for up to 12 hours; after a
  push, `https://purge.jsdelivr.net/gh/davidsitt810-ops/dikduk-space@main/static/embed.js` refreshes it.

What can go wrong: a macOS update that reboots the Mac — the service comes back by itself after the reboot, but the
Mac must reach the login screen (FileVault asks for a password before anything starts; if the Mac has FileVault on and
is rebooted remotely, nothing runs until someone types it). Power or internet at home: the site falls back to the Space.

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
- **Down alert**: `.github/workflows/watch.yml` asks `/health` every 15 minutes and opens one GitHub issue
  ("Mac checker is down") when the Mac does not answer three times; it closes it when the Mac is back.
- The scripts live in `~/dikduk/app/mac/` (the repo clone) — a nightly folder cleanup moved the Downloads copy.
