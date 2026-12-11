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

Answers one question about a recording of a pizmon line: **how well does the audio fit the sounds the hazzan
makes, word by word, and were the throat letters said from the throat?** Three ears, all deterministic (the same
bytes always give the same numbers): a phone recognizer (wav2vec2-xlsr-53-espeak-cv-ft) for the words, an
Arabic-letter recognizer (wav2vec2-large-xlsr-53-arabic) that writes ع / ح when it hears the throat, and a small
Hebrew-letter head (`letter_head.pt`) trained on the archive's own hazzanim, on the Arabic model's hidden features,
so ע/א and ח/כ are sounds it learned from them. Classifiers on the same features (`throat_models*.json`) add a
vote; "from the throat" needs two votes and none against. The hazzan's own archive recording is the yardstick,
not a dictionary.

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
answers `/health` first — a home server first, the Space as the fallback; `mac/` installs the server on an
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
as "not clearly right" (✕), and a "not sure" ע/ח counts as "not clearly from the throat". Rabbi Alouf's exam: wrong
words caught 76% → 89%, good words marked 0 → 0.4%. On an unclear take nothing is marked differently — there the
strict rule would mark about a fifth of good words (the archive's clean-but-other-singer takes: 18 of 86) — and the
page asks for a clearer take instead. Same rule in three places, checked word for word: `strict_of` (rule.py),
`strictOf` (index.html, embed.js) — `tools/t_parity.py`; the browser test `t_strict_ui.py`.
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
  the line's words light up while recording, only on a fast server (`/health` device mps/cuda) or with `follow: true`.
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

v6.5.1 (Dec 10; merged: David said merge): the Whisper ear's load is tried again when it fails. Found on the Mac
on Dec 10: it took v6.4 the night before, the model's first fetch (1 GB) broke at 84 MB, the server kept that one
answer and ran a day without Whisper — the sung lines rated as v6.3 rated them — and only `/health` said so
(`ears.whisper.why`). Now `wh.load` (the server's start) tries again, 30 times over half an hour, a longer wait
before each; a fetch that is tried again goes on where it stopped. `/health` says how many tries and whether it is
still at it (`tries`, `again`), the server's log has a line for each failure, and `mac/update.sh` ends by saying
whether the ear is there (`mac/ears.py`, which can be run alone). Nothing else changes: with the ear loaded on a
third try the 27 sung takes of the live check get the same numbers to the last digit (LAB_NOTES §54).
And an alert (David: "Yes, alert me"; branch `alert`, NOT merged — it runs only from main): the watch workflow opens one issue, "Mac checker: an ear is missing", when
the Mac answers but Whisper or a head is still not loaded 45 minutes after the checker's start, and closes it when
every ear is back (`.github/watch_ears.sh`, `mac/ears.py --missing`, `tools/t_watch.py`). GitHub runs that watch
about three times a day, not every 15 minutes: the down alert too can be hours late.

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
- `GET /health`, `GET /info`, `GET /lyrics` (the site's lyrics.json + the Tehillim perakim, with CORS).
- `GET /ref?f=<archive mp3 | tehillim-NNN.mp3>&t0=&t1=&words=<line>` — the hazzan's line, analysed and cached.
- `POST /check?words=<line>[&ref=<f>&t0=&t1=][&nikud=<pointed line>][&pid=<text id>][&job=1][&drill=throat|plain&key=][&student=<id>[&enroll=1]]` with the audio as the body — the take (v5.7: `take.snr`, the noise estimate; with `student`, heard with his own vowel head when it is made, and kept for it while `enroll=1`; v6.0: each note in `vowels` / `vowels_nikud` carries `ph`, `phc`, `phd` — the phone ear's vowel in the same syllable, its confidence, its distance in seconds — and, on a line with nikud, `p`, its trust; `vowels_trust` says the notes are rated; v6.1: each word of `take.words` carries `said` and `gone`, 0–1 — how sure the server is that the word was there, and that it was not — and `words_said` says the words are rated).
- `GET /student?id=`, `POST /student/train?id=`, `POST /student/use?id=&on=0|1`, `POST /student/forget?id=` — a student's own vowel ear (v5.7, `student.py`): how far it is, make it, switch it, forget all of it.
- `GET /drill?key=`, `GET /drill/export?key=` — the throat-drill recordings kept here (features, audio, labels) for the next classifier.
- `GET /record?set=<name>`, `POST /submit`, `GET /takes?key=`, `GET /score` — the recording booth and its scoreboard.
- `GET /tehillim/audio/<file>` — a Rabbi Alouf recording (when present).

Nothing here touches the site.
