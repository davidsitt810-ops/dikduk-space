---
title: Pizmonim dikduk fit-score
emoji: 🎤
colorFrom: yellow
colorTo: red
sdk: docker
app_port: 7860
pinned: false
---

# Pizmonim dikduk fit-score server

**Use it:** https://dikduk.thepizmonim.com/try — pick a pizmon or a perek and a line, tap Record, sing or read it into
the phone, then tap "Check my singing". The letters one by one: `/letters`; the recording booth: `/record`. It runs on
David's Mac mini (`mac/README_MAC.md`); the backup, slower, is a Hugging Face Space,
https://davidsitt-pizmonim-dikduk.hf.space/try (`tools/SPACE_SETUP.md`). Which version a server runs is in its `/health`.
For the site: `tools/SITE_HANDOFF.md`. Every experiment and number: `tools/LAB_NOTES.md`; tests and exams: `tools/README.md`.

Answers one question about a recording of a pizmon line: **how well does the audio fit the sounds the hazzan
makes, word by word, and were the throat letters said from the throat?** Three ears (and on sung lines two more:
Whisper since v6.4, and since v6.8 one taught on singing), all deterministic (the same bytes always give the same numbers): a phone recognizer
(wav2vec2-xlsr-53-espeak-cv-ft) for the words, an Arabic-letter recognizer (wav2vec2-large-xlsr-53-arabic) that writes
ع / ح when it hears the throat, and a small Hebrew-letter head (`letter_head.pt`) trained on the archive's own
hazzanim, on the Arabic model's hidden features, so ע/א and ח/כ are sounds it learned from them. Classifiers on the
same features (`throat_models*.json`) add a vote; "from the throat" needs two votes and none against. The hazzan's own
archive recording is the yardstick, not a dictionary.

v4 adds Rabbi Alouf's Tehillim (144 perakim, 5 hours, every pasuk aligned to its pointed text): the letter head
and the classifiers retrained with him, a vowel head (`full_head.pt`: letters + the five vowel classes A E I O U
from the nikud) that compares the student's vowels with the hazzan's or with the nikud, and the perakim themselves
in `/lyrics` (ids `t1`…`t150`), with their audio when the mp3s are in `static/tehillim/`.

v4.1 retrains the letter head on every synced archive recording (3,510 lines, 700 more recordings) plus Egyptian
Arabic read speech (FLEURS, CC BY 4.0: ع/ح from many throats, mapped onto Hebrew letters), adds a letters-heard
signal with per-letter "not heard" feedback, and a combined word score the page trusts on clean takes.

v4.2 runs on the Space davidsitt/pizmonim-dikduk: the Dockerfile pulls the code, the heads and `static/` from the
GitHub repo `davidsitt810-ops/dikduk-space` while building (push there, then rebuild the Space); a check is queued
(`/check?…&job=1`, polled at `/job/<id>`) so the proxy's request limit cannot cut a long first check; the page asks
for the hazzan's line as soon as a line is picked; torch uses the container's real CPU quota.

v4.3 adds whole-line evidence from the letter head (`order.py`): how much the audio prefers the line without each
word (a skipped word), with two neighbours the other way round (a swap), and what the written line costs against the
free path (another text). Measured on 70 of Rabbi Alouf's held-out pesukim, each intact and tampered four ways: a
skipped word caught 97%, swapped words 92% (was 45%), a replaced word 79%, a wrong line 100% at line level, and 0
false alarms on 1,850 right words. The ח vote uses the v2 classifier (all 79 of his ח from the throat; Israeli ח
said like כ: 92% plain, 0% throat); a plain ע/ח is a fault only where the hazzan says it from the throat; /record
is the recording booth and /embed.js the drop-in for a site page.

v4.4 (the Shabbat round, Oct 23–24) measures the pizmonim case too — the archive's own second recordings, another
hazzan with instruments, checked against the site's reference (`tools/exam_archive.py`, 87 right takes, 98 wrong
lines) — and fixes what it showed: a right word went red on 8.6% of those takes, because the per-word rule on a
poorly heard take trusted the phone recognizer twice (`skel`, `fit`) and never asked the letter head. Now (1) on a
take the heads hear poorly, red needs the head to agree (under half the letters heard); (2) the pw-red does not fire
when the hazzan's own sounds for the word were found (fit ≥ .5); (3) CLEAN leaves the lowest word out of the median
(one wrong word must not make a good recording look poor: swaps caught 92 → 99%, skipped 97 → 99% on Rabbi Alouf);
(4) the line gap speaks on every take, clean or not (0 false "wrong line" on 157 right takes); (5) a take whose head
median is under .3 is "I could not make out the words": nothing red, the doubtful words "not sure". Also: silence or noise says "I did not hear any
singing" (it used to be "not this line" with every word red); a skipped word is no longer called "swapped" with its
neighbour (the swap must gain ≥ 0.35 of the drop); the swap evidence works on half-heard takes too (head median
.5–.7, bar 12 nats). An independent review added: the skip-vs-swap guard uses the pair's own drop, the scoreboard scores by
position (repeated words), an empty fit is no hazzan, and CLEAN takes the true (lower-middle) median. Right words
red on the archive: 8.6% → 0.9% (4 of 456, words the singers do not sing as written), archive swaps caught 40 → 65%;
Rabbi Alouf: still 0 of 1,850 (and 0 of 2,290 on a fresh validation batch), skipped 97%, swapped 96%. The three copies of the rule (server, page, embed) are checked
word for word on every exam row by `tools/t_parity.py`. All 144 perakim of Rabbi Alouf's Tehillim are in
`static/tehillim/` (102 MB at 16 kHz / 48 kbps).

v4.5 (Oct 24) rebuilds the wrong-line verdict on the text's own lines (`order.rival_evidence`, `/check?pid=…`): another
line of the same perek or pizmon must beat the written one by 0.3 nats a frame and fit the audio itself. The free-path
gap, measured on 80 Israelis reading other sentences — voices the head reads poorly — called 33 of 80 right sentences
"not this line"; the rival test calls 0 of 80, and still 70/70 of Rabbi Alouf's wrong pesukim. A "plain" ע/ח and the
vowel notes are shown on clean takes only.

v4.6 (Oct 24, before dawn) ships the letter head retrained on other voices (`letter_head.pt`, head v7): 1,500 clips
of Israelis reading (FLEURS he_il train, ע written as א and ח as כ, as they say them) and 410 Egyptian Arabic clips
(ع ح from the throat) added to Rabbi Alouf and the archive. On Israelis reading: clean takes 2 → 15 of 80, "not sure"
32 → 21% of right words, swapped words caught 37 → 75%, the wrong sentence called 23 → 60 of 78; Rabbi Alouf
unchanged (0 false alarms of 2,290, skipped 98%, swapped 99%, wrong pasuk 79/79, ע 90% from the throat); the
pizmonim archive 0.9 → 2.0% right words red (words the singers do not sing as written). The wrong-line verdict also
asks that the other line be heard itself (its head median ≥ .3). `tools/exam_israeli_words.py` is the other-voices
exam; `tools/extract_il_train.py` and `train_head2.py … HEAD_IL=1 HEAD_EG=1` reproduce the head.

v4.7 (Oct 24, night) adds the **letter checker**: `GET /letters` (the page) and `POST /letter?c=<letter>[&want=b|v|
k|kh|p|f|sh|s][&strict=1]` with a 2–3 s take as the body. The student picks a letter, hears Rabbi Alouf say a word
that opens with it (`static/letters.json` + `static/letters/*.mp3`, cut from his Tehillim by `tools/make_letters.py`),
and says it — the letter with its vowel, or his word; the server trims the silence, finds the take's opening
consonant with both ears (`letters.py: onset_window`) and judges only that sound. Letters: ע ח (the throat vote:
head + classifier + Arabic ع/ح, with two measured changes for a word's start — the Arabic ear's alef is not a plain
vote there, a head that heard neither ע nor א is one), א (plain, the same ears read the other way), ק ט צ (the Arabic
ear's ق/ك, ط/ت, ص/س — heard best before a, o, u, so the student is asked to say them with "a"), ר (a rolled r as ر /
r; the Israeli r as غ), בּ/ב כּ/כ פּ/פ (b/v the phone ear's alone; k/kh and p/f with the Arabic ear), שׁ/שׂ, ת (always
t). Measured on word-initial letters (`tools/letters_study.py`, `letters_rules.py`; LAB_NOTES §27): Rabbi Alouf's
own letters called right / wrong: ע 72% / 6% (82% / 0 on clean onsets; the misses are takes where both ears first
fire on the next consonant), ח 85% / 1%, א 82% / 0, ק 85% / 1% (a/o/u), ט 84% / 6%, צ 93% / 4%, ר 88% / 2%, בּ 89% / 2%,
כּ 96% / 0, כ 89% / 3%, פּ 90% / 0, פ 92% / 0, שׁ 100% / 0, שׂ 96% / 1%, ת 84% / 1%; Israelis reading, whose ע ח ק ט צ ר
are the Israeli sounds, caught: ע 74%, ח 78%, ק 88%, ט 64%, צ 63%,
ר 30% (18% confirmed as rolled — some do roll it), and 0–5% of them called right. Two findings along the way: Rabbi
Alouf says a word-initial ב without dagesh as b (110 of 120; his vav is v), so the vet examples come from inside
words; and his ק before a sheva or i/e is heard as ك half the time — the emphasis lives in the vowel. `strict=1`
turns "not sure" into "not clearly right — work on this".
Also in v4.7: `embed.js` takes several servers (`api: [...]` or a space-separated `data-api`) and uses whichever
answers `/health` first — a home server first, the Space as the fallback (since v6.5.2 the first one listed, when it
answers within 1.5 s); `mac/` installs the server on an
Apple-Silicon Mac as a boot-time service behind a Cloudflare Tunnel (`install.sh`, `tunnel.sh`, `update.sh`,
`bench.py`); `DK_DEVICE=mps` tries the Mac's GPU; `DK_PUBLIC=1` keeps the booth's recordings behind `DK_KEY` off the
Space too.

v4.8 (Oct 26) changes no verdict — the same takes give the same numbers, word for word — and makes what comes next
safe to measure. The word rule lives in `rule.py` (numpy only), which the server, the exams and the tests import; the
page's and the embed's JavaScript copies are checked against it on every push (`.github/workflows/checks.yml`: the
pages' scripts parse, `tools/t_parity.py` on 1,737 exam lines, `tools/review/fuzz3.py`, and `tools/rule_baseline.py`,
which replays every committed exam row and fails when any tally moves; `--update` when a change is meant). The tools
run from this repo (no `../space`). `/health` says what is running (`build`: the commit — from `BUILD_COMMIT`, which
the Dockerfile writes from the tarball, or git —, a fingerprint of every code
file, head and classifier, the two models' revisions, the rule's hash) and whether recordings are kept (`storage`);
every check, booth take and drill item carries the same stamp. The hazzan cache key is that fingerprint (it was
`v4.1` since v4.1), so a new head re-analyses his lines; old analyses are removed at start. The booth: Skip while
recording no longer files the half-take under the next task's labels; an ע/ח task needs its yes/no; a server that
does not keep recordings says so before anyone records (kept = `/data` that this process can write, `DK_DURABLE=1` —
the default on a Mac unless the cache is in a temporary folder —, or a GitHub mirror that is working); one recording
at a time, and moving on stops it; a take's labels are mirrored at once, not after the grading, and a take saved but
not checked before a restart is checked after it (twice at most). The drill keeps the take's audio as well as its features, beside the
takes (`/data/drill` when there is `/data`), and only with the key (`/check?…&drill=…&key=`; the lab page keeps the key
from `/?key=…`); `/drill` and `/drill/export` need it too. Limits: uploads over 20 MB (`/check`), 5 MB (`/letter`),
40 MB (`/submit`) get 413, and an upload decodes to 41 s (7 s for a letter) at most; more than 40 waiting checks get
503 (`DK_JOB_MAX`), counted apart from the booth's grading (`DK_GRADE_MAX`, 200), so a booth backlog never makes the
page say "busy"; `/submit` refuses with under 1 GB free; `/ref` analyses at most 60 s. Start-up housekeeping (old
analyses, waiting takes) runs only in the served process, not in a tool that imports `app`; `DK_SIDE=1` (the Mac's
bench) leaves the takes alone. The
lyrics fetch no longer runs on the event loop or retries on every request after a failure. Colab gets a random
`DK_KEY` and `DK_PUBLIC=1`.

Also v4.8 (Oct 30, made on main before the two lines met) adds the **strict check** — a switch under the result in the embed and on the lab page (`data-strict="1"`
or `strict: true` starts it on; the person's last choice is remembered). On a clean take every "not sure" word counts
as "not clearly right" (✕), and a "not sure" ע/ח counts as "not clearly from the throat". Rabbi Alouf's exam (his
takes checked against his own recording): wrong words caught 76% → 89%, good words marked 0 → 0.4%. That 0.4% is his
voice, not a general rate: on clean takes by other voices the committed exam rows give 4 → 17 of 86 good words marked
(about 20%: the archive's other hazzan, with instruments) and 11 → 50 of 537 (about 9.3%: Israelis reading); without
the clean-take requirement it would mark 167 of the 528 good archive words (32%; 167 of the 383 on takes the head can
hear, 44%). (Today's rule, v5.6 on; the Nov 1 figures, 18, 51 and 168, were v5.2's: LAB_NOTES §28.) Hence strict only on a clean take: on an unclear one nothing is marked differently and the page asks for
a clearer take instead. Same rule in three places, checked word for word: `strict_of` (rule.py), `strictOf`
(index.html, embed.js) — `tools/t_parity.py`; the browser test `t_strict_ui.py`.
The home Mac's server runs on its GPU (`DK_DEVICE=mps`: 0.4 s a pasuk instead of 8–14 s, the same verdicts), and
`.github/workflows/watch.yml` opens a GitHub issue when it stops answering.

v4.9 (branch `next`, Shabbat Oct 30–31) adds **shva na / nah** for pointed lines (Tehillim). `shva.py` marks every
sheva the Sephardic way (start of a word, second of two, under the first of two identical letters, under a doubling
dagesh → said; after a short vowel, first of two, end of a word → silent; after a long vowel, after a meteg, after
the conjunction וּ, in a diphthong → left to the hazzan) and hears it on the phone ear: the pasuk's sounds aligned with
an optional short-vowel slot after each sheva consonant — "said" when an e-like vowel fills the slot (mass ≥ .5),
"silent" when no vowel at all reaches .15 between the two consonants. On Rabbi Alouf, perakim 41–150 (6,714 shvas;
the rules were set on perakim 1–40): a word-initial shva is heard said 78%, silent 1%; a shva after a short vowel
silent 91%, said 1%. A note ("say a short “e” after the ב (shva na) — a shva at the start of a word is said" / "no
vowel after the ר — its shva is silent") appears on a clean take where the take clearly differs from the rule and the
hazzan does not contradict it, or from the hazzan's own clear reading under the other rules. Tested on 243 held-out
pesukim (`tools/shva_eval.py`): 1% of his own correct shvas get a note (3% of pesukim), a short vowel put into a
silent shva is caught 69%, a shva na with its vowel cut out 36–45% (a crude stand-in for a real swallowed shva).
Also: a nikud vowel note is dropped where the hazzan is heard singing the vowel the same way (the vowel ear hears some
of his kubutz/holam as each other: 23:2's מְנֻחוֹת no longer gets "oh for oo"); ע/ח/ת notes end with "practice ע ›"
(`/letters?c=ע`, the embed's `letters` option); the booth has a list `shva` (8 short recordings) scored by `/score`.

v5.0 (Oct 31) takes one idea from each tool we studied (Tarteel, Fahm, Qara'a, Tilawa, Kriah Listener, Iqra'Eval):
- **What to check** (Tarteel's tashkeel switch): "Notes on: letters ע ח ת / vowels & shva" under the result; `notes`
  (`words` | `letters` | `all`) in `mount` / `data-notes` sets the start.
- **Hide a wrong note** (Tarteel): each note has ×; hiding one offers "send this recording, with the note you hid?" —
  with a yes, `POST /feedback` keeps the take, the hidden note and the server stamp (listed at `/feedback?key=`).
- **Ask a hazzan** (Qara'a): sends the take and a question to `POST /review`; the hazzan answers on `/hazzan?key=…`;
  the person's browser keeps the id and a token and shows the answer at the top of the checker.
- **The hazzan, then you** (Fahm's side by side): one button plays his line, then the take.
- **Tries on this line** (Tarteel/Tilawa): the last five scores, kept in the browser.
- **The voice card** (Kriah Listener): read Tehillim 23:1–2 once; the vowel confusions the ear makes on that voice —
  only kubutz/holam (U↔O) and hiriq/tsere (I↔E), never a dikduk mistake — are sent as `vc=` and those notes are left
  out (Rabbi Alouf's own 23:1–2 gives `U>O`: his מְנֻחוֹת).
- **Live follow-along** (Tarteel): `POST /follow` (the take so far → words reached, CTC path free to end anywhere);
  the line's words light up while recording, only on a fast server (`/health` device mps/cuda) or with `follow: true`
  (since v6.62, unless asked for, on Tehillim only).
- **Report card** (Iqra'Eval): `/report?key=` sums the booth's graded takes per kind of planted mistake and per person.
Older servers: the new embed hides "Ask a hazzan" and the send-it prompt (no `reviews` in `/health`) and never follows.

v5.1 (Oct 31 – Nov 1): on a pointed line, a "the hazzan says otherwise" vowel note is dropped when the student
said the vowel the nikud writes (the mirror of v4.9's rule). The Name with a prefix (ליהוה, ביהוה, ויהוה, ליי, כיי…) is
read as adonay with its prefix — before, every one of them was expected letter by letter and flagged. Every checked
line now gets **a score out of 100 and how sure** ("Score 92/100 · how sure: 85%", under the summary; the tries history
shows the scores): throat letters 30, vowels 25, shva 15, words 20 (✓ = 1, not sure = ½), clarity 10, over the parts
the line has; "how sure" falls on an unclear take and on very short lines. The server sends `score` and `score_parts`
(rule.score_parts / score_of); the embed recomputes the words part from the marks it shows, so the strict switch moves
it (embed.js scoreOf, checked against rule.py by tools/t_score.py in CI). No score on no speech, can't hear, or
another line. Found by testing on readers the checker never heard
(`tools/voice_register.py` aligns a new reader's Tehillim, one file per perek or one file for the whole book;
`tools/exam_voice.py` checks every pasuk against Rabbi Alouf's as the site does; LAB_NOTES §31).

v5.2 (Nov 1): the vowel ear (`full_head.pt`) is raised on Rabbi Alouf plus 17 correct readers of the community —
Tehillim (Ben Haim, Tawil, Be'eri) and the megillot from the pizmonim.com archive (Menahem Salem, Kairey, Hamaoui,
Daya, Azrak, Nahum, Sardar and seven more). On readers it never heard, false vowel notes fall (Faraj Samra 8.1% → 5.9%
of his correct words, Ben Haim left out of training 9.3% → 8.4%) and a planted vowel mistake is told more often
(81.5% → 86%); Rabbi Alouf's own exam does not move (vowel notes 4 → 3 in 1,022 vowels, the same word marks), and
Israelis reading get fewer "not sure" marks (21% → 18%). With three readers the same recipe had made new voices worse:
it takes many voices (LAB_NOTES §32, §34).

v5.3 (Nov 1–2): vowel notes line the take's vowels up with the nikud's and the hazzan's by the letter each vowel
follows (`vowels.compare_aligned` / `vowel_notes`), so a shva heard as a vowel, or a vowel heard after a mater (holam
male, hiriq male), no longer leaves the whole word unchecked. A planted "o for u" in three readers' pesukim is told
79–85% → 83–96% of the time (Faraj through the server: 86% → 98%), with fewer false notes on five correct readers
(139 → 131 words); Rabbi Alouf's own reading gets 3 → 4 notes in 1,029 vowels against the nikud. Found with real
mistakes: David's "yarbetseni" was never compared, because the ear heard one extra vowel in the word (LAB_NOTES §35).

v5.4 (Nov 2): the vowel ear is raised on 23 readers — v5.2's 17 plus six from the pizmonim.com archive and the Mac's
night batch (Abe Zami's and Eli Cabasso's Torah, a whole Mishle and Iyob, Moshe Dwek's Shir HaShirim, two more
megillot and a parasha): 5,726 pesukim, same recipe. On readers it never heard, under v5.3's rule: Faraj Samra's
correct reading 70 → 50 words with a false vowel note (of 1,300), Shmuelof 3 → 2 (of 216); a planted "o for u" still
told 96.1 → 96.7% of the time, with fewer false notes around it (5.3 → 4.2%); Rabbi Alouf's own exam unchanged (the
same word marks, 4 vowel notes in 1,035 vowels; a wrong word caught 42 → 44 of 60) (LAB_NOTES §36).

v5.5 (Nov 6): "ee where the page says eh" (a tsere or segol heard as hiriq) is told only when the ear heard no eh at
all in that vowel. Two of every three false vowel notes on Hazzan Faraj Samra, a reader the ear never heard, were
this one note on a clear eh (David listened to them); they keep a trace of eh, a real ee does not. Faraj's correct
reading 50 → 25 words with a false vowel note (of 1,300); a real ee read where the page says eh (his own hiriq, the
page rewritten) still told 96.5% of the time, as before; the planted "o for u" still 96.7%; Rabbi Tawil 22 → 19,
Ben Haim 27 → 25, Shmuelof 2 (LAB_NOTES §38). `vowels.EI_MAX_E`.

v5.6 (Nov 7): a furtive patah (רוּחַ, בֹּטֵחַ, לַמְנַצֵּחַ — said before the final ח / ע / הּ) is expected where it is said,
in the vowel slot after the letter before it. The ear's template has a slot only after each letter, so the "ah" landed
in the slot of the vowel before it and the page's patah waited in an empty slot after the last letter: a false "ah
where the page says eh" on לַמְנַצֵּחַ, which opens more than fifty perakim. Measured on every usable pasuk of Hazzan
Faraj Samra's Tehillim (1,683 takes, 13,498 words; a reader the ear never heard): words with a false vowel note 368 →
345 (perakim 1–55, where it was found: 198 → 185; 56–150, held out: 170 → 160, one added); a mistake planted one word
per pasuk is told as often as before (i for e 88.1%, e for a 83.8%, u for o 92.7%; e for i 78.1% → 76.8%, the six it
stops telling having been "told" by this very artifact) (LAB_NOTES §39). `vowels.expected_vowels`.
And a word is called "not heard" (red, dropped) only when the line is at least 20 nats better without it (was 10;
`rule.RULE['drop']`, the page and the embed alike): Faraj's right words marked red 50 → 11 of 13,498 (25 now ok, 14
"not sure"), while a word cut out of his audio is still red 344 of 500 times (was 350; the six are "not sure", none
passes); on the committed exams no skipped, swapped or replaced word passes either, and five go from red to "not
sure" (three of Rabbi Alouf's 80 skipped words, one swapped pair, one replaced word).
Both checked end to end through v5.6's own server (Faraj's perakim 56–150, 831 takes): the same vowel slots, notes and
marks as the replays above, take for take; the page tests (`t_rule`, `t_canthear`, `t_wrongline`, `t_noaudio`,
`t_strict_ui`, `t_v5_ui`) pass as before.

v5.7 (Nov 8): three things (LAB_NOTES §40). **The vowel notes reach the phone**: a take the letter head hears fairly
well (median ≥ .62, under the clean bar's .70) gets its vowel notes when the written line explains its audio closely
(line gap ≤ .17) and the line has nikud; the word marks, the dropped / swapped calls, strict and the shva notes keep
the .70 bar (`rule.vclean_of`, the page and the embed alike). Faraj through a simulated phone in a room (234 takes,
through v5.7's own server, take for take as the replay): vowels checked on 60% → 81% of the takes, a planted e for i
told 52% → 69% (the other words noted 1.0% → 1.3%), his correct reading's words with a vowel note 1.2% → 1.6%. Not
on a line without nikud (a pizmon against the hazzan alone), where it was not measured. **A too-noisy line**: the
server estimates each take's noise (`take.snr`, `app.snr_of`: the singing over the floor between the words, in
dB); under 26 dB on a take that lost its vowel check (or its words), the page and the embed say there is background
noise and to try a quieter spot with the phone close to the mouth — on 43 of the 44 phone takes that kept no vowel
check (Faraj as recorded: median 36 dB; through the phone 24; with the noise 10 dB under 15). **Learn my voice**
(the lab page only, off unless he turns it on): his clear, fully right takes of a pointed line (30 needed, 40 kept)
teach a copy of the vowel head his voice (`student.py`, the recipe of §39's calibration, with safe3 keeping a vowel he
says wrong most of the time out of it); his later takes' vowels are heard with it, the word marks keep the shipped
head. Faraj, 40 takes of perakim 1–10 kept through the server, his head made in 14 minutes (12 of them the anchor,
once per server): on his 234 takes of 56–150, words with a false vowel note 2.8% → 1.8% and a planted e for i told
77.7% → 83.6%, against the shipped head at the same bar. On the phone this calibration showed no gain (§39), so it
stays his choice; he can switch it off, or have everything kept for him forgotten. A server keeps at most 100 voices
(27 MB each).

v5.8 (Nov 9): two vowel rules from David's second listening test (LAB_NOTES §41), on lines with nikud. A kamats
katan said "a" is right too where he heard it so (before a hataf kamats, with a meteg, before a shva inside the word;
not כׇּל: "only kol"). "Eh where the page says ah / ee" on an unstressed vowel in a closed syllable is noted only when
the vowel ear is very sure (.99 of the slot; the stress from the line's te'amim). Replayed on every exam take, the
server's code giving the same notes on all 5,470: Faraj's false vowel notes 2.64% → 2.25% and 2.47% → 2.16%,
Shmuelof's 0.85% → 0.79%; a real e for i told 76.8% → 75.8%, e for a 83.8% → 82.7%, the other kinds as before.
Server only (`vowels.py`); the pages do not change.

v5.9 (Nov 9): "oo where the page says oh" is noted only when the vowel ear is sure (.97 of the slot), on any vowel —
the one large kind of false note where the ear is mostly unsure while a real "u for o" is heard at full strength
(LAB_NOTES §42). Replayed: Faraj's false vowel notes 2.25% → 2.05% and 2.16% → 1.93%, Shmuelof's 0.79% → 0.47%; a
real u for o told 92.7% → 92.3% (Faraj), 90.6% → 90.3% (Shmuelof); every other kind as in v5.8. Server only.

v6.0 (Nov 25): **each vowel note is judged on its own, and the page says what it did not check** (LAB_NOTES §43).
Until v5.9 the take decided: under the gate no vowel note at all, and nothing on the page said so — two of David's
own five phone takes of Nov 1, a real "menohot" in one of them — and over it every note, also a doubtful one. Now, on
a line with nikud, the server gives every vowel note a **second opinion** — the vowel the phone ear, another network,
wrote in the same syllable (`ph`, `phc`, `phd`: `vowels.second_opinion`) — and a **trust** (`p`, 0–1: how well the
two heads heard the note's word, how much of the slot the vowel holds, the second opinion; `vowels.note_trust`,
fitted on Faraj's Tehillim 1–55 as recorded, on a phone and with noise). The page shows the notes at .4 or more, and
on a take under the old gate at .6, where both ears must agree (`rule.note_shown`; the page and the embed alike,
fuzz3). Such a take is "only partly checked", and the page says so; a line without nikud, or a server before v6.0,
keeps the gate and now says "Your vowels were not checked this time". Replayed through `rule.summarize` on pesukim
the weights never saw (Faraj 56–150, 450 pesukim; v5.9 → v6.0), false vowel notes per right word and planted
mistakes told: as recorded 2.2% → 1.2% and 88.2% → 86.3%; on a phone 1.6% → 1.1% and 78.5% → 85.3%; with noise
0.6% → 1.2% and 36.9% → 74.2% (all three: 1.5% → 1.2%, 67.9% → 81.9%). A second reader the heads never heard, whose
recordings the letter head hears less well (LearnTefillah's haftarot, 300 pesukim, no hazzan, the gate open on 56% of
his takes): 1.5% → 1.6% and 49.1% → 78.3%; the same through a phone (the gate open on 23%): 0.6% → 1.7% and
19.6% → 72.4%. The dev server's own answers carry the replay's opinions and trust on every note (720 takes, 358
notes) and its planted runs are the replay's (80 of 80 takes). **The Name read "Elohim"**: where it is
pointed so (אֲדֹנָי יֱהֹוִה — eight pesukim of Tehillim) the parser and the ears now read אלהים (`nikud.read_name`,
`app.read_by_nikud`); a correct reader's Name there was ✓ once in 9 (Rabbi Alouf's own recordings and Faraj's) and
is now 9 in 9, with no vowel note (6 before); the haftarot reader's 0 → 21 of 24. Also: the line score counts the
vowel notes wherever they were checked; the lab page's details show each note's trust and the notes held back.
`embed.js` changed (the site chat copies it); a v6.0 server with an older embed behaves as v5.9. The test bench was
rebuilt after its machine was lost and now lives in `tools/bench/` (its README): one run of the server per kind of
recording, the whole answers kept, every planted mistake and every rule replayed offline.

v6.1 (Nov 29): **a word is called missing only when the checker knows, and "not sure" is gone** (LAB_NOTES §44).
David: "only tell me i didnt say a word if u know i didnt say it your wrong with that alot". He was: a hazzan's
correct reading through a phone came back with a word "not sure it was there" on 37 takes in 100, with noise on 83.
The mark came from absolute scores, which sink on any voice or recording the heads hear less well. Now the server
gives each word two numbers (`words.py`): `said`, how sure it is that the word was there, and `gone`, how sure that
it was not — each a logistic over the word's own scores AND the take's (what tells a skipped word from a poorly
heard one is a hole in a line that is otherwise heard), the two whole-line tests, the hazzan's fit, the consonants
the phone ear wrote there that are not the word's, and (for the tick only) its vowels against the nikud; both are
given only where the rest of the line was heard as this line, so a take of another line gets none. The page
(`rule.rated_mark`, the same in `index.html` and `embed.js`, fuzz3): ✓ at `said ≥ .5` or where the rule of v6.0
ticks the word; red "missing" only at `gone ≥ .9`; everything else a grey "couldn't hear", said once in the summary
and left out of the score's words part. On pesukim and a reader no weight saw (v6.0 → v6.1): said words not ticked,
and takes with at least one — Faraj as recorded 2.1% → 0.6% and 14% → 4%, on a phone 6.7% → 2.0% and 37% → 14%,
with noise 26.2% → 6.4% and 83% → 33%; the haftarot reader 6.9% → 2.0% and 54% → 21%, on a phone 12.8% → 3.0% and
76% → 29%; said words called missing 37 → 3 of 17,855. A word cut out of the take is told more often (on a phone
76.5% → 89.2%, never ticked; on the second reader 59% → 78%); another word said in its place about as often as
before (52% → 52.5%; the second reader 40% → 39%) and otherwise grey — but ticked more often: 7 → 16 of 320. The older rows: Israeli readers' right words ticked 76% → 85%, red 62 → 4; the sung archive's 45% → 60%, red
9 → 0 — sung pizmonim were not run anew (their recordings are a download David has not approved yet). A take of
another line shows as in v6.0 (the first weights ticked half its words; the guard above and a wrong-line exam in the
bench came of that). `embed.js` changed (the site chat copies it; its strings in SITE_HANDOFF); a v6.1 page on an
older server keeps that server's marks under the new words.

v6.2 (Dec 9; merged with v6.3 the same day): **the sung test, and the pizmon's other lines as the witness**
(LAB_NOTES §45). David approved the recordings; 154 sung lines of 32 pizmonim, a second hazzan's recording checked
against the main one: words ticked 43.6% (v6.0) → 58.9% (v6.1) → 63.4%, words called red 14 → 5 → 5. Half the sung
takes are under the tick's line guard (the level of a sung take is far under a read one's); where the rest of the
line was heard at .4 or more AND the take fits this line better than every other line the page sent, the tick's
number is now given all the same (`words.line_fits`) — on 153 sung takes of another line nothing moves. It is a
small step, and the notes say why: all three ears hear singing far less well than reading (a word's median score on
the archive's own main recording .64–.66, on Rabbi Alouf's reading .91–.97) — the letter head too, though it was
raised on the archive's sung lines — and on sung lines the rules are near what these ears allow (a word cut out of a
sung line is told one time in six, in every version). Server only: `embed.js` as it was.

v6.3 (Dec 9; merged: David said merge): **a sung line against the hazzan's own sound** (LAB_NOTES
§46). The ears hear singing poorly — the hazzan's too — and until now he entered a word's verdict as phones the
phone ear wrote, looked for in the take: on a sung line, a garbled string. The server now also lays the take's audio
against the hazzan's line frame by frame, with nothing written down (`like.py`: the phone model's hidden layer 12,
a DTW path of most likeness, and per hazzan word the likeness along it), and sends it with every check that has a
hazzan (`like`; his frames are kept beside his analysis, 100 KB a line). Alone it tells a sung word that was said
from a word of another line better than any ear (AUC .84; the ears .77–.79, the hazzan's phones .74). A pizmon line
— no nikud, a hazzan — gets a tick logistic of its own over fifteen facts, four of them the likeness
(`words.MODEL['sung']`, fitted by `bench/wordfit.py sung` on the right line, another line of the pizmon, a word cut
out, another word sung in its place): it adds to the reading logistic's number, judges alone a word that is unlike
the hazzan's in a take that is like him, and a word that IS like the hazzan's is not called missing. 151 sung lines
of 32 pizmonim, each rated by weights fitted without its pizmon: said words ticked 64.0% (v6.2) → 70.6%, called
missing 5 → 3, lines with every word ticked 55 → 59; another line's words ticked 8.6% → 10.4%; a word cut out or
replaced, ticked 10 → 8 of 154 certain plants. Read lines (nikud) are not asked: Tehillim as in v6.2. Also: the sung
exam plants replaced words and knows which of its plants are certain; three more sung takes found filed under the
wrong line — by sound — and left out; and some of the site's line times are off by a line in main recordings too
(§46). Server only: `embed.js` as it was; the lab page's details show each word's likeness.

v6.4 (Dec 9; merged: David said merge): **Whisper as a fourth ear on sung lines** (LAB_NOTES
§48). OpenAI's Whisper (small; Apache-2.0) reads Hebrew, so it can be asked what none of the three ears can: handed
the line's own words, how likely is each GIVEN THE SOUND — against how likely the words alone make it. What the
sound adds to a word (`wg`) tells a sung word that was said from another line's at AUC .90 (the best ear .81, the
likeness of v6.3 .84), and its frames, compared with the hazzan's along `like.py`'s path, at .89. `wh.py` is the
ear (the model loaded beside the server's start, 1 GB fetched once; `DK_WHISPER=small | base | off`; its 30-second
window cut to the clip: 0.7 s for a line on one thread); on a pizmon line with a hazzan the server sends `wh` (per
word: `g`, the hazzan's own `gh`, `lp`, and `like` on Whisper's frames) and `words.MODEL['sungw']`, the sung
logistic over v6.3's fifteen facts and eight of Whisper's, gives the tick where the answer carries them (without
Whisper: v6.3's, untouched). The Name is asked for by its sound, the words with their final letters. The same 151
sung lines, each rated by weights fitted without its pizmon: said words ticked 70.6% → **82.6%**, lines with every
word ticked 59 → 93, called missing 3 → 3, another line's words ticked 10.4% → 10.7%; the price: a word cut out is
ticked on 4 of 62 certain plants (1), a replaced word on 6 of 92 (7). On a phone 59.9% → 73.4% ticked, four
semitones down 41.4% → 65.7%, up 52.0% → 70.8%; a hazzan the fit never heard: 63% → 78% of his sung words over the
bar. Read lines (nikud) are not asked. Server only: `embed.js` as it was; the lab page's details show Whisper's
two numbers per word.

v6.5 (Dec 10; merged: David said merge): David's four picks of Dec 9 (LAB_NOTES §50–§53). Server only: `embed.js`
as it was.
- **A sung line with no hazzan.** Whisper now hears every line that comes without nikud; where there is no hazzan —
  a pizmon with no timed recording, a line whose times are missing — `words.MODEL['sungn']` rates the words from the
  ears and Whisper's opinion of the take alone (14 facts; it speaks only where the sound adds a nat or more to the
  word, `whmin`). The 151 sung lines read as a server with no hazzan answers them, out of fold: words ticked 62.6% →
  **79.0%** (with the hazzan: 82.6%), called missing 5 → 5, another line's words ticked 8.6% → 9.5%; a word cut out
  ticked on 3 of 62 sure plants (1), a replaced word on 10 of 92 (7). On a phone 52% → 70%. Read lines sent without
  nikud (a third reader's haftarot, a phone): right words not ticked 4.3% → 1.5%, and no planted word more is ticked.
- **A hazzan clip that is not its line** (1 line in 18 of the archive: §49). Measured for the first time
  (`exam_pizmon.py wclip`): a wrong clip takes no ticks from a student who sang the line (82.6% → 82.0%) — it makes
  the checker lenient: a skipped word is ticked 13 times in 62 instead of 4 and told as missing 3 times instead of
  13, a wrong word passes 20 times in 92 instead of 6. The guard (`words.hazzan_doubt`, `ghmin`): where Whisper does
  not find the page's words in the hazzan's own clip, the clip is set aside and the take is rated as a line with no
  hazzan (`ref_doubt` in the answer). It sets aside 142 of 151 wrong clips and 8% of the archive's clips as they are
  (half of those are in the scan's list); with it a skipped word is ticked 2 times in 62, a wrong word 11 in 92,
  and the right words 78% instead of 82% on such a line.
- **The vowels the page misses.** Where the vowel head placed no slot for a vowel the nikud expects, the phone ear
  makes the note itself when it wrote "eh" there (`vowels.phone_notes`; not in an unstressed closed syllable, not on
  a hataf; shown on a clear take). Three readers, ten kept exams: 146 planted mistakes more are told of 16,092
  (Shmuelof 92.2% → 94.7%, Faraj Samra 88.7% → 89.7%), 5 false notes more on 31,919 right words. Most missed vowels
  are another matter — the vowel head hearing the page's vowel — and want a better vowel head.
- **Vowel notes on a sung line are off** (`app.SUNG_VOWELS`; `DK_SUNG_VOWELS=1` turns them on). Counted for the first
  time (§52): against the hazzan's own sung vowels the vowel ear makes 35 notes on every 100 words that were sung
  right; the page showed 28 false ones on 677 right words and told 9 real differences in 100. David: "turn them off
  but we will be turning them back on, fix this, make it way better". And a first test of the way back (§53: 151
  sung lines pointed by hand): with nikud the same ear tells 30% of planted vowel mistakes at 5 to 7 false notes per
  100 right words — the vowel ear, raised on read Tehillim, is the bottleneck, not the missing nikud.

v6.5.1 (Dec 10; approved by David Dec 11): the Whisper ear's load is tried again when it fails. Found on the Mac
on Dec 10: it took v6.4 the night before, the model's first fetch (1 GB) broke at 84 MB, the server kept that one
answer and ran a day without Whisper — the sung lines rated as v6.3 rated them — and only `/health` said so
(`ears.whisper.why`). Now `wh.load` (the server's start) tries again, 30 times over half an hour, a longer wait
before each; a fetch that is tried again goes on where it stopped. `/health` says how many tries and whether it is
still at it (`tries`, `again`), the server's log has a line for each failure, and `mac/update.sh` ends by saying
whether the ear is there (`mac/ears.py`, which can be run alone). Nothing else changes: with the ear loaded on a
third try the 27 sung takes of the live check get the same numbers to the last digit (LAB_NOTES §54).

v6.5.2 (Dec 11; David asked for every fix to be ported): the safety and bug fixes of v5.2 (Nov 1: an audit of
v4.8–v5.1, made on a branch that was never merged while main went on to v6.5.1) brought onto v6.5.1, and what an
audit of v6.4 found (Dec 10–11: every v5.2 hole still open, and new ones in v5.7–v6.4). No word verdict is meant
to move and the notes change only where a fix below says so: every lenient number of `tools/rule_baseline.py` is as
in v6.5.1.
- **For the person checking**: in strict mode a word strict newly marks ✕ keeps its letter, vowel and shva notes and
  its throat colours (they were hidden exactly on those words), and a "not sure" ע/ח is no fault where the hazzan's
  own verdict on that letter is not "throat" either (as "plain" already was: who sounds as he does is not told to fix
  it); `data-strict` takes `1` / `true` / `on` / `yes`, and the person's own last choice wins over the site's; a double
  tap on Record no longer opens two recorders (the mic stayed on and every later take was undecodable — the embed, its
  voice card, the lab page and its drill, the letter page); the embed keeps the first server listed (the Mac) when its
  `/health` answers within 1.5 s, another one only after that or once the first has failed (it took whichever answered
  first: from some networks the Space, which runs v5.5); the live follow-along asks less often on a long take; the
  booth's shva tasks need their yes/no, like ע/ח (an unanswered take was scored neither caught nor missed), and a
  skipped task is no longer counted as saved: it comes again once after the rest (it was never offered again). The
  any-pasuk box reads what is read: of Sefaria's ketiv/qere only the qere, and no footnote (the ketiv was a word to
  read, so a right reading came out "Missing" twice, and the words outnumbered the nikud, so the vowel and shva checks
  were dropped without a word); a perek over 80 pesukim (Tehillim 119) says it was cut and how to ask for the rest.
  The line score's throat part leaves out the ע/ח of a word marked missing and a "plain" one where the hazzan is plain
  too (a skipped word with a ח cost 8 points the page never named). On the server: a ת is no longer called "sav" when
  the s-sound is its neighbour's (70 ms instead of 60: Rabbi Alouf's own 121:1); a shva at the end of a line is judged
  only on its own consonant's next ~100 ms, not on a sound after the line (a right final ךְ got a
  false shva note); the warm-up
  analyses the hazzan's Tehillim lines with their nikud, as the pages ask for them (it filled cache entries nobody used).
- **Safety** (the Mac answers the whole internet): "Ask a hazzan" and "send this recording" exist only on a server
  that keeps them on its own disk (`/health` `reviews`: `/data` or `DK_DURABLE=1`; a GitHub mirror only pushes), and the
  embed offers them only where `storage.takes` is `persistent` too, so the live Space (v5.5: `reviews` true on a
  temporary disk) gets no question it would lose at its next restart; the upload must decode to sound that is not
  silence or a constant level, and only the server's own 16 kHz wav is kept (it was the raw body: any bytes, a phone
  video, served back from `/review/<id>/audio`); the notes kept this month and the questions waiting are capped
  (`DK_FEEDBACK_MAX`, `DK_REVIEW_MAX`; it was every question ever, so one script could close "Ask a hazzan" for good),
  each sender's too (`DK_FEEDBACK_PER`, `DK_REVIEW_PER`), counted with nothing let in between the count and the write;
  a meta with `NaN` or `Infinity` is refused (one kept in a question made `/reviews` a 500, so `/hazzan` showed
  nothing), and a question whose notes are not a list no longer blanks `/hazzan`; a question's audio is served as audio
  (`nosniff`); a hazzan gets a key of his own (`DK_HAZZAN_KEY`: these questions only, not the booth, the drill or the
  notes) and can remove a question; the pages send the meta (name, contact, question) in the `x-dk-meta` header, not
  the URL, so the access log does not keep it; a booth take must decode to sound unless the key is sent; the plain
  `/check`, `/letter`, `/follow` and an uncached `/ref` count against `DK_JOB_MAX` like the queued checks (three plain
  checks made a page check take 40 s while `/health` said nothing was queued; about 40 froze every route), at most
  `DK_PLAIN_MAX` plain ones run at once and `DK_PLAIN_WAIT` more wait their turn without holding a thread; an uncached
  `/ref` (the pages' prefetch: a check analyses its line itself) has its own budget (`DK_REF_CONC`) and is refused past
  it, never queued ahead of what someone tapped; `/follow` runs one at a time, never beside a page's check (waiting or
  running), a plain check, an uncached `/ref` or a voice being learned (a booth grading may run beside it); a plain
  check or `/letter` waits (a minute at most) while a page's check waits or runs, and a booth grading waits behind every
  page check (20 anonymous booth takes made the next page check wait 31 s; 4 plain checks from one sender, 44–168 s);
  one sender has at most `DK_JOB_PER` page checks waiting or running; a line has at most 60 words and, v7.2, 600
  letters, at every door and in the booth's grading (and 60 rival
  lines); `/ref?emb=1` needs the key, and `/check` ignores `emb` without it; the hazzan
  analyses kept are capped (`DK_REF_KEEP`, and `DK_REF_MB` in all: the caller picks an entry's size), an analysis and
  the files beside it (his frames, v6.3; Whisper's, v6.4) counted and removed as one, the least used first, and so are
  the archive recordings fetched for them (`DK_MP3_MB`, none over 100 MB). ffmpeg reads only audio containers (a DASH
  manifest posted as a take made the server fetch any URL, its own localhost and LAN included, or read any media file
  on its disk and keep it: every version before v6.5.2); uploads are decoded four at a time, holding no thread; a
  booth take sent without the key must not be silence, and what anyone can leave there a day is capped
  (`DK_SUBMIT_PER`, `DK_SUBMIT_PER_MB`, `DK_SUBMIT_MB`; it was 40 MB a request with no cap, and any bytes behind a WAV
  header pass as noise, so the original bytes are kept only within these). A meta nested ~1000 deep no longer makes a
  500 that leaves the audio behind uncounted. A question's private token goes in the `x-dk-token` header to a server
  that lists `review_token_header` (the recording's link still carries it). `/health` says where the pages come from
  (`page_base`, and `pages_fetched`: when each last came from it; `page_from` looked at `/try` only). A student's own
  voice (v5.7): no folder for an id that has kept nothing (100 empty calls filled the server's 100 places), no id that
  hides from the count, a gigabyte left free, the same take kept once, at most `DK_STUDENT_NEW` new voices a sender
  a day, a voice not made and idle for 30 days no longer holds one of the 100 places (nothing is removed), and the
  learning (three cores for minutes) does not start while checks wait and shows in `/health` (`jobs.training`).
- **For David**: CI (`checks.yml`) compiles every top-level `.py` (shva.py, which app.py imports at start, was never
  compiled: a broken one would have passed CI and kept the Mac down after update.sh), runs `tools/t_shva_rules.py`
  (`shva.shva_marks` and every branch of `shva.notes`, no models), `rule_baseline.py` tallies the strict marks too, and
  `fuzz3.py` fuzzes the wrong-line rule (a random rival line), strict and the pages' own no-singing statement beside
  v6.0's notes and v6.1's two numbers. `watch.yml` says honestly what it is: GitHub ran it a median 7.5 hours apart
  (Nov 7 – Dec 10; gaps up to 25 h), not every 15 minutes, so for a real alert put an outside monitor (UptimeRobot or
  the like, free) on `https://dikduk.thepizmonim.com/health`; it tries the Mac 4 times 45 s apart (update.sh's restart
  takes 1–3 minutes) and also opens an issue ("Mac checker runs without Whisper") when the Mac is up but its Whisper
  load failed, as on Dec 9–10, when it said "success" for a day. The page tests (`tools/t_shva.py`, `t_shva_ui.py`,
  `t_strict_ui.py`, `t_deeplink.py`, `t_booth.py`) take the server as an argument (`t_booth.py` also the key, and it
  refuses a server not on this machine unless `--real`) and run from a clean clone. `/health` lists what the server
  can do beyond v6.5.1 in `caps`. The handoff notes say what is true now (`tools/SITE_HANDOFF.md`, `SPACE_SETUP.md`,
  `mac/README_MAC.md`): the Mac is the server to list first, the Space is a v5.5 backup until it is rebuilt, what the
  server keeps and what the browser keeps.
- **Deploying**: the pages (`static/`) update by themselves on a server that serves them from GitHub main (the Space;
  the Mac when `~/dikduk/env` has `DK_PAGE_BASE`, which install.sh writes), refreshed every minute, and they keep
  working with the servers as they run now (the Mac's v6.4, the Space's v5.5): a page uses a v6.5.2 feature only where
  `/health` lists it in `caps`, never by the version number (v5.2's pages asked for `version >= 5.2`, and 6.4 and 5.5
  have no header meta, no remove and no hazzan key). The v6.5.2 server works with main's pages of before (it still
  reads `?meta=`). The server part needs `bash ~/dikduk/app/mac/update.sh` on the Mac and a Factory rebuild of the
  Space with the repo's Dockerfile, which bakes Whisper in (`tools/SPACE_SETUP.md`); both were done on Dec 13
  (`/health` says which version a server runs).

Settings (environment variables) new in v6.5.2, beside `DK_KEY`, `DK_PUBLIC`, `DK_DURABLE`, `DK_JOB_MAX`, `DK_GRADE_MAX`:
- `DK_HAZZAN_KEY` — a key for the hazzan who answers on `/hazzan`: it opens `/reviews`, a question and its audio, the
  reply and the remove, and nothing else (`DK_KEY` opens these too, and every booth recording, the drill, the feedback
  and the report card — not a key to hand to a teacher). Unset: only `DK_KEY`. The page keeps it in its own browser
  storage (`dk.hzkey`) and takes a `?key=` out of the address bar.
- `DK_FEEDBACK_MAX` (default 2000) — recordings sent with a hidden note kept at most **this month**; past it
  `/feedback` answers 503 until the month turns. `DK_FEEDBACK_PER` (default 200): from one sender a month (429).
- `DK_REVIEW_MAX` (default 2000) — questions **waiting** for a hazzan at most (the answered ones do not count; before,
  it was 2000 questions ever); past it `/review` answers 503. `DK_REVIEW_PER` (default 20): waiting from one sender
  (429, "… from your network …"). A sender is one address (an IPv6 one by its /64): Cloudflare's `cf-connecting-ip`
  when the request came through the Mac's tunnel, else the nearest proxy's `x-forwarded-for` entry (the last one; the
  first is whatever the client wrote), else the connection. So a class on
  one school Wi-Fi shares the 20 (raise it for such a class), and where no Cloudflare is in front (a Space) a client
  can forge the header: the per-sender caps are best effort, the totals are the real limit. It is counted in memory
  only (no address is written to disk; a restart forgets it).
- `DK_PLAIN_MAX` (default 4, at least 1) — plain `/check`s and `/letter`s running at once; up to `DK_PLAIN_WAIT`
  (default 8) more wait their turn, and past that they get 503 "busy" (so one script cannot take the places the pages'
  checks need; all of them count against `DK_JOB_MAX` too). One that waited for a client who has hung up is skipped.
- `DK_REF_CONC` (default 2) — uncached `/ref` analyses at once; more get 503 at once (the page's prefetch just skips;
  the check analyses the line itself). A `/ref` already in the cache is always answered.
- `DK_REF_KEEP` (default 10000) — hazzan analyses kept in the cache at most, each with the files kept beside it (his
  frames and Whisper's: 100–200 KB a line, so 1–2 GB; all of Tehillim is 2,527 pesukim); past it the least recently
  used go, down to 90%. `DK_REF_MB` (default 2000): the same cache's megabytes at most (a whole minute of a recording
  is 0.8 MB an entry, so the count alone let 15 GB in). `DK_MP3_MB` (default 2000): the archive recordings kept for them.
- `DK_JOB_PER` (default 4) — a sender's page checks waiting or running at most (429 past it); `DK_JOB_MAX` is the total.
- `DK_SUBMIT_PER` (default 300), `DK_SUBMIT_PER_MB` (default 300) — booth takes, and their megabytes, one sender may
  leave a day without the key (429); `DK_SUBMIT_MB` (default 2000): from every sender together a day (503). Counted in
  memory, as the sender caps above.
- `DK_STUDENT_NEW` (default 5) — new student voices (`/check?student=…&enroll=1` for an id with no folder yet) one
  sender may start a day, counted when a voice's first take is really kept (v7.2); past it the take is checked but not
  kept for the voice.
- The `x-dk-meta` request header (on `/submit`, `/feedback`, `/review`): the meta JSON, URI-encoded
  (`encodeURIComponent(JSON.stringify(meta))`), in place of the `?meta=` query, which every version still reads. The
  pages send it only to a server whose `/health` `caps` has `meta_header` (the 6.4 Mac and the 5.5 Space read only the
  query).
- The `x-dk-token` request header (on `GET /review/<id>` and its audio): the question's private token, in place of `?t=`.
- `/health` `caps`: `meta_header` (the header above), `review_delete` (`POST /review/<id>/delete` for the hazzan),
  `hazzan_key` (`DK_HAZZAN_KEY` is read), `review_token_header` (`x-dk-token` is read). A page tests these, e.g.
  `SRV && Array.isArray(SRV.caps) && SRV.caps.includes('meta_header')`, never `version`.

v7.2 (Dec 27, on top of v7.1; one pull request for David to merge, with v6.62's pages in it): **the other faults of the read of the
whole project, in the server, the Mac's scripts and the guides** (LAB_NOTES §71). The pages are live a few minutes after the merge
and work with the servers as they are (7.1; tried with 6.5.2 too). The server part needs this once on the Mac, the whole line, for
the script that is there now does not know how to go back:
`git -C ~/dikduk/app pull --ff-only && bash ~/dikduk/app/mac/update.sh`
If git says "Not possible to fast-forward", the Mac's folder holds a commit of its own. This puts it aside, under the name
`mine-` and its number, and goes on:
`git -C ~/dikduk/app branch mine-$(git -C ~/dikduk/app rev-parse --short HEAD) && git -C ~/dikduk/app reset --keep '@{u}' && bash ~/dikduk/app/mac/update.sh`
Then a Factory rebuild of the Space, whose booth recordings are saved first (`tools/SPACE_SETUP.md`). Sung lines get the marks of v7.1.

- **What a singer does beside reading the line** (a line with nikud: Tehillim, and a pasted pointed line). Until now every word had to
  be found somewhere in the recording and every sound had to belong to one of the words, so a line started again, stopped half-way
  or with another word in it put false notes on the words read well. The server now asks first what was done (`order.read_as`):
  a start over, a word or the line twice, something said before, after or inside it, several pesukim on end, a jump into
  another one. What is not the line is taken out and said in a sentence; words left out are named as missing and not
  looked for; "In place of … I heard something else". Nothing of it is a mark against the words that were read. Two other readers of whole perakim,
  629 pesukim as they read them: it spoke up twice, both times rightly (three words said twice in 1:3; the perek's number said
  before 62:1). The bars were set on the same two voices, so a new voice may fare a little worse.
- **"Hashem" for the Name.** Whoever only practices and says "Hashem" in a pasuk was told that the Name was missing (one pasuk of
  Tehillim in four has it); now it gets its tick, as in a sung line since v6.8, also where the singer stops at the Name or begins with it.
- **A word that slipped in from a pasuk nearly the same** (מצור of 60:11 in 108:11) is told: "it sounds more like מצור, as in
  Tehillim 60:11", and gets no tick (`order.twin_words`: 95 of 131 times that the twin was read, two names of 102 not quite the
  word; none of 362 right readings that have such a twin).
- **The score.** A take with such a word is no longer 100; a line of which a third was left out, or that stops two words
  or more before its end, gets no score; a throat letter that nothing could hear, in a word that nothing could hear, no longer
  costs points.
- **Pasted lines.** A siddur writes both kamats signs alike, so whoever read its "oh" rightly (קדשו, חכמה) was told "you sang oh where
  the nikud says ah": 3,777 places in 9,138 siddur lines, now none. Where the text does not tell the two apart both are right.
  The Name as siddurim print it (ה׳, יְ-הֹוָה, אלקים, קל) is read as it is said.
- **The vowels a word is held to.** A wrong vowel before a furtive "ah" (רוח, למנצח) is called by its own name, not "ah"; ירושלם,
  עון, הוות, מיי are read as they are said; the stress is the one the word's own accent stands on; "kal" for the word kol is told
  also where it is written with a meteg (at 35:10, "kal atsmotai", both are right: Rabbi Alouf says "kal" there). The places of
  Tehillim 39:3, 39:4 and 150:5 in the recordings are right.
- **Waiting.** Another site that hangs holds the checks for 15 to 30 seconds and is then left alone for a minute (it was two minutes
  and more, again with every new recording); a line's length is now limited wherever a line comes in; the queue's number counts who
  comes before you, also while whole pizmonim are sung; the fifth singer on one network is told the true reason; a letter waits a
  minute at most for the pages' checks, and no longer for somebody's whole pizmon.
- **A whole pizmon**: "Check again" goes while a recording runs (a tap on it took the Stop button away and left the microphone open);
  lines that are not checked yet are pale, and the legend says so; two words that changed places are "out of order", not missing; where no
  line could be checked it says that, and the recording can be sent again. "The microphone is blocked" goes as soon as it records.
- **"Learn my voice"** says why a take was not kept, goes on by itself when a restart broke it off, and offers to learn again when
  the checker has a newer vowel ear. Five new voices a day from one network are counted where a first take is really kept.
- **The pizmonim's words** come from the live site; the old preview address, which had fallen behind, is asked only when the live one
  does not answer. `/health` says where they came from (`lyrics`) and which page could not be fetched (`pages_failed`).
- **The Mac.** `update.sh` watches the new version for a minute, lets it check a known recording, says in plain words whether
  it runs, and puts the version from before back by itself when it does not. No password, as since v6.7. A commit made on the Mac
  that is in the way of a newer version stops it; it names the commit and gives the line that puts it aside and goes on. The watch opens an issue also when
  the Mac runs without one of its ears, on the slow processor or with a temporary folder, when it has none of the site's words,
  and when the Space does not answer.
- **Before a rebuild of the Space**: `tools/save_takes.py` saves the booth's recordings (the guide named a page that has only the drill).
- **GitHub's checks start the server** (`tools/t_start.py`, a second job, `start`: every route, a line read and a line sung, the listening
  models made up) and rehearse the Mac's update, the watch and the new listening step (`t_update.py`, `t_watch.py`, `t_read.py`, `t_beside.py`,
  `t_server.py`); in a browser, by hand: `t_sing_ui.py`, `t_mic_ui.py`. Until now a version that could not start went through them green.
- Also: the booth's take of a sung line is checked with the sung ear, as a singer's is; a recording whose download was cut short is
  not kept, and a file of the hazzan's that was cut short is made again; a recording that is no sound is refused; a hazzan is told
  when another one answered the same question meanwhile, before his answer takes its place; the report card's catch rate is over
  planted mistakes only; the log leaves out a link's keys; nine tests that only printed now fail on a fault; both pages name at
  their foot whose words and recordings they use.
- **v6.62's doubtful clips, with v7.0's times.** Of the 343 lines whose clip in the main recording is doubtful, the ear has given
  298 another place, and they have their ▶ again; for 28 it found no place (another line is sung where the tap was, and this one was
  found whole nowhere), and 17 still want somebody's ears: these 45 have no ▶ (with a server before v7.0: all 343).
- **Line times for the recordings that nobody tapped** (`tools/more_times.py`, LAB_NOTES §72; a tool beside the server, for the sites' sing-along): of the 2,395
  recordings of the typed pizmonim 1,121 have line times. The sung ear goes over the others in a folder, finds out by itself which of them sing the pizmon's
  words, and writes their times in the same form as `tools/site_times.json`. With `--words` it takes pizmonim too whose words have no vowels, by their consonants. Of the 1,121 it hears those again that do not begin with the pizmon's first word: the ear misses the first words of some recordings. Tried on whole perakim of Tehillim; on singing it tries itself before it writes anything.
- **Not here** (it needs ears or a hand): those 17; whether `~/dikduk/cache` is in the Mac's backup; a rule for the branch main on
  GitHub; a real iPhone.

v6.62 (Dec 26; made on v6.61, pages only; it came to `main` with v7.2): **the pages mended after a read of the whole project**
(LAB_NOTES §70). The read found 103 faults; the 59 that sit in the pages are mended here, and what nine readings of the
mending found. The pages were tried against the servers 6.5.2 and 6.61, and once more with v7.2 (above).
The word marks and the score's sum are what they were; two lines of the rule changed, in all three copies (`rule.py`,
`index.html`, `embed.js`): a take that is another line gets no letter, vowel or shva notes, and noise is blamed for
unchecked vowels only where vowels were to be checked.

- **An answer stays with its take.** Choosing another line, recording or file, "Sing it again" or opening a step
  throws a running recording away and drops an answer still on its way (it used to appear, and to be saved, under the
  next line). A late download of the words, or a late answer from Sefaria, no longer does that to a singer who has
  gone on. One voice at a time: a new play, or Record, silences what is sounding (the hazzan could play on into the
  microphone); "then you" waits for the end of his part, not for a clock; one failed load no longer kills his button,
  and is said. **Stop answers the first click in Safari on a computer**: its running clock swallowed about half of them.
- **What the page says.** The headline counts ticked words only, names the words too short to check, and says "as the
  hazzan sings it" only where he was compared, the vowels were checked, no throat letter was left open and no other line
  of the text fits better. A take that fits another line is told which one. A word that has only its vowels checked (הוא)
  says so. A word that was not said gets no note on how it was said. A note under a word
  it could not hear begins "I could not hear this word well, so I may be wrong", with Strict on too. Errors are in plain
  words and say what to do; the raw text goes to the browser's console. "How sure" no longer jumps up with Strict on:
  strict turns grey words red, but it hears them no better.
- **Doubtful hazzan clips are not played.** On 343 of the 6,063 lines the main recording's clip is another line, or a
  scrap (LAB_NOTES §49). The pages now know the scan's list (803 clips in all recordings): no ▶ there, the check looks
  at the words alone, and the page names another recording that has the line where there is one (178 of the 343). The
  same is said on the 553 lines that are timed only in another recording ("there is no hazzan recording" was not true).
  `tools/doubt_list.py` keeps both pages' list equal to `tools/sync_findings.json`; a time mended on the site brings its
  line back by itself, and a clip somebody hears to be right gets `"ok": true` there.
- **Pasted lines and Tehillim.** Marks a siddur prints and invisible characters no longer cost a line its vowel check;
  כָּל with the plain sign is sent as kamats katan; pasted lines stay apart; a line of more than 60 words is shown pale
  and cannot be picked, the others can; words in brackets are said not to be checked; `23:4` opens the pasuk; words of
  the Name are found; the five pizmonim with a dot in their number open; a line that only begins like a book's name is a
  line. A link to a pizmon opens by itself once the server has the words, and only on a page where nobody has begun
  something else. While the words are on their way a turning sign shows that Open was heard. On a weak line they come
  sooner: every tap on Open used to begin the 1.1 MB again, and the downloads shared the line (49 s, now 24, at 45 kB/s).
- **"Learn my voice"** says what counts (lines with nikud, every word clear) and keeps its card, with Forget, while
  takes are kept, also when it is switched off; Forget says so when it is done, or that it cannot be done while the
  voice is being learned; a lost request is asked again.
- **The booth.** A list of sung lines (`/record?set=sung`: 12 short recordings of four pizmonim, right and with one
  mistake); "See how the machine did" on the start card, which speaks of the person whose name is in the box; "Start
  over" asks twice; a whole perek records up to 15 minutes and says when it stopped by itself, or was interrupted;
  Stop stays on the screen and never over the text, also when the phone is turned; "Record again" waits while a take is
  being sent; a recording of his that does not load is said.
- **The letters page** no longer mixes two letters up on a quick tap, or records his voice into the take; **the hazzan's
  page** keeps what he typed in the other answers and his key, is only added to and never drawn anew after a Send (new questions
  are offered, not pushed in), says when somebody else has answered meanwhile, and long links and Hebrew fit;
  Remove shows the words of the question it means, and an answer that is on its way cannot be written in.
- **The embed** (`tools/SITE_HANDOFF.md`, v6.62): readable on a light page, never moves the site's page by itself, can be
  mounted twice or again without two checkers getting in each other's way, words light up by default on Tehillim only,
  29 new strings.
- Screen readers and keyboards: messages and results are announced, Upload can be reached, every button has its name.
- **Not here:** what sits in the server, and a line of credits: both came with v7.2. Not tried: a real iPhone
  (Safari's engine was, on Linux, where it has no microphone: recording there was tried with a stand-in), and nobody has
  listened to the doubtful clips yet.
- Tests: new, `t_hazzan_ui.py` (the hazzan's page in random order, no server needed); `t_static.py` also compares the
  two lists; `t_vlost_ui.py` and `t_learn_ui.py` were behind the pages and say what is true now; `t_fallback.py` runs
  from a clean checkout (`tools/bench/demo_site.sh` makes its pages).

v7.1 (Dec 26; on `main` since that evening, with v6.7 to v7.0 under it): **sing the whole pizmon** (LAB_NOTES §69; `sing.py`, `POST /sing`). One recording of as much of a pizmon as somebody knows, up to eight minutes, and no line to pick. The checker follows it line by
line, checks every line that was sung as it checks a line, and shows what was sung, in the order in which it was sung, word by word.

- **On the site's page** (`embed.js`): a button, "Sing the whole pizmon", above the lines of a pizmon, on a server that can follow one (`/health` `caps`: `sing`). The words to sing from; the lines as they are found and checked; then each word: missing is red, "couldn't hear" is grey; a tap plays the hazzan's word and then
  the singer's; "Practice" opens the line by itself. A page of its own: `/sing` (`/sing?pz=313`).
- **Twenty whole recordings** by singers it had never heard in them (60 minutes, 418 lines, 1,567 words): 95.2% of the words ticked, 2 called missing; of 60 words cut out of the sound 52% told as missing (one line at a time: 96.1%, 13 of 2,117, 61%). As a phone in a room sends it (14 of them): 91.7% ticked, 3 of 1,026 missing.
- **It claims only what it knows.** A line it did not find is not called left out; half a line sung as a refrain is not called missing; a stretch it could not follow is said to be that.
- `POST /sing?pid=<pizmon>&ref=<recording>` with the sound as the body gives a job. `GET /job/<id>` gives its `part` while it goes on (`lines`, `done`, `todo`), and at the end the same with `count`. The recording is not kept. The work is done in pieces: whoever is waiting with a single line goes first.
- `DK_SING_MAX` (480): seconds of singing at most. `DK_ARCHIVE`: where the hazzan's recordings are read from (the address of a folder of mp3s, or a folder on this machine; default: the old site's).
- Tests: `tools/t_sing.py` (no models, in the automatic checks), `tools/t_sing_ui.py` (the page in a browser).

v7.0 (Dec 26, on top of v6.9): **the hazzan's line is cut where the ear found it, not where somebody tapped** (LAB_NOTES §68; `eartimes.py`, `ear_times.json`). The site's line times are taps: for one
line in 28 ▶ played a place where the hazzan sings something else, and one line in nine that he sings had no tap at all.

- The ear that v6.8 brought went over every recording that has times (1,121: the 445 main ones and 676 others; `linesync.py`: the whole recording laid over the pizmon's words, nobody tapping) and wrote down one place for each line. `/lyrics` gives these
  times to the pages in the site's own format, and only while the site's own are still the ones they were held beside: whatever is mended on the site wins. Nothing of the site is changed; `DK_EAR_TIMES=off`: the taps, as before.
- **On forty main recordings, with Whisper as the judge:** of the 248 lines whose place moved, the line was there for 92% and is there for all but one; of 117 lines that had no tap, 116 are there. 12% more lines have a hazzan to hear
  (6,782 of 9,492 in the main recordings; 6,063 before).
- **The line's words light up as he sings them**, when ▶ is tapped, on both pages (`GET /him`: when each word of a line begins, from the ear that found the line; no model is run). Nine main lines in ten have it. A line with the site's own time plays as before.
- Tapping Record stops the hazzan: until now he could go on singing into the student's take.
- The marks do not move (60 takes whose hazzan's line moved: 188 and 187 of 197 words ticked). The first check of each line analyses him anew, once.
- The walk itself follows half a line sung again, and a refrain that is written in every line and sung once (`tools/autosync.py`, `tools/one_ear.py`).
- Tests: `tools/t_eartimes.py` (the file that is shipped, and how it is put in), `tools/t_linesync.py`; `tools/t_him_ui.py` (both pages in a browser: the words, his end, an older server, the Record button).

v6.9 (Dec 26, on top of v6.8): **the vowel hint back on, with the sung ear in it** (LAB_NOTES §65). Vowel notes on sung lines went off in v6.5 because three of four
were wrong; since v6.6 the lab page has shown at most ONE soft hint a take ("One vowel to listen for in ⟨word⟩: the hazzan sings “oh” there, and yours sounded more like “ah”").

- **Better.** The ear that v6.8 brought hears a sung vowel as the page has it 93 times in 100 (the four ears of the hint: 85 to 87). It takes the sung head's place among them; the
  rule is the same (every ear must hear it so, in the take and in the hazzan's line, on a ticked word, one a take), its bar is 3 and not 4 (`DK_HINT_BAR`). Through the server, on 330 takes of second recordings
  sung right: **no false hint in 1,274 words** (the bench's fuller table: 5 in 2,318; v6.61: 7), and **65% of simulated wrong vowels told** (v6.61: 48%). On an imitated phone in a room none in 642 words and 62%; in much noise
  none in 602 and 54%. A real singer's real
  mistake has still not been measured. Within a family (oh/oo, eh/ee) it says nothing, on purpose.
- **On the site's page too.** `embed.js` asks for it (`hint=1`) on a sung line with a hazzan when the person has the vowel notes on, and shows it under the notes, as the lab page does, with a button that plays the word.
  `data-hint="0"` (or `hint: false`): never. It is not a mark and not in the score.
- It costs nothing more on the take; the first check of a hazzan line with the hint takes about 3 seconds longer, once.
- Tests: `tools/t_sunghint.py`, `tools/t_hint_ui.py` (both pages in a browser).
- **Two tools beside the server**, made of the sung ear alone (`sungear.Alone`: no Whisper, no phone model; a run peaks at 1.6 GB of memory, 1.25 with `--half`, where the server takes 4 to 5):
  - `python tools/autosync.py <recording> --pid 313` times a WHOLE recording with nobody tapping (`linesync.py`; LAB_NOTES §66): the site's own `t` string, and when each word is. On 99 recordings it had never heard, with Whisper as
    the judge: of the lines it stands behind **96 in 100** are where it says (the site's taps: 89), and 4 in 100 of the lines that are sung are left out. `--text song.txt`: any song whose words are written with vowels, a line a row.
  - `python tools/one_ear.py <recording> --text song.txt` checks a whole song word by word, with no hazzan and no line times (§67): words sung right ticked 94%, 3 of 2,117 called missing, a word left out told 39% (the server: 96%, 61%); through a telephone line 93%.
    For a machine that cannot hold the server. Grown singers all: no child's voice was in the test.

v6.8 (Dec 26, on top of v6.7): **an ear taught on singing** (LAB_NOTES §64; `sungear.py`, `sung_ear.pt`). Every ear the
word check had was taught on speech, and a sung word reached it half heard (a middle score of .5 where a read word gets
.9). So a word that was sung was often left "couldn't hear", and a word that was NOT sung was seldom told.

- **The ear.** The Arabic model's first twelve layers again (the ones the letter head and the vowel head read), with a small
  matrix beside each of their big ones and a head of its own, taught on 12,057 timed lines of the pizmonim archive (852
  recordings, 388 pizmonim): each line's letters and vowels, as the site's nikud says them. Lines were also taken apart
  while it was taught (a word left out, two halves joined), so that it writes what is SUNG and does not finish a pizmon it knows.
  `sung_ear.pt` (19 MB) holds the small matrices and the head; the big ones are the model's own, already in memory.
- **What it is asked.** For a line of a pizmon — a check with a pizmon id (`pid`) whose words are a line of the site's
  `nikud.json` — two things of each word: does anything explain its place in the sound better than the word does (`lr`), and
  does the line lose or gain when the word is left out of it (`need`); of the take, and of the hazzan's line (once, kept beside
  his analysis). The answer carries them in `se`, or says in `se_off` why there are none.
- **What changes on the page** (656 takes of second recordings, 2,117 words of two consonants or more; the same takes with a word cut out, or
  another word sung in its place; and as a phone sends them; v6.7 → v6.8):

  | | as recorded | on a phone in a room | ... in much noise |
  |---|---|---|---|
  | a word sung right: ✓ | 90.5 → **96.1%** | 80.7 → **94.4%** | 63.5 → **89.9%** |
  | a word left out: "missing" | 26 → **61%** | 10 → **59%** | 3 → **47%** |
  | ... ✓ all the same | 3.6 → 1.8% | 0.6 → 0% | 0 → 0.6% |
  | another word in its place: "missing" | 23 → **42%** | | |
  | ... ✓ all the same | 6.7 → 5.5% | | |
  | "missing" said of a word of a right take | 9 → 13 of 2,117 | 1 → 2 of 680 | 0 → 3 of 680 |

  Each of those 13 was looked for by three ears apart, one of them (Whisper) never taught on this archive: **none is in its recording** (the
  take begins after it or ends before it, or the singer sings something else). Of v6.7's 9, two were. In much noise one of the 3 is a real mistake.

- "Missing" is said only in a line that this ear hears, and never of a word half of whose letters it wrote down itself (`se.wrote`). A take
  it hears is never called one that could not be made out (`lheard` on its words), and a word the server is sure of no longer turns red beside a
  left-out one (the test for swapped neighbours did that). Where the ear has no say (Tehillim, words typed in, no `nikud.json`) everything is
  as in v6.7.
- **The Name.** Somebody who is only practicing says "Hashem". The line is asked for both ways, and the one that fits the sound
  is the one that was sung; it is ticked like any other word, or left "couldn't hear", never "missing". Tried with the word "hashem" of
  other singers put in the Name's place in 30 lines (27 heard, 17 ticked); nobody who really practices that way has been heard yet.
- **What it costs**: half a second more a check on two processor cores (a 6-second take: 3.5 → 4.0 s; far less on the Mac's GPU), 40 MB of
  memory. A hazzan line asked for the first time took 14 s there and not 9 (most of that is v6.7's), once, while the person records.
- Settings: `DK_SUNG_EAR` — a path to another ear, or `off` (the server then answers as v6.7). `/health`: `ears.sung_ear` is the
  file's fingerprint, or `{"why": …}`.
- Tests: `tools/t_sungear.py` (its arithmetic against every path there is, no models), `tools/t_words.py`, `tools/t_pznikud.py`,
  `tools/t_parity.py`, `tools/review/fuzz3.py`. The word rule in the pages changes in two places (`lheard`): a site with its own
  copy of `embed.js` needs it copied again.
- To have it: `bash ~/dikduk/app/mac/update.sh` on the Mac; a Factory rebuild of the Space.

v6.7 (Dec 25): **where the singing really begins** (LAB_NOTES §63; `edges.py`). David's standing complaint is a
word called missing that was sung. Of the 18 the checker still called missing on 656 right takes, at least 13 had been cut
off by the test itself, at the line's time — and the server cuts the HAZZAN's line at that same time.

- **What is not in the recording is never called missing.** `take.edge` = `{lead, tail, hot}`: does the take begin or end in
  the middle of the singing (`hot`: `start` | `end` | `both`: the person sang before the microphone was open, or tapped Stop
  on the last word)? Then the words of that edge that no ear heard get `gone` 0 and `cut` (`start` | `end`): "couldn't
  hear", and the page says that the recording is cut there, and what to do. With the first .4 s of the first word missing
  from the recording (110 takes) that word was called missing 14 times; now 3. Whole takes: nothing changes.
- **The hazzan's line is cut where he sings it.** The site's line times are taps, and a tap comes after the sound: on about
  half the lines both ears can place, his first letter is sung .1 s or more before the time, on one in five .3 s or more,
  on one in eight a whole second. The server now listens from up to 4 s before the time (never from before the line before
  it began), lays the line's words over the sound with both ends left free, on the phone ear and on the letter head
  apart, and moves the cut only where the two put its first (or last) words' letters at the same moments. To a third ear
  that had no part in it (Whisper) his first word is then in his clip on 94% of the lines moved by up to .3 s (78% before),
  98% by .3 to .6 s (72%) and 76% by more (29%). Once a line, kept beside his analysis (`ref_<hash>.span.json`); Tehillim keeps
  its own times. The marks of words that were sung right do not change with it (90.4% ticked both ways on 188 takes); a
  first word that was left out is ticked by mistake 2 times in 117 instead of 5.
  `GET /ref` and the answer's `ref` carry `from` and `till`; the words' times in `ref` still count from the site's time
  (`t0 + word.t0` is where he sings the word; the first can be under 0).
- **The pages** (the lab page and `embed.js`): Record says "Wait…" until the microphone is really open, then "Sing now";
  Stop keeps listening .35 s more; ▶ plays the hazzan from where he begins the line to where he ends it, and a tap on the
  first word plays that word (it used to play what came after it).
- **What it costs**: a hazzan line asked for the first time takes two more passes of the two ears over it (on the bench's two
  cores 2 to 8 s, on a GPU well under a second), while the person records; after that nothing. His recording is decoded
  once now, not three or four times.
- `mac/update.sh` needs no password any more, and says so when the Mac's disk is nearly full.
- Settings: `DK_LINE_FROM` — unset: both ends; `start`: the beginning only; `off`: the site's times, as before (the bench).
- Tests: `tools/t_edges.py` (50 checks, no models, in the automatic ones), `tools/t_edge_ui.py` (both pages walked through in a
  browser with a stand-in server and microphone). Bench: `tools/bench/exam_edges.py` (the sung exam with its takes cut where
  the words were sung, a first word left out, a recording cut at either end), `tools/bench/line_starts.py` (the same question
  for every timed line of the archive).
- To have it: `bash ~/dikduk/app/mac/update.sh` on the Mac; a Factory rebuild of the Space.

v6.61 (Dec 21; merged into main Dec 22 on David's word): **the hint's ears taught again** (LAB_NOTES §62). §61 found that the bench had
placed every teaching clip's vowels with the placing head's dropout on. The 3,500 teaching clips were made again with
the head as the server runs it, the ears taught again by the same recipe (`sung_head.pt`, `sung_ears.npz`: the 2,800
clips the pointed line fits best, 22,731 vowels, 372 pizmonim, 903 recordings), and tested on the same held-out set
against a rule written down before the result. At the bar: the same 7 false hints in 2,318 right words, 48% of a
simulated mistake told (the v6.6 ears: 47%); through the phone line 7 in 2,175 and 45% (the same). It is a tie, and
the rule keeps the ears taught as the server places vowels. Nothing else changes: the code is v6.6's.

v6.6 (Dec 20; merged into main Dec 21 on David's word): **one vowel hint on a sung line**
(LAB_NOTES §54–§61). Vowel notes on sung lines have been off since v6.5: held against the hazzan's slots they were
wrong three times in four (§52). This is another check, and it says far less. Server only; `embed.js` is untouched
and the site's checks cost what they did.

- **What a check can now carry.** A check of a pizmon line that asks for it (`hint=1`, with `pid` and the hazzan's
  `ref`, `t0`, `t1`) gets `vowel_hint` in its answer: `{bar, vowels, ears, hint}`, where `hint` is `null` (nothing
  to say) or ONE vowel — `{i, k, page, haz, you, fam, margin, word, pointed}`: the word, the letter the vowel
  follows, the page's vowel class, what the hazzan and the take were heard to sing (A E I O U) and their families
  (`ah` · `eh-ee` · `oh-oo`). When the check could not be made the answer says why in `vowel_hint_off` (no pointed
  copy of the line, the hazzan's clip set aside, the take not heard well enough, a line outside 3–8 words or 3–16 s,
  Whisper not loaded). It is never a mark and never in the score. `/health`: `caps` lists `vowel_hint`, and
  `sung_hint` says which ears are loaded and when the site's pointed lines were last read.
- **How it is made** (`sunghint.py`, `pznikud.py`). The site keeps a pointed copy of every pizmon line beside its
  lyrics (`app/nikud.json`: a machine's nikud, Dicta's Nakdan; the same as a hand's on 93 words in 100, §57). The
  server reads it hourly, rewrites the Name as `nikud.py` knows it, and writes a kamats katan where a rule is sure
  (866 of its 40,642 words — `כָּל` alone is 526; against the hand 95.4 words in 100 then, §58). That text is never
  shown; it is the ears' target. Four ears score each vowel of the line five ways (A E I O U), in the take and in the
  hazzan's own line: a vowel head **taught on singing** (`sung_head.pt`: `full_head.pt`'s shape, raised on 2,800
  lines of the archive's recordings) asked by substitution (the line scored with each vowel in that place, over every
  alignment), and three small classifiers (`sung_ears.npz`) on the frames of the vowel itself — the Arabic model's
  layer 9, the phone model's layer 18, Whisper's layer 6 — where the shipped vowel head's best path places it. A
  hint only where the hazzan is heard in the page's family and the take in another; both vowels placed 0.06 s or
  more; every ear alone agreeing, on both sides; the margin over a bar of 4.0 (fixed before the test); the word
  ticked; the take heard; the hazzan's clip his line. A take with two such vowels gets none.
- **Measured** on 656 right takes of 99 pizmonim nobody tuned on, each singer's fold taught without him and without
  his pizmonim (§59, and §61 where the bench's own mistake was put right): **7 false hints in 2,318 ticked right
  words (one in 330) and 47% of a *simulated* mistake told**; without the bar 1.55 per 100 and 66%. A real mistake
  has not been measured — David's six El Mistater memos and his taps on the "Vowel Note Check" page are that test.
- **The server's own path against the bench** (`tools/bench/hint_parity.py`, §61): a server started with one fold's
  ears and sent that singer's 155 takes. The word marks are v6.5.2's on every take. The take's side of the hint is
  the bench's to the last digit (326 vowels, four ears). The hazzan's side differs by the grain of where his line is
  cut (a sample apart: a few tenths in a score), and so: of the bench's 13 vowels that pass the guards the server
  finds 12, with the same margins (within 0.17); at the bar each shows 3 hints, two of them the same. That check
  is also what found the bench's mistake — its placing head had been running with its dropout on since Dec 12, so
  §58–§60's first vowel numbers were measured with a noisier placing than the server's (6 false hints then, 7 now).
- **A recording the server could not read** (found by that run; fixed here): `decode_audio` named its temp file
  `….bin`, ffmpeg breaks a tie between its probes by the name, and five of the archive's 1,121 recordings — mp3s
  whose tag leaves the content probe at 50 — were read as "binary text" and refused: the main recordings of
  pizmonim 283 and 391.01 among them have never worked as the hazzan. The temp file has no suffix now; all 1,121
  decode.
- **What it costs.** Nothing for a check that does not ask. One that asks: on the bench's two cores nothing measurable for
  the take itself (its frames are already there: 3.2 s a check without the hint, 3.0 s with it), and about 3 s more
  the first time a hazzan line is asked a hint for. The hazzan's side is made once a
  line and kept beside his analysis (`ref_<hash>.hint_<tag>.npz`, a few KB). No new model: the three the server
  already loads (it needs Whisper small; with `DK_WHISPER=base` or `off` there is no hint).
- **Where it shows.** On the server's own page (`/`, `/try`): one soft line under the notes — "One vowel to listen
  for in *word*: the hazzan sings “oh” there, and yours sounded more like “ah”. Hear him, then you. A hint, not a
  mark: listen and judge for yourself." The hazzan's vowel is named as the page has it, the take's by its family.
  The site's page shows nothing new until the site chat chooses to (`tools/SITE_HANDOFF.md`, v6.6).
- **Through a phone line** (§60: the same 656 takes through an imitated telephone call — 300–3,400 Hz, GSM, G.711):
  the word check ticks 83.1% of the words (as recorded 87.5%), says "couldn't hear" for 16.4% (11.9%), and wrongly marks
  12 of 2,681 words missing (18); the vowel ears, taught only on clean singing, hear 89.1% of the vowels (89.5%),
  with 7 false hints in 2,175 right words (0.32 per 100; as recorded 0.30) and 45% of a simulated mistake told
  (47%). Grown voices and an imitated line: a child's voice and a real handset are not in it. What that means for
  the hotline checker, and what only its own chat can test, is in a hand-off note given to David (not in this repo).
- Settings: `DK_SUNG_HINT` — unset: the ears are loaded when the two files are there, and a check gets the hint
  when it asks; `all`: every sung check with a hazzan and a pizmon id (the bench); `off`: not loaded.
  `DK_NIKUD` — the pointed lines' address (default: `nikud.json` beside `DK_LYRICS`). `DK_SUNG_HEAD`,
  `DK_SUNG_EARS` — other ear files (the bench's folds). `DK_HINT_BAR` — the bar (4.0). `DK_HINT_ALL=1` — every
  vowel that passed the guards in the answer (`vowel_hint.all`), for the bench; `2`: and both sides' scores
  (`vowel_hint.sides`).
- Tests (no models, in the repo's automatic checks): `tools/t_pznikud.py` (175 checks: the Name, each kamats-katan
  rule's own examples and the look-alikes it must leave, the file gzipped or plain, a line found by its pizmon and
  words), `tools/t_sunghint.py` (the placing; the rule's every guard; 3,000 random takes against the bench's own
  arithmetic — the same vowels, margins and the one shown). The pointed-line module gives the lab's own text on all
  9,492 lines of the site's file (0 differ), and every line is found by its pizmon and its words.
- To have it: `bash ~/dikduk/app/mac/update.sh` on the Mac (it now says
  "Vowel hint (sung lines): ready …" after the Whisper line); a Factory rebuild of the Space. Until then nothing
  changes anywhere.

The archive's line times, scanned (Dec 9; LAB_NOTES §49; `bench/sync_scan.py`). The checker cuts
the hazzan's line by the site's sync events, and some events point at another line. Every line event of every
synced recording (1,121 recordings of 445 pizmonim, 16,649 events; David approved the download into the bench) was
heard by two ears — Whisper's opinion of the line's words against its neighbours', then the server's own phone ear
where Whisper doubted: 787 events (4.7%) hold another line (336 sure), 178 are too short to hold a line; of the
6,063 lines the checker can be asked about with the main recording, 343 (5.7%) have such a clip. The list is
`tools/sync_findings.json` / `.md` (for the site's data, after a human ear: David has a page of them).

A third reader the weights never saw (Dec 9, LAB_NOTES §47: Abraham Shmuelof's Tehillim, 50 perakim, five exams),
v6.0 → v6.1 (v6.2 and v6.3 leave a line with nikud as it was): his correct reading on a phone — said words not
ticked 5.4% → 1.5%, takes with one 33.0% → 9.0%, called missing 6 → 0; a word cut out told 63.3% → 83.3%; another
word in its place told 38.0% → 51.3% (ticked 7 → 9 of 150); another pasuk told 94 of 94.


- `GET /` — the lab page (record on the phone, see the word-by-word result, keep a scorecard).
- `GET /letters` — the letter checker; `POST /letter?c=<letter>[&want=…][&strict=1]` with a short take as the body; `GET /letters.json`, `GET /letters/audio/<name>.mp3` — Rabbi Alouf's example words.
- `GET /health`, `GET /info`, `GET /lyrics` (the site's lyrics.json + the Tehillim perakim, with CORS). In `/health`, v7.2: `pages_failed` — the pages that could not be fetched from GitHub, and why; `lyrics` — where the site's words were read from (`url`, `err`, `read`, `pizmonim`); `jobs_taken` — how many checks the queue has taken up since the start (a whole pizmon counts once for each piece it is done in).
- `GET /job/<id>` — a check sent with `job=1`: `state` (`queued`, `running`, `done`, `error`, `gone`), `queued` — v7.2: how many checks come before this one, also as `ahead` (until then everybody who waited, those behind it too).
- `GET /ref?f=<archive mp3 | tehillim-NNN.mp3>&t0=&t1=&words=<line>` — the hazzan's line, analysed and cached.
- `POST /check?words=<line>[&ref=<f>&t0=&t1=][&nikud=<pointed line>][&pid=<text id>][&job=1][&drill=throat|plain&key=][&student=<id>[&enroll=1]]` with the audio as the body — the take (v5.7: `take.snr`, the noise estimate; with `student`, heard with his own vowel head when it is made, and kept for it while `enroll=1`; v6.0: each note in `vowels` / `vowels_nikud` carries `ph`, `phc`, `phd` — the phone ear's vowel in the same syllable, its confidence, its distance in seconds — and, on a line with nikud, `p`, its trust; `vowels_trust` says the notes are rated; v6.1: each word of `take.words` carries `said` and `gone`, 0–1 — how sure the server is that the word was there, and that it was not — and `words_said` says the words are rated; v7.2, on a line with nikud: `take.left` — runs `[i, j)` of words that were left out, each of them with `left`; `take.more` — what was said beside the line: `at`, how many of its words come before it, `t0`, `t1`, and `twice` `[i, j)` when it is the line's own words once more; a word's `twin` — the word of a pasuk nearly the same that fits better in its place: `w`, `at`, `gain`, `of`; `take.name` — the places where the Name was said "Hashem"; `score.score` is null for a line that was not sung whole; with `student`, `student_kept` — whether a take taught the voice, `student_why` and `student_say` — why not).
- `GET /student?id=`, `POST /student/train?id=`, `POST /student/use?id=&on=0|1`, `POST /student/forget?id=` — a student's own vowel ear (v5.7, `student.py`): how far it is, make it, switch it, forget all of it. v7.2: `room` / `room_why` — may this voice keep a take here, and why not; `interrupted` — a stop of the server broke the learning off; `learn_again` — why a learned voice should be learned again (null: it need not be).
- `GET /drill?key=`, `GET /drill/export?key=` — the throat-drill recordings kept here (features, audio, labels) for the next classifier.
- `GET /record?set=<name>`, `POST /submit`, `GET /takes?key=`, `GET /score` — the recording booth and its scoreboard.
- `GET /tehillim/audio/<file>` — a Rabbi Alouf recording (when present).

Nothing here touches the site.
