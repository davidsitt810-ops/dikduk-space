# The test bench

What every measured change to the ears or the rules is tried on before it ships. Rebuilt on Nov 25 after the first
one was lost with its machine (it lived in a scratch folder); the scripts now live here and the costly results are
copied somewhere durable after every exam (`save.sh`).

## What it needs

- A folder for the bench (`$B`) with `venv/` — Python 3.11 with `torch==2.4.1+cpu`, `transformers==4.44.2`, `numpy`,
  `fastapi`, `uvicorn`, `python-multipart` (torch 2.4.1 has no wheel for Python 3.13) — and room for `hf/` (the
  models, about 2.5 GB, fetched on the first start).
- Any Python 3 with `requests`, `numpy` and `playwright` for the exams and the page tests; `ffmpeg`.
- Readers the heads never heard. The recordings stay out of the repo:
  - Hazzan Faraj Samra's Tehillim, one mp3 per perek (`SephardicHazzanut/1.Tanach/3.Ketubim/Tehillim/PerekNNN.mp3`
    on David's Mac, 128 perakim) as `$LAB/data_samra/NNN.mp3`;
  - LearnTefillah's haftarot (one reader; `SephardicHazzanut/learntefillah/files/17-Haftara/` on the Mac), with the
    list of his pesukim the Mac batch lined up (`dikduk_lab/out/bench_lthaf_items.json`, made there from
    `man_lt_lthaf.jsonl` and `lt/texts/`).

## The steps

    bash tools/bench/server.sh $B                      # the dev server of this checkout on 127.0.0.1:7861
    PORT=7862 bash tools/bench/server.sh $B            # a second one beside it (page tests while an exam runs)
    python3 tools/bench/bench_index.py $LAB            # Rabbi Alouf's lines and times, as the page uses them
    cp nikud.py $LAB/tehillim/                         # + ctcutil.py (kept with the lab code, not in the repo)
    PY=$B/venv/bin/python HF_HOME=$B/hf bash tools/bench/align.sh $LAB samra "$LAB/data_samra/%03d.mp3"   # 99 minutes
    bash tools/bench/chain.sh $LAB samra 110 <durable folder> samra_rec_B:56-150:-:450 samra_phone_B:56-150:phone:450 samra_noisy_B:56-150:noisy:450
    python3 tools/bench/lt_jobs.py bench_lthaf_items.json <where the recordings are> $LAB/lt/jobs_lthaf.json 300 20
    DK_LAB_V=$LAB/v python3 tools/bench/exam_items.py $LAB/lt/jobs_lthaf.json lthaf_rec      # DEGRADE=phone for the phone
    export DK_LAB_V=$LAB/v
    python3 tools/bench/replay.py samra_phone_B lthaf_rec     # what the page shows: the correct reading, five planted kinds
    TRUST=off python3 tools/bench/replay.py samra_phone_B     # the same takes with the take's gate alone (v5.9)
    RULESETS='vp=.3,vpu=.6;vp=.5,vpu=.6' python3 tools/bench/replay.py samra_phone_B        # other bars
    python3 tools/bench/replay.py --live <an exam from a server that rates its notes>        # its numbers = the replay's?
    python3 tools/bench/notes_table.py samra_rec_A samra_phone_A samra_noisy_A               # every note with its facts
    CV=1 python3 tools/bench/trust.py samra_rec_A+samra_phone_A+samra_noisy_A                # what each group of facts adds
    FEATS="bias,hskel,vskel,m,you,you*c,ref,ref*c,none,you far,ref far" OUT=w.json python3 tools/bench/trust.py samra_rec_A+samra_phone_A+samra_noisy_A
    TRUST=w.json python3 tools/bench/replay.py samra_phone_B  # weights tried before they are written into vowels.py

An exam keeps the server's whole answer for every take (`exam_<name>.full.jsonl`, about 20 KB a take, 4 KB gzipped).
The take's vowel slots do not depend on the nikud, so one run of the correct reading serves all five planted
mistakes (`tools/plant.py`) and any new rule: `replay.py` rewrites the answer as the server would have given it for
the planted line and passes it to `rule.summarize` itself. `replay.py --check` compares that with a real planted run
of the server (the same on every take of the runs tried: 10 takes as recorded, 10 with noise, 40 on a phone, each
for two planted kinds).

Other tools: `check_take.py 23 2 take.m4a --words` (one recording as the lab page checks Tehillim, every note with
its second opinion and trust), `wordgate.py` (the phone ear's opinions on false notes and on catches; simple rules on
the note tables), `ear2.py` (the phone ear as a vowel checker of its own: tried, not built), `name_check.py` (the Name
read "Elohim", before and after).

## The word marks (v6.1): was the word said

    # a word that was NOT said, planted in a reader's correct takes (the server's own word spans, from his correct exam):
    bash tools/bench/chain.sh $LAB samra 110 <durable> skipx_phone_A:1-55:phone:300:PLANT=SKIP,SPANS=samra_rec_A \
        replx_phone_A:1-55:phone:300:PLANT=REPLACE,SPANS=samra_rec_A          # a word cut out; another word spliced in
    GONE=1 DK_LAB_V=$LAB/v python3 tools/bench/exam_items.py $LAB/lt/jobs_lthaf.json lthaf_gone    # no hazzan: planted in the TEXT
    OTHER=1 DK_LAB_V=$LAB/v python3 tools/bench/exam_items.py $LAB/lt/jobs_lthaf.json lthaf_other  # (a word written in; a word rewritten)
    python3 tools/bench/exam_pizmon.py pairs lyrics.json pairs.json && ... right / skip           # sung lines of the archive
    # ANOTHER line read (none of the page's words said): the take against another pasuk of the perek / another take's line
    bash tools/bench/exam.sh $LAB samra wline_phone_B 56-150 phone PLANT=LINE N=120     # (NO_ALTS=1: no rival lines sent)
    WLINE=1 DEGRADE=phone DK_LAB_V=$LAB/v python3 tools/bench/exam_items.py $LAB/lt/jobs_lthaf.json lthaf_wline_phone
    BRIEF=1 python3 tools/bench/wordmarks.py wline_phone_B              # what the page tells of each such take
    NO_RIVAL=1 BRIEF=1 python3 tools/bench/wordmarks.py wline_phone_B   # ... and as if no other line were known
    export DK_LAB_V=$LAB/v
    BRIEF=1 RATE=off python3 tools/bench/wordmarks.py samra_phone_B skipx_phone_A   # the marks of v6.0 on said and planted words
    BRIEF=1 python3 tools/bench/wordmarks.py samra_phone_B skipx_phone_A            # ... of this checkout (words.MODEL)
    python3 tools/bench/wordfit.py table t.json samra_phone_A skipx_phone_A replx_phone_A rows:exam_rows.json   # one row per word, its facts
    PRIOR=.5 OUT=said.json python3 tools/bench/wordfit.py fit t.json      # the tick's logistic (the words not said weigh as much as the said)
    PRIOR=.02 OUT=gone.json python3 tools/bench/wordfit.py fit t.json     # the "missing" logistic (the said words weigh most)
    python3 tools/bench/wordfit.py model said.json gone.json model.json hear=.4 line=.6
    BRIEF=1 RATE=model.json RULESETS='said=.5,gone=.9;said=.7,gone=.9' python3 tools/bench/wordmarks.py samra_phone_B replx_phone_B
    python3 tools/bench/wordfit.py model said.json gone.json model.json hear=.4 line=.6 rival=-.05 floor=.4   # v6.2: the tick's second guard
    python3 tools/bench/exam_pizmon.py wline ...       # a sung take against ANOTHER line of its pizmon; rivalpage: the bench's own labels checked
    python3 tools/bench/earlook.py pz_right pz_wline   # ear by ear: a said word against a word of another line (median, share at .6, AUC)
    python3 tools/bench/earlook.py pz_right            # the take's words against the hazzan's own line, as the same ears heard it

## Sung lines (v6.3): the take against the hazzan's own sound

    # the sung exams through a server that sends the likeness (v6.3 on): every kept answer has out['like']
    python3 tools/bench/exam_pizmon.py right lyrics.json pairs.json <second recordings> pz3_right 6
    python3 tools/bench/exam_pizmon.py wline lyrics.json pairs.json <second recordings> pz3_wline pz3_right   # another line of the pizmon
    python3 tools/bench/exam_pizmon.py skip  lyrics.json pairs.json <second recordings> pz3_skip pz3_right    # a word cut out
    python3 tools/bench/exam_pizmon.py repl  lyrics.json pairs.json <second recordings> pz3_repl pz3_right    # another word sung in its place
    DEGRADE=phone python3 tools/bench/exam_pizmon.py right ... pz3p_right 6      # the same takes as a phone in a room sends them
    python3 tools/bench/wordfit.py table t_sung.json pz3_right pz3_wline pz3_skip pz3_repl
    CUTW=8 MISS=.02 OUT=sung.json python3 tools/bench/wordfit.py sung t_sung.json   # the sung line's own tick logistic: 8 folds by pizmon, then every pizmon
    python3 tools/bench/wordfit.py model said.json gone.json model.json hear=.4 line=.6 rival=-.05 floor=.4 sung=sung.json lkgone=.4
    python3 tools/bench/wordfit.py ship model.json
    # how the likeness was found and chosen (needs torch; 3 MB of features a clip):
    python3 tools/bench/like_lab.py feat <second recordings> <the server's cache dir> <feat dir>
    python3 tools/bench/like_lab.py rows <feat dir> rows.json && python3 tools/bench/like_lab.py eval rows.json

    # (v6.4) Whisper's facts for kept sung exams, made with the server's own lines on the audio each take was sent with
    # (exams pz4_* = pz3_* + out['wh']); a degraded exam is named with the DEGRADE it was run with
    HF_HOME=$B/hf DK_WHISPER=small python3 tools/bench/wh_exam.py <second recordings> <the server's cache dir> <feat dir> \
        pz3_right pz3_wline pz3_skip pz3_repl pz3p_right:phone 'pz3d_right:pitch=-4'
    python3 tools/bench/wordfit.py table t_sungw.json pz4_right pz4_wline pz4_skip pz4_repl
    WH=1 OUT=sungw.json FOLDS=folds_sungw.json python3 tools/bench/wordfit.py sung t_sungw.json   # MODEL['sungw']: v6.3's facts and Whisper's
    python3 tools/bench/wordfit.py model said.json gone.json model.json ... sung=sung.json sungw=sungw.json
    RATE_FOLDS=folds_sungw.json python3 tools/bench/wordmarks.py pz4_right pz4_wline pz4_skip pz4_repl   # the page, out of fold
    bash tools/bench/server.sh $B . HF_HUB_OFFLINE=1 DK_WHISPER=small DK_WHISPER_WAIT=1   # a server with Whisper there before the first check
    python3 tools/bench/rows_out.py tools/exam_sungw_rows.json pz4_right pz4_wline pz4_skip pz4_repl   # the committed rows (rule_baseline.py)

    # (v6.5) a sung line with NO hazzan: the same kept exams read as a server with no hazzan would have answered them
    NOHAZ=1 python3 tools/bench/wordfit.py table t_sungn.json pz4_right pz4_wline pz4_skip pz4_repl
    NOHAZ=1 WH=n OUT=sungn.json FOLDS=folds_sungn.json python3 tools/bench/wordfit.py sung t_sungn.json   # MODEL['sungn']
    python3 tools/bench/wordfit.py model said.json gone.json model.json ... sungn=sungn.json whmin=1.0 ghmin=.5
    NOHAZ=1 RATE_FOLDS=folds_sungn.json python3 tools/bench/wordmarks.py pz4_right pz4_wline pz4_skip pz4_repl
    NOHAZ=1 python3 tools/bench/exam_pizmon.py right lyrics.json pairs.json <second recordings> pz5N_right 1    # the same, live: no ref sent
    NOHAZ=1 REVERSE=1 python3 tools/bench/exam_pizmon.py right ... pz5R_right 1     # a voice and none of the words: the take back to front
    NONIKUD=1 DEGRADE=phone N=80 [OTHER=1 | GONE=1 | WLINE=1] python3 tools/bench/exam_items.py jobs.json <name>   # READ lines as free words
    # (v6.5) a hazzan clip that is NOT the line: the right takes against the next line's times; GUARD=off reads any exam as a server before v6.5
    python3 tools/bench/exam_pizmon.py wclip lyrics.json pairs.json <second recordings> pz5W_right pz4_right
    # (v6.5) the phone ear's own vowel notes on kept Tehillim exams (replay adds them to answers kept before v6.5)
    PHNOTES=off python3 tools/bench/replay.py samra_rec_A shm_rec     # ... and without them
    # (v6.5) a sung line's vowel notes against the hazzan are off (the server: DK_SUNG_VOWELS=1 turns them on); kept answers are read
    # the same way — SUNGV=on keeps them (LAB_NOTES §52, §53: what they are worth, and what nikud would change)

The five sung takes whose archive line is another line (LAB_NOTES §45) are left out wherever an exam named `pz…` is
read (`replay.PZ_BAD`; `PZ_ALL=1` keeps them). The sung fit's said and not-said words: the right line's words and
the said words of a take with a planted word; every word of a take of another line, and the planted words `CUTW`
times each. `DEGRADE` also takes `tempo=1.25`, `pitch=-3`, `hp=200` (trials on sung takes that did not help: §46).

What the bench had to learn about its own plants (LAB_NOTES §44): the cut of a one-consonant word often misses it
(such a planted word is not counted, and so short a word is never called missing); the two words next to a cut are
clipped by it (not counted as said words); and the alignment's word spans are the word's core, two thirds of what the
server gives the word on a chanted reading — a cut or a splice by them leaves a tail of the word in the take (`SPANS=`
takes the server's own spans, which tile the take). And about its own blind spot: every exam above is the RIGHT line
with one word wrong. A rule that judges a word against the take's own level ticks words of a line that was never
read — so a change to the word marks is also run on the takes of another line (`wordmarks.py` on a `wline` exam says
what the page tells of each, and how many of the page's words it ticks; the committed rows have the older
`wrongline` cases: `tools/rule_baseline.py`).

## The archive's line times (LAB_NOTES §49)

    export HF_HOME=$B/hf HF_HUB_OFFLINE=1 THREADS=1       # Whisper base and the phone model at hand; the synced recordings in <mp3 dir>
    PART=0/2 python3 tools/bench/sync_scan.py hear lyrics.json <mp3 dir> <scan dir> all &    # two processes of one thread: every line event's
    PART=1/2 python3 tools/bench/sync_scan.py hear lyrics.json <mp3 dir> <scan dir> all      # clip heard by Whisper (16,649 clips: 2 to 3 hours)
    python3 tools/bench/sync_scan.py second lyrics.json <mp3 dir> <scan dir>                 # the phone ear's opinion where a neighbour won
    python3 tools/bench/sync_scan.py report lyrics.json <scan dir> findings.json findings.md

A recording already heard is skipped (one file per recording in `<scan dir>`), so a leg that was cut short is
started again as it was. `srvtext.py` gives a bench tool the server's own text-to-sounds lines without its models.

## A phone line (§60), and the vowel hint of sung lines (v6.6, §59–§61)

    # the same sung takes through a telephone line (300-3,400 Hz, GSM 06.10, G.711): degrade.py's kind `tel`
    DEGRADE=tel DK_LAB_V=$LAB/v python3 tools/bench/exam_pizmon.py right lyrics.json pairs3.json <mp3 dir> pz9tel_right 10
    DK_LAB_V=$LAB/v python3 tools/bench/compare_marks.py pz9_right pz9tel_right     # the word marks, side by side

    # the hint by the SERVER's own path against the bench's scores, on takes whose singer the ears never heard:
    # a folder of ONE fold's ears (sung_head.pt, sung_ears.npz — the test's judge keeps them: lab/w/set3.py, SET3_SAVE),
    # the lyrics and the pointed lines served from a local folder, every vowel that passes the guards in the answer
    (cd <folder with lyrics.json and nikud.json> && python3 -m http.server 7871 --bind 127.0.0.1 &)
    bash tools/bench/server.sh $B . DK_WHISPER_WAIT=1 DK_LYRICS=http://127.0.0.1:7871/lyrics.json \
        DK_SUNG_HINT=all DK_HINT_ALL=1 DK_SUNG_HEAD=<fold>/sung_head.pt DK_SUNG_EARS=<fold>/sung_ears.npz
    DK_LAB_V=$LAB/v python3 tools/bench/exam_pizmon.py right lyrics.json <that singer's pairs> <mp3 dir> hint_<singer> 10
    DK_LAB_V=$LAB/v python3 tools/bench/hint_parity.py hint_<singer> <the bench's table .npz> <its scores .npz> <singer>

With `DK_HINT_ALL=2` the answers carry both sides' scores too, and `hint_parity.py` holds them against the bench's
tables ear by ear: the take's side must agree to the last digit (it is the same audio); the hazzan's differs by
where his line is cut, a sample apart (LAB_NOTES §61 — that is how a bench that placed its vowels with the head's
dropout left on was found).

The hazzan's recordings are put into the server's cache beforehand under the names it would give them
(`<DK_CACHE>/mp3_<sha1 of the file name>`), so an exam fetches nothing. The repo's own `sung_head.pt` and
`sung_ears.npz` were taught on every teaching clip — the test's pizmonim and singers among them — so a count of
hints made with THEM on those takes is not a measurement; the fold's ears are.

## The page tests

    SAID=model.json python3 tools/bench/front.py 7863 &    # this checkout's pages and last steps in front of the server that is
    python3 tools/t_rule.py http://127.0.0.1:7863/         # busy with an exam (no second 3.5 GB of models): its answers get this
                                                           # checkout's word numbers, note trust and score on the way through

    bash tools/bench/demo_site.sh $B/demo              # a site page with this checkout's embed.js, on 127.0.0.1:8099
    python3 tools/t_vlost_ui.py                        # and t_noisy_ui.py, t_learn_ui.py, t_shva_ui.py, t_rule.py ...
    bash tools/bench/demo_site.sh $B/demo2 http://127.0.0.1:7862 8098     # the same against the second server:
    DK_URL=http://127.0.0.1:7862 DK_DEMO=http://127.0.0.1:8098 python3 tools/t_vlost_ui.py

## Speed (two cores)

A take of 8 seconds: about 4 seconds as recorded with the hazzan's line already heard once (the server keeps it), 7
the first time, twice that while a second job runs. 450 takes: half an hour to an hour. A haftarah pasuk (12 seconds):
10 seconds beside another exam.

## Do not

Edit `exam.sh`, `chain.sh` or `exam_voice.py` while a chain is running: bash reads a script as it goes (a run on
Nov 25 lost its log that way), and each exam starts a fresh Python that imports this checkout's `rule.py`.
