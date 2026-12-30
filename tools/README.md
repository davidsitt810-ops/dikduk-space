# tools — how the checker is tested

These scripts run from this repo (the ones that listen need Rabbi Alouf's mp3s, the alignment index and a local server;
the rule checks below need only numpy and node); they are here so the method is on record.

- `exam_alouf.py` — the exam: held-out pesukim intact and tampered four ways (skip, swap, replaced word, wrong line)
  through `app.analyse`; writes `exam_rows.json` / `exam_lines.json`.
- `exam_rules.py` — the word rule measured on those rows (false alarms, catches, thresholds), throat verdicts by
  position, vowel notes.
- `exam_throat.py` — throat verdicts on the intact pesukim through the live server; `exp_israeli_fresh.py` — the
  false-"throat" test on Israeli read speech (FLEURS he_il).
- `blind_test.py` — a folder of recordings + `manifest.txt` → the machine's claims per recording, as the page says them.
- With a server that has the models (`tools/bench/server.sh` starts one from this checkout on 7861, where they look;
  another address is most tests' first word, or `DK_URL`: their heads say) and Playwright, by hand before a release — they
  are not in GitHub's checks:
  `t_rule.py` (Rabbi Alouf's 23:1 as he said it, two words swapped, one left out), `t_wrongline.py` (another pasuk than
  the one picked), `t_canthear.py` (only noise), `t_noaudio.py` (a perek he did not record), `t_live.py` (the lab page end
  to end), `t_embed.py` and `t_fallback.py` (the embed, on the demo site: `tools/bench/demo_site.sh`), `t_compat.py` (this
  checkout's pages against an older server, on 7863), `t_booth.py`, `t_strict_ui.py`, `t_letters.py`, `t_deeplink.py` and
  the other `t_*_ui.py`; without a browser `t_fuzz.py` (odd inputs), `t_marks.py` (the verdicts a booth take gets; leaves 18
  takes on the server), `t_space_check.py` (one check from outside, on any server: saves nothing) and `t_shva.py`. (v7.2)
  Each ends with 1 on a fault; nine of them only printed before. `tools/take_shrem_l2.m4a`, which some use for a pizmon, is not in the
  repository: without it they leave that part out and say so. `shot.py` only takes pictures.
- `t_start.py` (v7.2) — does this version start at all? The real `app.py` under uvicorn with made-up listening models:
  `/health` with every ear, every page and route, a read line and a sung line through the queue, the booth, `save_takes.py`.
  A step that fails and is only printed is a fault too, and `mac/update.sh` must be able to read the server's answer.
  Needs torch, transformers, fastapi and ffmpeg, no download; about half a minute. On every push (job `start`).
- `t_server.py` (v7.2) — the server's own work: its doors, its queue, the files it fetches and keeps, the site's words, the booth's
  lists, the learned voices. `app.py` really served, its listening models made up, its clock too: 22 checks.
  As `t_start.py`, in the same job.
- `t_read.py` (v7.2) — what was read of a pasuk (`order.read_as`, `twin_words`, `app.name_said`, `name_again`,
  `this_or_other`), on letter probabilities made up there: numpy only. `t_beside.py` (v7.2) — the sentences that both pages
  make of it, held against each other (node).
- `t_update.py` (v7.2) — the Mac's `mac/update.sh` on a made-up Mac (its own small git repository, `launchctl`, `sudo`, clock):
  a good version, versions that do not start, die, hang, cannot check or hear nothing, an update that is cut off, and the
  way back; and `mac/install.sh`, for the first time and again. `t_watch.py` (v7.2) — the
  watch's alerts (`.github/workflows/watch.yml`, run as it stands with a made-up `curl` and `gh`). Both on every push.
- `save_takes.py` (v7.2) — not a test: saves a server's booth recordings, and its throat drill without the sound, into a
  folder, before the Space is rebuilt (`SPACE_SETUP.md`).
- `t_mic_ui.py` (v7.2), `t_sing_ui.py` (v7.1) — the pages with a made-up microphone and a made-up server: the message that it is
  blocked goes as soon as it records (both pages, the voice card, the booth); a whole pizmon with everything that can be tapped
  while it is recorded and checked. Neither needs a server.
- `t_hazzan_ui.py` — the hazzan's page in random order: answers, lists and new questions that cross each other on a poor
  line, and a second hazzan. The server is made up inside the page, so it needs only a browser (Playwright).
- `rule_baseline.py` (+ `rule_baseline.json`), `t_parity.py`, `t_static.py` (with `doubt_list.py`), `review/fuzz3.py` — the checks that need no
  models (numpy and node), run on every push by `.github/workflows/checks.yml`: the committed exam rows through today's
  rules must give the recorded tallies, the three copies of the word rule must agree, the pages' scripts must parse.
  After a rule change that is meant to move the numbers: `python3 tools/rule_baseline.py --update`, commit both.
- `LAB_NOTES.md` — the whole history with numbers; `SPACE_SETUP.md` — how the Space is set up and updated;
  `SITE_HANDOFF.md` — what the site chat gets.
