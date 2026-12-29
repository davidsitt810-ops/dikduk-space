# Dikduk checker — lab notes, night of Oct 12–13

Everything here was measured, not assumed. Where I am unsure I say so.

## 1. Why the old words check flip-flopped

Measured through the live `/api/asr` (Whisper on Cloudflare), from the preview's origin, on Moshe Dwek's own
recording of 319 (`md cd08 15.mp3`, line 1 = 0.35–6.9 s). 30 calls, nothing deployed.

| Input | Whisper wrote |
|---|---|
| hazzan's line 1, with the line as hint, **10 tries** | `מעזי אז כלה קץ עזבי למה` — identical 10/10 |
| same, **no hint**, 4 tries | `מה עוזי אזכה לקיס עוז בלמה` — identical 4/4 (old matcher: 1 of 6 words "right") |
| same, hint = **line 2's** words | `מי עשה לך עשה לך עשה בלמה` — 4 hint words nobody sang |
| עזבי **cut out** of the audio, with hint | `מעוזי אז כלה קצת למה` — caught |
| אז / כלה **swapped** in the audio, with hint | `מעזי אז כלה קץ עזבי למה` — **missed** |
| real audio, hint says כלב for כלה | wrote **כלב** |
| real audio, hint says שובי for עזבי | wrote **שובי** |

So: Whisper on the same bytes is stable (confidence numbers moved by 0.01, so these were real re-runs, not a
cache; fairly sure, not certain). The hint makes Whisper write the hint, so a wrong word that sounds anything like
the right one passes; without the hint Whisper mishears correct singing. Each of David's tries was a new take
(David confirmed), and Whisper, unsure on singing, tipped differently between "copy the hint" and "write what I
hear". The log's Oct 9 claim "a hint does not make Whisper write words that were not sung" is wrong (row 3).
Whisper writes dictionary spelling, so it can never hear ע vs א.

## 2. The new design (David chose "fit score on a small server")

One model, `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (a phone recognizer, IPA, 20 ms frames; its alphabet has
ʕ ħ ʔ h x χ). No Whisper, no hint, no 60/hour limit, deterministic. For any audio:

1. phone log-probabilities (one model run);
2. each word's **consonant skeleton** (Sephardic; a letter with several possible sounds is given all of them at
   once: ב b/v, כ k/x/χ, פ p/f, ש ʃ/s, צ ts/s, ח ħ/h/x/χ, ק k/q, ר r/ɾ/ʁ, ת t/θ, ג ɡ/ɣ, ד d/ð; א ע י ו left out;
   ה only inside a word) force-aligned on the probabilities (CTC Viterbi, checked equal to torchaudio's
   `forced_align` on random data): every consonant gets a time and a probability, and which sound was found;
3. word spans from the consonant spans;
4. the phones heard inside each word; for each ע/ח the window where it must have been said.

The hazzan's archive line goes through the same steps (`/ref`, cached on the server); his phones per word become
the expected sounds, force-aligned onto the take → **fit** per word. The take's own skeleton gives **skel** per
word. Nothing from a dictionary: the yardstick is the hazzan.

Files: `dikduk-space.zip` = `app.py` (server + the rules above, commented), `Dockerfile`, `README.md`,
`static/index.html` (the lab page, served by the server at `/` so the phone's microphone works). Tests in
`space_test/`: `t_plumbing.py` (random weights: alignment vs torchaudio, routes), `t_page.py` (page render, mocked
server), `t_live.py` (real page + real server + real m4a take), `eval_archive.py` (calibration).

## 3. What the measurements say

**Same singer (Dwek 319 line 1, model in the browser, q4f16):** self-fit .62–.94; עזבי cut out → .00; אז/כלה
swapped → אז .00; line 2's audio checked as line 1 → .00–.37.

**Other singers, same lines (real server, fp32), clean recordings:** 200 Shrem line 3 vs Dodi: skel/fit
והעדה .92/.70, לחובי .90/.63, בטבעו .64/.56, בים .37/.01 (one consonant, "yam"); לחובי cut out → .34/.02;
לחובי/בטבעו swapped → fit .31/.39 (skel unchanged: skel is order-blind inside the line); לחובי replaced by
another word → .49/.38. 200 Shrem line 2 vs Dodi: .91/.34 .67/.13 .91/.53; אשוב cut out → .00/.00.
42 Archives line 3 vs MKairey: fine except האיש .06 and הלך .08 as sung (an opening ה is barely voiced in
singing; opening ה now left out of the skeleton).

**Archive-wide (3 pizmonim, 14 takes by other hazzanim, 145 word rows; `eval_archive.py`):** medians right vs
wrong: skel .49 vs .23, fit .30 vs .11 (words with ≥2 consonants). No single threshold separates words cleanly:
flagging skel<.2 wrongly flags 16% of right words and catches 47% of wrong ones. Reasons seen in the rows: the
archive takes with instruments (Sayegh, Menaged) score ~.3 even when right; the sync times are coarse (a clip
can hold a line twice); the "wrong" test reuses words the lines share; one-consonant words are unconstrained.
Line-level means separate much better on clean recordings (right .5–.83, wrong .12–.43).

**ע and ח, honestly:** on Dwek's sung ayins the model gives ʕ at most .17 and usually nothing (the ayin melts
into the vowel). Four hazzanim's ח all come out as **h** (never x), so a ח said like כ should show as x/χ, a real
signal to test on David. For ע this model's phone head is not enough; the lab page's **throat drill** records
short paired words and saves the model's hidden-state embedding (layer 16) with each, so a small classifier
(throat vs plain) can be trained on David's own voice plus the hazzanim as positives.

## 4. The rule shipped in the lab page (first version, to be calibrated on David's takes)

- word with ≥2 consonants: **off** (red) when skel < .20 and fit < .15; **unsure** (yellow) when skel < .40 or
  fit < .20; else **ok**.
- one consonant: never red alone; unsure below .20.
- the sentence names red words ("X was not heard where it belongs") and yellow ones ("Not sure about X: tap to
  hear him, then you"). Tapping a word plays the hazzan's word, then yours.
- ח: reported from the aligned consonant (ħ / h / x / χ and their masses). ע: reported from its window, not judged.
- Your verdict row (✓/✕ per word) + Save → the scorecard (on the phone), Copy → paste it into the chat.

## 5. What a clean phone take should look like

Dwek's studio line scored .94–.99 on skel. David singing alone, close to the phone, should look more like that
than like the archive's accompanied takes. That is the first thing the scorecard will tell us.

## 6. Open points

1. The server needs a home. Prepared for a free Hugging Face Space (CPU, Docker). I cannot create the account or
   the Space; steps are in `SPACE_SETUP.md`. A free Space sleeps after 48 h idle and takes ~1–2 min to wake.
   Build time ~10 min (the model downloads while building). Check: ~3–6 s per take.
2. Line times for the hazzan come from the site's sync events (deciseconds); for 319 Dwek the hand-set phrase
   times are used. Coarse times make the reference worse. Later: take the reference from the sync'd words.
3. Vowels are not judged at all yet (no nikud in the lyrics). A hazzan-vs-you vowel comparison is possible with
   the same phones once the words check is trusted.
4. The old `pzdk.js` / `slHear` path is replaced entirely; plugging in = one POST to `/check` from `sline.js`
   with the line's words and the hazzan file + times (handoff note comes when David says it's perfect).

---

# Night 2 (1:00–2:10 AM): David chose "all the way". Two free experiments, both run on the archive.

## 7. Experiment A: an Arabic-LETTER ear (no language model)

Whisper's Arabic mode failed because its language model wrote the Arabic words it knows. A CTC letter model
(`jonatasgrosman/wav2vec2-large-xlsr-53-arabic`) has no such pull. On Dwek's 319 it wrote, line 1:
`مَع عُزِّي أز كالى عكيصعازِب لاما` — ع at both ayins; line 2: `عَنمِي عا سَيعوت ليَتابا وُوانحَاما` — ع at עמי, **ح** at
the ח of ונחמה; line 5: ع at מעזי, דמעי and both על. md cd03's ח also → ح.

Measured archive-wide (44 pizmonim, best recordings, 4 lines each; `exp_arabic3.py`, the ear used as an aligner
with letter alternatives, ע and א both offered {ع, ا, أ, ء}): a hazzan's **ע comes out ع 45%** of the time, an
**א 16%**; **ח → ح 43% / خ 29% / ه 28%**; **כ → ك 61% / خ 39%, never ح**; ה → ه 100%. So "ع heard" is good
evidence of a throat ayin and ح of a throat het; "not heard" is not evidence of a plain one (archive quality,
coarse windows).

## 8. Experiment B: throat classifiers on the phone model's hidden features

1,398 letter windows (ע 207, א 375, ה 342, ח 184, כ 290) from 316 lines of 57 best recordings; features = mean
and max of hidden layers 6/10/14/18/22/24 over the window; logistic regression; cross-validation holding out
whole recordings AND never letting a word appear on both sides (`exp_throat.py`, `exp_throat_fit.py`):

| task | phone head alone | best layer | AUC |
|---|---|---|---|
| ח vs ה | .77 | 6–24 (mean+max) | **.96–.97** |
| ח vs כ | .78 | 6 (mean+max) | **.94** |
| ע vs א | .61 (ʕ) | 10 (mean+max) | **.73** |

The throat het is clearly in the features. The ayin is only partly there with these loose windows.

## 9. Server v2 (in `dikduk-space.zip`): two ears + two classifiers

Each ע/ח now gets: the classifier's probability, the Arabic ear's window peaks and aligned winner, and a verdict
**throat / plain / unsure** (rules in `app.py`, `throat_probe`). Both ears must agree for "throat"; "plain"
needs a plain onset actually heard, not just a throat missed (a hazzan's weak ע in בטבעו would otherwise be
called plain).

Checks on the real server, real audio:
- **Dwek 319, 8 ayins:** 6 throat, 2 unsure, 0 plain. His ח: throat (classifier 1.00, ear ح 1.00).
- **Israeli read speech (FLEURS he_il, 40 sentences, ע said like א, ח like כ):** ע → plain 57%, unsure 35%,
  **throat 8%** (6 of 79; the false-alarm rate to beat); ח → plain 72%, unsure 28%, **throat 0%**.
- Same speech, words check on right words (≥2 consonants): median skel **.86**, below .2 only **4%** — clean,
  close-mic input behaves far better than archive clips. That is the regime your phone takes are in.
- Other hazzanim: Shrem's and Dodi's ח in לחובי → throat; their ע in בטבעו → unsure (was "plain" before the fix).
- Time per take with both ears: ~6–10 s on 2 CPUs.

## 10. The "all the way" plan (what training on the archive means)

Target: a model raised on Aleppo singing instead of guessing at it.
1. **Data** (free): every synced line of every recording with words (1,121 recordings, 445 pizmonim ≈ 10+
   hours), text = the Hebrew letters of the line. Hazzanim pronounce correctly, so ע and ח are separate target
   letters the model must learn to hear; vowels stay implicit (no nikud).
2. **Model**: fine-tune the phone model (or the Arabic one) with a Hebrew-LETTER output head on that data — a few
   hours on one rented GPU (T4/A10, ~$0.5–1/h), on the same Hugging Face account (a GPU Space or a job). I write
   the training script and the evaluation; you create the account and press start.
3. **Negatives**: Israeli speech (FLEURS, Common Voice) for "ע said like א / ח like כ", and your drill
   recordings; both ears' errors on these are the exam.
4. **What can go wrong**: the sync times are coarse (lines sung twice, stray words) — alignment must be cleaned
   first (the server's own aligner can do that); accompanied recordings must be filtered (the site already
   measures voice-above-noise); and if hazzanim's sung ayin truly melts into the vowel, the trained model will
   say "unsure" there too — that is a fact about singing, not a bug, and the lab page will show it.
5. **Vowels**: after the words check is trusted, compare your vowels to the hazzan's with the same phones;
   or add a nakdan (automatic nikud) to get expected vowels.

---

# Day 2 afternoon (12:50–3:10 PM): "do whatever makes it better"

## 11. A model raised on the archive, the CPU version (server v3's third ear)

The sandbox turned out to reach Hugging Face, so the archive training started here instead of waiting for a GPU:
- **Extraction** (`extract_lines.py`): 1,550 synced lines (the best recording of each pizmon, up to 8 lines) plus
  119 Israeli sentences, through the Arabic-letter model: hidden layers 12 and 18 and the line's Hebrew letters
  force-aligned on its letter probabilities (ע and א both offered {ع ا أ ء}). 2.8 GB of features. Lines whose
  alignment is poor (instruments, talk, a wrong sync) are filtered by their own alignment score; 1,024 lines kept.
- **The head** (`train_head.py`, `letter_head.pt`, 10 MB): three temporal-convolution layers on the frozen hidden
  layer 12, CTC-trained with the lines' Hebrew letters as targets (22 letters + space); 10 epochs, 11 minutes on
  two CPU cores. It outputs Hebrew-letter probabilities per 20 ms frame; the line's letters are aligned on them with
  ע/א and ח/כ as alternatives and the letter with the mass wins.
- **Exam, 21 pizmonim it never saw:** letter error rate 37% (greedy, no language model — fine for an aligner).
  **Hazzan ע heard as ע 80%** (n=75), hazzan א as א 81%; **ח as ח 94%**, כ as כ 80%. **Israeli ע (said like א) heard
  as ע 28%**, Israeli ח (said like כ) as ח 33%. For comparison the Arabic ear alone: ע→ع 45%, א→ع 16%.
- A second training with the Israeli sentences added (relabeled ע→א, ח→כ, as they are said) did not converge in two
  tries (loss stuck ~3 vs .5; letter error 70%) and was discarded; the archive-only head is the one shipped. Worth
  retrying with more data and a longer schedule.

## 12. Ayin classifier v2 (`train_ayin.py`, `throat_models_v2.json`)

On the Arabic model's hidden layer 12, windows = the letter's own aligned frames ±4 (80 ms), 931 hazzan ayins vs
1,386 hazzan alefs, plus Israeli ayins as extra negatives (what a plain ayin sounds like): held-out recordings and
words AUC .75, catches 65% of hazzan ayins at .5 while calling 4% of Israeli ayins "throat" (42% without the
Israeli negatives). For ח the v1 classifier (phone model, AUC .94–.97) stays primary.

## 13. The three-ear vote (server v3, `throat_probe` in `app.py`)

Each ע/ח: the head (mass ratio ≥ .7 throat / ≤ .3 plain, only where it put real mass), the classifier (ע: v2 ≥ .6 /
≤ .3; ח: v1 ≥ .7 / ≤ .3), the Arabic ear (ع or ح heard with peak ≥ .3 / a plain onset actually heard). "From the
throat" = two votes for and none against; "plain" the same the other way; else "not sure".

Measured on the real server:
| set | ע throat | ע unsure | ע plain | ח throat | ח unsure | ח plain |
|---|---|---|---|---|---|---|
| Dwek 319, lines 1, 2, 5 | **8/8** | 0 | 0 | 1/1 | 0 | 0 |
| four other hazzanim, recordings not in training (Shrem, Archives, md cd03, Sayegh) | **16/21** | 3 | 2 | 7/8 | 1 | 0 |
| Israeli read speech, 40 fresh sentences no model saw (ע said like א, ח like כ) | **0/48** | 21 | 27 | **0/77** | 27 | 50 |

So: a hazzan's throat letter is called "from the throat" about 3 times in 4 and never "plain" on the clean
recordings; a plain-said ע or ח is never called "from the throat". The two "plain" calls on hazzanim (Shrem's והעדה,
Sayegh's עלת) are either soft ayins or the checker's mistakes — I can't tell by ear; your ear decides.

## 14. Also today
- Word spans no longer swallow the clip's edges: the first word starts a little before its first consonant, the last
  ends a little after its last one (a line sung twice, an announcement, or silence no longer lands in a word).
- The head's own per-word letter score (`hskel`) is shown as a third number per word; on the noisy archive set it
  separates right from wrong words about as well as the IPA skeleton, so skel + fit stay the rule.
- Clean read speech, right words: only 2–4% below the red line (`exp_israeli*.py`) — your phone takes live here.
- Time per take with three ears: ~8–12 s on two CPU cores (the Space's free tier). A paid CPU would halve it.

## 15. Honest standing after day 2
words **7/10** (the yellow "not sure" zone is where the calibration from your takes goes), **ח 8.5/10**,
**ע 7/10** (up from 5: hears the hazzanim's ayin 3 times in 4, never accuses an Israeli-style one of being
throaty; your own voice is the open question), vowels **0/10**. Next lifts, in order: your takes and drills (the
page keeps them with features), a bigger head on all 3,000 lines (extraction continues), the GPU fine-tune of the
whole model on the archive (the plan in section 10).

## 16. Day 2 evening (5 PM): the head grown to 3,000 lines (server v3.1, the package now sent)

Extraction finished at 3,000 archive lines (1,944 kept after the quality filter). Training a fresh head on them
got stuck twice in the "all blank" trap that CTC training is known for; warm-starting from the 1,550-line head
and continuing 6 epochs at a lower learning rate worked:

| held-out pizmonim | 1,550-line head | 3,000-line head |
|---|---|---|
| letter error rate | 37% | **24%** |
| hazzan ע heard as ע / א as א | 80% / 81% | **86% / 87%** |
| hazzan ח heard as ח / כ as כ | 94% / 80% | **96% / 97%** |
| Israeli ע (said like א) still heard as ע | 28% | **21%** |
| Israeli ח (said like כ) still heard as ח | 33% | **28%** |

(The held-out set of the second run may overlap the first run's training pizmonim, so its hazzan numbers are a
little optimistic; the Israeli numbers are clean.) The v2 classifiers were refit on the same 3,000 lines (4,748
ayin/alef windows; AUC .76).

Three-ear vote, re-measured: fresh Israeli sentences, ע called throat **1 of 48**, ח **0 of 77**; the
accompanied/noisy third recordings of 200, 42, 1, 319 (Sayegh and Menaged "with instruments", BTB): ע 11 throat /
9 unsure / 2 plain, ח 3 throat / 9 unsure / 0 plain — on noisy input it mostly says "not sure", which is the right
failure. Also new: a ת said like samekh (the Ashkenazi sav) is offered to the aligner and reported when it wins
clearly.

# Night 3 (Oct 13, 5 PM – 11 PM): Rabbi Alouf's Tehillim (server v4)

## 17. What was done with the 146 files

**Alignment.** Every perek (144 of 150; 69, 87, 89, 104, 120, 139 are not in the folder) was decoded, run through
both models in 20-second windows (stitched), and its Masoretic text (Sefaria, "Miqra according to the Masorah",
qere in the text) force-aligned on the phone model — every consonant AND every vowel offered the sounds it may be
in Sephardic reading (`tehillim/nikud.py`: dagesh decides b/v k/x p/f, sin dot, furtive patah, matres, the Name read
אדני, kamatz katan = o). Long perakim use a banded Viterbi (`tehillim/ctcutil.py`; perek 119 = 17 minutes, 5,993
units, all placed, mean certainty .80). Result: 293 minutes, 97,305 sounds placed, mean certainty .795, no perek
below .6 — his reading is that clean. Pasuk and word times from this feed the site package and the lab page.
"Lechu Neranena" = Tehillim 95:1–3 (fit .83); "151 Mi Yiten Mi_sion" = 14:7 sung slowly (fit .68).

**His register** (`alouf_register.md`): the Arabic ear hears a pharyngeal ع in **83%** of his ayins (start of a word
91%, middle 83%, end of a word 47%; after ר 56%, after ש 67%) and ع in only 13% of his alefs; his ח is ح **99%**
(a כ never). ת always t, ד always d, ג without dagesh 81% g / 19% gh, צ = the emphatic ص (71%) rather than ts,
ק = uvular ق 88%, ר a front r, consonantal ו = v. NOT findings: ב/כ/פ and the vowel classes were dictated by the
nikud in the alignment, so the register does not test them; the vowel head's exam does (below). The 40
worst-fitting words (listed in the register) are the places to listen for a misread or a skipped word.

**Training.** 2,364 pesukim became training items (the Arabic model's layer 12 + its letter alignment, like the
archive lines), with 14 perakim (243 pesukim) held out and never seen by the heads.

| held out | letter head v3.1 (archive only) | **letter head v4** (archive + Alouf ×2, 4 epochs warm) |
|---|---|---|
| hazzan lines: ע→ע / א→א | 86% / 87% | 85% / 87% |
| hazzan lines: ח→ח / כ→כ | 96% / 97% | 93% / 96% |
| Alouf pesukim: ע→ע / א→א | – | **99% / 99%** |
| Alouf pesukim: ח→ח / כ→כ | – | **100% / 100%** |
| Israeli ע still heard as ע / ח as ח | 21% / 28% | **24% / 11%** |

So the head learned Rabbi Alouf nearly perfectly and kept what it knew about the hazzanim (the 3-letter drop on
ח is 3 letters of 104). Throat classifier v3 (`train_ayin2.py`, his ע/ח against his own א/כ/ה, same voice both
sides, plus the Israeli negatives): held-out Alouf ע caught 96% with 3% false alarms on his alef, ח 99% / 1%;
hazzan ע 70% / א 25% (unchanged: the archive labels are letters, not verified pronunciation); Israeli ע called
throat 10%, ח 2%. Cross-validated AUC .95 (ע) and .98 (ח), from .76 / .90.

**The Arabic ear's vote, changed.** Measured on ±4-frame windows: the ع PEAK is ≥ .5 for 82% of his ayins, 4% of his
alefs, 12% of Israeli ayins, 6% of Israeli alefs (hazzanim: 53% / 12%); the ح peak ≥ .5 for 98% of his hets, 0% of כ,
1% of ה, 0% of Israeli ח. The old rule also demanded that ع WIN the aligned frames against alef, which threw away
clear peaks (Alouf's רעי: ع .81 but "heard ا"). v4 votes "throat" on the peak alone (≥ .5); the "plain" rule is unchanged.

**The vowel ear (new, `full_head.pt` + `vowels.py`).** Same head shape, warm-started from the letter head, trained
on Alouf only with letters + the vowel classes A E I O U (from the nikud) as targets, 8 epochs. On the held-out
perakim, with each vowel offered all five classes: A 100%, E 99%, I 99%, O 100%, U 99% right. As the server uses it
(the line without nikud aligned as letter [vowel?] letter [vowel?] …, ו י א optional, and the vowels found compared
with the nikud position by position): the vowel count matched the nikud in 94% of words, 4,096 "clear" slots of
which 100% right, and **17 of 1,978 words flagged = 0.9% false alarms on a correct reader** (listed by
`vowel_flags.py`; several are real subtleties — a furtive patah, a final shuruk sung as o — not ear errors).
Through the whole server (`eval_vote_v4.py`, 40 held-out pesukim cut from the mp3): 1.9% of words flagged.
Caveat that matters: this is ONE voice, read speech. On sung pizmonim the same ear scores both the hazzan and the
student, and only clear disagreements are shown, but I have no measurement there until your takes — so the panel
says so and does not change a word's ✓/✕.

**The whole v4 server, measured** (`eval_vote_v4.py`, `eval_hazzan_v4.py`, `exp_israeli_fresh.py`):
| set | ע throat / unsure / plain | ח throat / unsure / plain | words red (right words) |
|---|---|---|---|
| Rabbi Alouf, 40 held-out pesukim | **43 / 6 / 0** | **43 / 1 / 0** | 0 of 318 (10 unsure) |
| 30 held-out hazzan lines (24 recordings, accompanied, site sync times) | 13 / 10 / 1 | 14 / 6 / 0 | 7 of 142 |
| 40 fresh Israeli sentences (ע like א, ח like כ) | **1 / 24 / 23** | **0 / 19 / 58** | 2% below .2 |

**Also in v4:** the Name is read אדני by every letter ear (it was יי before, two yods); Tehillim perakim in the lab
page (type `t23`), lines = pesukim with Rabbi Alouf's times, "hear the hazzan" from the server when the mp3s are in
`static/tehillim/`, and the check sends the pointed line so the vowels are judged against the nikud too; the live
test (`t_live.py`) runs a pizmon line and a Tehillim pasuk through the real page and server (Tehillim 23:1, his own
audio as the take: 6/6 words ok, ע throat ✓, ח throat ✓, no vowel differences, no page errors).

**Not done, and why.** True fine-tuning of the whole encoder on the 5 hours does not fit 2 CPU cores (about 100
hours per epoch). The script for it is written and smoke-tested on CPU (`finetune_gpu.py`; free Colab T4, ~1.5 h,
`FINETUNE_GPU.md`); it is your call whether to run it. The site integration is a package, not a deploy (hard rule 1).

## 18. Honest standing after night 3
words **7/10** (unchanged: the calibration from your takes is still the missing piece), **ח 9/10**, **ע 8/10**
(a clean reader's ayin is now caught 99% by the head and 96% by the classifier with 3% false alarms on his alef;
the open question is still your voice, sung), vowels **5/10** (near-perfect on one clean voice, untested on
singing; shown as notes only). The scorecard script (`scorecard.py`) turns your pasted scorecard into the
thresholds that would have agreed with you.

# Night 4 (Oct 14, midnight – 6 AM): "get this better" — server v4.1

## 19. More data (tier 1: the rest of the archive; tier 2: public Egyptian Arabic)

**The rest of the archive.** The 3,000 lines of v3/v4 came from one recording per pizmon (the best one). The site
holds sync times for 1,121 recordings; `extract_lines2.py` took the other 700 (new voices first, lines with ע/ח
first, streaming the mp3s because the disk is nearly full): 1,900 more lines in 6 hours of CPU, 3,510 archive lines
after the quality filter (the older recordings fail it more often). The remaining ~5,500 lines are queued for
another night.

**Egyptian Arabic (FLEURS ar_eg, CC BY 4.0, 723 clips, 400 used).** The Arabic transcript mapped letter by letter onto
Hebrew letters (ع→ע, ح→ח, خ→כ, ه→ה, ق→ק, ص→צ …; the lam of al- dropped before sun letters, ta marbuta dropped,
words with ظ skipped), aligned on the Arabic ear like an archive line, src "eg". Many throats saying ع and ح, in the
model's home language. One in ten clips held out.

| letter head, held out | v4 (archive 2,153 + Alouf) | v5 (archive 3,510 + Alouf) | **v5eg (+ 370 Egyptian clips)** = shipped |
|---|---|---|---|
| hazzan ע→ע / א→א | 85% / 87% | 94% / 91% | **94% / 94%** |
| hazzan ח→ח / כ→כ | 93% / 96% | 97% / 94% | **98% / 90%** |
| Alouf ע / א / ח / כ | 99 / 99 / 100 / 100 | 100 / 99 / 100 / 100 | 99 / 100 / 100 / 100 |
| Israeli ע still heard as ע / ח as ח | 24% / 11% | 29% / 14% | **12% / 3%** |
| Egyptian ع→ע / ح→ח (never trained on, for v4/v5) | – | 86% / 100% | 93% / 100% |

The held-out hazzan set is larger now (373 lines of 41 pizmonim, their other recordings included) so v4's row is
not the same test, but a +9 on the hazzan ayin and a halving of the Israeli false "ayin" are beyond the noise. The
public data did what it was supposed to: the head learned the sound from more throats, not the language — v5
(never shown Arabic) already heard the Egyptian ع as ע 86% of the time. Throat classifier v4 (all 3,510 lines + Alouf +
Israeli): cross-validated AUC .96 (ע) / .98 (ח); held-out Alouf ע caught 95% with 3% false alarms on his alef; Israeli
ע called throat 12%, ח 5% — about the same as v3, kept.

Whole server, re-measured: Rabbi Alouf's 40 held-out pesukim ע **43 throat / 6 unsure / 0 plain**, ח 43 / 1 / 0, words
0 red of 318; 40 fresh Israeli sentences ע **1 / 25 / 22** (throat / unsure / plain), ח **0 / 12 / 65** (plain 84%, from
75%); 14 held-out hazzan lines (the others' recordings are not cached) ע 10 throat / 5 unsure / 0 plain.

## 20. The words check, measured the brief's way, and two new signals

**The studies.** (a) `eval_archive.py`: another hazzan's recording of a line, checked against the best recording
(right) and as another line of the same pizmon (every word wrong) — 16 pizmonim, 97 clips. (b) `words_study2.py`: the
same takes with one word's audio cut out (skipped) or two neighbours' audio exchanged (swapped); every other word is a
correct word that must not go red. (c) `words_study3.py`: the same tampering on CLEAN audio — Rabbi Alouf's held-out
pesukim, 40 of them — with and without a reference.

**What the archive takes showed.** On accompanied archive takes with the site's sync times, 12–17% of the UNTOUCHED
words already fall under the shipped red rule (skel < .2 and fit < .15); the hits sit at line starts (15 of 66 first
words), in two old recordings (28 Menaged 9/25, "mah nikhbad" 6/11) and in Sayegh's accompanied takes — the sync
starts late, the singer repeats or skips, the instruments cover him. So that test cannot set a red line below ~12%
false alarms; it only ranks rules. On clean audio the same rule flags 0.2% of right words. Your phone takes will sit
between the two; the scorecard decides.

**Letters kept (new).** The line's letters aligned on the letter head with EVERY letter optional at a cost of 3 nats
(`vowels.py letters_kept`): a letter is kept only where the head's evidence beats the cost of skipping it. Rabbi Alouf,
right words: 98% of letters kept, none of 318 words below half; the words of another pasuk: 33%; a skipped word:
20–50% (its neighbours' letters absorb some); its neighbours: 99%. The page now names the letters not heard in a
word that is red or yellow ("בים: ב not heard"). On accompanied archive takes the head hears little (28–35% of
intact words lose half their letters), so the signal is NOT a red rule on its own.

**The combined score pw (new).** Logistic on the reference-free signals (skel, letter head, vowel head, consonant
count, letters kept), fitted on the clean tampered pesukim; the hazzan fit is left out of it on purpose (fitted with
the hazzan being the same voice it over-trusts fit — it flagged ושמחה with skel .68 because fit was .26). Clean audio,
pw ≥ .9: **0.9% false alarms, skipped words caught 92–100%, swapped 50–59%, a wrong line 83%** (the shipped rule on
the same data: 54% / 11% / 22%). Archive takes: 59% false alarms — the heads cannot hear those takes, so the page
trusts pw only on a clean line (median letter-head score ≥ .7; Rabbi Alouf's lines .93, archive takes .31 — 100% vs
8% pass) and only at pw ≥ .95 for red; pw ≥ .8 makes a word "not sure" anywhere. Everything (kept, pw, the clean
flag, the vowel notes) is saved in the scorecard, so your verdicts can set the real thresholds (`scorecard.py`).

**Also:** one sentence per word that needs work (letters not heard, throat verdict, vowels, all in one line per
word); the Arabic ear's throat vote by its ع/ح peak; the reference cache keyed by server version (a stale cached
hazzan analysis had kept the old vote); a Space without the Tehillim audio says so and checks against the nikud only.

## 21. Honest standing after night 4
words **7.5/10** on clean takes (a skipped word is now caught 9 times in 10, a swapped pair 1 in 2, with under 1%
false alarms — on Rabbi Alouf's voice; on accompanied archive singing the new signals are switched off and the old
rule stands), **ע 8.5/10** (hazzan ayin 94% by the head, Israeli ayin rejected 88%, the whole-server vote never
"plain" on a clean reader), **ח 9/10**, vowels **5/10** (unchanged: proven on one reader), stability ✓. What I still
cannot measure without you: your voice on your phone — the scorecard.

## 22. The Space is live (Oct 15, night) — and v4.2

`https://davidsitt-pizmonim-dikduk.hf.space` (Docker, CPU basic; `/try` for someone else; `/health`). What it took:
- A new Hugging Face account has **no** free-CPU quota (`Quota exceeded for flavor cpu-basic … limit=0`, "Paused");
  PRO (~$9/month) unlocked it at once.
- Safari's web uploader fails ("Error: Load failed") on every file the Hub routes through LFS, which it decides by
  type (`*.pt`, `*.zip` … regardless of size: a 5 MB fp16 head failed like the 10 MB one). So the Space holds only
  Dockerfile + README and the Dockerfile pulls everything else from GitHub `davidsitt810-ops/dikduk-space` at build
  (an `ADD` of the branch's commit feed busts the cache when GitHub changes). Update = push to GitHub, then on the
  Space either a trivial README commit (rebuild with cached layers, ~2 min) or Settings → Factory reboot (~15 min).
- Measured on the Space (2 vCPU): a 16 s take against a cached hazzan line 17–18 s; Tehillim 23:1 (6 s) 13 s; a
  cold pizmon line adds ~12 s (download + analysis). The very first page check after start (warm-up running, cold
  line, 14 s ref + 16 s take) died at the proxy ("upstream request timeout" came back as the body). Same verdicts
  as locally on 200 line 3 (Shrem) and Tehillim 23:1.
- v4.2 therefore: `/check?…&job=1` queues the check (one worker thread) and the page polls `/job/<id>`, showing the
  stage ("listening to your take", "listening to the hazzan's line", seconds, queue position); the page prefetches
  `/ref` the moment a line is picked (analysed while the person records); the plain `/check` now runs in a thread
  so `/health` keeps answering; `torch.set_num_threads` = the cgroup CPU quota (os.cpu_count() reports the host's
  cores inside a container), reported in `/health` as `threads` / `cpu_count`. fp16 copies of the heads
  (`space_small/`, 5.2 MB each) give identical verdicts (46 words, 11 throat letters, 101 vowel slots: 0 changes)
  — not shipped, kept in case a size limit ever matters.
- Done Oct 23: the other 136 perakim are in `static/tehillim/` (144 in all, 102 MB, three commits); the Space gets them at the next Factory rebuild.

## 23. Shabbat round (Oct 23): whole-line evidence, the exam on Rabbi Alouf, two vote fixes — v4.3

**The exam** (`space_test/exam_alouf.py` → `exam_rules.py`): 70 pesukim from the 14 perakim the heads never saw
(7, 12, 18, 21, 23, 32, 35, 40, 46, 94, 118, 123, 126, 140), each run five ways — intact; one word's audio cut out;
two neighbours' audio swapped; one word's audio replaced by another word's from the same perek; the whole pasuk
checked as another pasuk. 2,666 word verdicts. Reference = his own intact pasuk, as on the Space.

**New signals** (`space/order.py`, on the letter head's log-probs, ~0.3 s per line): `drop[j]` = best-path score of
the line without word j minus the line as written (nats); `swap[j]` = the same for words j, j+1 swapped; `gap` =
(free path − written line) per frame. Phone-recognizer versions too (`_ph`), weaker, not used yet.

| rule on clean takes | right words red | right words "not sure" | skipped caught | swapped caught | replaced caught | wrong line |
|---|---|---|---|---|---|---|
| shipped (v4.2) | 0 / 1,850 | 2–4% | 96% | 45% (18% passed) | 76% | 17% words, no line verdict |
| v4.3 | **0 / 1,850** | **0.4%** intact, 1–2% in tampered lines | **97%** | **92%** (2% passed) | **79%** | **100%** at line level |

v4.3 rule (page, embed and server identical): markOf as before, plus on a clean take — the line's **largest drop** ≥ 10
and ≥ 4 above the second → that word "not heard"; the line's **largest swap** ≥ 8 → both words "seem swapped";
**gap ≥ 0.6** → "this does not sound like this line" (intact lines max 0.11, one skipped word p50 0.18, wrong lines
p05 0.69); a **rescue**: kept ≥ .75 and head ≥ .6 and pw < .8 → the word is there whatever its consonant score (0 wrong
words rescued of 445); and **without a hazzan** a low consonant score is red only when the head also missed letters
(Tehillim without audio: 0 false alarms instead of 3). Winner-take-all is what keeps false alarms at zero: a
skipped word's neighbours also gain from being dropped, just less.

**Throat votes.** ח now votes with the v2 classifier (v1 kept 8 of 79 of his ח "unsure" against the head and the
Arabic ear): Alouf ח 79/79 from the throat; fresh Israeli ח said like כ: 92% plain, 8% unsure, 0% throat (was 84/16/0).
ע: when neither the Arabic ear nor the head heard any throat sound (ع peak < .1, head ע mass < .05), that counts as
plain like a heard alef does: Israeli ע 65% plain / 33% unsure / 2% throat (was 46/52/2); Alouf ע unchanged 63 throat /
11 unsure / 1 plain of 75 (the plain one: בערים 94:8, mid-word, v2 .09, Arabic alef). By position on Alouf: ע start
79% throat / 21% unsure, mid 95%, end 43% / 57% unsure — his word-final ע is soft (register §: 47% pharyngeal).
A plain ע/ח is now a fault only where the hazzan's own letter in that word was judged from the throat.

**Vowels** vs nikud on the 70 intact pesukim: 6 notes over 1,191 slots (0.5%). **Speed**: 3.0 s per 6 s pasuk in
process on 2 CPUs (with the new signals).

**Still open**: replaced words that resemble the original (באדני for אדני, ברד for עברו) pass or stay "not sure";
ע at word start on Alouf 21% "unsure" (v2 conservative where Israeli word-initial ע is zero); nothing of this is
measured on a student's voice yet — the booth exists for that. The Space runs v4.3 after one Factory reboot; the
page and the embed already carry the rule and work against the old server (the new fields are simply absent there).

## 24. Shabbat round, second half (Oct 23 night – Oct 24): the pizmonim exam and v4.4

**The gap in the testing.** Everything measured so far was Rabbi Alouf reading, checked against himself: clean
a-cappella, same voice. The site's use is a student singing a *pizmon* against *another* hazzan's recording. The
archive has that case ready-made: 15 pizmonim with two or more synced recordings in the cache. `exam_archive.py` takes
hazzan A's line as the reference (as the site does) and hazzan B's line k as a RIGHT take (another voice, often with
instruments), the same clip as line j of the same pizmon as a WRONG LINE, and, where B's take is clean, a word cut out
(SKIP) and two neighbours swapped (SWAP) from the machine's own placement. 216 takes, 1,172 word rows
(`exam_archive_rows.json`). The ground truth is only as good as the site's sync events: 11 "right" clips are shorter
than half the hazzan's line or twice as long and are left out of the tallies; a few lines are plainly sung with
other words than the site's text (the same words red in two independent recordings: ביום in 31:3, בחכמה כלם in 34:3,
לעם בחר in 17:3). 79 of 205 takes are on recordings the letter head was trained on; the rest are new to it.

**What it showed (v4.3 as shipped that morning).** On the 87 plausible right takes, **a right word went red 8.6% of
the time** and "not sure" 45%. Only 9 of 87 takes were CLEAN (median letter-head score ≥ .7), and on a non-clean take
the per-word rule was still the v3 rule: red when the phone recognizer finds neither the word's consonants (skel < .2)
nor the hazzan's sounds (fit < .15) — two readings of the one ear that hears least in sung, accompanied audio — and
the letter head was never asked. The whole-line evidence and the line gap were switched off on every non-clean take,
which also meant **a wrong line never produced the "not this line" headline** (a wrong line is non-clean by nature:
on Alouf the gap caught 70/70 as a number but 0/70 as a verdict — a bug since v4.3's rule went in).

**v4.4** (server `marks_of`, page and embed identical; `t_parity.py` runs the two JS copies in node on every exam row
against the server's python: 541/541 lines agree):
1. **Non-clean take, red needs the head to agree**: the skel/fit red is "not sure" when the head heard half or more of
   the word's letters (kept ≥ .5).
2. **The pw-red yields to a found hazzan fit**: on a clean take pw ≥ .95 is red only when the hazzan's own sounds for
   the word were not found (fit < .5) — אשר in 29:3 had fit .92 and went red on pw alone.
3. **CLEAN is robust**: the median letter-head score with the lowest word left out (three or more scoreable words).
   One wrong word in a short line was pushing the median under .7 and switching the whole-line evidence off exactly
   when it was needed: Alouf swaps caught 92 → 99%, skipped 97 → 99%, no new false alarm.
4. **The line gap speaks on every take.** Measured safe: 0 of 157 right takes (70 Alouf + 87 archive) reach .6; the
   archive's right takes top out at .45. It catches all 70 Alouf wrong lines as a verdict now, and 4 of 76 archive
   wrong lines (in noisy audio the free path is not much better than the forced wrong line — the gap is honest there).
5. **"I could not make out the words"**: a non-clean take whose robust head median is under .3 (and whose gap does not
   say "wrong line") gets that headline, nothing red, the doubtful words "not sure". Alouf never triggers it (his
   lowest intact median is .80); 16 of 87 archive right takes do — the heavily accompanied ones, where the reds were.

| | right words red, Alouf (1,850) | skipped | swapped | replaced | wrong line (verdict) | right words red, archive (456) | archive takes "cannot hear" |
|---|---|---|---|---|---|---|---|
| v4.3 | 0 | 97% | 92% | 79% | 0/70 (!) | **8.6%** | – |
| v4.4 | **0** | **97%** | **96%** | 77% | **70/70** | **0.9%** | 29 of 87 |

What is left red on the archive's right takes (16 words) is, by every ear at once, not in the clip: words the singer
does not sing as written, or cut off by the sync. Two borderline ones remain (hskel .3–.5 with kept .5–.67).

**Later the same night, three more.** (6) **No singing at all** (silence, noise, a microphone that missed the
person): the phone recognizer hears ~4 phones a second in reading, 1.5 in slow singing, 0 in noise — under 3 phones
or one per two seconds the headline is "I did not hear any singing", nothing is judged (pure noise used to come out
as "This does not sound like this line" with every word red). On a take the head could not make out, the ע/ח and
vowel claims are dropped too. (7) **A skipped word was being called "swapped" with its neighbour** (the archive's skip
takes: לישראל cut → "לישראל and אורה seem swapped", the neighbour red): a missing word also gains a little from a
swap (8–14 nats against a drop of 27–72). Now when the line's dropped word sits in the best swap pair, the swap must
gain at least 0.35 of the drop (real swaps 0.8–3.3 on Alouf, 52 of 52; skips 0.12 and 0.31) — archive skip false
alarms 4 → 0, Alouf swaps still 134/136. (8) **Swaps on a half-heard take** (head median .5–.7): the swap evidence is
safe there at a higher bar (right archive takes top out at 5.8 nats, real swaps 12–62): swap ≥ 12 → archive swaps
caught 40 → 75%, Alouf 136/136; the drop evidence stays clean-only (right words reach 40+ nats on such takes).

**An independent review** (a second agent that had not seen the work, with a 240,000-line synthetic fuzz of the
three copies) found: the skip-vs-swap guard only worked when a single word had won the drop (two skipped words in
one line, or a skipped one-consonant word, could still flag a sung neighbour as "swapped") — the guard now uses the
pair's own largest drop; the scoreboard collapsed repeated words (קדוש קדוש קדוש) into one — it now scores by
position; an empty fit list counted as a hazzan on the page ("as the hazzan sings it" with nothing compared) — now
it is "no hazzan" in all three copies; `head_median` took the upper middle, so one well-heard word made a 2- or
3-word line "clean" — now the lower middle (the true median). The last one costs a little on Rabbi Alouf (swaps
caught 99 → 96%, skipped 99 → 97%, replaced 80 → 77%: short pesukim whose two swapped words are the two poorly heard
ones are "not sure" instead of red) and buys a lot on the pizmonim archive: right words red 3.5% → **0.9%** (4 of 456,
all of them words the singers do not sing as written), with 29 of 87 accompanied takes now "I could not make out the
words". Also from the review: `/score` survives one broken record, `score_take` tolerates older summaries, a word
with no verdict gets no "letters not heard" note.

**Validation on pesukim the thresholds never saw** (`exam_alouf.py 80 11` with the first batch's pesukim excluded:
80 fresh held-out pesukim, 3,255 word rows, `exam2_rows.json`): right words red **0 of 2,290**, intact "not sure"
0%; skipped word caught **78/80**, swapped **155/156**, replaced 56/80 (70%; the weak case, as known), wrong pasuk
**78/79** as a verdict (the 79th: gap 0.59). Throat on the 80 intact pesukim: ע 90% throat / 10% unsure / 0 plain
(start 40/4, mid 57/2, end 5/5), ח 70/71 throat; vowel notes against the nikud 12 of 1,426 slots (0.8%).

**Other things done this round.** All 144 perakim of Rabbi Alouf's Tehillim are in the repo (`static/tehillim/`,
16 kHz mono 48 kbps, 102 MB, three commits; the Space gets them at its next Factory rebuild) — until then the page
decides per perek from the server's own list whether a hazzan exists (it used to assume audio for every perek once
any was present: broken play buttons and a failed hazzan request on perek 94, say). Swaps involving a short word
(על/פניהם, עמו/ואשתמר) are caught (one side n ≥ 2, the other n ≥ 1; 6/6 on the tampered test takes); one swap pair
per line (the largest); no vowel or throat notes on a word that was not there; the booth's scoreboard matches words
by their letters (final forms), says when the machine could not hear a take, and when it called the line wrong.
The exam of the morning (`exam_alouf.py`) and the pizmonim exam, the two-gate report (`exam_report.py`, which takes
the rule out of app.py itself), the variants (`exam_variants2.py`), the truth filter (`exam_archive_truth.py`) and
the parity test are in the repo's `tools/`.

**Still open.** (a) Nothing is measured on a student's voice yet — the booth and David's 20 recordings are the
calibration that matters most. (b) The archive exam's ground truth is the site's sync events; a cleaner archive
test needs lines whose second recording is known to carry the same words. (c) Replaced words resembling the original
still pass or stay "not sure" (באדני for אדני). (d) ע at word start on Alouf 21% "unsure". (e) One-consonant words
are never red on their own (רעה, את, עמו skipped → "not sure"): the Alouf rows show the drop evidence cannot
separate them safely (right one-consonant words reach drop 8.3, a skipped עמו 9.9).

## 25. Other voices (Oct 24, small hours): the wrong-line verdict rebuilt on the text's own lines — v4.5

**The test.** Everything so far was Rabbi Alouf against himself, or the archive's hazzanim. A student is neither.
`exam_israeli_words.py` runs 80 FLEURS he_il sentences — Israelis reading modern Hebrew, held out of all training,
clean recordings, no hazzan — against their own transcripts (RIGHT), with a word cut (SKIP), two swapped (SWAP) and
as another sentence (WRONG LINE). It is a stress test, not the student case (fast modern speech, 16-word sentences,
foreign names and numbers the transcripts write in Latin letters), but it is the only "other voices" data at hand.

**What it showed.** The letter head reads these voices poorly: head median p50 0.53 (Alouf ≥ 0.80), 2 of 80 takes
"clean", right words "not sure" 53%. The honest failure mode — but one verdict was not honest: **the free-path gap
called 33 of the 80 right sentences "This does not sound like this line"** (gap ≥ 0.6; Israeli right takes have gap
p50 0.50, p95 1.63, against Alouf's max 0.11). A voice the head reads poorly raises the gap exactly like a wrong
text. Right words red 2.4% — of which about four fifths are FLEURS's own faults (two clips whose audio stops before
the transcript ends; English words and numbers in the transcript that `he_words` drops), the rest a handful of
words at 0 on every ear and one false "swapped" pair (ביתר פירוט, head median .52, swap gain 35.7 — the one
half-band false alarm in 46 Israeli + 31 archive right takes).

**v4.5 — the rival line.** `order.rival_evidence`: the server scores the text's *other* lines (the perek's other
pesukim, the pizmon's other lines; `/check?pid=…`, or `alts=a|b|c`) on the same head matrix and reports how much the
best of them beats the written line, per frame. A wrong pick shows as a large positive gain whoever sings; a poorly
read voice does not (both lines suffer alike). Rule (server, page, embed; parity 541 + 397 lines): **wrong line =
another line beats the written one by ≥ 0.3 nats/frame AND that line itself fits the audio (its own gap to the
free path ≤ 0.4)**. The free-path gap alone no longer decides anything (shown in the lab line only). Calibration
(`calib_rival.py`, `calib_rival.json`): Alouf right pasuk vs the perek's others: gain max −0.26 (the written pasuk
always wins); Alouf wrong pasuk: min +0.40, the true pasuk's own gap ≤ 0.09 → **70/70 caught, 0/70 false**. Israeli
right sentence vs five others: 0/80 called wrong (the six with gain ≥ 0.4 all had the rival fitting badly too, gap −
gain ≥ 0.49: an unreadable voice, not a wrong text); Israeli wrong sentence: 26/80 caught — the rest are voices the
head cannot read, and those now get "I could not make out the words of this line — check that it is the right line"
instead of a confident wrong verdict either way. Without the text's other lines (free typed words) there is no
wrong-line verdict at all.

**Also this round:** a "plain" ע/ח on a take the heads hear poorly is not shown as a fault (the archive's other
hazzanim: 9 plain verdicts, all on such takes; Israelis: ח 156 plain of 174 — real, they say כ — and ע 87 plain / 39
unsure / 4 throat of 130), and the vowel ear is consulted only on a clean take (117 notes on 528 right archive words
otherwise, 0.5–0.8% on Alouf). The booth's scoreboard says per take whether it was clean.

**Re-measured end to end with the text's other lines passed to every check** (`exam_r1.log`, `exam_israeli2.log`,
`exam_archive3.log`; rows in the repo's `tools/`):

| v4.5 | right words red | "not sure" | skipped caught | swapped caught | replaced | wrong line called | right take called wrong | "cannot hear" |
|---|---|---|---|---|---|---|---|---|
| Rabbi Alouf, 70 pesukim | 0 / 1,850 | 0–2% | 67/69 | 130/136 | 54/70 | **70/70** | 0/70 | 0 |
| Rabbi Alouf, 80 fresh pesukim | 0 / 2,290 | 0–1% | 78/80 | 155/156 | 56/80 | 78/79 | 0/80 | 0 |
| archive, another hazzan + instruments, 87 takes | 4 / 456 (0.9%) | 53% | 7/10 | 14/20 | – | 12/72 (+48 "cannot hear") | 0/87 | 29/87 |
| 80 Israelis reading, no hazzan | 8 / 1,271 (0.6%) | 32% | 27/80 | 59/158 | – | 23/78 (+48 "cannot hear") | **0/80** (was 33) | 10/80 |

The server/page/embed parity holds on all of it (`t_parity.py`: 938 recorded lines + synthetic rivals). Also: the
text's other lines are looked up in the worker, not on the event loop (the site's lyrics may be fetched there).

## 26. The letter head retrained on other voices (Oct 24, small hours) — head v7

**Why.** §25's test showed the letter head reads voices it was not trained on poorly (Israelis: head median .53,
2 of 80 takes clean, half the words "not sure"). The head had never trained on a non-hazzan voice: the 119 Israeli
dev clips in the manifest were an exam set only.

**Data.** FLEURS he_il *train* split (CC BY 4.0, 1.8 GB tar, streamed): 1,500 clips of Israelis reading, 2–20 s,
transcripts without digits or Latin letters, **ע written as א and ח as כ** in the targets (that is how they say
them, so the head learns their voices without learning that an alef sound is an ayin); features = the Arabic
model's layer 12, as for everything else (`extract_il_train.py`, src `il2`). Trained warm from the shipped head,
3 epochs, LR 3e-4, Alouf ×2, archive ×1 (`train_head2.py letters 3 … HEAD_IL=1`).

| head | held-out hazzan lines LER / ע→ע | held-out Alouf LER / ע→ע | Israeli dev LER / ע→א | Egyptian ع→ע (throat speakers unseen) |
|---|---|---|---|---|
| v5 (shipped) | 25% / 94% | 7% / 100% | 63% / 71% | 86% |
| v6 (+Israeli) | 26% / 93% | 7% / 99% | **31%** / 98% | **19%** |
| **v7 (+Israeli +Egyptian)** | 26% / 92% | 6% / 98% | **32%** / 96% | **78%** |

v6 learned "an unknown voice's throat sound is an alef" (the Egyptian column): a student's real ע would have lost
the head's vote. v7 adds the 410 Egyptian Arabic clips (ع ح from the throat, mapped to Hebrew letters) and keeps
both. On the full exams, v7 against v5, same rule:

| | Alouf 80 fresh pesukim: FA / skip / swap / replaced / wrong pasuk | Israeli 80: clean takes / head median / "not sure" / red / skip / swap / wrong line | archive 87 right takes: red / "not sure" / clean |
|---|---|---|---|
| v5 | 0 / 98% / 99% / 70% / 79/79 | 2 / .53 / 32% / 0.6% / 34% / 37% / 23/78 | 0.9% / 53% / 9 |
| v7 | 0 / 98% / 99% / 71% / 79/79 | **15** / **.65** / **21%** / 1.3%* / **46%** / **75%** / **60/78** | (below) |

\* 16 words, 12 of them in sentences whose transcript has digits, Latin letters or quotes that `he_words` drops (the
audio says them, the written words do not): on clean-transcript sentences 4 of ~1,000 — the same ביתר/פירוט pair as
before, and one dropped word. Alouf's throat verdicts are unchanged with v7 (ע 90% throat / 10% unsure, ח 99%).
Also from the Israeli run: a "dropped" word whose consonants the phone recognizer found in place (skel ≥ .8, kept ≥ .6)
is now doubtful rather than red (1 of 202 true catches on Alouf had that).

**Archive with v7** (87 plausible right takes): right words red 9 of 456 (2.0%; v5: 4), clean 14 (v5: 9), one right take
called the wrong line — pizmon 17 line 1 in 'mah nikhbad.mp3', where the rival line (הנחילו יה צור עולמים) has a head
median of .80 against .24 for the written line: the clip holds line 2, the site's sync is off, the machine was right.
Wrong lines called 11 of 98 (the rest unreadable with instruments). The wrong-line verdict now also requires the
rival line to be heard itself (its own head median ≥ .3, `rival.head`): no cost on Alouf (70/70) or the Israelis
(65/80 caught with v7, 0/80 false).

**Shipped as v4.6**: head v7 is `letter_head.pt` (v5 kept as `space_test/letter_head_v5_shipped.pt`); the rule is
v4.5's plus the drop guard and the rival-head condition; parity 547/547; the regression suite green.

**The shipped v4.6 on all 199 held-out Israeli clips** (the 80 fresh + the 119 that served the head's own exam; none
trained on; `exam_israeli_all_*.json`): right takes clean 36/199, head median p50 .64, "not sure" 22%, red 1.6% —
but split by the transcript: on the 123 sentences whose transcript has no digits, Latin letters or quotes (which
`he_words` drops while the audio says them), **right words red 0.4% (8 of 1,803), "not sure" 16%**; on the other 76,
red 3.0% (the written words are not what was said). No right sentence called the wrong line (0/199); the wrong
sentence called 153/199; a cut word caught 46%, swapped words 70%. ע on Israelis: plain 262 / unsure 78 / throat 5 of
345 (they say it plain: "throat" 1.4% is the false-confirmation rate), ח plain 353 of 374.

**Not done, on purpose:** refitting the word logistic (`WORD_MODEL`, pw) on the v7 head's features. It would cut the
Israelis' "not sure" from 16% to 6% (archive 53 → 42%) but halves the replaced-word catch on Rabbi Alouf (57 → 33 of
80): pw ≥ .95 is what catches a replaced word on a clean take. A knob for later, with a learner's voice in hand.

## 27. The letter checker (Oct 24, evening–night) — v4.7

David's ask: "a letter checker where I say just the letter and you tell me right or wrong, and show it properly."
Built as `/letters` + `POST /letter` (`space/letters.py` holds the logic; `app.letter_probe` runs the ears).

**Design.** A letter cannot be said alone, so the student says it with a vowel (עַ), by its name (עַיִן), or in a
word Rabbi Alouf says that opens with it (עַמֶּךָ) — all three open with the letter, so the checker judges the take's
OPENING consonant and nothing after it: trim the silence (20 ms RMS, the louder of −35 dB and 5% of the peak), find
the onset with both ears (each ear's first confident symbol at or after the energy onset; the earlier one), close the
window a little after each ear's second symbol (the vowel, or the next consonant when the vowel was not heard;
whichever comes first), and read every ear's peaks in that window: the phone ear's symbols, the Arabic ear's letters,
the letter head's letters, the throat classifiers. The "hear him" examples are his own word-initial letters cut from
the Tehillim (`tools/make_letters.py`: 94 mp3s, 490 KB), chosen among the ones the checker itself hears right.

**The study** (`tools/letters_study.py`, 4,843 cuts, `letters_rows.json`): word-initial letters cut as a student would
record them — Rabbi Alouf's (120 per letter and variant; the nikud gives dagesh / rafe and shin / sin) and Israelis
reading (FLEURS dev + fresh, 199 sentences, the machine's own word placement), whose ע ח ק ט צ ר are the Israeli
sounds. Verdict per letter, Rabbi Alouf called right / wrong / not sure — Israelis caught / called right:

| letter | rule | Alouf | Israelis |
|---|---|---|---|
| ע | head ratio ≥ .6 / ≤ .3 (mass ≥ .2; neither heard = a plain vote), v2 classifier ≥ .5 / ≤ .3, Arabic ع ≥ .4; two votes and none against | 72% / 6% / 22% (clean onsets 82% / 0 / 18%) | 74% / 0% |
| ח | the same with ح, classifier ≥ .6, a khaf heard (خ / ه / phone x ≥ .5, ح < .15) a plain vote; no "neither heard" vote | 85% / 1% / 14% | 78% / 4% |
| א | the ע ears read the other way | 82% / 0% / 18% | (right 93%) |
| ק | Arabic ق ≥ .5 and > ك: right; ك ≥ .5 and ق < .2: wrong | 85% / 1% (a/o/u words) | 88% / 2% |
| ט | ط vs ت | 84% / 6% | 64% / 0% |
| צ | ص vs س (and the phone ear's ts) | 93% / 4% | 63% / 5% |
| ר | rolled: ر ≥ .5 or phone r ≥ .4, and غ < .3; from the back: غ ≥ .3 and ر < .15 | 88% / 2% / 10% | 30% / 18% (some do roll it) |
| בּ b / ב v | phone b vs v (the Arabic ear has no v) | 89% / 2%; v on his vav-initial words 66% / 8% | – |
| כּ k / כ kh | k, ك vs x, χ, خ | 96% / 0; 89% / 3% | – |
| פּ p / פ f | p, ب vs f, ف | 90% / 0; 92% / 0 | – |
| שׁ / שׂ | ʃ, ش vs s, س | 100% / 0; 96% / 1% | – |
| ת | t, ت vs s, θ, س, ث | 84% / 1% | (right 84%) |

**What the study taught.**
1. *At the start of a word the Arabic ear's alef is not evidence of a plain ʿayin*: it writes an alef (the hamza seat
   Arabic spelling wants there) for 34 of Rabbi Alouf's 120 word-initial ע; the line checker's "alef heard → plain"
   vote would have left 38% of them "not sure". Dropped for the letter checker; the ع peak keeps its throat vote
   (62% of his, 7% of the Israelis').
2. *The emphasis lives in the vowel.* Rabbi Alouf's ק before a sheva is heard as ك 13 of 19 times, before i/e half
   the time, before a/o/u 1 of 80; his צ before i/e is س 15 of 38 times, before a 1 of 39. The checker asks for the
   letter with "a" and the examples are such words.
3. *Rabbi Alouf says a word-initial ב without dagesh as b* — 110 of 120 (קִי בָנוּ, יִשָּׂא בְרָכָה…), while his vav is v
   (88 of 120 first phones) and his word-initial כ without dagesh is kh (69 of 79): the ear is fine, the reading is
   what it is. The vet examples therefore come from inside words (לָרֹכֵב, אוֹיֵב, אָהַבְתָּ), and the page tells the
   student to say just the letter there.
4. *The Israeli r is mostly nothing to these ears*: heard as غ in 30%, as a rolled r in 18% (plausibly real: Israelis
   of Mizrahi or Russian background roll it), as nothing in half. So ר confirms a rolled r and says "I did not hear a
   rolled r" otherwise — not "wrong".
5. A cut artifact in the Israeli set: a word's cut often holds the tail of the previous word's consonant, so the
   "onset" lands on it; on cuts with a clean onset ע is 80% / 2% on Rabbi Alouf and 78% / 0% on Israelis. The
   energy-anchored onset (symbols more than 50 ms before the take's energy onset are ignored) and the rule that the
   Arabic ear's opening alef / lam / sukun — a "ال" it writes when nothing was said yet — do not set the onset came
   out of the end-to-end test on the example snippets, 14 of which had landed in the leading quiet (88 of the 88
   word-initial ones come back right after the fix). The numbers in the table are from the final study run
   (`letters_rows.json`; the earlier runs, `letters_rows_v0/v1.json`, are within a few points). Known miss: a soft
   ʿayin whose vowel neither ear fires on, so the window lands on the next consonant (7 of 120 of Rabbi Alouf's).

**Strict mode** (`strict=1`, a checkbox on the page): "not sure" becomes "not clearly right — work on this one".
**End-to-end** (`tools/t_letters.py`): the 94 example snippets posted back → right or not sure, never wrong; Israeli
cuts for ע ח ק never right; silence and a tone → "I did not hear anything"; bad inputs → 400; the page drives through
a fake microphone in Chromium (`flow_letters.py`): record → post → ✓ with all three ears.

## 28. The strict check, and the Mac going live (Oct 29–30)
- Strict = on a clean take (head median ≥ .7) every "not sure" word is ✕ "not clear". Exam (Alouf, his takes checked
  against his own recording): wrong words caught 76% → 89%, skips 97 → 97%, swaps 96 → 96%; good words ✕ 0/537 → 2/537
  (0.4%). That 0.4% is his own voice, not a general rate. Recomputed (Nov 1, rule.py over the committed rows, right
  lines where strict is on: clean and heard): the archive's other hazzan 4/86 → 18/86 good words ✕ (21%; 12 of 16
  lines get a ✕, 4 before), Israelis reading (exam_israeli_all) 13/537 → 51/537 (9.5%; 26 of 36 lines, 8 before),
  head-v7 Israelis 7/251 → 25/251. Without the clean-take requirement it would mark 168 of the 528 good archive words
  (32%; 168 of the 383 on takes the head can hear, 44%) — hence the clear-take requirement: on an unclear take strict changes no mark and asks for a
  clearer take. (The same over the same rows with the rule of v6.5.2 — v5.6's drop bar moved some reds to "not sure":
  the archive 4/86 → 17/86, 11 of 16 lines; Israelis 11/537 → 50/537, 26 of 36 lines; head-v7 6/251 → 25/251; 167 of
  the 383 heard archive words. `tools/rule_baseline.json` tallies strict per case since v6.5.2.) Even on clean takes it is for Rabbi Alouf's kind of take; measure other voices before a site turns it
  on by default. Parity 547/547 (marks and strict marks), browser test t_strict_ui.py all good.
- The Mac mini (M4): mps = the same verdicts as cpu within .02, a pasuk 0.4 s (cpu 8–14 s), a letter 0.1–0.5 s.
  Live at https://dikduk.thepizmonim.com since Oct 29 (uptime 80 h before the mps restart). Install lessons in
  mac/README_MAC.md: Homebrew python's pyexpat vs the system expat, Canopy re-signing HTTPS (python gets the Mac's
  certificates; uv and Xet stayed blocked), cloudflared's service install without "tunnel run" (error 1033).

## 29. Shva na / nah (Shabbat, Oct 30–31; v4.9 on branch `next`)
- Rules (shva.py) checked against what Rabbi Alouf does, all 144 perakim, 9,286 shvas (A = e-like slot, B = any vowel;
  "said" = A mass ≥ .5, "silent" = no B frame ≥ .15 between the consonants). Perakim 41–150 (rules set on 1–40):
  start said 78% / silent 1%; dagesh 73/0; second 70/0; twin 81/1; long (Sephardic rule) 60/14 — mixed; meteg 15/62 —
  the rule fails for him; short silent 91% / said 1%; final 91/1; first 97/0; וּ+shva ("uvderekh") silent 91%;
  diphthong (לַיְלָה) silent 51% / said 5%. Trusted for notes without the hazzan: start, second, twin, dagesh, short,
  first, final.
- First try with an e-like slot only: a shva na before a guttural or a yod is coloured by the next vowel (בְּיִרְאָה
  "bi-yir'a"), so "silent" read 7% of his word-initial shvas; with "silent" = no vowel of ANY kind it is 1%.
- The phone ear's slot is a CTC spike inside the vowel: cutting just the spike frames leaves the vowel (21 of 22 still
  "said"); the drop test cuts the whole stretch between the consonants (keeping 20 ms each side).
- Held-out tampering (243 pesukim): own reading 8/818 trusted shvas noted (1%), 3% of pesukim; a vowel cut out caught
  36% (tn .05) / 45% (tn .15); a vowel put in caught 69%; collateral notes 2/250.
- Vowel notes vs the nikud are now dropped where the hazzan's own vowel (same slot) is heard as the take's: the vowel
  ear's kubutz/holam confusion on his reading (exam2v7: 7 of 12 nikud notes were U↔O) no longer reaches a student who
  sings it as he does.

## 30. Vocal separation before the check — not worth it (Oct 31)
- The archive exam (15 pizmonim, 226 takes) run twice: on the original audio, and with every take and reference
  first passed through Demucs htdemucs (vocals only). space_test/exam_archive_sep.py, SEP=0 / SEP=1.
- Right words ✕ 1.7% → 1.9% (9 → 10 of 518), not sure 53% → 53%. Skipped words caught 4/15 → 9/15; swapped words
  caught 15/30 → 12/30 (passed 2 → 4); wrong line caught 4% → 3%. Throat verdicts on right takes the same (ח throat
  23 → 22, ע 33 → 35). 19% slower.
- No clear gain (the skip gain is 5 words of 15, the swap loss 3 of 30). Not shipped. A student's phone take has no
  instruments to remove anyway; only the archive references do.

## 31. Readers the checker never heard: Be'eri and Shmuelof (Oct 31)
- Sources (open, downloaded): Rabbi Dan Be'eri's Tehillim (archive.org "Tanakh_Cantillation_Beeri_14Psalms",
  CC BY-SA 3.0) — chanted "according to the musical tradition of the Jews of Aleppo, as taught by Rabbi Mordecai
  Attiya"; one 237-minute file with perakim 1–49 and 113–150. Abraham Shmuelof's Hebrew Bible (archive.org
  "HebBible_AShmuelof", CC BY-NC-ND 4.0: testing here, training only with permission) — plain careful reading, one
  file per perek, 929 files.
- tools/voice_register.py: the Alouf method (both ears, the pointed text force-aligned) for any reader. For one file
  holding a whole book, each perek (or 25 pesukim of a long one) is aligned LOCALLY in a window starting where the last
  one ended: free states before and after the text, scored as each frame's best symbol minus 0.05. With a 0.5 penalty
  the path preferred to stretch Tehillim 1:6 over all of perek 2 (CTC blanks are cheap; "תאבד ... דרך" matched 2:12)
  — nearly free ends fixed it: perakim 1–4 found at 0.0/1.5/3.5/5.1 min, pasuk starts on the pauses, mean unit
  probability .87–.91 (Rabbi Alouf's own perakim: .75–.80). The phone ear runs in 30-minute blocks kept on disk.
- Throat letters, the Arabic-letter ear on the same perakim: Be'eri (1–4) ע→ع 95%, ח→ح 96%; Shmuelof (1, 2, 23)
  ע→ع 88%, ח→ح 90%; Rabbi Alouf (same perakim) 76–82% / 95–100%. Both read ע and ח from the throat; neither merges
  them with א/כ. Vowels: both say every class as written (A a 97–99%, O o 100%).
- tools/exam_voice.py: each of his pesukim as the student's take, Rabbi Alouf's pasuk as the hazzan, the perek's other
  pesukim as rival lines, through /check and rule.summarize — every word is right, so every ✕ is a false alarm.
- Shmuelof, 24 pesukim of perakim 1, 2, 23: 22 clean takes; words 216: ✕ 0, not sure 2 (0.9%); no line called wrong;
  ע throat 70% / not sure 30% / plain 0; ח 90 / 10 / 0. Vowel notes 9 — 3 of them "the hazzan says otherwise" on vowels
  said exactly as written (מְנֻחוֹת's נֻ, וּמִשְׁעַנְתֶּךָ's וּ, שִׁבְטְךָ's ךָ: the vowel ear hearing Rabbi Alouf's vowel wrong)
  → v5.1: a hazzan vowel note is dropped when the take's vowel is the nikud's. Re-run: 6 notes, all the vowel ear's
  O→U (מְשִׁיחוֹ, בּוֹ) and E→I (יֶהְגּוּ) on his voice — the voice card's O>U / E>I. Shva notes 5, all "the hazzan is
  silent, you said a vowel" (after a long vowel 2, after a short one 2, after וּ 1): his reading differs from Rabbi
  Alouf's there (after a long vowel the Sephardic rule itself says na) — not clear checker faults.
- Be'eri's whole file: all 87 perakim found in order (1–49, 113–150), back to back with ~2 s gaps, mean unit probability
  .86–.91 on every perek, Tehillim 119 included (25.6 min, 6,213 units). Phone ear 95 min for 237 min of audio on 2 CPUs
  (8 blocks of 30 min). Throat letters, Arabic-letter ear, 14 perakim: Be'eri ע→ع 91%, ח→ح 92% (5% heard as ه);
  Rabbi Alouf on the same 14: 84% / 98%.
- Be'eri exam (exam_voice.py, 200 pesukim from 19 held-out perakim, hazzan = Rabbi Alouf, the perek's other pesukim as
  rivals): 190 clean takes, no line called wrong. Words 1,751: ✕ 6 (0.3%), not sure 20 (1.1%); strict ✕ 24 (1.4%).
  ע throat 97% / not sure 3% / plain 0; ח 93 / 7 / 0. Vowel notes 52 (3.1% of clean words), shva notes 14.
- 4 of the 6 ✕ were the Name with a prefix (ביהוה, ליהוה) "left out": he_read/skeleton turned only the bare Name into
  adonay, so ליהוה was expected letter by letter (l-y-h-w-h) and a reader saying "ladonai" lost the word. Every
  prefixed Name in the exam was flagged (10 of 10: 4 ✕, 6 not sure). Fixed (v5.1, app.py name_prefix: one of ו ב כ ל מ ש,
  or ו/ש + ב כ ל מ, before יהוה or יי; חיי, עניי, והיי, גויי stay as they are). Re-check: 10 of 10 ✓, nothing else moved.
  Tehillim has 97 such words, the pizmonim lyrics 54 (ליי 42, כיי 7, ביי 4, ומיי 1). Be'eri after the fix: ✕ 2 (0.1%),
  not sure 14 (0.8%). The two left: רב (31:20, a short word in a melisma) and למנצח (19:1, the perek's first word).

## 32. Three Syrian readers, a score per reader, and the vowel ear raised on new voices (Oct 31 – Nov 1, night)

**The readers.** Miqra al pi ha-Mesorah's per-perek Tehillim (fetched with the checker's own user agent, with David's
OK): Ben Haim and Tawil (all 150), Riahi, Daya, Shrem (a few perakim). Ben Haim and Tawil aligned on the 19 held-out
perakim (`voice_register.py`), the others on what they recorded. Riahi sings with repeats (a perek takes 3x a
reading; unit probability .05–.40) — no truth to grade against, left out. Exams (`exam_voice.py`, hazzan = Rabbi
Alouf, the perek's other pesukim as rivals, seed 7):

| reader | takes | clean | ✕ | not sure | ע throat / unsure / plain | ח | vowel notes (word-slots, % of clean words) |
|---|---|---|---|---|---|---|---|
| Ben Haim | 150 | 86% | 0.8% | 6.2% | 82 / 15 / 2 | 94 / 6 / 0 | 104 (9.3%): oo→oh 38, oh→ah 30, ee→eh 14 |
| Tawil | 150 | 79% | 0.7% | 4.2% | 76 / 20 / 4 | 90 / 9 / 1 | 72 (7.1%): ee→eh 30, ee→ah 11 |
| Daya | 75 | 15% | 0.7% | 30% | 57 / 42 / 1 | 71 / 29 / 0 | (11 clean takes) |
| Shrem | 5 | 0 | 0 | 64% | | | |

(`exam_voice.py`'s own summary counts a vowel noted against the hazzan AND against the nikud twice — 196 = 17.4% for
Ben Haim and 130 = 12.7% for Tawil as first reported; once per word-slot it is the table's. `compare_exams.py` counts once.)

**A score per reader** (`score_voice.py`): throat 30%, vowels 25% (1 − notes per vowel said), shva 15%, words 20%
(share ✓), clarity 10% (the alignment's mean unit probability); "how sure" = share of clean takes x a size factor x
the alignment's shakiness. Be'eri 96.7 (sure 96), Shmuelof 91.0 (47 — 24 pesukim), Ben Haim 90.5 (82), Tawil 90.1 (75),
Daya 78.1 (10), Shrem 67.4 (0). The same parts per line are the page's new score (v5.1: `rule.score_parts / score_of`,
`embed.js scoreOf`; `t_score.py` checks the two agree on 20,000 random lines).

**Training items, one ear** (`perek_to_manifest.py`): per perek, the Arabic-letter model over the recording (log-probs +
layer 12, 20 s windows with 1 s context), the perek's letters aligned LOCALLY (free states before and after), the
pesukim cut from their letters' frames, layer 12 kept as int8 + a scale per frame. Ben Haim and Tawil: the even
perakim 2–120 (1,029 + 1,039 pesukim); Be'eri: his 68 perakim outside the exams' set, cut by his alignment's spans
(1,107 pesukim). The exams' perakim are never written.
- **Bug on the way:** the first Be'eri pass kept 21 pesukim of ~1,100. This Arabic model writes the vowels out (harakat,
  long vowels as ا و ي ى, the word bar |); the text path has no such tokens and could only sit in blank there, while
  the free states took each frame's best symbol — on a reader who says every vowel clearly, the free states won and
  the perek's whole text was squeezed into its last seconds (perek 4: text at 70–102 s of 104, letter probability
  .15–.22). Fix: the blank carries the mass of every vowel-like token (`blank_merge`); perek 4 then lands within 0.1 s
  of the phone ear's alignment on all 9 pesukim (.82–.95). Ben Haim re-cut with the fix (26, 62): the same spans (one
  first pasuk 1.5 s longer), so his and Tawil's items stand. (`voice_register.py` is not affected: its local alignment
  runs on the phone ear, whose tokens include the vowels.)
- **Held out so the exams stay honest:** 10% of the new voices' perakim (18 perakim, 505 pesukim) for the heads' own
  exams; and the new voices never train on the TEXT of Rabbi Alouf's 14 held-out perakim (7, 12, 18, 21, 23, 32, 35,
  40, 46, 94, 118, 123, 126, 140), so his held-out exams stay unseen in voice and text.

**The vowel ear (`full_head.pt`, raised on Rabbi Alouf only) raised again** — `train_head2.py full 5 full_head.pt`
warm, LR 3e-4, new voices x1 (`HEAD_NV=1`); nv1 = Alouf x1, nv2 = Alouf x2 (`HEAD_AL_FULL=2`). Head-level exam
(held-out perakim; % of a correct reading's words the vowel ear would flag):

| | shipped | nv1 | **nv2** | nv2 without Ben Haim (`HEAD_NV_SKIP`) | nv2 without Tawil |
|---|---|---|---|---|---|
| Ben Haim | 9.9% (U heard U 68%, O→A 11%, I→E 10%) | 1.8% | **2.0%** (U 95%) | 8.1% (U 70%, O→A 9%, I→E 4%) | 1.8% |
| Tawil | 5.8% (I heard I 89%, I→E 8%, O→U 2%) | 1.9% | **1.9%** (I 98%) | 2.2% | 4.1% (I 92%, I→E 6%, O→U 3%) |
| Be'eri | 1.0% | 0.2% | **0.2%** | 0.2% | 0.2% |
| Rabbi Alouf | 0.9% | 1.5% | **1.2%** | 1.4% | 1.2% |

nv1's 15 new flags on Rabbi Alouf: 7 his E heard as I, 6 his O heard as U — the very boundaries moved to hear Ben
Haim's u (the old ear: o) and Tawil's i (the old ear: e). Alouf x2 won back half.

Through the whole server, on the exams' held-out perakim (word-slots with a vowel note, % of clean words):

| reader | shipped | nv2 | nv2 without that reader |
|---|---|---|---|
| Ben Haim (150) | 104 (9.3%); not sure 6.2%; ✕ 10 | **29 (2.6%)**; not sure 4.2%; ✕ 10 | 103 (9.2%); not sure 5.3%; ✕ 13 |
| Tawil (150) | 72 (7.1%); not sure 4.2%; ✕ 9 | **23 (2.3%)**; not sure 2.8%; ✕ 8 | 67 (6.6%); not sure 4.2%; ✕ 9 |
| Shmuelof (24, never trained on) | 3 (1.5%) | **9 (4.5%)** | |

Left out, each reader's notes are mostly swapped, not removed. Tawil: ee→eh 30 → 16 (Ben Haim says some i's like e
too, and that carried over), but eh→ee 10 → 16 and oh→oo 4 → 13 — the o/u line moved for Ben Haim's u-like-o and
Tawil's o now falls on the u side, as Shmuelof's did (33 notes gone, 28 new). Ben Haim: oo→oh 38 → 26, ee→eh 14 → 8,
but eh→ah 4 → 12, and oh→ah 30 → 32 untouched.

Shmuelof's 6 new notes are all O→U and E→I (יוֹמָם, בְאַפּוֹ, וּבַחֲרוֹנוֹ, יְבַהֲלֵמוֹ, חֹק, יֶהְגֶּה); on three of them the phone
ear hears "o" (יבהלמו "m o", חק "h o k a") or "o u" (באפו) — the new ear calls his o a u. Reader scores (`score_voice.py`):
Ben Haim 90.5 → 91.5, Tawil 90.1 → 90.8, Shmuelof 91.0 → 90.7 (vowels are 25% and were already 96–99 per vowel
said; the gap left is the throat part, 30%: Ben Haim's ע 15% not sure, Tawil's 20%).

**What it means.** The head learned the VOICES, not the vowels: on a voice it heard, notes drop by three quarters;
on a voice it never heard — Ben Haim left out — nothing (9.3% → 9.2% through the server, and 3 more ✕ from the word
score, which leans on the vowel ear's `vskel`); Tawil left out, next to nothing (7.1% → 6.6%, most of it swapped
notes); and on Shmuelof it got worse. What transfers is what voices share:
Tawil's i-like-e taught the head Ben Haim's I→E too (10% → 4%), but Ben Haim's own u-like-o (U heard U 68% → 70%)
did not move. Every student is a voice the head never heard, so nv2 would not help them — **not shipped.** Three
readers are not enough; it takes many voices of the community (the outreach), or the head learning each student.

**Calibration — a reader's first K pesukim** (`HEAD_NV_KEEP=benhaim:K`, x W, + 300 of Rabbi Alouf's pesukim to anchor
it, 6 epochs from the shipped head; Ben Haim's held-out perakim, head level):

| K (x W) | 0 (shipped) | 10 (x10) | 30 (x5) | 100 (x2) | all 728 (nv2) |
|---|---|---|---|---|---|
| Ben Haim flagged | 9.9% | 6.2% | 5.0% | 3.7% | 2.0% |
| Rabbi Alouf flagged | 0.9% | 1.1% | 1.5% | 1.7% | 1.2% |
| Tawil (not in the K runs) | 5.8% | 4.4% | 4.6% | 4.6% | (trained on: 1.9%) |

Ten pesukim of his own voice take out about 40% of his false notes, thirty about half, a hundred about two thirds.
Through the whole server on his exam perakim, the 30-pesukim head: word-slots with a vowel note 104 (9.3%) → 53 (4.7%),
not sure 6.2% → 5.2%, ✕ 10 → 10 (one new: תוציא, one gone: נדחי).

**The same on Tawil** (`HEAD_NV_KEEP=tawil:30`, same recipe): head level Tawil 5.8% → 3.9% (Ben Haim 9.9% → 9.7%:
Tawil's 30 do nothing for him; Rabbi Alouf 1.6%, Be'eri 1.1%). Through the server: 72 (7.1%) → 47 (4.6%) — a third of
his false notes, not half — not sure 4.2% → 2.8%, ✕ 9 → 8 (מהר gone); ee→eh 30 → 10, but oo→oh 6 → 9.

**Control — is it his OWN voice?** The table's last row hinted not: Ben Haim's 30 alone took Tawil to 4.6% at head
level, near his own 30's 3.9%. So the same recipe with the other reader's 30, through the whole server:

| calibrated on | Tawil's exam (notes; not sure; ✕) | Ben Haim's exam |
|---|---|---|
| nobody (shipped) | 72 (7.1%); 4.2%; 9 | 104 (9.3%); 6.2%; 10 |
| **his own 30** | **47 (4.6%); 2.8%; 8** | **53 (4.7%); 5.2%; 10** |
| the other reader's 30 | 76 (7.5%); 4.3%; 9 | 95 (8.5%); 5.8%; 12 |

The other reader's 30 only swap notes — Tawil: 25 gone, 29 new (oh→oo 4 → 12: Ben Haim's o/u line again);
Ben Haim: oo→oh 38 → 38 untouched, only the shared ee→eh moved (14 → 8), and 2 more ✕ (אשר, תוציא). The gain is
the student's own voice, in both readers and both directions. The head-level exam pointed the wrong way here (it
grades other pesukim — the held-out even perakim — on the vowel ear alone, while the server also compares with the
hazzan, whom a calibrated head hears differently too; which of these made the difference is not checked): judge
calibration through the server.
Rabbi Alouf drifts as the reader's weight grows — which would not matter if the calibrated head heard only that
student's takes and the shipped head kept hearing the hazzan. The catch: it learns whatever the student says,
mistakes included, unless only takes the checker already trusts (clean, confident) are used to calibrate.

## 33. Does learning a student's voice also learn his mistakes? A planted mistake (Nov 1)

**Why.** §32: 30 of a reader's own pesukim cut his false vowel notes by a third to a half. But the head learns whatever
his pesukim are labeled with, and by sound alone it cannot tell a voice from a mistake. (The voice card, v5, carries the
same risk for its four pairs: a card read with "menohot" for מְנֻחוֹת drops every "oh for oo" note that student will
ever get — `drop_card` — and Tehillim 23:1-2 has a single u, so one word decides it.)

**The plant** (`tools/mistake_lab.py`). On a correct reader, the o-vowels of his text are written u (pron O→U, the Name
kept), in his 30 calibration pesukim and in his held-out pesukim alike: he now "says o where the page says u".
- **every time**: in every o-word — 81 planted vowels in Tawil's 30 pesukim, 85 in Ben Haim's;
- **in some words**: in 30% of his o-words, the same words each time — 29 and 17 planted vowels.

**What the calibration may learn**, each judged by the shipped head on the 30 pesukim (recipe as §32's cal30,
`HEAD_NV_PRON` gives train_head2 the labels):
- naive — the 30 pesukim as labeled;
- safe1 — only the pesukim the shipped head raises no flag on (mistake every time: 1 of 30 survives; true text: 15 of
  Tawil's, 12 of Ben Haim's);
- safe2 — every vowel the shipped head CLEARLY hears otherwise is relabeled to what it hears;
- safe3 — the same, only for a confusion that is his USUAL way of saying that vowel (at least half its slots clearly
  heard as the other). Mistake every time: U→O 67 of 100 (Tawil), 73 of 101 (Ben Haim), blocked. True text: no
  confusion reaches half (Ben Haim's u heard o 9 of 29, Tawil's i heard e 9 of 69), so safe3 changes nothing there —
  it IS the naive calibration, with its whole gain.

**Head level** (his held-out pesukim; caught = a mistake word the vowel ear flags):

| calibration | mistake every time, caught: Tawil | Ben Haim | his correct reading, words flagged: Tawil | Ben Haim |
|---|---|---|---|---|
| none (shipped) | 86% | 73% | 5.5% | 9.4% |
| naive | **39%** | **27%** | 3.9% | 4.8% |
| safe1 | 86% | 70% | 4.3% | 7.5% |
| safe2 | 82% | 75% | 3.9% | 8.2% |
| **safe3** | **83%** | **72%** | **3.9%** (= naive) | **4.8%** (= naive) |

The mistake in some words (30%): caught — none 86% / 69%, naive 81% / 72% (the clean calibration itself: 88% / 80%),
safe3 81% (= naive; U→O 28 of 59, under half) / 79% (U→O 23 of 44 = 52% with his own o-like u, blocked — his correct
reading then flags 6.2% instead of naive's 4.5%). A mistake made in some words is hardly learned: the same o is
labeled o in his other words, and the head hears sounds, not words. Rabbi Alouf's held-out reading under these heads:
1.0–1.8% flagged (naive with the mistake every time 2.1–2.3%; shipped 0.9%) — the calibrated head is for that student's
takes only.

**Through the whole server** (`exam_voice.py` with `PLANT=OU NO_REF=1` — the planted text, no hazzan: he says those
vowels exactly as the hazzan does, and the v4.9 rule drops a nikud note the hazzan shares — 80 takes on the exam
perakim; `planted_catch.py`; on clean takes, "told" = a vowel note on the word or ✕):

| calibration | Tawil: mistake words told | other words with a note | Ben Haim: told | other words with a note |
|---|---|---|---|---|
| none (shipped) | 85.6% (oo→oh 131 of 153) | 6.2% | 77.8% (oo→oh 105, oo→ah 19 of 167) | 7.6% |
| naive | **23.5%** | 4.0% | **22.8%** | 2.7% |
| **safe3** | **81.7%** | 4.3% | **72.5%** | 4.9% |

The quick test pointed the right way this time (head level 86 / 39 / 83% and 73 / 27 / 72%); the server is harsher still on
the naive head. On his correct reading, with the hazzan, safe3 is §32's cal30: Tawil 7.1% → 4.6%, Ben Haim 9.3% → 4.7%.

**What it means.**
- The risk is real for a mistake made every time: calibrating on it as written, the checker stops telling him about
  three quarters of it (through the server: Tawil 86% → 24%, Ben Haim 78% → 23%).
- Trusting the ear where it is sure (safe2) blocks it, but on Ben Haim it throws away most of the gain (9.4% → 8.2%
  instead of 4.8%): the shipped head is SURE his u is an o. A voice can sound as clear to the ear as a mistake.
- What separates them here is how often: Ben Haim's u is heard o in a third of his u's; a mistake made every time, in
  most of them. safe3 uses that — it blocks the every-time mistake as well as safe2 (through the server: 82% and 73% told, 4-5
  points under no calibration) and keeps the whole gain on a correct reader.
- Its limits: a mistake made in some words passes as voice — but the head barely learns those anyway; a voice whose
  difference reaches half (a stronger accent, or Ben Haim's with a sometimes-mistake on top) loses part of the gain;
  and the line at half is a choice. Not shipped: it would be one calibrated head per student (10 MB, about 3 minutes of
  training here on 2 cores), made from his first clean takes with safe3, the shipped head kept for the hazzan, and the
  confusions it blocked or learned shown to the teacher.

## 34. The community's archive: fourteen more readers, and the vowel ear raised on seventeen voices (Nov 1)

**The recordings.** pizmonim.com's reading sections — the Syrian community's archive of Torah, haftarot, the megillot,
Mishle and Iyob, which David has the community's permission to train on — surveyed (`section_survey.py`) and fetched
one at a time with the checker's own user agent (`archive_fetch.py`): 198 recordings, 1.8 GB (Esther 47, Haftarot 59 —
50 of them M. Kairey's — Pentateuch 30 of 80 (one reader's 50 more parashiyot skipped: more voices, not more hours),
Iyob 27, Shir HaShirim 10, Ruth 9, Eicha 8, Mishle 6, Kohelet 2). Each book's text: Sefaria's Miqra according to the
Masorah (`fetch_texts.py`). Used so far: the three megillot below. The Torah, haftarot, Iyob, Mishle, Ruth and Kohelet
are on disk and wait. Readers already in (Ben Haim's and Max E. Tawil's — §32's Tawil — full megillot) were left out: more of the same
voices, not more voices.

The Sephardic Hazzanut Project (Hazzan Faraj Samra, born in Damascus — Torah, Tehillim, Shir HaShirim, Esther; 554
files, 3.5 GB): fetching it from here through the Wayback Machine was refused and was not worked around; David
downloaded it on his Mac. His Tehillim on the 19 exam perakim came here as a test voice no head trains on
(`step_samra.sh`; lined up at mean unit probability .76).

**Lined up** (`book_chain.sh`, `book_rest.sh`). A file per chapter goes straight to `perek_to_manifest.py` (`TEXT` =
the book, `BOOK` = its tag: items `<reader>_<book><chapter>_<pasuk>`); a whole-book file is first lined up chapter by
chapter (`voice_register.py <file>:book:<chapters>`, the phone ear, each chapter aligned locally) and cut by those
spans. Kept, as before: a pasuk with unit probability ≥ .5 and every word placed.

| reader | book | file | mean p | pesukim kept | minutes |
|---|---|---|---|---|---|
| Menahem Salem (Argentina) | Esther | whole | .81 | 167 | 39.2 |
| M. Kairey | Esther | per chapter | | 166 | 40.5 |
| Y. Hamaoui | Esther | per chapter | | 160 | 43.8 |
| Haim Daya | Eicha | whole | .59 | 143 | 15.0 |
| E. Azrak | Esther | whole | .57 | 136 | 22.9 |
| R. Edmond Nahum | Esther | whole | .55 | 118 | 24.2 |
| H. Zaki Sardar | Shir HaShirim | whole | .76 | 103 | 17.5 |
| H. Obadia Yosef (Iraqi Sigah chant) | Esther | whole | .47 | 31 | 5.2 |
| D. Binker-Duek | Esther 1 | one chapter | | 22 | 6.8 |
| H. Mourad Maslaton (1945) | Esther | whole | .44 | 22 | 4.1 |
| Habusha | Esther 1 | one chapter | | 16 | 3.7 |
| Eddie Mishaan (2015) | Esther | whole | .47 | 8 | 1.7 |
| Felix Tourgeman | Shir HaShirim 8 | one chapter | | 6 | 1.4 |
| D. Tawil | Shir HaShirim | whole | .46 | 4 | 0.5 |

4,277 new pesukim in all with Ben Haim, Tawil and Be'eri (§32). A reading made in a full synagogue (crowd, speed, an
old record) lines up badly — mean p under .5 keeps a few dozen pesukim of a whole megillah. Azrak's mp3 had no length
header: ffprobe said 33.6 minutes for 26.6 of audio, the second 30-minute block came out empty and the run failed;
`voice_register.py` now takes the length of the decoded audio (beae44f).

**nv3** = the shipped vowel ear raised on every voice: Rabbi Alouf x2 + the 17 readers (`HEAD_NV=1 HEAD_AL_FULL=2`,
`train_head2.py full 5 full_head.pt`, LR 3e-4): 7,742 training items, 3,500 of them the new voices'; held out, 425
pesukim of 27 of their chapters, and, as always, the text of Rabbi Alouf's 14 held-out perakim. Head level on held-out
chapters (% of a correct reading's words the vowel ear would flag): Rabbi Alouf 1.3% (shipped 0.9%, nv2 1.2%), Be'eri
0.0%, Menahem Salem 0.9%, Tawil 2.3%, Obadia Yosef 2.5%, Ben Haim 3.1%, Azrak 8.0%, Nahum 8.4%, Daya 11.2%,
Binker-Duek 12.9%, Maslaton 19.0% (42 words).

**Readers no head ever heard** — through the whole server (`exam_voice.py`, hazzan = Rabbi Alouf, seed 7; word-slots
with a vowel note, % of clean words; `compare_exams.py`):

| reader | shipped | nv2 (3 voices) | **nv3 (17 voices)** |
|---|---|---|---|
| Faraj Samra (150 takes, 97% clean) | 102 (8.1%); not sure 1.6%; ✕ 7 | 120 (9.5%); 1.4%; 7 | **74 (5.9%); 1.3%; 7** |
| Ben Haim, left out of training (150) | 104 (9.3%); 6.2%; 10 | 103 (9.2%); 5.3%; 13 | **94 (8.4%); 5.5%; 11** |
| Shmuelof (24) | 3 (1.5%) | 9 (4.5%) | **4 (2.0%)** |

Faraj: eh→ee 60 → 53, oh→oo 9 → 4, ah→ee 6 → 3, ee→eh 12 → 3 (45 notes gone, 17 new). Ben Haim: oo→oh 38 → 32,
ee→eh 14 → 4, eh→ah 4 → 10, oh→ah 30 → 31 untouched; one new ✕ (תוציא, as with the other reader's 30 in §32).

**Does it still hear a real mistake?** Faraj's takes with §33's plant (he "says o where the page says u", `PLANT=OU
NO_REF=1`, 80 takes, `planted_catch.py`): told 81.5% → **86.0%** of the planted words (oo→oh 147 → 158), other words
with a note 7.9% → **5.7%**, ✕ 1.0% both.

**Before shipping: the regression exams** (`step_reg.sh` → `step_r.sh`: the current code in process, shipped heads vs
nv3; `exam_report_r.py`, `exam_rules.py`):

| | shipped | nv3 |
|---|---|---|
| Rabbi Alouf, 60 held-out pesukim intact: right words red / not sure | 0 / 0 of 455 | 0 / 0 |
| … a skipped word caught | 56 of 59 | 56 |
| … swapped words caught | 110 of 116 | 110 |
| … a replaced word caught / not sure / passed | 43 / 12 / 5 of 60 | 42 / 13 / 5 |
| … vowel notes against the nikud, intact | 4 of 1,022 slots (0.4%) | 3 of 1,029 (0.3%) |
| Israelis (80 FLEURS sentences, unpointed): right words red / not sure | 16 (1.3%) / 264 (21%) of 1,271 | 17 (1.3%) / 224 (18%) |
| … a skipped word caught / swapped words caught | 37 of 80 / 118 of 158 | 37 / 118 |
| ע / ח verdicts, both exams | | the same (the letter head did not change) |

The head-level rise on Rabbi Alouf (0.9% → 1.3% of his words flagged) does not reach the checker: vowel notes come
only on clean takes and clear slots, and his own intact pasuk is the hazzan. The Israelis' "not sure" falls by a
sixth (the word marks lean on the vowel ear's `vskel`, §32).

**What it means.** With three voices, a reader the head never heard gained nothing (§32: 9.3% → 9.2%). With
seventeen, he gains a little — a tenth of Ben Haim's false notes, a quarter of Faraj's — the ear hears a planted vowel
mistake better, not worse, and nothing the regression exams measure got worse. What transfers is what the voices
share, and seventeen share more. A reader's own voice is still worth far more (Ben Haim trained on: 2.6%), so the
per-student calibration of §33 stays the bigger step. **v5.2 ships nv3 as `full_head.pt` (sha 6f55a83e3a1c).**

**Next voices** (`torah_chain.sh`, `parasha_text.py`): the archive's Torah readers — Abe Zami (Bereshit, Noah, Lekh
Lekha, Vayera, full: 2.4 hours), Eli Cabasso (Behar, Behuqotai, Nissabim-Vayelekh, Shelah), Moshe Dabbah (Egyptian;
part of Eqeb), Amerique Ashear (1989; part of Shofetim) — each file lined up against its parasha's text alone; a full
Iyob and Mishle by one reader the archive does not name (an album "qeri'ah nusah eres", tracks 07–08: 2.6 hours);
Moshe Dwek's Shir HaShirim, Rabia's Esther ("from Syria"), Eli Cabasso's Esther sample.

## 35. Real mistakes in a new voice, and the vowels lined up by letter (Nov 1, evening → v5.3)

**David's takes** (Voice Memos on his phone, 6–9 s each; through the v5.2 server as the site checks Tehillim, hazzan =
Rabbi Alouf; `david_takes/check_takes.py`):

| take | said | the checker | |
|---|---|---|---|
| 1 | 23:1 right | clean, 100/100, ע ח from the throat | ✓ |
| 2 | "lo **ah**sar" | "ah for eh" on אחסר, against the hazzan and the nikud (also: ח plain) | ✓ |
| 3 | 23:2 right | not clean (head median .56): no vowel check; not sure on דשא, על | |
| 4 | "yar**be**tseni", "me**no**hot" | not clean (.54): neither told | ✗ |
| 5 | ע like א, ח like כ | both plain | ✓ |

Inside take 4 the server had the menohot note (his O .97 against the hazzan's U .86) and the page's rule hid it: vowel
notes come on clean takes only. v5.2's ear hears Rabbi Alouf's מְנֻחוֹת as u — v5's voice card notes that the old ear
heard it o, which through the v4.9 rule would have hidden exactly this mistake. "yarbetseni" was never compared: the
ear placed five slots (the shva after ר heard as I) against the nikud's four, and `compare_vowels` leaves a word alone
when the counts differ. His 23:2 takes are quieter than his 23:1 takes and their ע / ח come out unsure; whether the
reading or the recording made them unclear is open (he will record them again). The voice card (23:1 + 23:2 in one
take, no hazzan): from his correct takes, unclear (.69), no card; with take 4's mistakes, no pair learned — but only
because menohot was passed over for the same count reason (an extra E heard after מ): luck, not design.

**Two rules tried offline** (`tools/vowel_rules.py` on the exams re-run on v5.2 with `RAW=1`, which keeps the vowel
ear's slots; its base rule reproduces the server's notes on all 789 takes):
- **A** — each word's slots and the reference's vowels (the hazzan's slots, or the nikud's vowels, each with the
  letter it follows) lined up in order: a slot pairs only with a vowel after the same letter, or the neighbouring one
  when the later letter is a mater (ו י א) or a final ה; an unpaired slot or vowel is passed over (cost .5; a pair of
  different vowels .9). The v4.9 and v5.1 cross-checks kept.
- **B** — also on an unclear take: a note the hazzan and the nikud comparisons both make on a slot placed with score
  ≥ .9 (without a hazzan, the nikud note alone); "@.6" only on takes with head median ≥ .6.

| | base (v5.2) | A | A + B@.6 |
|---|---|---|---|
| planted o→u told: Faraj / Ben Haim / Tawil (80 each) | 84.5 / 82.3 / 79.0% | 96.1 / 89.5 / 83.4% | 97.8 / 95.0 / 94.5% |
| other words noted in those runs | 5.3 / 2.3 / 2.5% | 5.3 / 2.1 / 2.1% | 5.7 / 2.3 / 2.3% |
| correct readers, words with a note: Faraj 150 / Ben Haim 150 / Tawil 150 | 71 / 30 / 27 | 70 / 27 / 22 | 75 / 29 / 23 |
| … Daya 75 (11 clean) / Shmuelof 24 | 7 / 4 | 9 / 3 | 22 / 3 |

(Ben Haim's and Tawil's are low because v5.2's ear was trained on their other perakim.) B by the take's clarity, on
unclear takes only: head .6–.7 — 2.1% of a correct reader's words noted (A+B 3.1%), a planted mistake told 77–85%;
head .5–.6 — 6.2% (8.8%). David's takes 3–4 sit at .54–.56: B at .6 would not have told him, and below .6 it gives
too many false notes. On his takes, A on a clear take would tell yarbetseni and menohot (and one doubtful "el" for
על); B@.9 told menohot with no false note on take 3.

**Through the real server** (v5.3 = A, `step_v53.sh`): Faraj's planted takes — told 86.0% → **97.8%** on clean takes,
other words 5.7% → 5.7%; Ben Haim's correct reading — word-slots with a note 32 → **27**, ✕ / not sure / throat
unchanged; Rabbi Alouf's 60 held-out pesukim — notes against the nikud 3 → 4 in 1,029 vowels (no hazzan to cross-check
here), word marks unchanged.

**What it means.** A tells more of a real mistake with fewer false notes: **v5.3**. B tells more on near-clear takes,
but its false notes come mostly from poor recordings (Daya +13), the kind a student's phone makes — held back until
there are real student takes to judge it by. Only one kind of mistake is planted (o for u) besides David's two.

## 36. Six more voices in the vowel ear (v5.4), and LearnTefillah's recordings: who reads what (Nov 2)

LearnTefillah (learntefillah.com, Syrian communities of Brazil, Brooklyn and Panama) let us use its recordings, on
condition that the checker credits it. Ten folders from its Drive — 714 mp3 files, 4.6 GB: the Tehillim (150), the
five megillot, Mishlei 1–5, Iyov 1–20, the Torah by aliyot (54 parashiyot × 7, plus the holidays), the haftarot (78)
and three ta'amim lessons. The download sat in ~/Downloads, where a nightly cleanup runs at 1:40; the three zip parts
were hard-linked into `SephardicHazzanut/learntefillah/` (no copy, no extra disk), checked (`unzip -t`: no errors)
and unpacked there.

**Who reads what.** The files carry almost no names, so every folder was compared with the voices we have, with a
speaker-recognition model (SpeechBrain ECAPA, VoxCeleb; 45-s snippets, cosine of the embeddings; `tools/spk_check.py`,
`tools/spk_archive.py`). Yardstick: two recordings of the same reader score .78–.94, two different readers below .45.

| LearnTefillah folder | nearest known voice | verdict |
|---|---|---|
| Tehillim 1–150 | Ben Haim (Miqra) .89–.93 | **Ben Haim** — left out: his Tehillim are already in training and his held-out perakim are an exam |
| Shir HaShirim | Ben Haim (archive) .89 | Ben Haim |
| Esther (one file, tagged) | Ben Haim (Miqra) .73 | Ben Haim |
| Ruth, Eikha, Esther 1–10 ("Mac Tawil"), Kohelet, Mishlei 1–5, Iyov 1–20 | Tawil (Miqra) .75–.88; the archive's "Job NN — Max E Tawil" .90–.91 | **Rabbi Max Tawil** |
| Torah aliyot (tagged Abe Zami in 3 books) | Abe Zami (archive) .96 | Abe Zami |
| Torah, holidays (Pesach, Shavuot) | **Faraj Samra .82 / .87** | **Hazzan Faraj Samra — left out: he is the reader the checker is tested on as never heard** |
| Haftarot (78, one reader: .81–.91 among themselves) | nothing above .44 (51 archive hazzanim, every known voice) | **a new voice** (the files are named in Portuguese: Brazil) |
| Esther, Hacham Sion Levy (one recording in three encodings) | nothing above .42 | **a new voice** |

Without the check, Faraj's holiday readings would have gone into training and his exam would have stopped meaning
"a reader it never heard".

**Batch 2** (`dikduk_lab/run2.sh` on the Mac's GPU, built by `tools/lt_build.py`): every file goes straight to the
cutter (`perek_to_manifest.py`), which aligns the letters locally — so a file needs only the text of what it holds.
New in the cutter: a job may carry its own text and book tag (`...:text=<file>:book=<tag>`), the ear is not run twice
on one file, a perek that kept nothing may be tried again, and one bad file no longer stops the run.
- the haftarot: the Sephardic haftarah of each parasha (Sefaria's calendar, custom=sephardi, five years of Shabbatot;
  where a special Shabbat or a joined parasha always took its place, the Sephardic custom's); where customs or years
  differ, a second passage that does not overlap the first (Vayishlach: Obadiah or Hosea 12; Pinhas: I Kings 18 or
  Jeremiah 1 ...) — the wrong one finds nothing; for the holidays, the verses every custom reads.
- Tawil: one perek per file; Mishlei's folders 3 and 4 hold "Daleth" and "Ghimel", so both files are tried as 3 and 4.
- Abe Zami: nine parashiyot the archive did not have, by Sefaria's aliyot, one verse trimmed at each inner end (the
  Sephardic aliyot can move a verse).
- Sion Levy and Ben Haim's Esther: one file for the book, lined up by `voice_register.py` first, as in batch 1.

**nv4 — the vowel ear on 23 voices** (`voices/step_nv4.sh`): nv3's 17 plus the six that came after it — Abe Zami's and
Eli Cabasso's Torah (the archive, §34), and the Mac night batch's (`dikduk_lab/run.sh` on the Mac's GPU, imported with
`voices/mac_import.py`): a whole Mishle and Iyob by one unnamed reader (pizmonim.com's), Moshe Dwek's Shir HaShirim,
Rabia's and Cabasso's Esther, Ashear's Shofetim. 5,726 pesukim (4,765 in training, 10% of their perakim held out);
the same recipe and starting point as nv3 (the Alouf-only head, 5 epochs, `HEAD_NV=1 HEAD_AL_FULL=2`), so the
difference is only the added voices. Through the v5.3 server, `RAW=1`, scored with `tools/vowel_rules.py` (rule A =
the server's):

| | shipped (nv3) | **nv4** |
|---|---|---|
| Faraj, correct (150 takes, 145 clean), words with a vowel note | 70 / 1,300 (5.4%) | **50 (3.8%)** |
| Faraj, planted "o for u" (80 takes): told / other words noted | 96.1% / 5.3% | **96.7% / 4.2%** |
| Shmuelof (24), words with a note | 3 / 216 | **2** |
| Rabbi Alouf, 60 held-out pesukim: vowel notes (base / A) | 3 / 4 in 1,029 vowels | 1 / 4 in 1,035 |
| … word marks: wrong word caught / not sure / passed | 42 / 13 / 5 of 60 | 44 / 12 / 4 |
| held-out Alouf at head level, words flagged | 26 (1.3%) | 27 (1.4%) |

Every other word mark of Rabbi Alouf's exam is the same (intact 455 right, none red; skips and swaps caught 95%).
**v5.4** = nv4. Fewer false notes for a voice it never heard, with the planted mistake told as often: more voices
keep helping (§34: 3 voices made it worse, 17 better, 23 better again).

**The haftarot, cut in the cloud** (`voices/lt/cloud_cut.sh`, while the Mac waited): 1,613 pesukim of the 1,660 the
78 haftarot hold (97%). Where two passages were tried, the right one kept all its verses and the wrong one 0–3: the
reader follows the Sephardic custom every time (Vayetzei Hosea 11:7, Vayishlach Obadiah, Shemot Jeremiah 1, Vayakhel
I Kings 7:13, Pekudei 7:40, Kedoshim Ezekiel 20, Pinhas I Kings 18:46, Matot Jeremiah 1, Masei Jeremiah 2, Vayelekh
Hosea 14 + Micah 7 without Joel). One file matched nothing (Hayye Sara: not I Kings 1, perhaps another haftarah).
**A wrong text can slip through the cutter's filter:** the 9 verses a losing passage kept (skel .50–.64, 8–25 s) were
dropped (`tools/drop_losers.py`); of the real items 98.6% have skel ≥ .6, so a .6 floor for the new voices would
cost little — not changed yet (it would move every voice).
**Hacham Sion Levy's Esther gave nothing:** the phone ear found perakim 1–7 in order but at mean unit probability
.37–.43 (a good reader: .7+), 8–10 not at all, and the cutter kept 0 pesukim, in the cloud and on the Mac alike — an old
recording the ears cannot follow (or read with something besides the text). Left for now.

**nv5 — nv4 plus the haftarot reader** (`voices/lt/chain_nv5.sh`; 7,339 pesukim of new voices, 6,390 in training;
the same recipe): on the readers it never heard, Faraj's correct reading 50 → 48 words with a vowel note (of 1,300),
the planted "o for u" told 96.7 → 97.8% (other words 4.2% both), Shmuelof 2 → 1 (of 216); Rabbi Alouf's 60 held-out
pesukim: vowel notes (A) 4 → 5 in ~1,033 vowels, a wrong word caught 44 → 45 of 60, every other mark the same;
held-out Alouf at head level 27 words flagged both. Every never-heard measure moves the right way, each by a word or
two — not worth an update on its own: it ships with batch 2's readers (Tawil's books, Ben Haim's Shir HaShirim and
Esther, Zami's Torah), as one update, with LearnTefillah credited.


**Batch 2, cut in the cloud (Nov 5):** Rabbi Tawil's six books 1,248 pesukim (97% kept), Ben Haim's Shir HaShirim
114, Zami's Torah 575 from 50 of his 80 aliyot (about half his pesukim pass the cutter, but the ones that pass line up
best of every new reader: skel median .84 against .69–.75). The cutting job was stopped by the 2-hour limit on one
background job before Zami's last 30 aliyot and Ben Haim's Esther (~500 pesukim); it was not restarted. Long trainings
now run as planned parts that each end inside that limit (`HEAD_STOP_AFTER=k`, then the same command with
`HEAD_RESUME=1`; `voices/lt/nv6_train.sh`, `nv6_exams.sh`).

**nv6 = nv5 + those 1,937 pesukim** (nv5's recipe and starting point; 9,276 new-voice pesukim, 8,008 in training):

| | nv4 (= v5.4, live) | nv5 | nv6 |
|---|---|---|---|
| Faraj, never heard, correct reading: words with a vowel note (of 1,300) | 50 | 48 | 53 |
| Faraj, planted "o for u": told / other words noted | 96.7% / 4.2% | 97.8% / 4.2% | 98.3% / 4.6% |
| Shmuelof, never heard (216 words): words with a note | 2 | 1 | 4 |
| Rabbi Alouf, 60 held-out pesukim: vowel notes (A) in ~1,033 vowels | 4 | 5 | 6 |
| … a wrong word caught / not sure / passed (of 60) | 44 / 12 / 4 | 45 / 12 / 3 | 44 / 13 / 3 |
| held-out Alouf at head level, words flagged (of 1,978) | 27 | 27 | 30 |

Every difference is a few words — inside the noise of exams this size — but nothing is better and the false notes on
readers it never heard go the wrong way. **Not shipped; v5.4 stays.** Adding more readers of the same kind has stopped
paying: +17 voices helped (§34), +23 helped again, +1 (the haftarot) a word or two, +3 (batch 2) a few words worse.
nv5 alone is not worth an update either. What would move the vowel ear now is not more of the same readers but exams
big enough to see a difference of a few words (Faraj's 1,300 words and Shmuelof's 216 cannot), and cleaner data
(a skel floor for the new voices; §36's 98.6% ≥ .6 for the haftarot, but 15–97% below .6 for some archive readers).

## 37. IqraEval's throats for the letter head (v8): no gain where it counts (Nov 5)

**Data** (`tools/extract_iq.py`; IqraEval's Iqra_train, CC BY-NC 4.0, allowed for this free checker by its authors):
shard 0's 2,462 clips → 1,723 kept: 623 recited verses and 900 read sentences with ع or ح (each with as many E/H in
its phoneme transcript as ع/ح in its writing; 20 disagreed), 200 sentences with neither; Arabic mapped letter by letter
onto Hebrew (ع→ע, ح→ח, خ→כ …; al- before a sun letter assimilated, its alef dropped inside a sentence; ظ sentences
dropped). Lined up on the Arabic ear: skel median .91; the Arabic ear itself heard 90% of the ع and all ح as such.
1,670 clips (2.0 h) in training at weight 1, every tenth clip held out. **v8** = v7's recipe + these (warm from v5eg,
Israeli and Egyptian ×1, Alouf ×2, LR 3e-4, 3 epochs; two planned jobs, `voices/iq/v8_train.sh`).

| head level | v7 (live) | v8 |
|---|---|---|
| held-out hazzan lines: LER / ע→ע / א→ע / כ→ח | 26% / 92% / 10% / 9% | 27% / 92% / 9% / 11% |
| held-out Alouf: LER / ע→ע | 6% / 98% | 7% / 99% |
| Israeli read speech: LER / ע→ע (they say it plain: false throat) | 32% / 4% | 33% / 5% |
| **Egyptian Arabic, unseen speakers: ע→ע** | **78%** | **78%** |
| held-out IqraEval, read: LER / ע→ע / ח→ח | 27% / 75% / 92% | 12% / 92% / 96% |
| held-out IqraEval, recited: LER / ע→ע / ח→ח | 31% / 74% / 85% | 16% / 87% / 91% |
| 16 Hebrew readers the letter head never trained on (1,418 ע, 942 ח): ע→ע / ח→ח / א→ע / כ→ח | 91.2% / 98.5% / 3.8% / 3.6% | 91.0% / 98.3% / 3.3% / 4.1% |

v8 learned IqraEval's own clips (held out by clip, not by speaker: the same reciters and Common Voice speakers recur,
so that column is in-distribution) and nothing else moved: unseen Egyptian throats 78% → 78%, the Hebrew readers it
never heard the same to a tenth of a point, the Israelis' false throat 4% → 5%. **Not shipped; v7 stays.** The 22% of
unseen Egyptian ع heard as א is not for lack of Arabic throat data. Faraj (never heard) already gets ע 98% and ח 98%
"throat" from the full checker, Rabbi Alouf ע 90%. What would teach the head more is Hebrew read by the people who
will use the checker (a community student reading with a real ע), not more Arabic.

## 38. Faraj's "eh" heard as "ee": the note now needs no trace of eh (v5.5, Nov 6)

**Where the false notes come from** (`tools/false_notes.py`): on Faraj Samra's correct reading (v5.4, 150 takes),
67 of the 96 false vowel-note slots are one note, "ee where the page says eh" (a tsere or segol heard as hiriq):
יִשְׂרָאֵל as "yisra-il", בְּנֵי, הַנֹּתֵן, צֶדֶק … The other readers each have their own (Ben Haim oo→oh and oh→ah,
Tawil oo→oh and ee→ah) with only a few e→i. David listened to four of Faraj's (a page with each word and its pasuk):
a clear eh. The ear mishears this voice.

**A real ee where the page says eh** (`exam_voice.py PLANT=IE`: the page's hiriq written tsere, the Name kept, so
Faraj's own ee is read where the page now says eh; 80 takes, no hazzan): 287 planted words. The ear's share for ee
is 1.000 in both kinds of note; what tells them apart is the eh left in the vowel: a real ee has none (0.000 at the
90th percentile), the misheard eh keeps a trace (median 1.6%, 75th percentile 8%) (`tools/ei_rules.py`).

| keep "ee where the page says eh" when … | Faraj correct: words with a false note (of 1,300) | a real ee told (of 287) | planted o→u told (of 181) |
|---|---|---|---|
| always (v5.4) | 50 | 96.5% | 96.7% |
| the ear's share for ee ≥ .99 | 27 | 95.1% | 96.7% |
| … ≥ .999 | 23 | 90.2% | 96.7% |
| a long ee (mass ≥ 1.5) | 27 | 74.2% | 96.7% |
| **eh at most 0.5% of the vowel (v5.5)** | **25** | **96.5%** | **96.7%** |
| never | 15 | 2.1% | 96.7% |

With v5.5 also: the other words noted around the plants 22 → 11–12, Rabbi Tawil 22 → 19, Ben Haim 27 → 25, Shmuelof
2 → 2 (the raw exams replayed through `vowels.vowel_notes`, the server's own function). David chose "only when very
sure"; sure had to mean "heard no eh", because the ear's own certainty was 99% on three of the four words he heard as
a clear eh. What it may cost: the real ee in this test is Faraj's hiriq, a clean ee; a student's ee for tsere said
half-way may now go untold.

**Through the server** (v5.5 on the dev server, the shipped heads, `exam_samra_v55*.json`): Faraj's correct reading
50 → **25** words with a vowel note of 1,300 (e→i slots 67 → 18; every word mark the same: 1,268 ok, 6 red, 18 not
sure); the planted real ee 277/287 told before and after, the other words noted around them 22 → 11. **v5.5.**

## 39. Bigger tests (Nov 6–7): every pasuk of Faraj Samra, planted mistakes, a skipped word, the student's own voice, a phone in a room — v5.6

**Why.** The numbers so far came from 80–150 takes per reader: a false-note share of 1.9% could be anything from 1%
to 3%. This round runs every usable pasuk of a voice the checker never heard — Hazzan Faraj Samra's Tehillim, 1,683
takes (13,498 words) — through the dev server (v5.5, the shipped heads, `exam_voice.py RAW=1`, `big/exam.sh`), in
parts that each end inside two hours. Ranges are 95% Wilson intervals. The rules are tuned on perakim 1–55 and checked
on 56–150, which no rule here was fitted to; Shmuelof's Tehillim is a second held-out voice.

**Faraj's correct reading (v5.5)**

| | Tehillim 1–55 (tuned on) | 56–150 (held out) |
|---|---|---|
| takes / clean | 852 / 800 | 831 / 752 |
| words with a vowel note (all false) | 198 of 7,012 = 2.8% (2.5–3.2) | 170 of 6,486 = 2.6% (2.3–3.0) |
| v5.4 on the same takes (replayed) | 4.4% | 4.6% (4.1–5.1) |
| right words red | 23 (0.3%) | 27 (0.4%) |
| ע throat / unsure / plain | 95% / 5% / 0.2% | 95% / 4% / 0.4% |
| ח throat / unsure / plain | 98% / 2% / 0.1% | 98% / 2% / 0 |

The replay of the server's notes from the raw slots (`big/rules.py`) matches the server on every take (0 of 1,683
differ), so rule variants below are measured on exactly what the page would show. The small tests were optimistic:
§38's 1.9% is 2.6–2.8% on the whole book. The kinds: e→i 41% of the false slots (155 + 145), a→e 15%, o→u 12%,
i→e 8%, e→a 6%.

**The furtive patah (v5.6 candidate).** The parser puts a furtive patah (רוּחַ, לַמְנַצֵּחַ, בֹּטֵחַ) before its own
consonant, and the ear's template has a vowel slot only after each letter, so the "ah" said before the final ח/ע/הּ
lands in the slot of the vowel before it while the expected patah waits in the empty slot after the last letter: a
false "you said ah where the page says eh" on לַמְנַצֵּחַ, which opens more than fifty perakim. `vowels.expected_vowels`
now expects it in the slot after the letter before it. 1–55: 13 of 198 false notes go, none added; 56–150: 11 of 170
go, 1 added (בֹּטֵחַ 135:18). The dense i-for-e plant: other words noted 102 → 88; one planted word stops being told,
לַשְׁמִעַ 26:7, whose old note said "ah where the page says eh" — the artifact itself, not an i heard.

**One planted mistake per pasuk** (`PLANT_ONE=1`, 500 takes each, all of Tehillim, no hazzan): a student rarely
misreads more than a word, and a mistake planted on every word looks like the reader's own way of speaking to any rule
that weighs the whole take. Each kind is the exact counterpart of one kind of false note (`PLANT=EI`: the page's e
written i, so Faraj's correct e is "e where the page says i"; `EA` e written a; `UO` u written o; `OU` o written u;
`IE` i written e).

| a real mistake, one word per pasuk | Faraj: told, v5.5 (clean takes) | v5.6 | Shmuelof: told, v5.5 (clean) | v5.6 |
|---|---|---|---|---|
| i for e | 88.1% of 478 (94.8%) | the same | 86.0% of 406 (94.6%) | the same |
| e for i | 78.1% of 475 (84.5%) | 76.8% (83.1%)* | 80.2% of 400 (89.4%) | 78.8% (87.7%)* |
| e for a | 83.8% of 463 (90.7%) | the same | 79.7% of 379 (88.6%) | the same |
| u for o | 92.7% of 313 (99.0%) | the same | 90.6% of 267 (99.6%) | the same |
| o for u | 89.3% of 449 (96.9%) | 89.1% (96.6%)* | 89.0% of 382 (98.3%) | the same |
| other words noted around them | 2.6–3.3% | 2.3–2.9% | 1.2–1.4% | 0.7–0.8% |

\* the words the fix stops telling were told only by the artifact: Faraj's לַמְנַצִּחַ ×5 and שֹׁמִעַ, Shmuelof's לַמְנַצִּחַ ×6
("you said ah where the page says ee"), Faraj's יָשֻׁחַ ("ah where the page says oo") — the ear heard the furtive "a" in the slot, never the planted
vowel. Nothing real is lost on any test (the dense plants too: i for e 1,282 → 1,281 of 1,450, o for u 1,021 → 1,017 of
1,138, every one of the five a furtive word whose old note was "ah"). On unclean takes (7%) no vowel note is given at
all, by design. What these show besides: **the vowel right before a furtive patah is not checked at all** — in כֹּחַ,
בְּכֹחַ, יָשֹׁחַ, בִּפְרֹחַ the ear's one slot after that letter holds the furtive's "a" and never Faraj's "o" (a second slot
before a final ח / ע would be needed; not tried).

What the ear does on the mistakes it misses (clean takes, the planted vowels): e for i — 27 heard as i (the ear's own
e→i on this voice agrees with the planted page), 29 with no vowel slot placed at that letter, 13 unclear; e for a —
18 no slot, 16 unclear, 7 heard a; i for e — 12 no slot. A template that requires a slot where the nikud has a full
vowel might recover the "no slot" ones (a third to a half of the misses), at an unmeasured cost in false notes. Not
tried, because of where the missing slots are (`big/coverage.py`, his correct reading 56–150, clean takes, every
vowel the nikud expects): the ear places a slot for 98–99.7% of his a, i, o, u, but for only 93.9% of his e — and on
5.2 of those 6.1% Rabbi Alouf's path on the same pasuk has one. It is his eh again, the one the ear also hears as
ee: the head gives it too little vowel mass to place a slot, so a slot forced there would mostly hold too little to
judge, or an ee.

**Rules tried against these, and turned down** (each replayed from the raw slots on the same takes; `big/compare.py`,
`big/table.py`; false = Faraj's correct words with a vowel note; told = the planted mistakes, one per pasuk):

| rule (on top of the furtive fix) | Faraj 1–55 false | 56–150 false | i for e | e for i | e for a | u for o | o for u |
|---|---|---|---|---|---|---|---|
| v5.5 | 2.82% | 2.62% | 88.1% | 78.1% | 83.8% | 92.7% | 89.3% |
| **v5.6: the furtive patah** | **2.64%** | **2.47%** | **88.1%** | **76.8%** | **83.8%** | **92.7%** | **89.1%** |
| per-take calibration: drop "ee for eh" when ≥ 50% of the take's other eh (3+, other words) were heard ee | 2.48% | 2.39% | 86.6% | | | | |
| … ≥ 25%, 2+ | 2.14% | 2.20% | 75.3% | | | | |
| drop "ee for eh" altogether | 1.50% | 1.39% | 1.7% | | | | |
| drop a→e, i→e on unstressed vowels | 1.94% | 1.97% | | 54.9% | 57.9% | | |
| … only in a closed unstressed syllable | 2.07% | 2.02% | | 69.5% | 75.2% | | |
| drop u→o right after ע / ח (a throat letter lowers the vowel) | 2.61% | 2.37% | | | | | 84.4% |
| … and i→e | 2.57% | 2.33% | | 72.0% | | | 84.4% |

(empty cells: as v5.6.) Every rule that removes false notes removes real catches of the same kind at about the same
rate or worse; none is a trade worth making without knowing how often students make each mistake.

The calibration cannot tell the ear's steady mishearing of a voice from a reader's steady mistake: Faraj's own eh is
heard ee often enough (6.7% of his eh's) that a real ee planted among them is excused too. The e→i notes have no
context that holds them: per opportunity they run 0.5–8% after every letter (highest after ו, י, ק, ע), the same
in closed and open syllables, before a mater yod or not; and of all 345 words with a note, 325 are noted against
the hazzan too (Rabbi Alouf's eh is heard eh, Faraj's ee) — it is this voice, not a rule.

**Faraj's kamats katan.** Of his 12 "ah where the page says oh", 9 are a kamats katan that he says "a" and Rabbi
Alouf "o" (the ear sure of both): before a hataf kamats he says a 7 times in 15 (אׇהֳלֵי, פׇּעֳלֶךָ, צׇהֳרָיִם, בׇּאֳנִיּוֹת…),
with a meteg 3 in 18 (שׇׁמְרֵנִי, רׇדְפִי, מִיׇּרְדִי), before a plain shva 3 in 98 (שׇׁפְטֵנִי, שׇׁמְרָה, יִתׇּצְךָ), elsewhere
(כׇּל, חׇכְמָה) 1 in 221. Rabbi Alouf says o in all but one or two of each. A reading tradition, not the ear — a
question for David.

**A skipped word** (`exam_voice.py PLANT=SKIP`: one word of two letters or more cut out of the take's audio at its
aligned span, a 10 ms crossfade; the page and Rabbi Alouf unchanged; 500 takes): the take is clean 78% of the time
(the cut itself makes it less so). On clean takes the skipped word is red 78%, "not sure" 15%, passed 7% (strict:
red 93%); on the rest red 42%, not sure 52%, passed 6%. What it misses is the short words: a cut under 0.2 s passed
44% (and the aligner's span may leave part of such a word in), 0.2–0.4 s 11%, longer 1%. Rabbi Alouf's own voice
(his 60 held-out pesukim, replayed): 56 of 59 red, 3 not sure. Other words red around the cut 0.37%; the replay of the page's word rule from the stored inputs matches
the server on all 500 takes (`big/drops.py`). Shmuelof, the same test on all his 429 takes (`big/skipstats.py`):
clean 77%; on clean takes red 74%, "not sure" 18%, passed 8% (strict: red 92%); on the rest red 31%, not sure 67%,
passed 1%; a cut under 0.2 s passed 44% again, 0.4 s or longer 2%.

**Faraj's red words, and the drop bar (v5.6).** Of the 50 right words marked red in his 13,498, 47 were "dropped" (the
line fits better without the word by at least 10 nats, `rule.RULE['drop']`), short words mostly (כל, מן, שם, בם, כן,
אליך, the Name) at 10–29 nats; the other 3 the letter check. Re-run with their rule inputs kept (`samra_drops`, the
50 takes) and replayed (`big/dropsweep.py`, the server's own `rule.marks_of`, which reproduces every stored mark):

| drop bar (nats) | Faraj's right words red (of the 50) | a word cut out of his audio: red / not sure / passed (500) | Rabbi Alouf: skipped / swapped / replaced red | Israelis: right red / skipped red | archive |
|---|---|---|---|---|---|
| 10 (v5.5) | 50 | 350 / 114 / 35 | 56 of 59 / 55 of 58 / 44 of 60 | 16 / 37 of 80 | unchanged |
| 15 | 24 | 347 / 117 / 35 | 56 / 55 / 43 | 16 / 37 | unchanged |
| **20 (v5.6)** | **11** (25 now ok, 14 not sure) | **344 / 120 / 35** | **56 / 55 / 43** | **15 / 37** | **unchanged** |
| 25 | 8 | 344 / 120 / 35 | 56 / 55 / 43 | 14 / 37 | unchanged |

A skipped word that the bar no longer calls "dropped" is still caught by the letters (only 6 of 500 go from red to
"not sure"; none passes; on clean takes red 77.9% → 76.4%, strict 92.6% either way). On the second voice, run after
the bar was chosen: Shmuelof's skipped words 3 of 429 go from red to "not sure" (clean takes 73.9% → 72.9%, strict
91.8% either way), none passes; his right words red 2 → 1. On the exams committed with the code (`tools/rule_baseline.py`,
the CI's accuracy alarm, whose baseline was not updated with the change and failed every v56 push from ed1ee9c to
6120013 — updated now): no skipped, swapped or replaced word passes; five go from red to "not sure" — three of
Rabbi Alouf's 80 skipped words (`exam2`: the Name, באפו, בל, dropped by 11–14 nats), one Israeli swapped pair, one
replaced word (אשית, 11.1) — and the Israelis' right words red 64 → 62 (all 199), the archive's one "not sure" → ✓.
With the strict switch on, a "not sure" on a clean take is ✕, so there they are still caught. The skip-vs-swap guard reads the same bar but cannot move with it: a swap that could fire
has ≥ 8 nats, and the guard needs swap < 0.35 × drop, so a drop over 22.9 — above both bars. Changed in all three
copies (rule.py, index.html, embed.js; `t_parity` 547/547, `t_score` 20,000/20,000): **the site's copy of embed.js
needs copying again.**

**Shmuelof's Tehillim, the second voice never heard** (33 perakim, 429 takes, 3,416 words, Israeli reading; v5.5):
words with a vowel note 39 = 1.1% (0.8–1.6) → **29 = 0.8%** with the furtive fix (10 gone, none added: 7 of his 13
"ah where the page says eh" were it); right words red 2 → 1 with the drop bar at 20; what is left is mostly his holam
heard as u (11). His ע: throat 71%, unsure 27%, plain 2% — he says it as a glottal stop, as Israelis do, and the
checker says so; ח 94% throat.

**v5.6 through its own server** (the worktree's code on a dev server of its own, `/health` version 5.6, commit
955fac0, the shipped heads; `DK_SERVER_REPO=… DK_VERSION=5.6 big/exam.sh samra_v56B samra 56-150`), Faraj's correct
reading, against the v5.5 exam of the same 831 takes (`big/v56check.py`): the ear's slots the same on every take;
the vowel notes the furtive replay's on 828 takes — on the other 3, one more word each, a word v5.5 had called "not
heard" (red hides a vowel note) and v5.6 keeps (`big/v56why.py`); right words red 27 → 4 (17 now ✓, 6 "not sure");
13 words "not sure" → ✓ (a word over the old bar but under the new one that the letters had found, `rule.py`'s
"heard" guard — it made them "not sure", never red). On perakim 1–55 as well (`samra_v56A`, 852 takes, against
`samra_bigA`): the slots and the clean flag the same on every take, the vowel notes the furtive replay's on every
take (185 words), right words red 23 → 7 (8 now ✓, 8 "not sure"), 10 words "not sure" → ✓. The page tests through the same server and a demo site with
v5.6's embed.js: `t_rule`, `t_canthear`, `t_wrongline`, `t_noaudio`, `t_strict_ui`, `t_v5_ui` all as before (on
Tehillim 23:1 the swap of רעי and לא is missed by v5.5 and v5.6 alike — its drop 1.4, swap −7.6 —, the swap of
the first two words and the skipped לדוד are caught by both).

**The student's own voice, on the big tests** (§32–33's cal30: the shipped head + 30 of Faraj's pesukim from perakim
1–10, ×5, with 300 of Rabbi Alouf's, 6 epochs, 5 minutes on 2 cores; `voices/perek_to_manifest.py` into a manifest of
its own, `HEAD_MAN_EXTRA`, so no other run sees his voice). Judged on perakim 56–150 through the server
(`HEAD_FULL=… big/exam.sh`; the hazzan heard with the same head), against the shipped head on the very same takes,
under v5.6 as a whole on both (`big/cal56.py`: the furtive patah, and the marks replayed at the drop bar of 20 from
each take's stored rule inputs — a replay that gives the v5.6 server's own marks on 831 of 831 takes; the shipped
head's correct reading is the v5.6 server run itself):

| Faraj, perakim 56–150 | shipped head | calibrated on 30 of his pesukim | (words told by one only: shipped / calibrated) |
|---|---|---|---|
| his correct reading (831 takes): words with a vowel note | 163 of 6,486 = 2.5% (2.2–2.9) | **111 = 1.7% (1.4–2.1)** | 63 / 11 |
| … words noted i where the page says e (the largest kind) | 73 | 43 | |
| … e where the page says a / u where it says o | 26 / 23 | 12 / 15 | |
| right words red | 4 | 5 | |
| i for e told (220 planted) | 83.6% | 83.2% | 2 / 1 |
| e for i (220) | 72.3% | **76.4%** | 3 / 12 |
| e for a (211) | 77.7% | **80.1%** | 4 / 9 |
| u for o (158) | 88.6% | 88.0% | 1 / 0 |
| o for u (210) | 84.8% | **87.1%** | 0 / 5 |
| other words noted around the plants | 2.0–2.8% | 1.8–2.1% | |

(The shipped head's i-for-e takes were run again through v5.6, `samra_v56_oneie`: its first run kept no rule inputs.)

A third fewer false notes and every kind of real mistake told as often or more — the one lever in this round that
moves both at once, because it changes what the ear hears instead of what the rule shows: his eh is heard eh, so a
real ee where the page says eh still stands out, and a real eh where the page says ee stands out more. These planted
mistakes sit in the judged takes, not in the 30 (§33 is the other risk: a mistake inside the calibration pesukim is
learned unless safe3 relabels it). Not shipped: one head per student (10 MB), trained from his first clean takes.

**The same on Shmuelof** (30 of his pesukim from perakim 1–6, `big/queue.sh shm_man / shm_cal`; judged on his 369
takes from perek 7 on, v5.6 on both, `big/cal56.py`): his correct reading — words with a vowel note 24 of 2,915 =
0.8% (0.6–1.2) → 18 = 0.6% (0.4–1.0) (8 gone, 2 new; u for o 8 → 5, a for e 6 → 4), right words red 1 → 1.
The planted mistakes (one per pasuk, the same takes):

| Shmuelof, perakim 7–150 | shipped head | calibrated on 30 of his pesukim | (told by one only: shipped / calibrated) |
|---|---|---|---|
| i for e (347 planted) | 86.2% | **89.6%** | 0 / 12 |
| e for i (345) | 79.4% | 80.3% | 6 / 9 |
| e for a (326) | 79.8% | 79.8% | 5 / 5 |
| u for o (230) | 90.9% | 90.4% | 1 / 0 |
| o for u (328) | 89.6% | 89.6% | 2 / 2 |
| other words noted around the plants | 0.7–0.8% | 0.6–0.7% | |

On a voice the ear already hears well the gain is small — but nothing is lost: on both voices, every kind of real
mistake is told as often or more (the differences in either direction are within a handful of words), and the false
notes go down.

**How many pesukim the student reads first** (`big/queue.sh calhead10`: 10 of the same 30 — the seeded shuffle's
first ten — ×10, with the same 300 of Rabbi Alouf's, 6 epochs; about 1½ minutes of his reading, against 4½ for the
30; judged through the v5.6 server itself, `HEAD_FULL=… DK_SERVER_REPO=… big/exam.sh samra_cal10_B`, on the same takes):

| Faraj, perakim 56–150 | shipped head | 30 of his pesukim | 10 of his pesukim |
|---|---|---|---|
| his correct reading: words with a vowel note | 163 = 2.5% (2.2–2.9) | 111 = 1.7% (1.4–2.1) | 133 = 2.1% (1.7–2.4) |
| … i for e / e for a / u for o / o for u | 73 / 26 / 23 / 9 | 43 / 12 / 15 / 10 | 54 / 19 / 10 / 15 |
| right words red | 4 | 5 | 5 |
| i for e told (220 planted) | 83.6% | 83.2% | 82.3% |
| e for i (220) | 72.3% | 76.4% | 75.5% |
| e for a (211) | 77.7% | 80.1% | 80.6% |
| u for o (158) | 88.6% | 88.0% | 87.3% |
| o for u (210) | 84.8% | 87.1% | 87.6% |
| other words noted around the plants | 2.0–2.8% | 1.8–2.1% | 1.9–2.5% |

Ten pesukim bring the real catches up as far as thirty do (e for i, e for a, o for u: within a word or two of each
other), but take away only 30 of the 52 false notes that thirty take away, and they tilt the ear on his o and u —
"o where the page says u" on his correct reading 9 → 15, u for o told two fewer. Thirty pesukim (about 4½ minutes of
reading) is the length; ten would be a start, not the end.

**…and on the phone** (`samra_calphone`, `samra_calphone_oneei`: the head calibrated on his 30 recorded pesukim,
judged on the phone's version of the 234 takes, `DEGRADE=phone`): no gain. On the 140 takes clean in all four runs
(1,083 words of his correct reading; 130 planted e for i):

| | shipped head, as recorded | calibrated, as recorded | shipped head, on the phone | calibrated on his recordings, on the phone | calibrated on the phone, on the phone |
|---|---|---|---|---|---|
| his correct reading: words with a vowel note | 26 = 2.4% | 22 = 2.0% | 23 = 2.1% | 23 = 2.1% | 23 = 2.1% |
| planted e for i told | 84.6% | 87.7% | 88.5% | 84.6% | 89.2% |

The last column is the matched case — an enrollment made on the phone (`perek_to_manifest.py` with `DEGRADE=phone`
on the same perakim 1–10, 30 of those pesukim, calhead's recipe; `samra_calph30`, `samra_calph30_oneei`): it keeps
the catches the mismatched head loses, but on the phone no calibration takes a false note away on these 1,083
words (the phone's noise already blurs some of his eh / ee: 26 → 23 with no calibration at all). Small numbers;
what can be said is that the gain shown on his recordings is not shown on the phone.

**A phone in a room** (`exam_voice.py DEGRADE=phone`: a small room's early echoes, pink noise 20 dB under the
singing, Opus at 24 kbps; seeded by take; the hazzan's recording as it is; the shipped heads through the v5.6 server;
`big/phonecmp.py`, `big/throatcmp.py`, `big/cal56.py`), on the 234 takes of 56–150 that carry the planted e-for-i:

| Faraj, the same 234 takes | as recorded | on the phone |
|---|---|---|
| clean takes | 88.9% | **59.8%** |
| his correct reading: words with a vowel note / "not sure" / red | 2.6% / 2.3% / 2 | 1.2% / 7.0% / 2 |
| ע throat / unsure / plain | 94.7 / 4.9 / 0.4% | 92.3 / 7.4 / 0.4% |
| ח throat / unsure / plain | 99.4 / 0.6 / 0% | 93.0 / 6.3 / 0.6% |
| planted e for i told (220) | 72.3% | **52.3%** |
| planted o for u told (210, its own 234 takes) | 84.8% | **60.5%** |

The ear itself is not what fails: on the 140 takes clean both ways the planted e for i is told 84.6% as recorded and
88.5% on the phone, other words noted 1.9% and 1.7%. What fails is the clean bar — the letter head's median drops by
.08 (.80 → .73), 68 of the 208 clean takes go under .70 (36 of them to .65–.70, 24 to .60–.65), and a take under it
gets no vowel notes at all. The phone makes words "not sure", not red; ע and ח more often unsure, almost never plain.
On all 831 of his takes of 56–150 (`samra_phone_B`; the 234 above, which all hold an e, are harder): clean 90.5% →
66.5% (209 lost, 10 gained), the letter-head median .82 → .74, words "not sure" 2.0% → 6.4%, red 4 → 8, one take
"can't hear" (56:3, head .25), ע throat 95.3% → 92.5% and ח 98.0% → 94.5% (plain 4 → 1 and 0 → 1). Shmuelof
(`shmuelof_phone_big`, his 369 takes from perek 7): clean 90.2% → 52.6%, median .80 → .71, "not sure" 1.0% → 6.3%,
red 1 → 7 (five by the word logistic, pw ≥ .95, on clean takes; two dropped at 21.6 and 22.5 nats), ח throat
94.2% → 88.4%. His planted e for i (`shmuelof_phone_oneei`, 345): told 79.4% → 44.3%, other words red 3 → 9.

Which part of the phone does it (`DEGRADE=` one part at a time, `kbps=24`, `room`, `snr=20`, on the same 234 takes
read correctly, with the hazzan; `big/dgparts.py`):

| Faraj, 234 takes | clean takes | letter-head median | words "not sure" | ע / ח throat |
|---|---|---|---|---|
| as recorded | 88.9% | .801 | 2.3% | 94.7 / 99.4% |
| Opus at 24 kbps alone | 90.2% | .804 | 2.3% | 95.1 / 98.7% |
| the room's echoes alone | 85.0% | .778 | 3.2% | 93.3 / 98.1% |
| pink noise 20 dB under alone | 73.5% | .756 | 4.5% | 93.7 / 94.9% |
| all three (the phone) | 59.8% | .726 | 7.0% | 92.3 / 93.0% |
| all three, Opus at 64 kbps | 58.5% | .728 | 6.9% | 94.0 / 96.2% |
| all three, the noise 10 dB under (`noisy`) | 22.2% | .613 | 26.3% | 88.4 / 81.0% |

The codec costs nothing, alone or with the rest; the noise is most of it and the room the rest, about adding up.
With the noise 10 dB under (`DEGRADE=noisy`, a television in the room) the planted e for i is told 18% (72% as
recorded); his correct reading: "not sure" 26%, red 9 words of 1,862 (0.5%), ע / ח never plain: the checker gives
way to "not sure", as it should, but it no longer checks. What
a student can do is a quiet room and the phone near the mouth; what the page could do is measure the take's noise
floor and say so before it says "unclear" (not built).

What the page actually sends: Chromium 141 (headless, a fake microphone), with the page's own `getUserMedia` and
`MediaRecorder` options, records `audio/mp4;codecs=opus` at 128 kbps (`audioBitsPerSecond` at start; ~113 measured) —
far above the 24 kbps here. Safari (an iPhone) not measured.

**The clean bar** (`big/cleanbar.py`: the clean test replayed from the stored rule inputs and vowel slots under v5.6;
the replay at .70 gives the server's marks and clean flag on 831 of 831 takes). A take whose letter-head median is
under .70 gets no vowel notes (nor the clean kind of word call, nor the strict check); the bar was set for the
whole-line evidence (Rabbi Alouf's lines .93, the archive's .31), and the vowel notes were put behind it when the
archive's hazzanim with instruments drew 117 notes on 528 right words (§25). On good recordings
it is now the largest single loss of real catches: 7–10% of Faraj's and Shmuelof's takes are under it, and their
planted mistakes go untold there. Replayed lower for the vowel notes alone (every word mark as v5.6):

| | v5.6 (.70) | vowel notes from .62 | … and the line gap ≤ .17 |
|---|---|---|---|
| Faraj, correct, 56–150 (831): words with a vowel note | 163 = 2.5% | 178 = 2.7% | 175 = 2.7% |
| Faraj planted, all of Tehillim: e for i / e for a / u for o / o for u | 76.8 / 83.8 / 92.7 / 89.1% | 81.9 / 89.0 / 97.4 / 94.0% | 81.3 / 88.3 / 97.1 / 93.3% |
| … i for e (234 takes, v5.6 run) | 83.6% | 91.4% | 90.0% |
| … other words noted | 2.4–2.9% | 2.6–3.1% | 2.6–3.1% |
| Shmuelof, correct (429): words with a vowel note | 29 = 0.8% | 31 | 31 |
| … planted e for i / o for u | 78.8 / 89.0% | 86.8 / 97.1% | 86.5 / 96.9% |
| Faraj on the phone (234): e for i / o for u told | 52.3 / 60.5% | 72.7 / 88.1% | 68.6 / 82.4% |
| … other words noted | 1.0 / 1.2% | 1.3 / 1.8% | 1.3 / 1.6% |
| Faraj on the phone, all 831 of 56–150, read correctly: clean takes / words with a vowel note | 66.5% / 1.5% | 88.7% / 2.0% | 84.2% / 1.9% |
| Shmuelof on the phone (369, read correctly): words with a vowel note | 18 = 0.6% | 36 = 1.2% | 35 = 1.2% |
| Shmuelof on the phone, planted e for i (345; run after .62 and .17 were chosen): told / other words noted | 44.3% / 0.7% | 71.9% / 1.2% | 68.4% / 1.1% |
| Daya's Tehillim (75 takes, a poor recording: 11 clean, head median .61; through v5.6 today, `daya_v56`): words with a note | 7 = 1.2% | 26 = 4.6% | 10 = 1.8% |
| … the same with v5.2's ear (`daya_raw`, Nov 1) | 9 = 1.6% | 31 = 5.5% | 12 = 2.1% |
| Ben Haim / Tawil (150 each, v5.2's ear) | 24 / 19 | 29 / 20 | 29 / 20 |

The line gap is what keeps Daya out: the written line explains his audio poorly (gap median .23, against .12 for
Faraj on the phone and .07 for Shmuelof). Moving the bar for the word marks too was not pursued: at .65 a cut word
would be red 74% instead of 69% (Shmuelof 71% instead of 63%), but right words red around the cuts 12 → 18, and at
.62 Daya's right words red 2 → 9.
**Not built.** .62 and .17 were read off these same exams, and the poor-recording side rests on one voice. The real
question is where a student's phone takes sit: David's own (Nov 1, Voice Memos, through v5.6 today) — his 23:1 takes
clean (head .81–.87, gap .03–.04), his 23:2 takes not (.56 and .54, gap .23 and .17), out of this rule's reach too;
forced clean, the one with his two mistakes would tell menohot (and a doubtful "eh" on על).

**A reader the ear never heard, on all his pesukim** — Abe Zami's Torah, 1,147 pesukim, 15,302 words: his archive
recordings of Bereshit to Lekh Lekha (`zami_<parasha>.mp3`, in nv4's training and since) and batch 2's aliyot (nine
other parashiyot, in nv6's only). noZami = nv6's recipe and data with every one of his pesukim left out
(`big/queue.sh train noZami`: 5 epochs from the Alouf-only head, 36 + 21 minutes in two planned parts); each head's
own vowel-ear exam (`train_head2.py`, the live rule A against the nikud, i→e and o→u planted on every word it can),
split by recording (`HEAD_NV_SPLIT=zami`, `big/queue.sh zsplit`):

| Abe Zami, words with a vowel note on his correct reading | archive Torah (7,545 words) | batch 2's aliyot (7,757) |
|---|---|---|
| noZami — never heard him | 53 = 0.70% | 93 = 1.20% |
| noZamiSkel — the same, new voices' pesukim under skel .6 left out (§36's floor; 10,324 items, not 11,193) | 55 = 0.73% | 79 = 1.02% |
| nv5 — heard the archive Torah (90% of it in training) | 15 = 0.20% | 56 = 0.72% |
| nv4 (v5.4, live) — the same | 17 = 0.23% | 62 = 0.80% |
| nv6 — heard both (90% of each in training) | 11 = 0.15% | 19 = 0.24% |
| planted i for e told: noZami / noZamiSkel / nv5 / nv4 / nv6 | 94.3 / 94.3 / 95.9 / 95.7 / 96.3% | 94.7 / 94.8 / 95.2 / 94.8 / 96.6% |
| planted o for u told | 94.9 / 94.8 / 95.2 / 95.2 / 95.4% | 98.2 / 98.3 / 98.3 / 98.2 / 98.7% |

On the aliyot, which noZami, nv4 and nv5 all never trained on: having heard his other recordings gives 0.72–0.80%
against 1.02–1.20% for never having heard him — a fifth to two-fifths fewer false notes, the planted mistakes told as
often (within a point). (noZami's data also has batch 2's other readers, which §36 found worth a few words the wrong
way on readers never heard, so part of the gap may be theirs.) The lower numbers on pesukim a head trained on are
memory, not a test. What 23 other readers give a new one is a false note on about 1% of his words; what moves it is
hearing him — the same lesson as the calibration above, from the other side.

On the other readers' held-out perakim noZami is close to nv6 (they share the draw; the head's own words flagged:
Rabbi Alouf 30 / 31 of 1,978, Tawil 38 / 33, the haftarot 54 / 53 — Ben Haim the widest, 38 / 57 of 1,445).
Against nv4 those numbers cannot be compared: `train_head2.py` draws the held-out perakim afresh whenever the
manifest grows, so most of today's were in nv4's training (it looks better on Dwek, Sardar, Daya for that reason;
the Zami split above is not touched by it: no head but nv6 trained on the aliyot).

**What it means.**
- **v5.6** (the furtive patah, the drop bar at 20) is the same through its own server as in the replays on all 1,683
  of Faraj's takes, and every page test passes: ready to merge on David's word. The site's copy of embed.js needs
  copying again.
- **The vowel rule is where it should be for now.** Every rule tried that takes false notes away takes real catches
  away at the same rate or worse; which trade is right depends on how often students make each mistake, which no
  recording here can say.
- **What moves both at once is the ear hearing the student**: 30 of his pesukim (4½ minutes) take a third of Faraj's
  false notes away and a quarter of Shmuelof's, with every kind of real mistake told as often or more; 10 pesukim a
  little over half of it. A product, not a rule: an enrollment, a head per student (10 MB, 5 minutes on 2 cores),
  safe3 against learning a mistake he makes every time (§33). Not built, and shown on recordings only: on the phone
  no calibration, on his recordings or on the phone, took a false note away (1,083 words). Zami says the
  same from the other side: a head that never heard a reader gives him about 1% false notes whatever the other 23
  readers in it; one that heard his other recordings, a fifth to two-fifths fewer.
- **A phone in a room takes the vowel check away, not its accuracy**: a third of Faraj's takes and half of
  Shmuelof's fall under the clean bar (the noise most, the room the rest, the codec nothing); with the noise 10 dB
  under, four in five. The bar replayed lower for the vowel notes alone, with a gap condition, brings most of it back
  at a small cost on these voices. Held for real student phone takes — David's own 23:2 takes sit under even that.
- Open: Faraj's kamats katan (a reading tradition — David's call); the vowel right before a furtive patah is never
  checked; a skipped word under 0.2 s passes 44% of the time.

## 40. v5.7: the vowel check on the phone, a too-noisy line, the student's own vowel ear (Nov 8)

David (Nov 8): "All three build all of them" — the three things §39 ended on, built on branch `v57` and run end to
end through v5.7's own dev server before any merge.

**1. The vowel notes on a phone take** (`rule.vclean_of`; `vcleanOf` in index.html and embed.js). A take gets its
vowel notes when it is clean (the letter head's median ≥ .70, as before) or when the head hears it fairly well
(median ≥ .62), the written line explains its audio closely (line gap ≤ .17) **and the line has nikud**. Everything
else keeps the .70 bar: the word marks, the "dropped" / "swapped" calls of the clean kind, strict, the shva notes.
The three copies agree on every take of the committed exams (`t_parity`, 1,737 lines, a line without nikud one time
in four) and on 20,000 synthetic edge cases with the head at .61/.62/.63 and the gap at .16/.17/.18 (`fuzz3`).
- Why nikud only: .62 and .17 were measured on Tehillim (§39's table), where the nikud cross-checks the hazzan's notes.
  On a pizmon there is only the hazzan: the archive's accompanied takes on the v5.7 code (`exam_archive57.py`, 226
  takes, other hazzanim against one) — the lower bar would open 9 of the 98 right takes, with notes on 7 of their 54
  words (the clean ones: 12 of 86), and the archive holds no vowel mistakes to catch. Not measured → not opened.
- With the noise 10 dB under (Faraj, 234 takes, replayed): vowels checked on 22% → 41% of the takes, a planted e for i
  told 18% → 35%, other words noted 0.4% → 0.9% (on his correct takes 0.3% → 0.9%) — under his rate as recorded
  (2.5%). One case seen on the page: Rabbi Alouf's own 23:1 with that noise opens at .648 and draws a false "ah where
  the hazzan sings eh" on אחסר.
- Through the v5.7 server (`v57_phone`, `v57_phone_ei`: Faraj's 234 takes of the e-for-i list through the simulated
  phone, the same seeds as v5.6's `samra_phone_B` / `samra_phone_oneei`): the vowel gate, the words noted and every word
  mark exactly as the replay, on 234 of 234 takes of each. Vowels checked on 59.8% → 81.2% of the takes; his
  correct reading's words with a vowel note 23 → 29 of 1,862 (1.2% → 1.6%); the planted e for i told 115 → 151 of 220 (52.3% → 68.6%), the other words noted 1.0% → 1.3%.

**2. A too-noisy line.** The server measures each take's noise (`app.snr_of`: 20 ms frames, the 95th percentile of
their level minus the 10th — the singing over the floor between the words, in dB). Faraj's 234 takes: as recorded,
median 36 dB (26 under 26 dB); in a room, 35; through the simulated phone (room, pink noise 20 dB under, Opus 24
kbps), 24 (227 under 26); with the noise 10 dB under, 15 (all). Under 26 dB **on a take that lost its vowel check (or
its words)**, the page and the embed say: "There is background noise in this recording, so your vowels were not
checked this time. Try a quieter spot, with the phone close to your mouth." (when the words were not made out, which
the page already says above it, without the middle clause). Never on a take with no speech. `t_noisy_ui`: Rabbi
Alouf's 23:1 as recorded (31 dB), through the phone (22 dB, clean), with the noise 10 dB under (15 dB: its vowel check kept at .648) — no line;
5 dB under (10 dB, head .57) — the line, and no vowel notes; the page and the server agree on each. Through the
server, the 234 phone takes: the line on 43 — 43 of the 44 that kept no vowel check (the 44th at 26.2 dB); noise
estimate median 24.1 dB, as measured offline. As recorded (`v57_stu`): the line on 1 of the 11 takes without a vowel
check (19.7 dB; the other ten 27.7–39.9 dB: not noise, and no line).

**3. The student's own vowel ear** (`student.py`; the lab page's "Learn my voice"; the embed does not have it). His
choice, off by default. While it is on, each check goes with an id of his own (kept in his browser); the server keeps
a take as a training item when it is clean, every word is right (a word too short to judge, like יה or הוא, does
not keep it out: 44 of Faraj's 660 clear right takes have one), and the line has nikud — its Arabic layer-12
features as int8 with a scale per frame (about 400 KB) and the shipped head's vowel slots. At 30 kept (at most 40)
he can ask for his head: safe3 (§33) relabels a confusion that is his usual way of saying a vowel (at least half of
its clearly heard slots) to what the shipped head hears, so that it is not learned and the page keeps telling him;
then 6 epochs from the shipped head on his takes ×5 with 300 of Rabbi Alouf's pesukim to anchor it (LR 3e-4, AdamW,
OneCycle, batch 12) — the recipe of §39's cal30. One training at a time on a server, in a thread; Rabbi Alouf's
anchor pesukim are made once per server from its own Tehillim audio (12 minutes on two cores, 117 MB). His later takes are heard with his
head (the hazzan's line keeps the shipped head). He can switch it off and on, or have everything kept for him
forgotten — at any stage, with a second tap. The panel says when the server does not keep it past a restart (no
/data, not the Mac's kept disk), why a training did not start, and when the server is full: one server keeps at most
100 voices (/check is open to anyone; a new id stops there) — a voice is about 27 MB (its 40 takes' features 16, its
head 10.5), the anchor 117 MB once. Endpoints: `GET /student?id=`, `POST /student/train`,
`POST /student/use?on=`, `POST /student/forget`; `/check` takes `student=<id>` and `enroll=1`.
Through the server, Faraj (`faraj_test_0001`; scratch `v57test/run57.sh`, `drive57.sh`): 60 of his pesukim of perakim 1–10 checked
with learning on (`v57_enroll`): 55 clear, 40 kept (the cap). His head made in 14 minutes on the dev server's two
cores, 12 of them Rabbi Alouf's anchor (made once per server; a second student's takes about 3). It learned two sometimes-confusions (his
eh heard as ee in 8 of 91 clear slots, ah as eh in 2 of 271) and left none out. Then his 234 takes of the e-for-i
list (perakim 56–150, never enrolled), heard with it, against the shipped head on the same takes:

| Faraj as recorded, 234 takes | v5.6 | v5.7, the shipped head | v5.7, his own head |
|---|---|---|---|
| correct: words with a vowel note | 48 = 2.6% | 53 = 2.8% | **33 = 1.8%** |
| planted e for i: told | 72.3% | 77.7% | **83.6%** |
| … other words noted | 2.2% | 2.4% | **1.6%** |

(v5.6 and the shipped head's column: the clean-bar replay of the v5.6 server runs `samra_v56B`, `samra_oneei`, at
.70 and at .62/.17; his column: the v5.7 server, `v57_stu`, `v57_stu_ei`.) A third fewer false notes and six points
more of the planted mistake told — the offline cal30 head (30 other pesukim, §39) gave 2.0% on the same takes. His
head also moved the word marks a little, through each word's vskel (an input of pw): 6 of the 234 takes, 5 words
"not sure" → ok and 1 ok → "not sure"; 7 of the planted ones. Skipped words were not tried with it, so the word marks
keep the shipped head's vskel: his head gives his vowel slots only (`app.analyse`, `flp_own`); the numbers above
are the same with that (the notes do not move, and the marks become v5.6's exactly — `v57_stu_fix`, 30 takes with those six among them,
through the fixed server: the marks v5.6's on 30 of 30, his vowel slots and notes as before on 30 of 30).
On the phone this gain was not shown (§39: calibrated on recordings or on his phone, judged on the phone, no false note
fewer on 1,083 words), and that is where students record. So it stays the student's choice, on the lab page only.

**Page tests** (the v5.7 dev server, the v5.7 demo site): `t_rule`, `t_canthear`, `t_wrongline` (each word for word
as v5.6's), `t_noaudio` (on perek 69, whose audio this server lacks), `t_strict_ui`, `t_v5_ui`, `t_shva_ui`,
`t_follow_ui` — all pass; the new `t_noisy_ui` and `t_learn_ui` pass, the second also with a made head (Faraj's)
switched off and on. CI (compile, parse, the three copies on 1,737 lines and 20,000 synthetic ones, the score, the
baseline) green on every push. The five recordings the page tests needed and the repo lacked (Rabbi Alouf's 23:1
with a word skipped and two swapped, his 23:2, a take of noise) are now in `tools/`; `t_strict_ui` also needs an
archive take (Shrem, pizmon 200 line 2) that stays out of the repo.

**What it means.**
- **v5.7 is ready to merge on David's word**: every word mark as v5.6's on every take tried through its server, the
  vowel notes as the replays, every page test passing. The site's copy of `embed.js` needs copying again (SITE_HANDOFF).
- **The phone**: the lower bar brings back half of the vowel check the simulated phone took away (94 takes without it
  → 44), for a quarter more false notes on a correct reader (1.2% → 1.6% of his words). Real students' phones are still not measured — David's own
  23:2 takes (Nov 1) sit under even this bar.
- **The noise line** says why the vowels were not checked where noise is the reason (43 of 44 on the phone; as
  recorded, 1 of 11, the one noisy take). Its 26 dB comes from simulated noise.
- **Learn my voice**: on recordings, a gain both ways (a third fewer false notes, six points more of the planted
  mistake told); on the phone none was shown (§39). It costs the server 14 minutes the first time (3 after) and 27 MB
  a voice; the embed does not offer it.
- Open: his head's effect on skipped words (until then the word marks do not use it); its gain on real phones; the
  lower bar on pizmonim (it needs vowel mistakes in accompanied takes to measure).

## 41. v5.8: two vowel rules from David's second listening test (Nov 8–9)

David listened to sixteen of Hazzan Faraj Samra's words that the checker noted though he reads right (the listening
page "Sixteen words from Faraj Samra") and answered each:
- **e heard as i** (10:11 לָנֶצַח, 47:3 הָאָרֶץ, 21:10 לְעֵת, 45:18 וָעֶד): all four "like the page" — with the first
  test, 8 of 8. The ear mishears his e; no rule tells these from a real "i for e" (88% told), so nothing changes for
  everyone. Learn my voice (§40) is the cure for his voice.
- **unstressed a heard as e** (31:5 אַתָּה, 27:3 אֲנִי, 31:4 תַּנְחֵנִי, 22:26 אֲשַׁלֵּם): all four "like the page".
- **i before a shva heard as e** (38:13 וּמִרְמוֹת, 35:22 תִּרְחַק, 2:11 עִבְדוּ: "quick, swallowed"; 46:1 לִבְנֵי:
  "what the checker heard").
- **kamats katan said a** (91:6 צׇהֳרָיִם, 90:16 פׇעֳלֶךָ, 16:1 שׇׁמְרֵנִי, 7:9 שׇׁפְטֵנִי): all four "both are right".

**What v5.8 does** (`vowels.py`: `vowel_context`, `keep_note`, `qq_letters`; on lines with nikud, against the page
and against the hazzan alike):
1. A kamats katan said "a" is not noted where David heard it right: before a hataf kamats, with a meteg, before a
   shva inside the word. Asked afterwards about כׇּל and the like: "Only 'kol'" — those stay noted.
2. "eh where the page says ah" and "eh where it says ee" on an **unstressed vowel in a closed syllable** only when
   the ear is very sure: its winner at least .99 of the slot's mass (`SURE_UNST`). The stress is read from the
   line's te'amim (the pages already send them); David chose this over dropping these notes outright.

**Measured** (the replay of every Faraj and Shmuelof exam, `big/table.py`, variants `furtive` → `furtive,qq` →
`furtive,qq,sure=0.99/AE+IE`, and `furtive,qq,unstc=AE+IE` for dropping outright):

| | v5.7 | kamats katan | + very sure (v5.8) | dropped outright |
|---|---|---|---|---|
| Faraj 1–55, words with a false note | 2.64% | 2.57% | **2.25%** | 2.00% |
| Faraj 56–150 | 2.47% | 2.41% | **2.16%** | 1.96% |
| Shmuelof | 0.85% | 0.82% | **0.79%** | 0.79% |
| Faraj: a real e for i told | 76.8% | 76.8% | **75.8%** | 69.5% |
| Faraj: e for a | 83.8% | 83.8% | **82.7%** | 75.2% |
| Shmuelof: e for i / e for a | 78.8 / 79.7% | same | **78.0 / 78.9%** | 66.5 / 64.9% |
| i for e, u for o, o for u (both) | | same | same (Faraj i for e 88.1 → 87.9%) | same |

Why .99 and not lower: the ear is as sure on most of these false notes as on the real ones (closed unstressed a→e:
false median m 1.00) — a lower bar takes nothing away. On the sixteen words: the four kamats katan accepted;
תַּנְחֵנִי (.91), אֲשַׁלֵּם (.86), תִּרְחַק (.75), עִבְדוּ (.88) no longer noted; לִבְנֵי (.99, the one he heard as the
checker did) gone too; אַתָּה and וּמִרְמוֹת stay (the ear at 1.00); אֲנִי stays (an open syllable); the four e/i stay.

**Checked**: the server's code gives the replay's notes on every take of the exams (5,470 of 5,470,
`v58test/parity58.py`), and the live v5.8 dev server on 16 of 16 of Faraj's takes whose notes change (`v58_fix`).
The word marks and the pages are untouched (no page file changes; CI as before).

## 42. v5.9: "oo where the page says oh" only when the ear is sure (Nov 9)

David (Nov 9, after merging v5.8): "You have 16 min to improve this in the greatest ways possible go". The replay
table takes 11 seconds, so the next cut was looked for where v5.8's false notes are. On the two correct readers
(Faraj 1–150, Shmuelof), 330 vowels still drew a false note:

| kind (page > heard) | notes | under .99 sure |
|---|---|---|
| e > i (stressed 57, unstressed open 58, closed 43) | 158 | 1 |
| **o > u** (unstressed open 28, stressed 14, closed 13) | **55** | **43** |
| a > e (closed 19, open 11) | 30 | 2 |
| a > i (closed unstressed 18, stressed 5) | 23 | 15 |
| i > e (closed 12, open 3) | 15 | 0 |
| u > o (closed unstressed) | 12 | 6 |

e > i is the ear being fully sure and wrong (Learn my voice, §40). o > u is the one large kind where the ear is
mostly *not* sure — and a real "u for o" is. A bar on the winner's share of the slot, for that kind, on any vowel:

| bar on o > u | Faraj 1–55 false | Faraj 56–150 | Shmuelof | u for o told (Faraj / Shmuelof) |
|---|---|---|---|---|
| none (v5.8) | 2.25% | 2.16% | 0.79% | 92.7% / 90.6% |
| .90 | 2.12% | 2.05% | 0.56% | 92.7% / 90.3% |
| .95 | 2.11% | 1.96% | 0.53% | 92.3% / 90.3% |
| **.97 (v5.9)** | **2.05%** | **1.93%** | **0.47%** | **92.3% / 90.3%** |
| .98 | 2.05% | 1.91% | 0.47% | 92.3% / 89.9% |
| .99 | 2.03% | 1.91% | 0.47% | 91.4% / 89.1% |

Every other kind of planted mistake is told exactly as in v5.8. Tried and left out: the same bar on u > o (o for u
told 89.1% → 83.5% at .99, 87.5% at .90: real ones are not surer than false ones there); v5.8's unstressed rule
widened to open syllables (2.25% → 2.22% for two points of e for i and e for a); the same on e > i (nothing: the ear
is at 1.00). Not measurable yet: a > i on closed unstressed vowels (15 of 23 under .99; with it Faraj 1–55 would be
1.95%) — there is no planted "i for a" exam to say what it costs.

`vowels.SURE_ANY = {('O', 'U'): 0.97}` in `keep_note`; the server's code gives the replay's notes on every exam take
(`v58test/parity59.py`: 5,470 of 5,470; all the exams' vowel notes together 4,043 in v5.7, 3,813 in v5.8, 3,674 now). The live v5.9 dev server on all 15 of Faraj's takes of 56–150 whose notes
change (`v59_fix2`): the replay's notes on 15 of 15 (32 notes → 2). Server only; the pages do not change. David:
"Merge" (Nov 9).


## 43. v6.0: each vowel note on its own — what was not checked is said, and a second ear (Nov 25)

David (Nov 25): "Keeep cooking up with this improve make better". The machine the bench lived on was gone (the
exams, the caches, the readers' alignments: all in a scratch folder), so this section starts with the bench.

**The bench, rebuilt to last** (`tools/bench/`, its `README.md`): `server.sh` (the dev server of a checkout),
`bench_index.py` (Rabbi Alouf's lines and times as the page uses them, from `lyrics_tehillim.json` — until now the
exams used an alignment of their own), `align.sh` (a never-heard reader's Tehillim lined up: Hazzan Faraj Samra's 128
perakim, 99 minutes on two cores), `exam.sh` / `chain.sh`, `save.sh` (the alignments and the exams copied somewhere
durable after every exam). Two things are new:

- **An exam keeps the server's whole answer for every take** (`exam_voice.py FULLOUT=1`, about 20 KB a take, 4 KB
  gzipped). Anything the page could show is then replayed offline with `rule.summarize` itself (`bench/replay.py`) —
  not with a copy of the rule written for the bench, as `tools/big/` did.
- **One run of the server per kind of recording serves every planted mistake.** The take's vowel slots come from the
  audio and the line's letters alone (`app.analyse`); the nikud only says which vowel each slot should be. So the
  five planted kinds (`tools/plant.py`, moved out of `exam_voice.py`: EI EA IE OU UO, one planted word per pasuk) are
  made offline from the correct reading's answers: the answer rewritten as the server gives it for the planted line
  with no hazzan. Checked against real planted runs of the server (`replay.py --check`): 10 of 10 takes the same for
  EI and for OU, as recorded and with noise — the planted line, its words, the nikud notes, and all the page shows.
  Six exams of 25 minutes became one.

The numbers below are on the new index (the page's own times), so they are not to be set beside §39–§42's to the
decimal; the same takes under the old rule are always given next to the new one.

**David's own five recordings of Nov 1, through v5.9** (`bench/check_take.py`; his phone, a quiet room):

| take | he said | v5.9 |
|---|---|---|
| 1 | 23:1 right | clear (letter head .81), all ✓ |
| 2 | 23:1, "lo ahsar" | clear (.87): "ah where the hazzan / the nikud has eh" on אחסר ✓ |
| 3 | 23:2 right | **not clear (.56, gap .23), 42 dB — far from noisy. No vowel check, and nothing on the page says so** |
| 4 | 23:2, "yarbesseni", "menohot" | **not clear (.54, gap .17), 44 dB. Nothing about vowels. The server's answer holds "oh where the page has oo" on מנחות (.99) — hidden by the take's gate** |
| 5 | 23:1, ע like א, ח like כ | clear (.86): both "plain" ✓ |

Two of his five real takes got no vowel check and no word about it; one of them held a real mistake that the ear had
heard. Louder does not help (the same take 10 dB up: .564 → .565; the models normalise their input), nor is it speed
(Rabbi Alouf's 23:1 played 1.8 times faster is still heard at .99): the letter head just hears these two takes of his
less well, on every word (דשא .30, על .48, בנאות .50), and the vowel head's own letter score falls with it (דשא .46,
על .50). The "yarbesseni" is another matter: the vowel head placed no vowel slot after the ב at all (it put an "i"
after the ר instead, and the counts came out even), while the phone ear wrote `r b e t e n i` — it heard his "be".
And it wrote `e l` (.84) for his עַל in the same take, where the vowel head also heard "eh": that note, which looked
like a false one, has two ears behind it.

**What was not checked is now said.** `rule.summarize` gives `vlost` (the take had vowels to check — a hazzan or a
nikud to compare with — and was not clear enough, with no noise line, no "can't hear" and no wrong line to say so) and
the page shows *"Your vowels were not checked this time: the recording was not clear enough for that. Try again with
the phone close to your mouth."* (hidden under the strict line, which already asks for a clearer take; in the embed
also when the vowel notes are turned off). The lab's vowel panel no longer says "no clear vowel differences" on a
take it did not check. And the line score counts the vowel notes wherever they were checked: since v5.7 a phone's
take under .70 showed vowel notes that its score left out (`score_parts`).

**A second ear.** The phone ear — the IPA recognizer the words are placed with, another network than the two heads —
writes vowels too, with a time and a confidence. For each vowel note the server now looks up the vowel it wrote in
the same syllable (`vowels.second_opinion`: the nearest vowel within a quarter of a second with none of its own
consonants in between — David's long "aah-sar" has the two networks' marks 90 ms apart; `ph`, `phc`, `phd` on the
note), and `opinion_of` reads it: **you** (the vowel the note says the reader said, and not the page's), **ref**
(the page's, and not that one), other, none. On Faraj's Tehillim 1–55, 450 pesukim, each as recorded, as a phone in
a room sends it, and with the noise 10 dB under (`DEGRADE`, §39) — the notes on his correct reading (false) and the
notes of the planted kind on the planted words (catches), every note the ear gives, shown by v5.9 or not:

| the phone ear heard | false notes: as recorded (71) | phone (56) | noise (83) | catches: as recorded (1,742) | phone (1,703) | noise (1,629) |
|---|---|---|---|---|---|---|
| you (it agrees with the note) | 44% | 59% | 54% | 92% | 92% | 90% |
| ref (it heard the page's vowel) | **42%** | 21% | 23% | 3% | 3% | 3% |
| other / none | 14% | 20% | 23% | 5% | 5% | 7% |

A catch is confirmed nine times in ten and contradicted three in a hundred; a false note is confirmed about half the
time (the two ears do share mistakes — a short unstressed "i" is "e" to both) and contradicted two to four times in
ten. So the second ear is not proof, but it is real evidence, most of all where it is missing.

**Each note rated on its own** (`vowels.note_trust`, `tools/bench/trust.py`). Until v5.9 the TAKE decided: under the
gate no vowel note, over it all of them. What is known about the note itself says more — a logistic over
`vowels.note_features`: how well the letter head and the vowel head heard the note's WORD (hskel, vskel), how much
of the SLOT the winning vowel holds (m), and the phone ear's opinion (at the same moment, within 80 ms, with its
confidence; or only in the same syllable). Fitted on the 5,284 notes of the three exams above (5,074 catches, 210
false notes on 11,034 right words), a catch weighed as if a reader misread 5 words in 100, so the number reads as
"the chance this note is right, for such a reader". What each group of facts adds, out of fold (5 folds by pasuk) —
planted mistakes told at a given number of false notes per 100 right words:

| facts used | 0.75 | 1.0 | 1.25 | 1.5 |
|---|---|---|---|---|
| the take's gate, as v5.9 (its own point: 1.32 false, 69.8% told) | | | | |
| the gate + the word's two scores + the slot | 49% | 60% | 72% | 81% |
| the phone ear alone | 63% | 80% | 82% | 86% |
| the word, the slot, the phone ear (the one built) | 69% | 79% | 83% | 86% |
| the same + the take's gate, head median and gap | 71% | 79% | 83% | 86% |

The take's own facts add nothing once the word and the second ear are known, so they weigh 0. In their place a take
under the old gate must clear a higher bar — the one prudent thing while all of this rests on one reader's voice:
`rule.RULE['vp'] = .4` over the gate, `'vpu' = .6` under it. Without the phone ear's vowel at the same moment a note
cannot pass .6 (a perfect word and slot give .59), so **under the gate both ears must agree**; over it a clear note
with no second opinion still shows (David's "ahsar": .53).

`TRUST_W`: bias −3.37, hskel +1.18, vskel +0.54, m +2.03, you +0.92 and +1.06 × its confidence, ref −0.62 and
−1.25 × its confidence, none −0.15, you in the same syllable only −0.08, ref in the same syllable only −1.15.

**On the pesukim the weights were set on** (Faraj 1–55, 450 pesukim, 3,678 right words, 1,949 planted words, five
kinds; through `rule.summarize` — `bench/replay.py`), v5.9 → v6.0:

| | false notes per right word | planted mistakes told | on the takes under the gate: false / told |
|---|---|---|---|
| as recorded (gate open on 98%) | 1.88% (69) → **1.03%** (38) | 91.1% → 88.9% | 7 takes: 0 → 1 of 53 words / 0 → 19 of 25 |
| on a phone (87%) | 1.25% (46) → **1.01%** (37) | 79.2% → **86.7%** | 59 takes: 0 → 1.4% / 0 → 80.2% |
| with noise (43%) | 0.84% (31) → 1.25% (46) | 39.1% → **79.1%** | 258 takes: 0 → 1.3% / 1.0% → 74.8% |

Other bars on the same pesukim (over the gate / under it), all three kinds of recording together — v5.9: 146 false
notes, 69.8% told: .3/.3 151, 87.4%; .4/.4 132, 85.9%; **.4/.6 121, 84.9%**; .5/.6 109, 82.5%.

**Tried and not built: the phone ear as a vowel checker of its own** (`bench/ear2.py`: its vowels lined up with the
nikud's between the consonants it placed; a vowel of another class is a note, unless the vowel head heard the page's
vowel there). It would have caught David's "yarbesseni" — and on Faraj as recorded, at .7 sure, it adds 40 false
notes (1.1% of the right words, as many as everything v6.0 shows) for 1.5 points of catches; at .8, 22 for 0.9.
Its short "i" written "e" is the same mistake the vowel head makes, without the cross-checks.

**On pesukim the weights never saw** (Faraj 56–150, 450 pesukim, 3,427 right words, 1,921 planted words; the
same three kinds of recording), v5.9 → v6.0:

| | false notes per right word | planted mistakes told | on the takes under the gate: false / told |
|---|---|---|---|
| as recorded (gate open on 97%) | 2.22% (76) → **1.23%** (42) | 88.2% → 86.3% | 12 takes: 0 → 1 of 92 words / 0 → 40 of 51 |
| on a phone (85%) | 1.63% (56) → **1.14%** (39) | 78.5% → **85.3%** | 66 takes: 0 → 1.1% / 0 → 76.8% |
| with noise (42%) | 0.61% (21) → 1.20% (41) | 36.9% → **74.2%** | 261 takes: 0 → 1.2% / 0.7% → 68.2% |
| all three | 1.49% (153) → **1.19%** (122) | 67.9% → **81.9%** | |

As on the pesukim they were set on. Where the old gate was open nearly always, a third to a half of the false notes
go for two points of catches; where it was shut — the phone, the noise — the mistakes are told at last, at the
false-note rate of a clear take. Other bars, all three kinds together: .3/.6 134 false, 83.1% told; .5/.6 111, 79.2%;
.4/.4 127, 83.1%.

**A second reader the heads never heard** — the haftarot of LearnTefillah (one reader, Brazil; nv6, which learned
him, was not shipped: §36). The Mac batch of Nov 2 had lined up 1,622 of his pesukim; 300 of them, up to 20 seconds
(37 haftarot, 3,787 words), each with its nikud as the page, the haftarah's other pesukim as the rival lines, and no
hazzan (`bench/lt_jobs.py`, `exam_items.py`; nothing was fitted on him). The letter head hears his recordings
less well than Faraj's — the gate is open on 56% of his takes as recorded — which is the case the old gate was made
for (§40: Daya), and the one the trust had to be tried on:

| LearnTefillah's haftarot, v5.9 → v6.0 | false notes per right word | planted mistakes told | under the gate |
|---|---|---|---|
| as recorded (gate open on 56%) | 1.48% (56) → 1.56% (59) | **49.1% → 78.3%** | 133 takes: false 0 → 1.5% (25 of 1,693 words), told 0 → 75.1% |
| on a phone (23%) | 0.61% (23) → 1.72% (65) | **19.6% → 72.4%** | 232 takes: false 0 → 1.7% (51 of 2,992 words), told 0.3% → 71.2% |

By kind, told: e for i 48 → 81%, e for a 47 → 79%, i for e 49 → 72%, o for u 53 → 88%, u for o 49 → 71%. The same
number of false notes — fewer on his clear takes (56 → 34), 25 on the ones that showed nothing — and three planted
mistakes told in four instead of one in two. The phone ear on him: a catch confirmed 84–86%, contradicted 6–7%; a
false note confirmed 39% / 59%, contradicted 27% / 27% (gate open / shut). Through a phone in a room — the worst
case here: another voice, another kind of recording, the room and the noise on top; v5.9 opened 68 takes of 300 and
told one planted mistake in five — v6.0 tells seven in ten at 1.7 false notes per 100 right words, the rate of his
clear takes (v5.9 on the takes it opened: 23 on 795 words, 2.9%; v6.0 on the same takes: 14, 1.8%). With the bar
under the gate at .7 instead of .6: 1.43% and 67.2%. Both of his exams ran on the v6.0 server: its opinions and trust
are the replay's on all 600 takes (275 notes).

**The server's own numbers.** The dev server of this code, on 120 held-out phone takes of Faraj (his correct reading,
planted e-for-i, planted o-for-u): its opinions and trust equal the replay's on every note (83 of 83,
`replay.py --live`), and the replay of the two planted kinds from the correct reading's answers equals the server's
own planted runs on 40 of 40 and 40 of 40 — the planted line, the notes with their trust, the marks, the lines the
page shows. `rule.note_shown` in the three copies: fuzz3 (20,000 lines, 35,000 notes). `tools/t_trust.py` (in CI, no
models): which of the phone ear's vowels belongs to a slot, the opinion's names, the two bars, a server without
weights (it gives no `p`, the page keeps the gate), a line without nikud, and David's three notes with the server's
numbers. Page tests on the v6.0 server — `t_vlost_ui` (new: partly / not checked on both pages, the second by sending
the check without its nikud), `t_noisy_ui`, `t_learn_ui`, `t_shva_ui`, `t_rule`, `t_canthear`, `t_wrongline`: all
good. The new page on a server that does not rate its notes (the Mac's 5.7, the Space's 5.5): the gate as before,
and "not checked" under it.

**David's five takes on v6.0**: 1, 2, 5 as before ("ahsar" at .53). Take 3: no note, "Your vowels were only partly
checked this time…". Take 4: **"מנחות: you sang oh where the hazzan sings oo"** (.74) and "על: you sang eh where the
hazzan sings ah" (.78, the one both ears heard), with the same line. The "yarbesseni" is still not told.

**The Name read "Elohim"** (found on the way: a note on יהוה in the first haftarah take). Where the Name follows or
precedes אֲדֹנָי it is pointed יֱהֹוִה and read "Elohim" — eight pesukim of Tehillim (68:21, 69:7, 71:5, 71:16, 73:28,
109:21, 140:8, 141:8), often in the prophets. The parser read every Name "Adonai", and the server listened for those
letters. `nikud.read_name` now gives אֱלֹהִים for that pointing (`name_elohim`: a hiriq under the vav), and
`app.read_by_nikud` hands the ears the letters the parse gives (a `ReadAs` word: written as before, read אלהים).
A correct reader's Name there (`bench/name_check.py`), before → after:

| | ✓ | not sure | red | a vowel note shown |
|---|---|---|---|---|
| Tehillim: Rabbi Alouf's own 7 pesukim + Faraj's 2 | 1 → **9** of 9 | 7 → 0 | 1 → 0 | 6 → 0 |
| the haftarot reader, 24 Names in 23 pesukim | 0 → **21** of 24 | 22 → 3 | 2 → 0 | 21 → 0 |

Until now Rabbi Alouf's own recording of 140:8 had its Name marked "not heard". Nothing else moves: of Tehillim's
19,586 words, those 8 parse differently (`tools/t_name.py`, in CI), and 40 phone takes without that reading come out
the same in every mark, score, word number and note on the server before and after.

**Not done, and what would tell more.** Everything here is two readers. Shmuelof and Daya (§31, §40) went with the
old machine; they are a download away (archive.org; Miqra) if David says so. The phone ear's opinion is read from the
vowels it wrote, not from what it weighed (its frames are not in the answer): a finer second opinion is there to be
had. A line without nikud — the pizmonim — keeps the take's gate: there is no planted exam for a sung line. And a
vowel the vowel head never placed (the "yarbesseni") is still out of reach.

**David, Nov 26** (three tapped answers): merge — v6.0 is `main`. The audio already in the repo (Rabbi Alouf's
Tehillim in `static/tehillim/`, the letter clips, the eleven test takes in `tools/`) stays, and none is added. Next,
of four offered: the missed vowels, the pizmonim lines, a third reader (not his own phone takes). And a minute later,
unasked, the thing that goes first: *"only tell me i didnt say a word if u know i didnt say it your wrong with that
alot for some reason"* — the word marks (§44).

## 44. v6.1: "only tell me I didn't say a word if you know I didn't say it" (Nov 26–29)

David, Nov 26, unasked, a minute after choosing three other things: *"only tell me i didnt say a word if u know i
didnt say it your wrong with that alot for some reason"*. It went ahead of the three. His answers to what I asked
back (Nov 29): he sees it **both** singing pizmonim and reading Tehillim; the mark he means is the **yellow "not
sure"**; and a word the checker could not hear, with no proof that it was skipped, should be **grey: "couldn't
hear"**.

**He is right, and it could be counted.** A hazzan who reads every word, on pesukim no weight ever saw
(`bench/wordmarks.py`, RATE=off — the page of v6.0):

| who, how | said words not ticked | takes with at least one | said words called red |
|---|---|---|---|
| Faraj Samra, as recorded (450 takes) | 2.1% | 14.4% | 1 |
| ... through a phone in a room | 6.7% | 37.1% | 5 |
| ... the same with noise 10 dB under | 26.2% | 82.9% | 14 |
| the haftarot reader, as recorded (300) | 6.9% | 54.3% | 11 |
| ... through a phone in a room | 12.8% | 75.7% | 6 |

On a phone, more than one take in three of a correct reading came back with a word "not sure it was there"; with
noise, five in six; and the sung archive of October (the committed rows) has more than half of its sung words yellow.
His own two takes of 23:2 both said it of דשא — a word the phone ear wrote down letter for letter (d-e-sh-e), and
whose hazzan sounds were found (.64, .80).

**Why.** The mark came from a hand rule over absolute scores (`rule.mark_of`) and a small model fitted on Rabbi
Alouf's own clean reading (`app.word_pw`, heavy on the letter head). On another voice or through a phone every score
of a word that WAS said sinks, and the word goes yellow: the rule asked "is this score high?", when the question is
"was the word there?". What tells a skipped word from a poorly heard one is the **contrast inside the take**: a hole
in a line that is otherwise heard.

**The design (words.py, new).** The server gives each word two numbers:

- `said` — how sure it is that the word was there. Given only where some ear heard the word (the best of the phone
  ear's consonants in place, the letter head, the vowel head's letters, the hazzan's sounds: `best ≥ .4`) and the
  rest of the line was heard as this line (the median of the other words' best ear `≥ .6`; below).
- `gone` — how sure it is that the word was NOT there. Given only for a word of two consonants or more, where the
  rest of the line was heard (the same `.6`), and both whole-line tests ran (is the line better without this word: on
  the letter head, and on the phone ear).

Each is a logistic over the word's facts (`words.take_facts`): its own scores **and the take's** — the median of the
other words on each ear — the two whole-line tests and the take's median of them, the hazzan's fit and the take's,
its length against the take's pace, how many of the consonants the phone ear wrote inside its span are NOT its own
(`xtra`: the median for a said word is 0, for a replaced one .67), and its vowels against the nikud (a note on 2 to 4
said words in 100 — on a phone, in noise, on the second reader alike — and on 73 replaced words in 100; a cut word
has, half the time, no vowel at all). The vowels count for the tick only: a vowel heard differently must never help
call a word missing. They are counted per vowel (one that differs in a word of one vowel is one note, not "all its
vowels"), and only against nikud: against a hazzan alone his notes fall the same way on read Tehillim (2.3 said, 72
replaced), but on a sung line nobody has counted, so a pizmon's words are rated "vowels not known" — a case the fit
learned (every word is also learned without its vowels, as it is without the hazzan's fit).

The page (`rule.rated_mark`, the same lines in `index.html` and `embed.js`):

- ✓ if `said ≥ .5`, **or the rule of v6.0 ticks it** — a word keeps the tick it had;
- red, "missing", only if `gone ≥ .9` (and two consonants or more);
- everything else **grey, dashed, "couldn't hear"** — no line of its own under the words, said once in the summary
  ("6 of 7 words came through. I couldn't hear על clearly."), and left out of the score's words part.

A server before v6.1 sends no numbers: the page keeps the marks of v6.0 (its yellow as the grey tile, its red in
its own old words: below).

**The fit** (`bench/wordfit.py`). Two weighted logistics on Faraj's perakim 1–55 — his correct reading as recorded,
through a phone, with noise; the same with a word cut out; the same with another word spliced in — and Rabbi Alouf's
rows (`exam_rows.json`, `exam2_rows.json`): 25,186 words, 1,928 of them not said (878 cut out, 900 replaced, 150 of
Rabbi Alouf's replaced). The tick's is weighed as if half of all words were not said (it must not tick what was not
there); the "missing" one as if 2 in 100 were (it must not call a said word missing). Learned on words of two
consonants or more; every row also without the hazzan's fit and also without its vowels. The cut words are the
older plants, by the alignment's spans (lesson 3 below; an exam of precise cuts was started and stopped for the
checks at the end — 3 takes of it are kept); the replaced ones are precise. The weights are in `words.py` (written
there by `wordfit.py ship`) and, with their fit's settings, in the bench's durable folder (`words_model_v61.json`).

**What the bench had to learn about its own plants.** (1) The cut of a one-consonant word often misses it: 9 of the
14 "skipped" words the ears heard best on the clean takes were כי, לא, לי. Such a planted word is not counted, and so
short a word is never called missing. (2) The two words next to a cut are clipped by it: not counted as said words.
(3) The alignment's word spans are the word's core — two thirds of what the server gives the word on a chanted
reading; a cut by them leaves the word's tail in the take, and a spliced-in word sits beside what is left of the one
it replaces. `SPANS=` plants by the server's own spans, which tile the take. (4) A replacement with nearly the same
consonants (לנו for לו) is neither said nor not: left out. And the Name is never the planted word.

**Tried, and dropped.** One number per word instead of two: the weight that keeps a said word from being called
missing also ticks words nothing heard. Gradient-boosted trees: worse than the logistic at the same rate of replaced
words ticked. A plain "some ear is sure" rule: equals v6.0. A fit with no replaced words in it: ticked 8 to 17 in 100
of them. Fitting each number only on the words it is given for: the same curve. The vowels as a share of the word's
vowels instead of a count: the same in the totals, harsher on a short word. Rabbi Alouf's rows left out of the fit,
or marked as rows without a phone ear: the same on every exam.

**A mistake of my own, caught by the old rows: the wrong line.** Every exam of the bench is the RIGHT line with one
word wrong. A rule that judges a word against the take's own level has a blind side there: in a take of ANOTHER line
the ears still find a consonant here and there, and against so low a level such a word stands out. The first weights
looked fine on every bench exam — and on the committed rows of older exams (`tools/rule_baseline.py` tallies them
with the server's numbers too, as '<file> rated') they ticked half the words of lines that were never sung:

| takes of another line | the page of v6.0 | the weights with no guard | **with the guard (v6.1)** |
|---|---|---|---|
| sung archive, 72 takes: "not this line" / "could not make out the words" | 9 / 51 | 9 / 28 | 9 / 50 |
| ... of the rest: no word ticked / some / half or more | 5 / 5 / 2 | 0 / 2 / **33** | 5 / 5 / 3 |
| ... the page's words ticked (none of them sung) | 8.9% | 38.2% | 10.3% |
| Israeli readers, 199 takes: "not this line" / "could not make out" | 153 / 42 | 153 / 33 | 153 / 42 |
| ... of the rest: half or more ticked | 1 | **12** | 2 |
| ... the page's words ticked | 2.5% | 10.9% | 2.9% |

What separates the two cases is the take's level itself: where the model added a tick on a right reading, the median
of the other words' best ear was .61–.97 (10th–90th percentile: Faraj with noise .61–.91, the haftarot reader on a
phone .81–.95); on a take of another line .21–.53. So the tick's number is given only where the rest of the line was
heard as this line (`≥ .6`, the guard "missing" already had): **both numbers speak only where there is a line around
the word**; elsewhere the rule of v6.0 decides, minus its reds. The price is paid by the poorly heard right readings:
Faraj with noise 4.9% → 6.4% of said words not ticked (v6.0: 26.2%), the Israelis' right words ticked 87.5% → 84.7%
(v6.0: 76.1%), the sung archive's 72% → 60% (v6.0: 45%). The bench now plants the wrong line too (`exam_voice.py
PLANT=LINE`, `exam_items.py WLINE=1`), and `wordmarks.py` reports such an exam by what the page tells of each take.

The guard on takes it was not chosen on (run after the weights were in): Faraj 56–150 through a phone, each take
against ANOTHER pasuk of its perek (107 takes). With the perek's other lines sent along, as the site sends them, 105
are told "not this line" — by v6.0 and by v6.1 alike. The other two are pesukim that share their words with the one
read (62:3 for 62:7 — the same words and one more; 129:2 for 129:1): the shared words are ticked, and the word that
was not said (רבה; יכלו) is "missing" — rightly. As if no other line were known (the kept answers replayed without the rival
evidence): 78 "could not make out the words", 10 with no word ticked, 18 with some, 1 with most — the same takes in
both versions; the page's words ticked 11.5% → 11.8% of 802, red 23 → 3. The haftarot reader on a phone, each take
against another take's line (120; the rival lines sent are that line's own, the one read is not among them): "not
this line" 39, "could not make out the words" 69, some words ticked 10, half 2 — the same in both versions, the
page's words ticked 14.8% → 14.9% of 935, red 20 → 0. Faraj as recorded with no rival line sent at all (90): half
the words or more ticked on 2 takes → 4, the words ticked 12.0% → 12.7%, red 21 → 3.

**The two bars.** The tick at `said ≥ .5`, "missing" at `gone ≥ .9`. The tick's fit weighs the two kinds of word
alike, so .5 is "as likely said as not, if half of all words were unsaid" — and of a student's words nearly all are
said: if 3 in 100 are not, a word at .5 was said 97 times in 100. Against .7, on what no fit saw: takes with a word not ticked 13.8% and not
17.1% (phone), 33.1% / 40.7% (noise), 20.7% / 28.0% and 28.7% / 37.3% (the second reader) — for up to 0.6 more
not-said words in 100 ticked. "Missing" at .8 instead of .9 tells 4 to 8 more cut words in 100 and 7 to 10 more
replaced ones, and calls 10 said words missing instead of 3: David's sentence decides — .9.

**What it does on what no fit saw** (the page of v6.0 → v6.1; `bench/wordmarks.py`):

| a correct reading | said words not ticked | takes with at least one | said words called missing |
|---|---|---|---|
| Faraj 56–150, as recorded (450 takes) | 2.1% → **0.6%** | 14.4% → **4.0%** | 1 → 0 |
| ... through a phone in a room | 6.7% → **2.0%** | 37.1% → **13.8%** | 5 → 0 |
| ... the same with noise 10 dB under | 26.2% → **6.4%** | 82.9% → **33.1%** | 14 → 0 |
| the haftarot reader, as recorded (300) | 6.9% → **2.0%** | 54.3% → **20.7%** | 11 → 2 |
| ... through a phone in a room | 12.8% → **3.0%** | 75.7% → **28.7%** | 6 → 1 |

Said words called missing, all five: **37 → 3 of 17,855**.

The older rows (no audio here; the numbers the server gave then — they carry no phone-ear consonants and no vowels,
and the Israelis' and the archive's no second whole-line test, so no word of theirs can be "missing"): Israeli
readers' right words (3,203) ticked 76.1% → 84.7%, red 62 → 4; the **sung archive**'s right words (518, pizmonim
sung by a second hazzan) ticked 45.4% → 60.0%, red 9 → 0, takes "could not make out the words" 30 → 22 of 98.

**A word that was not said** (the planted word: told "missing" / "couldn't hear" / ticked):

| on what no fit saw (run after the weights were in, but for the first row) | v6.0: "missing" / "couldn't hear" / ticked | v6.1 |
|---|---|---|
| a word cut out of the take — Faraj 56–150 on a phone (166 words) | 76.5% / 23.5% / 0.0% | **89.2%** / 10.8% / 0.0% |
| a word written into the page and not read — the haftarot reader on a phone (105) | 59.0% / 41.0% / 0.0% | **78.1%** / 21.9% / 0.0% |
| another word spliced in its place — Faraj 56–150 on a phone (200) | 52.0% / 45.5% / 2.5% | 52.5% / 43.5% / **4.0%** |
| the page's word rewritten as another — the haftarot reader on a phone (120) | 40.0% / 58.3% / 1.7% | 39.2% / 54.2% / **6.7%** |

**The price, on fresh takes: a wrong word is ticked more often** — 7 of 320 → 16 of 320 (the 8 on the haftarot reader:
2 that v6.0 ticked too, 6 new ones with middling scores in a line otherwise heard, no vowel note, at most two
foreign consonants heard; their `said` .51 to .94). The tick's bar moves this slowly: at .7 the two readers have 6 and 6 instead of 8
and 8, at .9 6 and 3 — for takes with a said word not ticked 17% and 37% (at .7), 25% and 52% (at .9) instead of 14%
and 29%. A wrong word that is not ticked is grey either way, "couldn't hear" — the page tells the student nothing of
it — so the bar buys little; what would is an ear for "another word was said here" (not built).

On the pesukim the fit learned from (243 cut words and 300 replaced ones per kind of recording): a cut word told
83.5% → 88.9% as recorded, 72.8% → 84.8% on a phone, 58.0% → 65.0% with noise (ticked 0, 1, 0 → 1, 2, 1 of 243);
another word in its place told 64.7% → 61.0%, 52.3% → 56.3%, 34.3% → 31.3%, ticked 6.3% → 6.7%, 4.7% → 5.7%,
1.3% → 3.3%. So: **a skipped word is told more often than before; another word said in its place about as often
— and where it is not told it is grey, not ticked.** Rabbi Alouf's own rows: every word of his 80 intact takes
ticked, as before; a cut word told 75 → 74 of 80; a spliced-in word 57 → 30 of 80 — those rows lack the phone ear's
consonants, the fact that carries a replaced word (blanked on the bench it costs the same: 61% → 44% as recorded,
56% → 31% on a phone); the live server always has it.

**Two swapped words.** The swap test of v6.0 (is the line better with the two words changed over) stays, but yields
where the server is sure of both words in their places (both `said ≥ .5`), and on a take heard half-well it no longer
takes a word of one consonant. Without that, on the two readers' correct takes the test called 8 of 17,855 said
words "out of order" (יהללו את, נשיר את, שבעת ימים, עלה ליהוה — a short word swallowed beside a clear one) and 11 of
the Israelis' 5,982; with it none, and 7. Truly swapped words told: Rabbi Alouf's 154 → 153 of 156, the Israelis'
276 → 263 of 392, the sung archive's 15 → 12 of 30. One false pair is left that the bench shows (148:5, in a take
with a planted word elsewhere): a clean take where a one-consonant word (את) was not heard — as in v6.0.

**The page.** "not sure" / "not sure it was there" is gone from both pages. A word the checker could not hear is a
grey, dashed tile, "couldn't hear", with no line of its own; red reads "missing" ("missing: I heard the words around
it, but not this one"), a swapped pair "out of order". The summary: "Every word came through…" only with no grey;
"6 of 7 words came through. I couldn't hear על clearly." (neutral colour); more than half not heard adds "try again
with the phone closer to your mouth". "Could not make out the words" no longer shows over a take half of whose words
are ticked. The score leaves a not-heard word out of its words part (it counted as half a word), and "how sure"
falls by the share of words not heard. The embed's strings: `notSure`, `unsureOnly`, `wUnsure`, `labelUnsure` gone;
`labelDim`, `dim`, `dimOnly`, `dimMany`, `fewDim`, `someCame`, `outOfOrder`, `labelSwapped`, `labelGone`, `wGone`,
`someGone` new (SITE_HANDOFF).

**The new page on an older server** (the Space serves its pages from `main` over a 5.5 server; the site's embed may
be copied before the Mac is updated). Such a server sends no numbers, so the page keeps the marks of v6.0 — and must
not put the new claim on the old evidence: its red stays "not heard" / "not heard where it belongs" (`labelOff`,
`wOff`, `someOff`, as they were), and only a server that rates its words gets "missing: I heard the words around
it, but not this one". Its yellow becomes the grey "couldn't hear" all the same: that claims less, not more. Seen on
both pages through `front.py FRONT_OFF=1` (this checkout's pages, the running server's answers untouched): Rabbi
Alouf's cut take "5 of 6 words came through. Not heard: לדוד."; David's take 3 "5 of 7 words came through. I
couldn't hear דשא, על clearly."

**David's own takes of Nov 1** (23:2; through the new page on the dev server's ears): take 3 — "6 of 7 words came
through. I couldn't hear על clearly."; דשא ticked (.93), על grey (.37; v6.0: both "not sure it was there"). Take 4 —
every word ticked (דשא .98), with its two vowel notes; על keeps the tick v6.0 gave it although the server's own
number for it is low (.03: its one vowel was heard as another).

**Checked.** `tools/t_words.py` (new, in CI, no models): the facts of a word; the letters' sounds are the server's
own table; David's two takes with the numbers the server gave; a hole in a clear line is "missing" and the same
scores in a line that is not heard are not; a take of another line gets no number; a line of one word; one
consonant is never missing; a vowel note never makes a word missing; no nikud means "vowels not known"; a server
without weights rates nothing. The three copies of the rule: fuzz3 with the server's numbers on none, some or all
of a line's words (30,000 + 20,000 lines), the committed rows (1,737 lines), the score (20,000). The alarm
(`rule_baseline.py`) holds the tallies of v6.0, which must not move again, and the rated ones. Page tests through
`bench/front.py` (this checkout's pages and last steps in front of the running server — no second 3.5 GB of models):
`t_rule` (Rabbi Alouf's intact take all ✓; the cut one "5 of 6 words came through. Missing: לדוד."), `t_canthear`,
`t_wrongline`, `t_strict_ui`, `t_vlost_ui`, `t_noisy_ui`: all good. And the server itself, started from this
checkout once the exams were done (`bench/server.sh`; /health says 6.1): 30 of Faraj's phone takes through it —
every one of 254 words carries the `said` and `gone` the replay gives it (largest difference 0.0000; `replay.py
--live` now checks this beside the notes' trust), and the marks are the replay's of the v6.0 answers on 30 takes of
30; then the page tests on it directly: `t_rule` (the cut take: "5 of 6 words came through. Missing: לדוד."),
`t_wrongline`, `t_canthear`, `t_strict_ui` on the embed, `t_fuzz` (odd inputs: an answer or a clear error each time),
and by hand silence, noise, a line of one word (said 1.00) and the take against another pasuk's words (no number on
any word): no `said_err` anywhere.

**Not done, and said plainly.**
- **Sung pizmonim are only re-scored from October's rows.** No sung take was run on these ears: the recordings are a
  download David has not yet said yes to (64 recordings of pizmonim.org's archive, 75 MB; `exam_pizmon.py` is ready).
  On a sung line the level is low, so the server often gives no number: a skipped sung word will mostly be grey.
- Another word said in a word's place is told about as often as in v6.0, not more — and ticked more often (above).
- One-consonant words (על, כי, לא) are a fifth to a quarter of all words and 26–52% of the said words still not
  ticked (on a phone 5.4% of them, 1.2% of the longer ones): there is little of them to hear, and they are never
  called missing.
- The readers of the bench are hazzanim. Faraj 56–150 and the haftarot reader were looked at many times while the
  facts and the bars were chosen: they are unseen by the weights, not by me. Fresh at the end: the replaced words on
  56–150, the wrong-line takes, the second reader's planted words (the table above).
- A pizmon's vowels against its hazzan are not used for the tick (never counted on sung lines).

**David, Dec 9** (three taps): **merge** — v6.1 is `main` from this commit on (his part: `update.sh` on the Mac; the
site chat copies `embed.js`, the site shows the old marks until then). **Both downloads, for testing only**: the 64
recordings of pizmonim.org's archive for the sung test (`bench/exam_pizmon.py`), and Abraham Shmuelof's Tehillim from
archive.org as a third reader. And the throat-letter rows (ע, ח) **keep "not sure"** — asked, answered, not to be
changed with the words' wording. Next: the sung test on these ears (§45), then the three things he chose on Nov 26
(missed vowels, pizmon lines, a third reader).

## 45. The sung test, and v6.2: the pizmon's other lines as the witness (Dec 9)

**The recordings** (David's yes of Dec 9; for testing only, in the bench's scratch folder, nowhere else): the 32
second recordings of the sung pairs from `https://www.pizmonim.org/MP3/` (37.3 MB, 78 minutes; the main recordings
the server fetches itself, as it does for any student), and Abraham Shmuelof's Tehillim from archive.org
(`HebBible_AShmuelof`, the 150 `hbofPsa_NNN.mp3`, 56 MB, 5.5 hours, CC BY-NC-ND 4.0).

**The sung exam** (`bench/exam_pizmon.py`): 32 pizmonim with a solo main recording and a second solo recording that
share timed lines; up to six shared lines of each; the second hazzan's line is the take, the main recording the
hazzan, the pizmon's other lines the rivals — what the site does with a student. 159 takes, every word sung. Run on
the server of v6.1 itself (`replay.py --live`: its `said` and `gone` are the replay's on 159 takes of 159, 708 words).

**The bench checked its own labels** (`exam_pizmon.py rivalpage`): the 46 "right" takes for which the server found
another line fitting as well or better were checked against THAT line. 21: neither line heard; 12 unclear; 8 the
filed line after all; **4 the other line** (pizmon 148 line 1, 34:18, 438:1, 69:0 — the archive's line times are off
for that recording) and 1 with both lines in the clip. Those five are left out of every count below (154 takes).

| sung lines, every word sung (154 takes, 686 words) | v6.0 | v6.1 | **v6.2** |
|---|---|---|---|
| words ticked | 43.6% | 58.9% | **63.4%** |
| words called red | 14 | 5 | 5 |
| takes with every word ticked | 16 | 46 | 55 |
| "could not make out the words" | 40 | 33 | 30 |

**Why a sung word is not ticked in v6.1.** Of 300 such words (all 159 takes), 246 are in takes under the tick's line
guard (the rest of the line's best ear under .6): 79 takes of 159 — the level of a sung take is .31 / .46 / .60 /
.78 / .93 at the 10th / 25th / 50th / 75th / 90th percentile, of a read one .69 at the 5th. 26 are words no ear
heard, 28 rated and under the bar. With the guard simply off the same weights tick 78% — and that was the number I
gave David as what a better guard could reach. It cannot:

**The other lines of the pizmon as the witness.** The same 159 takes against ANOTHER line of the same pizmon
(`exam_pizmon.py wline`, 158 takes; 145 share no word with the line sung). What tells the two apart, by take
(AUC): the rival-line test (`take.rival.gain`: this line against the best other line the page sent) .945; the
median whole-line test .88; the level the guard uses .87; the gap .85. By what the rival test says:

| the rival test says | right takes (159) | their words ticked: v6.1 → guard off | wrong-line takes (158) | their words ticked: v6.1 → guard off |
|---|---|---|---|---|
| this line fits best (gain < −.05) | 79 (22 under the level guard) | 79% → 88% | 1 (pizmon 438: the filed line was wrong) | — |
| about even | 56 (34) | 44% → 66% | 9 | 7% → 26% |
| another line fits better (> .05) | 24 (23) | 20% → 45% | 148 | 7% → 27% |

So the test is a safe witness only where it is sure — and it is sure for half of the right takes. A logistic over
the take's facts (rival, the whole-line tests, gap, level, foreign consonants, the share of words not heard) does no
better at the strict end (8-fold by pizmon: AUC .91–.94; with 1.3% of wrong lines let through, 52–59% of right ones
against the rule's 50%).

**v6.2** (`words.line_fits`, `MODEL['rival'] = -.05`, `MODEL['floor'] = .4`): the tick's number is also given where
the rest of the line was heard at .4 or more AND the take fits this line better than every other line sent, by the
margin. "Missing" stays behind the level guard alone: a hole needs a line that was heard, not only named. Under the
floor the rival lines are not asked — a take of a line that is not among them fits "best" by chance (the haftarot
reader's wrong-line takes: 8 of 120, at a level of .34). End to end, v6.1 → v6.2:

- sung, right: words not ticked 41.1% → 36.6%; takes with one 70% → 64%; red 5 → 5;
- sung, another line: nothing moves (its words ticked 8.4%; 5 takes of 153 with half or more — one a pair of lines
  sung together, the others two short words of four);
- sung, a word cut out (`exam_pizmon.py skip`, 111 counted): told 17% → 16% (v6.0: 18%), ticked 3.6% → 5.4% (4 → 6;
  v6.0: 1) — **on a sung line a skipped word is told one time in six, in every version**;
- read: Faraj with noise 6.4% → 5.3% not ticked, on a phone 2.0% → 1.9%; every planted exam and every wrong-line
  exam as it was (the haftarot reader's wrong lines: its words ticked 14.9% → 15.2%);
- October's rows: the sung archive's right words ticked 60.0% → 61.8%, its wrong lines as they were.

Tried and left: the margin at +.05 (the "about even" takes too): sung right words not ticked 32.5%, but October's
wrong-line takes with half their words ticked 3 → 6 of 72. No floor: 36.3% (nothing gained) and 7 cut words ticked.

**What this says** (corrected the same day: the first version of this paragraph, and my message to David, said "the
heads were taught on reading" — wrong for one of them). On sung lines the rules are near what these ears allow: 63
words in 100 ticked on a second hazzan's singing, a skipped word mostly "couldn't hear". All three ears hear singing
far less well than reading, and it is the singing more than the recording (`bench/earlook.py`: the take's words, and
the hazzan's own line as the same ears heard it — `out.ref.words` of the kept answers):

| a word of two consonants or more: median score (share at .6 or more) | phone ear | letter head | vowel head |
|---|---|---|---|
| Rabbi Alouf reading his own pasuk (the hazzan's side of 450 takes) | .91 (94%) | .94 (98%) | .97 (99%) |
| Faraj Samra reading it, on a phone (the take) | .85 (85%) | .72 (75%) | .92 (93%) |
| the archive's main recording singing its own line (the hazzan's side of the 154 sung takes) | .64 (54%) | .66 (60%) | .66 (61%) |
| the second recording singing it (the take) | .50 (38%) | .44 (30%) | .53 (42%) |

One ear alone tells a said word from a word of another line at AUC .93–.95 on read takes (Faraj on a phone; the
haftarot reader .90–.94) and .77–.79 on sung ones (the best of the ears: .94 and .81). The phone ear and the base
under the two heads were taught on read speech, by others. The letter head itself WAS raised on the archive's sung
lines (§11, §19: 3,510 lines of every synced recording, nine pizmonim in ten held in — so most of these very
recordings; the sung test flatters it if anything) and hears the main recording's singing no better than the phone
ear, which never heard a pizmon (.66 against .64). So "teach the letter head more sung lines" is not the next step:
that is what was done in October, on the frozen features of a model of read Arabic, and this is what it gives. What
is left for pizmonim: an ear whose BASE knows singing (a model trained on songs as well as on speech; Whisper is the
candidate — a download and a cost per check, David's to approve), or the base itself taught on sung lines (a GPU
job, not this bench's). And one thing the sung test cannot say: how a student's own phone take compares with a
second archive recording (old tapes, some with a room or instruments behind the voice).

Bench: `exam_pizmon.py wline` / `rivalpage`; `wordfit.py model ... rival= floor=` (written into `words.py` by
`ship`); `rule_baseline.py` now gives the rated tallies the rival evidence of the rows; `t_words.py` checks the new
guard (opens only above the floor and only with the witness; never opens "missing").

## 46. Sung lines: not the weights, not the tempo — the take against the hazzan's own sound (Dec 9, v6.3)

§45 ended on "the rules are near what these ears allow". Three checks of that, and then a fourth kind of evidence.

**1. The weights.** Would the tick's logistic do more for sung lines if its fit had seen sung lines? 8 folds by
pizmon, `said` ≥ .5 under v6.2's guards, on the held-out pizmonim (154 right takes, 153 of another line, 111 cut
words): v6.2's own weights 54% of the right words (1.1% of another line's, 5.4% of the cut words); read rows + the
sung rows ×5 / ×20: 53%; the sung rows alone: 57% (1.0%, 5.4%). And a sung-only logistic with no hard guard, fitted
with another line's words and the cut words among the not-said, the rival-line number among its facts: 47% / 57% /
70% of the right words at the bar that lets 1% / 2% / 5% of another line's words through. v6.2 is on that curve.
With what the ears give, the rule is where it can be.

**2. The take itself changed before the check** (`bench/degrade.py`: `tempo=`, `pitch=`; 54 right sung takes, two
lines of each pizmon): as they were, words ticked 64.0%; 1.25 times faster (the pitch kept) 63.6%; 1.5 times 61.4%;
three semitones lower (the tempo kept; the formants move with the pitch) 45.5%. Every ear's median within .03 for
the tempo, .10 to .13 lower for the pitch. Nothing to gain there.

**3. What the hazzan is to the checker.** Until v6.2 he entered a word's verdict through letters: the phone ear wrote
his line as phones, and those phones were looked for in the take (`fit`, `app.fit_against`). On a sung line that ear
hears the hazzan himself poorly (§45: .64 where Rabbi Alouf's reading is .91), so the student is measured against a
garbled string — `fit` is the weakest fact on sung lines (a said word against a word of another line: AUC .74; the
ears .77–.79).

**4. Nothing written down** (`like.py`, `bench/like_lab.py`). The phone model's hidden layer of the take and of the
hazzan's line, each frame with the clip's own mean taken off and made of length one; the product of two frames is
their likeness; a DTW path of most likeness between the two audios — every frame of the hazzan's line, first to
last; the take free to begin before the line and to go on after it; per hazzan word (his own word times) the mean
likeness along the path, each hazzan frame weighed by how much of it is sound and not the model's blank (`like`),
the same against what those hazzan frames are like to the whole take (`c`), and how much of the take the path gives
the word against its length in the hazzan (`st`). On the sung exams of §45 (words of two consonants or more; no
training anywhere in this — the features are the model's as it came):

| one number alone | a said word against a word of another line (AUC) | take by take | against a cut word |
|---|---|---|---|
| the best of the ears / the phone ear / the letter head / the vowel head | .807 / .769 / .783 / .787 | .87 / .83 / .86 / .85 | .82 / .82 / .78 / .81 |
| the hazzan's phones in the take (`fit`) | .736 | .77 | .78 |
| **the likeness, layer 12 of 24** | **.842** | **.90** | .80 |
| ... layer 18 / layer 24 / layers 12 and 18 together | .831 / .848 / .839 | .88 / .88 / .89 | .79 / .81 / .79 |
| ... the path held at both ends of the take | .817 | .85 | .76 |
| ... the clip's mean not taken off | .852 | .90 | .80 |
| ... the phone posteriors (blank left out) instead of the layer | .812 | .84 | .78 |
| ... layer 12 projected to 128 / 64 / 32 numbers (random) | .837 / .851 / .845 | .89 / .90 / .90 | .81 / .76 / .77 |
| ... as the server computes it (`like.py`: 128 numbers, a fixed matrix of signs) | .841 | .90 | .77 |
| the rival-line test (the take against the pizmon's other lines), take by take | | .956 | |

A logistic over the server's facts, 8 folds by pizmon: AUC .876; with the likeness .895. It is one more ear, a
better one than the others on singing, and it does not go through a transcription of anybody — not a cure: a second
hazzan's sung word is like the first hazzan's at a median of .52, a word of another line at .25.

**The bench checked its labels again, by sound.** 36 of the 154 "right" takes are unlike the hazzan's line as filed
(the words' median likeness under .4). Each was laid against EVERY timed line of the hazzan's recording (the whole
line's likeness along the path): 11 are most like their own line, 5 are like another line of his at .45 or more and
.12 over the filed one, the rest like none (another rendition, a poor tape). Those five were then checked as the
page against the other line's words: **pizmon 153 line 4 is its line 5** (0 of 3 words ticked as filed, 3 of 4 as
line 5; its line 3 the same way), **pizmon 389 line 0 is its line 1** (1 of 4; 2 of 2) — three more takes whose
second recording's line times are off, left out from here on (`replay.PZ_BAD`: eight in all; 151 right takes). The
other two (45:2, 285:45) have the filed line's WORDS (4 of 4 and 2 of 2 ticked) and another line's SOUND: there it is
the main recording's clip that is off — the hazzan's own line is heard at .33 where the take is heard at .87. By how
well the ears hear the hazzan's own clip: at .7 or more (106 takes) the take is like him at .55 and v6.2 ticks 69% of
its words; at .5 to .7 (26 takes) .51 and 50%; under .5 (19 takes) .33 and 49% — pizmon 220 line 3 (.05), 260:1,
69:17, 45:2, 20:4, 260:5. **Some of the site's line times are off by a line, in main recordings too**; a student on
such a line is measured against — and hears — the wrong clip. (A scan of the whole archive for this is a job of its
own: every line of every main recording against its own text and its neighbours'.)

**Another word sung in a word's place** (`exam_pizmon.py repl`, new): the word's span replaced by another word of
the same second recording, from another of its takes (0.7 to 1.3 times as long, other consonants). And a plant has
a certainty now (`agree`): the server's span of the word against the path's (the right run's `out.like` t0, t1) —
where the two placements share less than .6 of the span, one of them is off and the cut or the splice may have
missed the word (47 of the 109 cut words, 57 of the 149 replaced). Such a plant is neither said nor not said: left
out of the fit, and counted apart.

**v6.3: a sung line's own tick.** A pizmon line — no nikud, and a likeness to the hazzan in the answer — has a
logistic of its own (`words.MODEL['sung']`, fitted by `wordfit.py sung`). Said: the right line's words and the said
words of a take with a planted word (1,038). Not said: every word of a take of another line (566), and the planted
words whose placement is certain, eight times each (62 cut, 92 replaced). Fifteen facts — best, vskel, fit, the two
"an ear is sure" facts (ph, hd), the two whole-line tests, n, the foreign consonants, the rival-line number, and
four of the likeness: the word's (+4.9), its take's (−2.9: a word is judged against its own take), the contrast
(+4.3), the stretch — as good out of fold as the tick's twenty-seven with these added. Its bias is moved so that .5
is the bar that lets 2% of another line's words through. Three rules around it (`words.rate`):
- it ADDS to the reading logistic's number (the better of the two) ...
- ... except in a HOLE — the take is like the hazzan (the other words' likeness at .4 or more) and this word is not
  (under them by .15 or more): there the reading logistic is not asked (`lkhole`). On sung lines it ticks one
  replaced word in ten, since v6.1;
- a word that is LIKE the hazzan's own word (.4 or more) is not called missing (`lkgone`): of the 18 cut words
  called missing on the sung exam 17 are under .35; of the 9 said words called missing, 3 are at .45 or more.
A line with nikud is not asked any of this: read lines keep the rule they were measured with.

The page, counted by `wordmarks.py` on the 151 / 150 / 138 / 149 takes — all four exams through the server of this
branch (`pz3_right`, `pz3_wline`, `pz3_skip`, `pz3_repl`; the fit is from these answers); v6.3 out of fold — every take rated by the
sung logistic that was fitted without its pizmon, its bar set on the others (`wordfit.py sung FOLDS=`,
`wordmarks.py RATE_FOLDS=`):

| sung lines | v6.0 | v6.1 | v6.2 | **v6.3** |
|---|---|---|---|---|
| the right line: said words ticked | 43.9% | 59.4% | 64.0% | **70.6%** |
| ... called missing (of 677) | 14 | 5 | 5 | 3 (the shipped weights, in sample: 5) |
| ... takes with every word ticked (of 151) | 16 | 46 | 55 | 59 |
| another line of the pizmon: "not this line" / its words ticked where that is not said (of 568) | 27 / 8.1% | 27 / 8.6% | 27 / 8.6% | 27 / 10.4% |
| a word cut out (109): missing / ticked | 18.3% / 0.9% | 17.4% / 3.7% | 16.5% / 5.5% | 16.5% / 4.6% |
| ... the 62 certain cuts: missing / ticked | 11 / 0 | 12 / 1 | 12 / 1 | 13 / 1 |
| another word in its place (149): missing / ticked | 15.4% / 3.4% | 8.1% / 8.1% | 8.1% / 9.4% | 8.1% / 10.1% |
| ... the 92 certain ones: missing / ticked | 13 / 3 | 9 / 7 | 9 / 9 | 9 / 7 |

Seven words in a hundred more for a singer who sang the line, two fewer called missing, the planted words as before
or a little better, another line's words ticked a little more often (2% is the bar). A small step again — and the
table says what no version does on a sung line: a word that was skipped or sung wrong is called missing one time in
six to twelve, and is otherwise "couldn't hear".

Other settings, out of fold (said words ticked / certain cuts ticked of 62 / certain replaced ticked of 92): the
planted words three times each instead of eight, 74.4% / 4 / 10; five times, 73.0% / 3 / 9; the bar at 1%, 70.5% /
2 / 10 (no hole rule); the sung logistic as the tick's ONLY number on a sung line, 65.9% / 1 / 5; no hole rule,
72.8% / 2 / 10; the planted words of doubtful placement in the fit too, 69.4% / 1 / 7. (These from the kept answers
of v6.1's server with the lab's likeness put in; the table above from the server's own — the two fits' weights
differ by .1 at most, the counts by a word or two.)

The sung exams' words are a committed row file now (`tools/exam_sung_rows.json`, `bench/rows_out.py`: 2,742 words of
588 takes, each with its likeness), so `rule_baseline.py` — the push check — fails when a change to the rules moves a
sung tally, as it does for the read ones.

**The same sung takes through a phone, and in another voice** (three lines of each pizmon, 82 right takes; `DEGRADE`
on the take only — the hazzan stays as he is; the pitch shift moves the formants with it: a crude other voice):

| the take | said words ticked: v6.2 | **v6.3** (out of fold) | a said word's likeness to the hazzan (median) | its best ear |
|---|---|---|---|---|
| as it is | 61.7% | **68.8%** | .50 | .64 |
| as a phone in a room sends it (echoes, noise 20 dB under, Opus 24 kb/s) | 51.0% | **60.2%** | .48 | .54 |
| four semitones up | 43.4% | **52.0%** | .42 | .49 |
| four semitones down | 35.5% | **41.4%** | .39 | .47 |

The phone costs the ears a tenth of their level and the likeness almost nothing; another voice costs both. Takes of
another line through the phone (81): its words ticked 5.7% (v6.2) and 7.3% (v6.3) where the page does not say "not
this line" — less than as recorded (7.5% and 9.7%).

**The real server.** The dev server of this branch: the likeness it sends is the lab's to the third decimal (699
words of 159 takes: median difference 0, the largest .09), every ear's number on those takes is what the server of
v6.1 gave (721 of 721 words), and its `said` and `gone` are the replay's on every word (26 of 26 sung takes, 130
words; `replay.py --live`). The page tests on Tehillim (`t_rule.py`, `t_canthear.py`, `t_wrongline.py`) as before.

**Not done, and next.** (1) The same comparison with another model's frames: any network's hidden layer can be laid
against the hazzan's this way. The Arabic model's layer 12 (the base under the two heads, already computed for
every take) was tried after the fit: alone it is the better frame — a said word against another line's at AUC .867
(the phone model's .843), take by take .92 (.90), against a cut word .82 (.78); layer 18 .83; the two models' likeness
averaged before the path .85. In the sung logistic itself (the same fit, out of fold, the sung logistic's own number
over its bar): with no likeness at all 54.7% of the right takes' words, and 9.8% of the certain replaced words; the
phone model's frames (shipped) 61.9% and 3.3%; the Arabic model's 65.1% and 3.3%; both 63.8% and 3.3% — the likeness
is what tells a replaced word, and the Arabic frames are worth three more words in a hundred. That swap is one
line in `app.py` and every sung exam through the server again: left for the next round, together with — above all —
a model raised on songs as well as speech (Whisper's encoder: a download and a second or two a check; David's to
approve), so that the frames are chosen once, among all three.
(2) The likeness on READ lines: the server sends it for Tehillim too (a reader against Rabbi Alouf's pasuk) and no
rule reads it yet. (3) A scan of the archive's line times with it (above). (4) David's own sung takes: a second
hazzan's old tape is not a student's phone.

## 47. A third reader: Abraham Shmuelof's Tehillim (Dec 9)

David's pick of Nov 26, and his yes of Dec 9 for the recordings (archive.org `HebBible_AShmuelof`, CC BY-NC-ND 4.0:
testing only). The first bench had him (§31, §38); it was lost with its machine. Now: 50 perakim lined up (every
third one, 100 minutes; `align.sh`: 96.2% of the units placed, mean p .86), and five exams through the server of
v6.3 (`chain.sh ... shm`): his correct reading as recorded and as a phone in a room sends it (200 pesukim each), a
word cut out, another word of his spliced in its place (150 each, on the phone, by the server's own spans), another
pasuk of the perek (94). No fit has seen him: the weights of v6.1 are from Faraj's perakim 1–55 and the older rows.

| Shmuelof | v6.0 | v6.1 | v6.2 = v6.3 (a line with nikud) |
|---|---|---|---|
| correct, as recorded (200 takes): said words not ticked / takes with one / called missing | 0.6% / 4.5% / 0 | **0.2% / 1.5% / 0** | the same |
| correct, on a phone (200): the same three | 5.4% / 33.0% / 6 | **1.5% / 9.0% / 0** | the same |
| a word cut out (150): told missing / "couldn't hear" / ticked | 63.3% / 36.0% / 0.7% | **83.3%** / 16.0% / 0.7% | the same |
| another word in its place (150): told missing / "couldn't hear" / ticked | 38.0% / 57.3% / 4.7% | **51.3%** / 42.7% / 6.0% | the same |
| another pasuk (94 takes): "not this line" | 94 | 94 | 94 |

What v6.1 did for Faraj and for the haftarot reader it does for a third voice: a said word left unticked on a phone
take one time in eleven instead of one in three, no said word called missing (6 before), a skipped word told more
often, not less, and the replaced word ticked as rarely as it was (9 of 150 against 7).

**The likeness on read lines** (the server of v6.3 sends it for Tehillim too: Shmuelof against Rabbi Alouf's pasuk;
no rule reads it yet). A said word: median .57, 91% at .4 or more; a cut word .23 (2% at .4 or more), a replaced
word .27 (8%), a word of another pasuk .24 (5%). Alone it tells a said word from a cut one at AUC .964, from a
replaced one .951, from another pasuk's .950 — the best of the ears: .992, .973, .948. On reading the ears lead,
and the likeness is a fourth opinion of nearly their strength that goes through no letters: the place to try it is
the replaced word (told half the time) — a fit for "missing" with it, once Faraj's exams have been through this
server too. Two simple uses were counted and are not worth it: "not missing at .4 or more" spares no said word (none
is called missing) and 7 words that were not said; "a tick at .5 or more" gives 13 of the 38 unticked said words
their tick, and 2 planted ones.

**A read line that arrives without nikud** is taken for a sung one by v6.3 (no nikud, a hazzan: `words.rate`) and
gets the sung logistic. Safe: his phone takes replayed with their nikud evidence taken away — said words ticked
98.9% (with nikud 98.5%; without it under v6.2 97.6%); the cut word ticked 5 of 150 (1) and told missing 122 (124);
the replaced word ticked 11 (12 without nikud under v6.2; 9 with nikud), told missing 74 (78).

**David, Dec 9, evening** (four taps): **merge** — v6.3, with v6.2 in it, is `main` from this commit on (his part is
still `update.sh` on the Mac, which runs 5.7). **Whisper: yes, download** (OpenAI's `whisper-base` and
`whisper-small` from Hugging Face, into the bench only) — to be tried as the frames of the likeness, and as an ear.
**His own sung takes: not now.** **Scan the archive for line times that are off: yes** (the synced recordings from
pizmonim.org into the bench — 1,121 files of 445 pizmonim; nothing published). Next: §48.

## 48. Whisper as an ear for sung words (Dec 9, evening — the bench only)

David's yes brought OpenAI's Whisper into the bench in two sizes: `whisper-base` (74 M weights, 295 MB) and
`whisper-small` (244 M, 971 MB) — from Hugging Face, the weights once (safetensors) with the config and tokenizer
files; Apache-2.0. Nothing of it is in the checker. It was asked two things, on the sung exams of §46 (151 right
takes, 150 of another line, 138 with a word cut, 149 with another word in its place — the answers of the v6.3
server; second recordings from the archive against the main one):

1. **Its frames in the likeness.** The encoder's hidden layers, projected and compared with the hazzan's along
   `like.py`'s path, exactly as the phone model's layer 12 is (`wl<layer>`).
2. **Its opinion of the words** — which the other ears cannot give, because Whisper reads Hebrew. Teacher forcing:
   the decoder is handed the line's own words (Hebrew, no timestamps) and asked, word by word, how likely each is
   GIVEN THE SOUND; the same question with no sound (two seconds of silence) says what the words alone make likely.
   The difference is what the sound adds to the word: `wg` (mean over the word's tokens of log p(token | sound, the
   words before) − log p(token | no sound, the words before)). No alignment, no table of letters to sounds, no nikud:
   the unpointed line as the archive has it.

**Each fact alone** (AUC of a said word, 552 of them with two consonants or more, against: a word of another line,
566 / a cut word, 62 certain plants / a replaced word, 92 certain plants):

| | another line's | cut | replaced |
|---|---|---|---|
| the best of the three ears | .810 | .868 | .792 |
| fit (the hazzan's phones looked for in the take) | .738 | .822 | .716 |
| the likeness on the phone model's layer 12 (v6.3, `lk`) | .843 | .823 | .843 |
| the likeness on the Arabic model's layer 12 (§46) | .867 | | |
| the likeness on Whisper base, layer 5 of 6 | .872 | .841 | .850 |
| the likeness on Whisper small, layer 10 of 12 | **.886** | .861 | .864 |
| Whisper base's word (`wg`) | .859 | .874 | .847 |
| Whisper small's word (`wg`) | **.904** | **.885** | **.879** |

The layers: Whisper's first layers know where a frame is in the window and not what is said in it (base 2-3 and
small 2-6: AUC .55 — two clips are alike frame for frame whatever they hold); the layer before the last third is the
one (base 4-5: .87; small 10: .886, 8: .839), and the last falls back (base 6: .809, small 12: .805). Take by take
(the median of a take's words): `wg` tells a right take from another line at .941 (base) and .946 (small); the
phone model's likeness at .895.

**In the sung logistic** — the same fit as `wordfit.py sung` (the certain plants ×8, the bar where 2% of another
line's words pass, 8 folds by pizmon), the logistic alone, out of fold; of the right takes' 677 said words, how many
are over the bar, and how many of the planted ones:

| the likeness facts in the fit | said words over the bar | another line's | cut (of 62) | replaced (of 92) |
|---|---|---|---|---|
| none | 54.7% | 2.8% | 3.2% | 9.8% |
| the phone model's frames (**v6.3**) | **61.9%** | 2.3% | 1.6% | 3.3% |
| the Arabic model's frames (§46) | 65.1% | | | 3.3% |
| Whisper base: layer 5 frames | 65.3% | 2.8% | 3.2% | 4.3% |
| Whisper base: word scores | 69.6% | 2.5% | 4.8% | 9.8% |
| Whisper base alone: frames + word scores | 74.6% | 2.8% | 1.6% | 8.7% |
| v6.3's + Whisper base: frames + word scores | 74.2% | 2.1% | 3.2% | 7.6% |
| Whisper small: layer 10 frames | 69.9% | 2.7% | 3.2% | 6.5% |
| Whisper small: word scores | 75.5% | 2.7% | 9.7% | 10.9% |
| Whisper small alone: frames + word scores | **78.7%** | 1.9% | 1.6% | 5.4% |
| v6.3's + Whisper small: frames + word scores | **79.2%** | 2.8% | 4.8% | 4.3% |

(word scores = `wg`, the median `wg` of the take's other words, the hazzan's own `wg` on the word, the raw
log-probability; frames = the likeness, the other words' median, the contrast, the stretch — as v6.3's four.)

So: of a hundred words that were sung, the sung logistic of v6.3 can tick 62; with Whisper base 74-75; with Whisper
small 79. The price is in the replaced word: 3 of 92 pass today, 4-5 with small, 7-8 with base (a cut word: 1 of 62
today, 1-3). The word scores alone let the planted words through (a decoder that is told the line expects its
words); it is with Whisper's own frames beside them that the cut word stays out. These are the logistic's numbers,
not the page's (the page adds the reading logistic and the hole rule: 70.6% by `wordmarks.py` for v6.3) — the page's
come when the facts are in `words.py`.

**The cost** (one thread of this bench, the scan running beside it; an 8.6-second line): base — encoder 0.8 s, a
decoder pass 0.2 s; small — 2.8 s and 0.5 s. Whisper's window is 30 s whatever the clip; cut to the clip (+1 s of
the padding's silence, at least 6 s; the encoder's own layers on the shorter input): base 0.22 s + 0.08 s, small
0.69 s + 0.23 s.

**Three things settled before it was built** (small):

- *The cut window gives the same facts.* What the sound adds to a word, the full window against the cut one, on the
  takes done both ways (292 said words): r = .971, medians +2.45 and +2.47, over 0.5 in both or in neither 97.9%
  (the hazzan's own lines: r = .982, medians +2.62 both). The fit below is on the cut window's facts.
- *The Name.* It is written יי and sung "Adonai", and asked for the letters יי Whisper cannot find them in the
  sound: the sound adds −0.2 nats to the Name on the takes and −1.1 on the hazzan's own lines (8 lines of the right
  exam hold it), where the line's other words get +2 and +3. Asked for by its sound: אדני +1.3 / +0.9, אדוני
  +1.9 / +1.8, **אדונאי +2.6 / +2.4** (over 0.5 on 8 of 8 takes and 7 of 8 hazzan lines), השם −0.7. So Whisper is
  asked for אדונאי, after the Name's prefix (`app.whisper_words`; the other ears go on listening for אדני).
- *The letters as written.* The other ears are asked for sounds, and a final letter is its plain form to them;
  Whisper reads words, and is asked for them with their final letters (לך, not לכ — a test caught the first run of
  the facts being made with `he_letters`).

### v6.4 (merged Dec 9: David said merge): Whisper in the server, and the sung logistic fitted with its facts

`wh.py` is the ear (the model loaded beside the server's start; `DK_WHISPER=small | base | off`; a check that comes
before it is there, a clip over 30 s, a server without it: answered as v6.3). On a sung line with a hazzan —
no nikud — `run_check` asks it for the take (`wh.Ear.hear`: its layer-10 frames as `like.feat` keeps them, the
words' log-probabilities with the sound and without) and for the hazzan's line (kept beside his analysis:
`ref_<hash>.wh_small.npz`), and sends `out['wh']` = `wh.facts`: `g` (what the sound adds to each word in the take),
`gh` (in the hazzan's own line), `lp`, and `like` (the word against the hazzan on Whisper's frames: like, c, st —
`like.against` on the two clips' frames, the hazzan's sound read at Whisper's 50 frames a second). `words.py`:
eight more facts (`wg`, `m_wg`, `wgh`, `wlp`, `wl`, `m_wl`, `wlc`, `wlst`) and `MODEL['sungw']`, the sung logistic
over v6.3's fifteen and these, used where the answer carries Whisper's facts (else `MODEL['sung']`, untouched).
The hole rule and "not missing when like the hazzan" are v6.3's, on the phone model's likeness.

The facts for the fit were made from the kept exams without running them again: `bench/wh_exam.py` rebuilds the
audio each take was sent with (the cut, the spliced word, the phone's degradation by the same seed) and calls the
server's own lines (`wh.Ear.encode / heard`, `wh.facts`, `app.whisper_words`) — exams `pz4_*` = `pz3_*` + `wh`.
(The rebuilt degraded audio is the audio that was sent: on it the phone model's likeness comes out as the kept
answers have it — max difference .05 for the phone, .03 and .015 for the two pitch shifts, and .07 to .12 for a
shift of one semitone less.)

**The fit** (`WH=1 wordfit.py sung`: the same recipe as v6.3's — certain plants ×8, the bar where 2% of another
line's words pass, L2 1, 8 folds by pizmon; 2,015 words of 32 pizmonim). Out of fold, over the bar: said words
79.4% of 1,295 (v6.3's facts on the same rows: 60.4%), another line's 2.3% (2.3%), a cut word 6.5% of 62 (1.6%), a
replaced word 5.4% of 92 (3.3%). The weights: `wg` +4.02 and `wl` +4.05 lead, with `wlc` +3.07, `lkc` +3.00,
`lk` +2.56 (it was +4.99), `m_lk` −2.49, `best` −2.12, `m_wl` −1.71, `ph` +1.69, `xtra` −1.50, `wgh` −1.39 (a
word the hazzan's own line gives Whisper easily counts for less in the take), `vskel` +1.28.

**What the page shows** (`wordmarks.py`, each take rated by the logistic fitted without its pizmon):

| the sung exam (second recordings against the main one) | v6.3 | v6.4 |
|---|---|---|
| right takes (151; 677 said words): ticked | 70.6% | **82.6%** |
| ... "couldn't hear" / called missing | 29.0% / 3 words | 17.0% / 3 words |
| ... takes with every word ticked | 59 | **93** |
| another line (150 takes): "not this line" | 27 | 27 |
| ... its words ticked where the line is not told (568) | 10.4% | 10.7% |
| a word cut out (109; 62 certain): ticked / of the certain | 4.6% / 1 | 11.0% / 4 |
| ... called missing, of the certain | 13 | 13 |
| another word in its place (149; 92 certain): ticked / of the certain | 10.1% / 7 | 14.1% / 6 |
| ... called missing, of the certain | 9 | 9 |

(The shipped weights, in sample: 82.9% ticked, 3 called missing; a certain cut word ticked 2 of 62, a replaced one
5 of 92.) The price of twelve more ticks in a hundred is the cut word: 4 of 62 certain plants ticked where v6.3
ticked 1 (all plants: 12 of 109 against 5). The replaced word is where it was. Stricter fits were counted
(`CUTW`, `MISS`): plants ×16 with the bar at 1% ticks 76.8% and no certain cut word (5 replaced), plants ×8 at 1%
ticks 79.3% and 2 cut words — and both call 4 or 5 said words missing instead of 3 (a word the sung logistic no
longer ticks falls to the reading's "missing"). The recipe of v6.3 was kept: David's first complaint is the said
word that gets no tick.

**Does it hold away from home?** The same 82 takes as they were, as a phone sends them, four semitones down and up
(out of fold; said words ticked): v6.3 68.3 / 59.9 / 41.4 / 52.0% → v6.4 **79.9 / 73.4 / 65.7 / 70.8%** — the
pitch that cost v6.3 a third of its ticks costs v6.4 a sixth; another line's words ticked where the line is not
told: 9.7% → 9.4%, on the phone 6.9% → 7.3%. And a voice the fit never heard (`loho.py`: each second-recording
hazzan rated by a logistic fitted on the other six; the logistic alone): said words over the bar 63.2% → **78.0%**
of 677, another line's 2.1% → 2.7%, cut 2 → 3 of 62, replaced 4 → 5 of 92; every one of the seven gains
(Shrem 65 → 77, Menaged 43 → 54, Sayegh 75 → 85, Cabasso 64 → 84, Archives 78 → 93, Kairey 73 → 93, Tawil 28 → 72).

The said words that are still called missing were looked at with Whisper's facts: on all of them the sound adds
nothing either (−0.2 to +0.1 nats, in takes whose other words get +1 to +4) — Whisper does not hear them, the
ears do not, and they may not have been sung at all (a second recording does not always sing every word the main
one does; a clip may begin a word late). No veto of "missing" by Whisper was built on them.

**On the real server** (the dev server of this branch, Whisper small loaded before the first check; a sung exam of
one line a pizmon, 26 takes, 135 words): every take came back with Whisper's facts; what the sound adds to a word
(`g`) and the hazzan's own (`gh`) are the offline facts to the third decimal on every word (the fit's facts are the
server's); the likeness on Whisper's frames differs by a median of .000, .014 at the 95th percentile, .11 at most
(the hazzan's sound per frame is read from his cache there and from kept posteriors here); `replay.py --live`: 26 of
26 takes carry the replay's "said" and "gone" on every word. A pasuk sent with its nikud comes back without `wh`
and with the numbers of v6.3; the same take sent without nikud gets Whisper's facts (the Name in it, asked for by
its sound: +2.8 nats). The page tests (`t_rule`, `t_canthear`, `t_wrongline`, `t_strict_ui`): no errors. A check of
a sung line took 25 s with the scan's two processes beside it on the bench's two cores (v6.3 alone: 4 to 7 s;
Whisper's share is about 1.5 s of it).

**A leak found by the scan and closed in the server too.** The decoder was asked with its cache on (the library's
default), and the cache's objects were freed only when Python's collector came round: a scan process grew by 2 MB
a clip and was stopped by the machine at 4 GB. `use_cache=False` in `sync_scan.py` and in `wh.Ear.words` (the
numbers do not change: the cache is for generating, and nothing is generated here); the scan also collects after
every recording.

## 49. Are the archive's line times right? A scan of every timed line (Dec 9, evening)

The checker cuts the hazzan's line by the site's sync events — the first event of the line, up to the next event
(`app.sync_lines`). An event that points at the line before or after hands the student ANOTHER line as his hazzan,
and the sung exams met such clips one at a time, by ear (§45, §46: eight second-recording takes and six probable
clips of main recordings, in 32 pizmonim). David, Dec 9: scan them all. The synced recordings came from
pizmonim.org into the bench (1,121 files of 445 pizmonim; **2.7 GB** — I had told him "roughly 1.2 GB": the files
are the ones asked about, the size was my guess from a sample and it was wrong); nothing of them is published.
16,649 line events.

**The method** (`bench/sync_scan.py`). Two ears, each asked the same question of an event's clip — do the words
of the event's own line fit this sound better than the words of the lines around it (two each side; a line with
the same words is not a rival)?
1. *Whisper* (base, the bench only) hears every clip: per line the mean over its words of what the sound adds to
   them (§48's `wg`). The margin is the own line's number less the best neighbour's. Where a neighbour wins, every
   line of the pizmon is scored once more (a line farther off may be the one). The own line is also kept word by
   word (a first or last word the sound adds nothing to: a time a little late or early).
2. *The phone ear* (the server's own; `srvtext.py` reads `app.py`'s consonant skeletons without loading the
   server) gives the second opinion wherever Whisper's margin is under zero: the best CTC path of the own line
   against its neighbours', per frame.
An event is doubted for **another line** when both margins are under their bars (Whisper −0.3, the phone ear
−0.02), or when a line farther off beats the own one on both; **sure** when both ears name the same line. Two more
kinds are counted: a clip **too short** to hold a line (under 1.5 s — a fact, not a judgement), and a line **not
heard** (the sound adds nothing to its words, by Whisper alone: one ear, and it hears a choir or a loud band
poorly — counted, not listed as a finding).

**What the margins are worth** was measured before the scan, on the sung exam's clips, where every line of the
pizmon was scored on each clip (151 second-recording takes and their 151 hazzan lines from main recordings — the
six clips already known as probably mis-timed left out of the "right" side): a clip under its own label is a
right time; the same clip under the label of the line before or after is a time off by one line.

| | the clip's own line is first among its neighbours | off-by-one against right: AUC | found at 1% / 2% / 5% false |
|---|---|---|---|
| the phone ear, main-recording clips | 86.8% | .976 | 47 / 53 / 94% |
| Whisper base, main-recording clips | 91.4% | **.993** | 82 / 89 / 94% |
| the phone ear, second recordings | 88.7% | .967 | 23 / 57 / 85% |
| Whisper base, second recordings | 90.7% | **.988** | 80 / 89 / 95% |

Both ears must say so (Whisper < −0.3 and the phone ear < −0.02): 87% of the off-by-one found on main-recording
clips and 2.8% of the "right" ones flagged (4 of 145 — and those four are three lines of one pizmon and one more,
which may well be off themselves); on second recordings 80% found, none of 151 right ones flagged. (Alone, either
ear prefers a neighbour on one right clip in ten: singing is hard to hear, and no single ear makes a list.)
The line not heard: the sound adds less than nothing to the own line's words on 2.8% of the right main-recording
clips and 6.0% of the second recordings' — too many for a finding by one ear.

**The window.** Whisper's encoder is made for 30 seconds, so a 5-second line costs what a 30-second one does:
1.45 s a clip on one thread. Cut to the clip (+1 s, at least 6 s): 0.49 s, and the same verdicts — the two margins
on 120 clips r = .98 (main recordings) and .96 (second), the same sign on 100% and 98%, off-by-one AUC .989 and
.981 against .988 and .988. The scan runs on the cut window, as two processes of one thread (two small models side
by side use two cores better than one model on two threads).

**Caveat kept:** the scan asked Whisper for the Name as it is written (יי), which it cannot find in the sound
(§48) — a line that ends in the Name loses a little of its own margin; the bars are far enough for one word in a
line, but a two-word line with the Name is the weakest case.

**What the scan found** (Dec 9, 21:35; `sync_scan.py report`; the findings: `tools/sync_findings.json` and `.md`).
1,121 recordings of 445 pizmonim, 16,649 line events — 6,063 of them the checker's own clips (the main recording,
the line's first event). 16,471 clips heard.

| | events | in main recordings | the checker's clips |
|---|---|---|---|
| **another line in the clip** (both ears) | **787** (4.7%) | 325 | 282 |
| ... sure: both name the same line and Whisper hears it there (+1 nat a word) | 336 | 157 | 145 |
| **too short to hold a line** (under 1.5 s) | **178** (1.1%) | 72 | 61 |
| the line not heard (Whisper alone — counted, not a finding) | 575 (3.5%) | 187 | 164 |

**343 of the 6,063 lines the checker can be asked about with the main recording (5.7%) have a clip that holds another
line or is too short** — one line in eighteen is checked against a hazzan who is singing something else. A finding in
431 of the 1,121 recordings and in 246 of the 445 pizmonim.

On the way there: Whisper gave a neighbour more than the own line on 1,941 clips (11.8%), by its bar or to a line
farther off on 1,498 (9.1%); the phone ear, asked about those, has a neighbour ahead on 1,065 (71%), and by its own
bar on the 787. The shape of the 787 says they are not noise: the line named is the line AFTER 239 times and the line
before 45 (of the sure ones; noise would not take sides) — an event set a line late, or a first line sung before the
first event; 17% are a recording's first event or a pizmon's first line; 28% stand in runs of two to five consecutive
events with the same shift (a stretch of times moved together: `133 el norah.mp3` 10 of 22 events, `485 Shrem2` 11 of
25, `142 md cd01 09` 10 of 19, `464 Eliyahou` 10 of 24, `420 yaheed umyuhad corrected` 10 of 19); their clips are
short (a median of 3.5 s against 5.4 s; under 3 s: 35% against 13%). Main recordings and the others alike (4.6% and
4.9% of their heard events). Three or more in 103 recordings.

**Against what was known before.** The eight second-recording takes the bench had left out as filed under the wrong
line (§45, §46 — found by ear and by sound, one at a time): the scan calls six of them another line (four sure, two
probable) and the other two not heard. The six main-recording clips §46 had noted as "probably" mis-timed (the ears
found almost none of the line's words in them): two are findings (45 line 2: sure, it holds line 3; 260 line 1); in
two more Whisper hears the line well in its clip (69 line 17: the sound adds 1.5 nats a word; 20 line 4: 1.1) — the
suspicion there was the ears' deafness, not the time; the last two are under no bar. And the sung exam's own takes:
the scan doubts the hazzan's clip of 6 of the 151 right takes and the take's clip of 2 (7 takes) — the page's count
without them: said words ticked 70.0% (v6.3) and 82.3% (v6.4), against 70.6% and 82.6% with them (`hygiene.py`).
The exam was not standing on bad clips.

**Not a finding: the first word.** In a clip whose line is clearly heard, the sound adds nothing to the FIRST word
13% of the time, to a middle word 5% and to the last 5.5% — which would look like times set a little late. But the
sung exam's takes, cut a quarter of a second BEFORE the time, show the same (14.4% against 3.9%): Whisper's decoder
is weaker on the word it starts with. (Told which word is first, the sung logistic of v6.4 gains nothing: 79.4% →
79.5% over the bar.)

**What it is for.** (1) The site's data: each finding is an event of `lyrics.json` — its recording, its index, its
time, the line it is filed under and the line it sounds like. A human ear decides; David has a page of them with
the clip one tap away and three buttons (the Artifact "Line-Time Suspects"; its marks are kept in the page's own
store and can be read back; its source: `tools/bench/sync_page/`). (2) The checker: on a line with a doubted clip the
student is measured against another line's sound — a share of "the checker is wrong on a sung line" is this. With
v6.4 the server itself knows, at check time, what Whisper makes of the hazzan's clip (`wh.gh`): a hazzan line the
sound adds nothing to could be set aside before it is used. Not built. (3) Lines with no hazzan at all: a sung
logistic over the ears and Whisper's word opinion alone — nothing of a hazzan — ticks 75.5% of the said words out
of fold (with the hazzan: 79.4%; the ears alone: 54.2%), at the price of the planted words (cut 11%, replaced 12%).
Not built either; counted for the next round.

The lab's scripts behind these two sections (not general enough for `tools/bench`): `whfeat.py`, `wh2fit.py`,
`whpick.py`, `whpick2.py`, `whname.py`, `linepick_ph.py`, `offroc.py`, `fit4.sh`, `loho.py`, `hygiene.py`,
`livecmp4.py` — kept with the bench's other files (`lab_w_scripts_dec9b.tgz`), with the scan's raw answers
(`scan_dec9.tgz`: one file per recording, both ears) and the fitted models (`model_v64.json`, `sungw.json`,
`folds_sungw.json`).

**David, Dec 9, night** (three taps): **merge v6.4** — it is `main` from this commit on (his part is still
`update.sh` on the Mac, which runs 5.7; the Mac fetches Whisper small by itself, 1 GB, beside its start). **The scan's
list: "not sure what to do, help"** — so the page opens on ten of the sure findings among the checker's clips, one
a recording, drawn at random (a sample that grades the scan's "sure"; his taps are read back from the page's
store), and nothing goes to the site chat before that. **Next: all four** — missed vowels, a guard against a
hazzan clip that is not its line, sung lines with no hazzan, vowel notes on Pizmonim lines. The order taken: the
sung logistic with no hazzan first (the guard needs it: a line whose hazzan clip is set aside is a line with no
hazzan), then the guard, then the vowels. Next: §50.

## 50. v6.5: a sung line with no hazzan, and a hazzan clip that is not its line (Dec 9, night)

David's picks, in the order taken (§49's end). Both rest on Whisper's opinion of the take's own words, which needs
no hazzan (`wh.py`: `g`, what the sound adds to a word; `lp`, its raw log-probability).

**A line with no nikud and no hazzan** — a pizmon without a timed recording, a line of the page whose times are
missing, words typed into the lab page. Until v6.4 the server asked Whisper only beside a hazzan; such a line was
rated by the reading logistic and the two guards of v6.1/v6.2, which keep half of a sung take's words from their
tick. Now Whisper hears every line that comes without nikud (`app.run_check`; with no hazzan the answer's `wh` is
`{size, g, lp}` alone), and `words.MODEL['sungn']` is a sung logistic over the ears and those two numbers — nothing of
a hazzan.

- *The bench reads the kept exams as a server with no hazzan would have answered them* (`replay.no_hazzan`, `NOHAZ=1`
  for `wordfit.py`, `wordmarks.py`): the take's own analysis does not depend on the hazzan, so nothing is run again.
  Checked against the live server (27 takes sent with no `ref`, `exam_pizmon.py NOHAZ=1`): the take's facts, Whisper's
  numbers (to .000), every `said` and every mark of the page are the same in 26 of 26.
- *The facts.* v6.3's fifteen without the hazzan's four, plus `wg`, `m_wg`, `wlp` — and one more, **`m_best`**, the
  ears' level on the take's OTHER words: without it a word cut out of the take passes 7 times in 62 out of fold, with
  it 2 (in a take the ears hear well, a word they do not hear needs more from Whisper than in a take they hear
  poorly). The same fact added to v6.4's logistic with the hazzan does nothing clear (cut 4 → 2, replaced 5 → 7 of
  92): left as shipped. Tried and dropped: how far the word is under its take in Whisper's opinion (hinges on `wg`),
  the reading logistic's other take-level facts, and — a run of Whisper over all 588 takes — Whisper's OWN choice
  against the page's word (the margin of the word's tokens over the best other token, the share of its tokens that
  are Whisper's first choice, the entropy): alone they tell a said word at AUC .72 to .86 (`wg`: .90), and added to
  the logistic they move nothing (said 75.1% → 73.5–75.2%, replaced 13% → 11–13%).
- *The fit*, v6.3's recipe (certain plants ×8, the bar at 2% of another line's words, 8 folds by pizmon), out of fold:
  said words over the bar 75.1% of 1,295 (the ears alone: 54.4%), another line's 1.9% of 566, cut 3.2% of 62, replaced
  13.0% of 92. Stricter fits were looked at (plants ×16 with the bar at 1%: said 66%, replaced 7.6%).
- *A floor on Whisper's own evidence* (`MODEL['whmin']` = 1 nat). The logistic's facts mostly say what is AGAINST a
  word; a word of a take in which nothing at all is heard — no ear has a consonant, the sound adds nothing — gets
  .74 from it. So it speaks only where the sound adds a nat or more to the word. Out of fold that costs 3 points
  of said words over the bar (75.5% → 72.2%) and takes the replaced words from 13% back to 7.6%; on the page less
  than a point (below), because the reading logistic and the rule of v6.0 tick some of the same words.
- *The page, out of fold* (`wordmarks.py`, `NOHAZ=1`), the same four exams as §48, read with no hazzan:

  | | v6.4, no hazzan | v6.5 |
  |---|---|---|
  | 151 right takes: words ticked | 62.6% of 677 | **79.0%** |
  | … "couldn't hear" / called missing | 36.6% / 5 | 20.3% / 5 |
  | 150 takes of another line: "not this line"; its words ticked | 27; 8.6% of 568 | 27; 9.5% |
  | a word cut out: ticked (the 62 sure plants) | 3.7% of 109 (1) | 7.3% (3) |
  | another word sung in its place: ticked (the 92 sure) | 7.4% of 149 (7) | 10.7% (10) |

  The five "missing" on right takes are the same five with and without the logistic (it never calls a word
  missing): three of them Whisper does not hear either (`wg` at 0: the second recording's own line times cut the
  word off, most likely), two are a two-word line the swap test calls "out of order" (with a hazzan the same words
  are ticked, and the test is not asked). With the shipped weights, in sample: 79.6% ticked.
- *On a phone, in another key* (the 82 takes of §48): ticked 61.7% → 78.2% as recorded, 51.8% → 70.1% on a phone,
  34.5% → 62.9% four semitones down, 42.4% → 66.5% up; another line's words ticked 7.8% → 8.8% (phone 6.3% → 6.6%).
- *Leave one hazzan out* (`lab/w/loho_n.py`, the floor in): 71.9% of 677 over the bar (the ears alone 53.5%), another
  line's 1.6%, cut 2 of 62, replaced 7 of 92; all seven hazzanim gain (Menaged, the lowest: 36% → 50%).
- *A voice and none of the words* (the same 26 takes turned back to front, live): v6.4 ticks 14 of 130 words (the
  rule of v6.0 and the reading logistic, on short words), the logistic without the floor 15, v6.5 14 — it adds none.
- *READ lines without nikud* — LearnTefillah's haftarot on a phone, 80 pesukim sent as free words (`exam_items.py
  NONIKUD=1`), which a v6.5 server rates the same way: right words not ticked 4.3% → 1.5% (with their nikud: 3.2%);
  a word rewritten as another: ticked 3 of 80 before and after, "missing" 41; a word written in that was not read:
  ticked 0 of 64, "missing" 51; the pasuk checked against another pasuk's words: 27 of 80 "not this line" both
  ways, its words ticked 14.4% → 14.7% of 617. Whisper hears read words well (the sound adds a nat or more to 94 of
  100), and the logistic adds no tick to a planted word there.

**A hazzan clip that is not its line.** The scan (§49) doubts 343 of the 6,063 clips the page plays — 1 line in 18.
What does the checker do with a student who sings the line right against such a clip? Not what §49 guessed. A new
exam (`exam_pizmon.py wclip`: the 151 right takes, each against the hazzan's times of the NEXT line), v6.4:

| the 151 right takes | words ticked | called missing | every word ticked |
|---|---|---|---|
| against the right clip | 82.6% of 677 | 3 | 93 takes |
| against another line's clip, v6.4 | 82.0% | 6 | 93 |
| … v6.5 (the clip set aside: 142 of 151) | 78.4% | 5 | 77 |
| no hazzan at all, v6.5 | 79.0% | 5 | 78 |

The ticks stay. v6.4's logistic had learned that a word Whisper does not hear in the HAZZAN's line (`wgh` low: his
instruments, a word he swallows) should lean on the take's own evidence instead — and in a clip of another line that
is every word. So the wrong clip costs the student nothing; it makes the checker **lenient**. Planted words under a
wrong clip were not run as an exam; they are put together from two (`lab/w/wclip_plant.py`: the planted take's own
facts from §46's exams, the hazzan facts of the wrong clip for the same take from this one):

| the sure plants | right clip | another line's clip, v6.4 | … v6.5 |
|---|---|---|---|
| a word cut out (62): ticked / told as missing | 4 / 13 | **13 / 3** | 2 / 9 |
| another word in its place (92): ticked / missing | 6 / 9 | **20 / 5** | 11 / 6 |
| the said words around them: ticked | 80–83% | 77–80% | 75–76% |

Against a clip that is not its line, a skipped word got a tick one time in five and was told one time in twenty.

*The guard* (`words.hazzan_doubt`, `MODEL['ghmin']` = 0.5): Whisper has heard the hazzan's clip under the page's words
already (`wh.gh`). In his own line the mean over the words is +2.6 (the middle clip of 227); in a take of another
line −0.1, and under +0.5 in 96 of 100. A clip under the bar, two words or more heard, is set aside
(`words.no_hazzan`): the answer is the one a server with no hazzan gives — no `ref`, `fit`, `like`, no vowel notes
against him — with `ref_doubt: {mean, n}` in it, and the words are rated by the logistic above. No rival lines are
asked (the scan's two-ear test needs them; the server has the pizmon's other lines only as text, and one number that
is already there does nearly as well).
- Of the 151 wrong clips it sets aside 142; of the 227 clips of the sung exams as the archive has them, 19 (8%) —
  9 of those are in the scan's own list of doubted times (and one more in §46's), the others are lines Whisper hears the hazzan poorly in
  (two-word lines most of all). A false alarm costs little: the same exams with the guard on, words ticked 82.6% →
  82.3%, another line's 10.7% → 10.4%, cut and replaced as before.
- A line with nikud is never asked (Whisper is not run there), nor a line of one word.
- The lab page's details say when a clip was set aside; the embed shows such a take as any take with no hazzan
  (no new string).

**What ships** (`words.py`): `MODEL['sungn']` (14 facts), `whmin`, `ghmin`; `wh.facts` without a hazzan;
`app.run_check` asks Whisper on every line without nikud and runs the guard. Tests: `t_words.py` (the no-hazzan
logistic, the floor, the guard, the wrong clip's leniency on a made-up line), `rule_baseline.py` (the sung rows a
third time, as a server with no hazzan rates them; the guard applied where a clip's own numbers call for it: 11
numbers of the sung rows moved by 1 or 2). On the live dev server, the final code: see §51's end.

## 51. The vowels the page misses, and the phone ear's own notes (Dec 9, night — v6.5)

David's pick, twice (Nov 26, Dec 9): the missed vowels. Where the page stands (the kept exams of §39–§47 replayed
with today's code, `replay.py`; one planted word a pasuk): Faraj Samra as recorded 88.7% of 1,949 planted mistakes
told (e for i 78%, e for a 85%, i for e 93%, u for o 96%, o for u 92%), on a phone 86.6%; Shmuelof 92.2% and 87.2%;
LearnTefillah's haftarot 78.2% and 72.4%. False notes on 1.0%, 0.3% and 1.6% of right words.

**Why a planted mistake is not told** (`lab/w/vmiss.py`; Faraj as recorded, 220 misses of 1,949; Shmuelof, 66 of 851):

| what became of it | Faraj | Shmuelof | the phone ear wrote the reader's vowel there |
|---|---|---|---|
| the vowel head's slot holds the PAGE's vowel (it did not hear his) | 64 | 6 | 55% / 83% |
| a note was made, its trust is under the bar | 65 | 15 | 9% / 0% (it wrote the page's vowel: 74% / 93%) |
| the vowel head placed NO slot for the vowel | 39 | 33 | **64% / 91%** |
| a rule dropped the note (the very-sure rules of v5.8, v5.9) | 20 | 10 | 60% / 90% |
| the slot is unclear, or holds a third vowel | 32 | 2 | |

Three places where the phone ear could add a note were counted on all the kept exams — every such note on the
readers' correct reading is false (`lab/w/vph.py`): (B) the slot holds the page's vowel and the phone ear wrote
another: 4.3 false notes per 100 right words for 1.1 points of planted mistakes told — no; with the slot's own mass
asked too, still more false than true. (C) a note a rule dropped, where the phone ear agrees: on Faraj 7 false for 2
told, on Shmuelof 0 for 6 — no. **(A) no slot at all, and the phone ear wrote another vowel there**: 0.27 false per
100 for 1.7 points at a confidence of .5, 0.10 for 1.1 at .7 — and by vowel: its "eh" is a true note 230 times and a
false one 58, its "ee" 24 and 33. And by syllable (`lab/w/vph_ctx.py`, three readers, ten exams):

| the phone ear's "eh", no slot from the vowel head | on planted words | on right words (false) |
|---|---|---|
| a stressed syllable | 106 | 7 |
| unstressed, open | 103 | 5 |
| **unstressed, closed** | 18 | **38** |

The closed unstressed syllable is where a reader's "i" and "a" are short and both ears write "e" (v5.8's very-sure
rule, for the vowel head, is about the same place). Outside it: 209 true, 12 false.

**What was built** (`vowels.phone_vowels`, `phone_notes`; `app.run_check` after `vowel_notes`). The phone ear's writing
inside the word is lined up with the word's consonants, in order, by the letters' sounds (`words.SOUNDS`); the one
vowel it wrote after a consonant, before its own next consonant, is its vowel for that letter. Where the nikud
expects a vowel after that letter, the vowel head found no slot for it (`compare_aligned(..., with_pairs='used')`),
and the phone ear wrote "eh" where the page has another vowel — a note, `src: 'ph'`, `m: None`. Not in an unstressed
closed syllable, not on a hataf (David's own take 3, read right: an "eh" after the ה of יְנַהֲלֵנִי at .68), not where
the hazzan is heard saying "eh" there, not on a letter that has a note. The second-opinion step leaves such a note
as it is.

**Its trust** (`PH_TRUST_W`, in `note_trust`): a logistic over its confidence and the take's gate, a true note
weighed as if a reader misread 5 words in 100, like `TRUST_W`. The confidence says little once the syllable rule is
in (right at that weighing: 61%, 56%, 48%, 86%, 72% from .5 to 1 in steps of .1 — few false notes to count); the
gate says more: on a clear take 148 true and 5 false, under the gate 61 and 7, all seven from one reader
(the haftarot, the recording the heads hear least well). So: .70 to .75 on a clear take, .48 to .54 under the gate —
shown on a clear take, not under it (the page's bars are .4 and .6). A fit without that reader cannot see the
difference (it has 3 false notes in all): the caution under the gate rests on him.

**The count** (`replay.py`, `PHNOTES=off` against on; told = of the planted words; false = right words with a note):

| | told before | with the phone ear's notes | false-noted words |
|---|---|---|---|
| Faraj as recorded, 1–55 / 56–150 | 88.7% / 86.1% | 89.7% / 87.2% | 38 → 38 / 42 → 43 |
| Faraj on a phone | 86.6% / 85.1% | 87.4% / 85.8% | 37 → 37 / 40 → 40 |
| Faraj in noise | 78.3% / 74.0% | 78.8% / 74.4% | 47 → 48 / 42 → 42 |
| Shmuelof as recorded / on a phone | 92.2% / 87.2% | **94.7% / 89.7%** | 5 → 5 / 10 → 11 |
| LearnTefillah's haftarot / on a phone | 78.2% / 72.4% | 79.0% / 72.7% | 59 → 61 / 66 → 66 |

146 planted mistakes more are told, of 16,092 (+0.9 in 100; his e for i and e for a, which are the two kinds the
page tells least: Shmuelof's go from 88% and 89% to 94% and 95%, Faraj's from 78% and 85% to 80% and 88%), for 5
false notes more on 31,919 right words. It
is a small step: the largest group of misses — the vowel head hearing the page's vowel where the reader said another
— has no second ear that can be trusted against it, and wants a better vowel head.

**David's "yarbesseni"** (Nov 1, take 4; §43): the note is now MADE — "eh where the page says ee" on יַרְבִּיצֵנִי, the
phone ear at .90 — and not shown: his take is under the gate (the letter head at .54), where its trust is .53 and
the bar .60. On a clear take it would show.

**The final code on the live dev server** (v6.5 as committed; Whisper small loaded before the first check), for §50
and this section together:
- 26 sung takes three ways (`exam_pizmon.py`: `NOHAZ=1 right`, `wclip`, `right`) — `replay.py --live`: all 26 of each
  carry the replay's `said` and `gone` on every word (130 words each).
- No hazzan sent, against v6.4's live answers for the same takes read as no hazzan: the same in 26 of 26 (Whisper's
  numbers to .000, every mark). The next line's clip: the server set aside 26 of 26, and what it then answers is what
  the bench makes of the earlier server's answers with the guard applied, word for word. The right clip: 2 of 26 set
  aside — the same two the bench names.
- Tehillim through `check_take.py`: David's take 4 comes back with the phone ear's note on יַרְבִּיצֵנִי ("eh" for "ee",
  .897, trust .535, held back under the gate) beside the two notes it had; his take 3 with none; Rabbi Alouf's 23:1
  and 23:2: clear, every word ticked, no note.
- The page tests (`t_rule`, `t_canthear`, `t_wrongline`; `t_strict_ui` on the embed): no errors. Before that, the
  push checks (compile, `t_static`, `t_parity` 1737/1737, `fuzz3`, `t_trust`, `t_name`, `t_words`, `t_like`, `t_wh`,
  `t_score`, `rule_baseline`): all good.

**Not done.** The fourth pick, vowel notes on Pizmonim lines: counted in §52, not built. Per-word doubt of a hazzan clip (a clip that is half a
line, a word he sings differently from the page) was left for later: the guard is one number for the whole clip. The
swap test on sung lines with no hazzan calls a two-word line "out of order" on 1 right take of 151 (two of the five
false "missing" there); no sung exam has swapped words to measure a change against.

The lab's scripts behind §50 and §51 (kept with the bench's other files, `lab_w_scripts_dec10.tgz`): `redlook.py`,
`leaklook.py`, `whmargin.py`, `wm_eval.py`, `guardlook.py`, `loho_n.py`, `clipguard.py`, `guardgroups.py`,
`wclip_eval.py`, `wclip_plant.py`, `live5.sh`, `live5b.sh`, `live5c.sh`, `live5cmp.py`, `live5d.py`, `vmiss.py`,
`vph.py`, `vph_fit.py`, `vph_ctx.py`, `vph_hataf.py`; the fitted model `model_v65.json` (`sungn.json`,
`folds_sungn.json`).

## 52. Vowel notes on a sung line: counted for the first time (Dec 10 — nothing built)

David's fourth pick. A pizmon has no nikud (none of the site's 445 texts has: `lyrics.json` carries `ln` for
Tehillim alone), so on a sung line the student's vowels are held against the HAZZAN's — the vowel head's slots for
the take against its slots for his line (`vowels.compare_aligned`), shown when the take passes the gate
(`rule.note_shown`: a line without nikud has no trust number). Nobody had counted what that says (§43: "there is no
planted exam for a sung line").

`lab/w/sungv.py`, the 151 right takes of the sung exam (a second hazzan singing the same line: by the text, the same
vowels — every note is false), and a planted difference made the way the Tehillim plants are, in the reference and
not in the audio: one clear vowel slot of the hazzan's rewritten as another vowel (e→i, i→e, a→e, o→u, u→o; one a
take), so the student "sang another vowel than the hazzan" there.

- **On right words the vowel ear makes 236 notes — 35 for every 100 words.** Two voices and a melody: either slot
  list can be the one that is off. The phone ear "agrees" with 107 of them (it mishears singing the same way), has
  nothing at 76, contradicts 28.
- A planted difference gets a note at its slot 90 times in 151 (naming the hazzan's real vowel 77 times).
- **Today's page** (the take's gate: 20 of the 151 takes pass): 28 false notes on right words — 4 for every 100
  right words over all takes, about one word in four on the takes where vowel notes show at all — and 9% of the
  planted differences told.
- **No fact tells the true ones.** A logistic as `TRUST_W` (the slot, the word's two scores, the phone ear's
  opinion), and the same with the word's likeness to the hazzan, Whisper's opinion of it and the take's gate, out of
  fold: planted differences told at 1 false note per 100 right words (the level of read Tehillim): 5%; at 2: 7–11%;
  at 8: 21–24%.

So a vowel note on a sung line is, today, wrong far more often than right, and nothing at hand can sort them. What
would: a vowel ear that has heard singing (labelled sung vowels: pizmon recordings with pointed text — neither is
in the project), or pointed text at least, which would take the hazzan's noisy half out of the comparison and let
the plants of §39 run on sung takes. Until then the honest page says nothing about vowels on a sung line; the
server could simply not send `vowels` where a line has no nikud (the pages then show no vowel note and no "not
checked" line there — no change to the embed). Asked of David.

**David, Dec 10** (three answers): **merge v6.5**; the sung vowel notes: *"turn them off but we will be turning them
back on, fix this, make it way better"*; pointed text for the pizmonim: *"ask the site chat and if not then I'm sure
there are tools we can use to assign nekudot"*.

**Off** (`app.SUNG_VOWELS`, in v6.5 as merged): on a line without nikud the server makes no vowel notes against the
hazzan; the answer has no `vowels` and says `vowels_off: 'sung'`. `DK_SUNG_VOWELS=1` turns them on again. The bench
reads kept answers the same way (`replay.load`; `SUNGV=on` keeps them). On the sung exam's 151 right takes: words
with a (false) vowel note shown 23 → 0, takes with the "vowels were not checked" line 24 → 0, the mean line score
83.4 → 83.9. A line with nikud is untouched (`t_trust.py`). On the live dev server: 26 sung takes with their hazzan
come back with no `vowels` and `vowels_off: 'sung'`, every word's `said` as before the switch (26 of 26;
`replay.py --live`: 26 of 26); David's take 4 of Tehillim 23:2 keeps its two vowel notes against the hazzan and the
nikud; the page tests (`t_rule`, `t_canthear`, `t_wrongline`, `t_strict_ui`) pass.

## 53. Would nikud make the vowel check work on singing? A first test, nothing fetched (Dec 10)

Before asking anyone for pointed pizmonim: is the missing nikud what is wrong? The 151 lines of the sung exam's right
takes were pointed by hand (`lab/w/sung_nikud.py`: 689 words, checked letter for letter against the site's text;
only the vowel's class after each letter matters to the checker, and the 16 words with a second likely reading are
listed and counted apart). The take's vowel slots are in the kept answers and do not depend on the nikud, so the
whole of the Tehillim machinery runs on them as it is (`lab/w/sungv2.py`): the notes against the nikud, the phone
ear's own, the trust, the page's bars — and the five planted kinds of §39, 504 planted words.

| the 151 sung takes, 677 right words | false notes shown | planted mistakes told |
|---|---|---|
| against the HAZZAN's vowels, as until v6.4 (§52) | 4.1 per 100 right words | 9% (a planted difference) |
| against the nikud, as Tehillim is checked | 7.5 per 100 | 30% (e→i 32, e→a 32, i→e 16, o→u 47, u→o 29) |
| … with the hazzan's cross-check | 4.7 per 100 | 30% |
| read Tehillim, for scale (§51) | 0.3 to 1.6 per 100 | 72% to 95% |

Three times the catches of the hazzan-against-hazzan notes at the same number of false ones — and still not a
check. Where it stops (`lab/w/sungv3.py`): the vowel ear makes a note at the planted vowel in **54%** of the cases
(273 of 504; on read speech nine in ten), and makes 21 notes per 100 words that were sung right (20 of the 51 shown
ones are "oh where the page says oo", 15 "eh where it says ee"). No trust number sorts them: Tehillim's own, one
refitted on these sung notes, with the kind of vowel, with the take's and the word's other facts — out of fold all
of them tell 5 to 8% of the planted mistakes at 1 false note per 100 right words, 10 to 15% at 2, 27% at 5.

**So the nikud is not the bottleneck; the vowel ear is.** It was raised on read Tehillim, and a sung vowel — held,
bent over several notes, another singer's colour — is another sound to it. Pointed text alone would give a sung
line a vowel check that is wrong about as often as it is right. What pointed text WOULD give is labels: the archive
has 1,121 timed recordings (fetched Dec 9 with David's leave; "allowed for training and tuning"), and with nikud
under their lines every sung vowel in them is a labelled example. A vowel ear raised on those is the way to "way
better", and it is a project of its own: nikud for 445 pizmonim (the site's own, if the site chat has it; Dicta's
Nakdan has a setting for poetic Hebrew — its open model is for modern prose and says so), features for some tens
of hours of singing on this machine, a head trained and tested by pizmon, and the plants above as its exam. Not
started; what a small probe on the 151 pointed lines says comes first.

## 54. The Mac ran v6.4 without Whisper for a day; and a probe of sung vowels (Dec 10, evening)

*(Dec 20: this section's verdict on teaching the vowel ear on singing — "flat" — was a small sample's; with 1,200 clips it is +5 to +8 points. See §58.)*

**The Mac.** After the merge of v6.5 the Mac's `/health` was read for the first time since David updated it (Dec 9,
about 22:30): `version 6.4`, commit d6a8bd6 — and `ears.whisper: {size: null, why: "ChunkedEncodingError:
('Connection broken: IncompleteRead(84578579 bytes read, 882416501 more expected)'…"}`. The model's first fetch
broke at 84 MB of 967; `wh.ear()` keeps its first answer, so the server never tried again and rated every sung
line as v6.3 did, for twenty hours. Nothing told David: the page works without the ear by design. (The hub's own
retry does not catch this error — it retries a refused connection or a timeout, not a body cut short.)

v6.5.1 (branch `v651`; approved by David Dec 11): `wh.load()` is what the server starts now. A load that fails is tried again — 30 tries, a
wait of 15 s, 30 s, 45 s, then a minute before each (half an hour in all), the reason logged each time; a missing
package and `DK_WHISPER=off` are not retried. The hub keeps the part of a file it has, so each try goes on where
the last stopped: a line that drops every 84 MB gets there in twelve. `/health`: `ears.whisper` = `wh.state()`
(`tries`, and `again` while it waits). `mac/ears.py` reads it and says one line; `mac/update.sh` ends with it
(that takes effect the run AFTER the one that pulls it: a running script is not replaced).

Checked: `t_wh.py` (a made-up Ear that fails n times: the tries, the waits, the log, the states; `ears.say` on the
Mac's own answer of Dec 10) — and live on the dev server (`lab/w/live7.sh`): started with the model's folder
missing, try 1 and try 2 fail (`OSError`), the folder is put in place, try 3 loads it 60 s after the start, and
`/health` says each step. The 27 sung takes of §52's live check through that ear: every word's `said` and every
Whisper gain the same as v6.5 answered (27 of 27, the largest difference 0.0000), `replay.py --live` 26 of 26, the
page tests pass.

Not done: an alert. `watch.yml` opens an issue when the Mac is down; "up, but an ear is missing" would have caught
this in an hour. It mails David, so it is his to ask for. (Dec 11, v6.5.2: done — `watch.yml` opens "Mac checker runs
without Whisper" when `ears.whisper` has a `why` other than loading or off and the server is no longer trying; and the
watch itself is slow: GitHub ran it a median 7.5 hours apart from Nov 7 to Dec 10, so an outside monitor on `/health`
is the real alert.)

**The probe of sung vowels** (§53 ended on it: "the vowel ear is the bottleneck … a vowel ear raised on the
archive's sung recordings is the way"). Before asking anyone for nikud for 445 pizmonim: does an ear taught on
singing hear a sung vowel better? The 151 hand-pointed lines, each sung twice (the take and its hazzan's clip): 302
clips of 32 pizmonim, 44 minutes of singing, 1,402 vowels a side. Frames made for all of them (`lab/w/sp_feat.py`:
the Arabic model's layers 9, 12, 18; Whisper small's 6, 8, 10, 12; the phone model's 12, 18, 24 were kept from §46).
Everything out of fold, five folds by pizmon. Scripts: `lab/w/sp_*.py` (copies in the bench's outputs folder).

*How a vowel is judged here: by substitution.* The pointed line is the vowel head's target; for each vowel the line
is scored five times, with A, E, I, O, U in that place (CTC's sum over every alignment), and the five scores are
the vowel's posterior (`sp_lib.gop`). Every expected vowel gets an answer and nothing is placed in time. (The slot
method the server uses puts a slot at the expected letter for 62% of these vowels, 871 of 1,402, and hears 47% of
them as pointed.) With the SHIPPED head this gives the curve §53 found with slots and trust: the five planted kinds
told 4–6% at 1 false note per 100 right words, 24% at 5. So the measure is sound, and the method is not the gain.

| a sung vowel heard as it is pointed | takes | hazzan clips | in ticked words |
|---|---|---|---|
| the shipped head (read Tehillim), by substitution | 70.2% | 73.2% | 75.8% |
| the same head taught on the other pizmonim's singing (student.py's recipe, 6 epochs) | 72.4% | 77.1% | |
| … on a third of them / two thirds / all: 74.0% / 73.9% / 74.8% (both sides) — flat | | | |
| a classifier on the vowel's own frames, taught on singing — Arabic 9 / 12 / 18 | 71.5 / 69.1 / 70.8 | 77.0 / 75.2 / 74.5 | 76.0 / 73.3 / 75.5 |
| … the phone model's 12 / 18 / 24 | 70.5 / 71.3 / 69.7 | 77.6 / 76.7 / 74.7 | 75.1 / 76.1 / 74.5 |
| … Whisper's 6 / 8 / 10 / 12 | 71.5 / 71.2 / 71.5 / 70.2 | 76.8 / 76.4 / 74.8 / 72.7 | 76.4 / 75.5 / 76.6 / 73.4 |
| four of them averaged (shipped + Arabic 9 + phone 18 + Whisper 6) | | | 83% (all: 80.6%) |

**Teaching the ear on singing does not do it.** Two points from the head's own training, and ten layers of three
unrelated models all land where the shipped head is. The planted kinds: 5–6% told at 1 false per 100 (shipped 4–6%).
Why, as far as this data says:
- *The same vowels are wrong for every ear.* Wrong for all three of Arabic-9, Whisper-6 and phone-18: 12.1% of the
  vowels (1.7% if their errors were unrelated); wrong on both singers of a line 10–14% (6–8%). That is not the ears:
  it is my pointing, a singer's other reading, or a line that does not sit where the site's times put it.
- *ee and oo.* By class (the four averaged): ah 90%, eh 78%, oh 71% unstressed and 83% stressed — but ee 58% and
  74%, oo 66–69% (the shipped head: ee 33% and 50%, oo about 50%). A hiriq is heard as "eh" and a shuruk as "oh"
  again and again, on both singers, by every model. Singers open these vowels, and this tradition's short i and u
  are close to e and o to begin with (§41: David heard them "as written or swallowed"). No ear will sort them.

**What did come out: another check.** Three families instead of five vowels — ah / eh-ee / oh-oo — heard as pointed
90.4% in ticked words (four ears averaged). And a note only where the HAZZAN is heard to sing the page's family and
the take another (`sp_check3.py`, `sp_check4.py`). Bare, that tells 22–28% of a mistake between families at 1 false
note per 100 right words. Its false notes are of two kinds (`sp_cases.py`): a vowel the forced line squeezes into
one or two frames (placed under 0.06 s: it would speak on 27% of those, 6% of the others), and a few takes that
throw several (438:11, 34:20–23, 42:4 and 42:7, 215:2 and 215:6 — lines the scan of §49 knows). Three guards:
both vowels placed for 0.06 s or more; each of the four ears alone agrees; a take with more than one note shows
none.

| the 140 right takes with ticked words: 554 words, 1,136 vowels | false notes | a vowel of another family told |
|---|---|---|
| vowel notes against the hazzan as until v6.4 (§52; planted differences, five kinds) | 4.1 per 100 right words | 9% |
| against the nikud with the shipped ear, as Tehillim is checked (§53; five kinds) | 7.5 per 100 | 30% |
| hazzan-confirmed, three families, no guard | 0.9 per 100 | 22% |
| … with the three guards, no bar at all | **1.1 per 100** (6 notes) | **45%** (two halves of the pizmonim: 1.10 and 47%, 1.06 and 43%) |

Read this for what it is. The mistakes are SIMULATED: the take's posterior at a vowel is replaced by the same
singer's own posterior at one of his vowels of another family, with that vowel's placing and ears — no audio is
touched, nobody sang a mistake. The guards were chosen on these same 554 words (six false notes is a small number
to choose by). "eh for ee" and "oh for oo", the planted kinds of Tehillim, are not asked at all. And it needs the
line POINTED — that is how it knows where the vowels are — so the question to the site stands (SITE_HANDOFF), and
the four ears: the shipped head and three small classifiers taught on 1,100 sung vowels.

Not built into the server. What would make it real: (1) the same recipe, frozen, on lines it never saw — another
150 lines pointed by hand from other pizmonim; (2) David singing six short lines, three right and three with one
vowel wrong on purpose: the only test with a real mistake in it; (3) nikud for the pizmonim that are to have it.

## 55. The stricter sung-vowel check, frozen, on lines it never saw (Dec 10, night)

David, asked what to do with §54's finding: "Test it properly". The archive has 32 pizmonim with two timed solo
recordings, and all 32 are in the first exam — so the new lines are the SHARED LINES THAT EXAM DID NOT TAKE: 142 of
them, at most 16 a pizmon, 20 pizmonim (`pz/pairs2.json`, seeded). Pointed by hand (`lab/w/sung_nikud2.py`: 141
lines, 590 words, each checked letter for letter against the site's text; 17 words with a second likely reading
listed; one line, 483:3, I cannot read and left out). Run as right takes on the dev server (`exam pz8_right`: 142
takes, no errors); 8 of them are on the bench's own list of lines whose times are off (`replay.PZ_BAD` — that is
why the first exam had passed them over), which leaves 133 pointed lines, 266 clips, 1,072 vowels a side, 809 of
the takes' vowels in 418 ticked words of 115 takes. Other lines, other words; the same recordings and singers —
the archive has no other pairs.

**First, the words — v6.5 on lines nothing was fitted on** (`wordmarks.py pz8_right`): 556 said words, ticked
77.7% (the first set, out of fold: 82.6%), called missing 2 (0.4%). Read as lines with no hazzan: 73.6% (79.0%),
missing 3. A few points under the first set, the same picture.

**The check, exactly as §54 left it** (`lab/w/sp_test.py`): the shipped head by substitution; three classifiers
(the Arabic model's layer 9, the phone model's 18, Whisper's 6) fitted on every vowel of the FIRST set; three
families; a note where the hazzan is heard in the page's family and the take in another; both vowels placed for
0.06 s or more; each of the four ears alone agrees; a take with more than one note shows none; no bar.

| | the first set (out of fold, §54) | the second set (never seen) |
|---|---|---|
| a vowel heard as pointed, one ear | 72–74% | 72–75% |
| … the four averaged (in ticked words) | 80.6% (83%) | 81.0% (84.5%) |
| … its family (in ticked words) | 87.6% (90.4%) | 86.5% (89.2%) |
| false notes on ticked right words | 6 on 554 = 1.1 per 100 | **6 on 418 = 1.4 per 100** |
| a simulated mistake between families told | 45% | **42%** |
| (the same with no guard) | 14.6 per 100 at no bar | 14.1 per 100, 84% told |

It holds. Fewer or more ears, tried afterwards on the second set and so only a description: two ears (shipped +
Arabic 9) 4.1 per 100 and 47%; three 1.7 to 2.4 and 44–46%; six 1.0 and 33% — one curve, more witnesses for
fewer catches.

**What 1.4 per 100 and 42% are worth.** For a student who gets a vowel's family wrong in 2 words of 100, the page
would show 0.8 true notes for 1.4 false ones: a note right four times in ten; at 5 in 100, six in ten. Not a red
mark — David's own rule is to speak only when it knows (§44). A hint, perhaps ("listen to this vowel again").

**Are the six false notes false?** They are places where two recordings of the "same" line differ, heard so by
four ears. A fifth witness that is no network (`lab/w/sp_formant.py`: the vowel's two lowest formants, LPC on the
sound itself) says the take's vowel IS another sound than the hazzan's in three of the six (44:24, 536:23, 69:18:
a back vowel against a front one, an open one against "oo"), is not in one (536:28), and cannot tell in two. That
witness is weak — alone it names a clean vowel's family 73% of the time — so this is a lean, not a count. But it
fits what §49 and §54 keep finding: the archive's second recording does not always sing the line the times say,
and some of what the exam must call false is the check being right about the sound.

**What is still missing is a real mistake.** Every "told" above is a posterior moved from one place to another.
The next thing is not more of this: it is six short takes by David — three lines of a pizmon he knows sung as
written, the same three with one vowel wrong on purpose — and then the check built into the server for lines that
have pointed text, as a hint, if he wants it.

## 56. A second opinion on v6.5.2 (pull request #2), a watcher that is on time, and what David will record (Dec 11)

**Two chats, one alert.** While §55 was run, David's other chat made pull request #2 (v6.5.2: the v5.2 safety
fixes on v6.5.1, the v6.4 audit's, the audio decoder closed to non-audio formats) — and in it the Whisper alert that
§54 had left undone, built in `watch.yml` itself. This chat had built the same alert the same evening (branch
`alert`: `mac/ears.py --missing`, `.github/watch_ears.sh`, `tools/t_watch.py`), David had said "merge" to it, and
it is NOT merged: it collides with the pull request in three files, one alert is enough, and the pull request
carries a fix that must not wait behind a collision. What the unmerged one has and the merged one has not: the
other ears (a head or the throat classifier that did not load), "still loading 45 minutes after the start", and a
test of the open-once / close logic with a made-up `gh`. Worth adding some day. This branch (`notes56`) is these
notes on top of the pull request's commit, nothing else.

**The second opinion** (`lab/w/pr2.sh`, `pr2_conc.py`; the pull request's code read from its own worktree,
nothing in it changed):
- *The decoder.* On this machine (ffmpeg 6.1.1) main's call, handed a text file that says it is a streaming
  manifest, made a request to the address the file names — a listener on 127.0.0.1 got it. The pull request's call
  refuses the format and makes none. Thirteen real recordings of one take (webm and ogg with Opus, ogg Vorbis, mp4,
  fragmented mp4, m4a and 3gp with AAC, ADTS, mp3, flac, wav, caf, mka) decode to the same samples under both.
- *The answers.* Its push checks pass here. Its server (6.52, Whisper loaded): the 27 sung takes of the live check
  get v6.5.1's number on every word (27 of 27, the largest difference 0.0000; `replay.py --live` 26 of 26); three
  Tehillim takes (David's take 4, Rabbi Alouf's 23:1 and 23:2) the same answer line for line; `t_shva.py`; and with
  its pages `t_rule`, `t_canthear`, `t_wrongline`, `t_strict_ui`, `t_shva_ui`, `t_deeplink`, `t_booth`: all pass.
- *The lock* (page checks ahead of the others — the change its author calls the riskiest): six sung takes at once,
  six answers, the same numbers as one at a time, 27 s; a Tehillim check sent beside six more answered right in
  24 s. Two cores here, so this says "not stuck, nothing lost", not how fast.
- *Not looked at:* every line of the 1,916 added; the upload and booth limits beyond `t_booth`; the embed's wait
  for the Mac on the real site.

**A watcher that is on time.** GitHub starts the watch a few times a day (§54; the pull request counts a median
7.5 hours between runs). David: "Every 6 hours is enough" — a scheduled task of his Claude account, "Dikduk Mac
watch": 7:40, 13:40, 19:40 and 23:40 New York time, nothing on Shabbat; it reads `/health` with curl (the tunnel
turns Python's own client away with a 403) and pushes to his phone only when the Mac does not answer or an ear is
missing 45 minutes after a start. It changes nothing.

**The real mistakes.** David agreed to record six voice memos of El Mistater's last stanza, the bakashot tune:
lines 1:40, 1:42 and 1:2 as written, and each once more with one vowel wrong on purpose, on a vowel the four ears
hear clearly in the hazzan's clip — סְפִירוֹת sung "sefarot", מְאִירוֹת sung "me'orot" (the line before ends in
מְאוֹרוֹת: a mistake a singer makes), מֻכְתָּר sung "mukhtir". Three right takes and three real mistakes between
vowel families: small, and the first test of §55's check that is not a posterior moved by hand.

## 57. The site has nikud for every line — a machine's. Measured (Dec 12)

§53's question, answered by the site's chat through David: `thepizmonim.com/app/nikud.json` (gzip, 142 KB;
`{"v":1,"s":{pizmon:[lines]}}`) — Dicta's Nakdan on all 445 pizmonim, 9,492 lines, line for line with
`lyrics.json`; "checked against the Red Book" says the app's credit, and nothing records who checked or how much.
The Red Book itself is scans. The checker does not use the file: its server reads `lyrics.json`, and a pizmon line
has no nikud for it. Fetched with David's leave into the bench (`site_nikud/`; not in the repo).

**What is in it.** The letters of all 9,492 lines are the plain words'. 9,490 parse with the plain line's count of
words: 79,826 vowels in 40,633 words. Two things a server that takes it must know: the Name is written יְיָ (and
לַייָ, לַיְיָ, לִייָ, כַּייָ, בַּיי: 234 in all), which `nikud.py` reads as letters, not as the Name
(`lab/w/site_nikud_mod.py` rewrites it to יְהֹוָה); and the pizmon ids '34.9' and '349' have the same digits (the
exams' `per`).

**Against a hand** (`lab/w/sn_cmp.py`: the 292 lines of §53 and §55, at the level the checker reads — the vowel's
class after each letter): 1,189 of 1,279 words the same (93.0%); 54 of 2,537 vowels of another class (2.1%), and
23 words with a vowel more or less. What the 90 differing words are:
- a kamats katan left a plain kamats — 30 of the 54: כָּל twenty-two times, חָכְמָה, צָהֳרַיִם, פָּעֳלָם, צָהֳלָה,
  גָּדְלְךָ, שָׁמְרֵם. The parser reads "ah" where "oh" is sung. A short list of words would mend most of it;
- the suffix written ־ָךְ where I wrote ־ְךָ (לָךְ eight times, חַסְדָּךְ, עַמָּךְ, עֻזָּךְ, בָּךְ …), twice the
  other way: the same vowel, one letter over;
- about 25 words that are another READING (נְשָׁמוֹת עִמּוֹ or נִשְׁמוֹת עַמּוֹ; מְעֻלֶּה or מַעְלָה; יְהוֹדֶה or
  יְהוּדָה; שָׁם or שֵׁם; רָחַם or רִחַם; עֵדוֹת or עֵדוּת …). Some are the machine's mistakes and some are mine:
  nine of the ninety were on my own list of unsure words, and nobody here has the book to say.

**The stricter check with the site's nikud all the way** (the three ears taught on the first set with ITS labels,
judged on the second with its labels; `sp_test.py` with `SP_TRAIN`, `SP_TEST`): the four ears averaged hear 80.7%
of the vowels as pointed (84.3% in ticked words), the family 86.3% (89.4%) — the hand's numbers to a point — and
the check gives **5 false notes on 418 ticked right words (1.2 per 100) and tells 38% of a simulated mistake**;
with my pointing 6 (1.4 per 100) and 42%. A machine's nikud serves this check as well as a hand's: where it is
wrong the hazzan is not heard to sing it, and the check is silent there by its own rule.

## 58. Taught on 1,500 sung lines of the archive, the vowel ears DO get better — §54's "does not do it" was a small sample (Dec 12, night; written up Dec 20)

*(Dec 20, night: every clip of this section and the next was made by `sp_arch.py` with the placing head's dropout left on — random noise in which frames a vowel is given. The numbers here are as they were measured; §61 found it and measured the third set again without the noise: the same to within a note. The teaching clips themselves have not been made again.)*

The work was done on the night of Dec 12 and the chat stopped before it was written up or told to David; this is
the record, from the bench's logs (`dikduk_bench/week50/`), written when he asked "where is this at" a week on.

**Why now.** §57: a machine's nikud serves the check as a hand's does — so every timed line of the archive is a
POINTED sung line, and the ears can be taught on far more than the 2,800 vowels §54 had.

**The teaching set** (`lab/w/sp_arch.py make 2 1500`). Of the archive's 1,121 recordings, the usable line clips —
3 to 8 words, 3 to 16 s, the site's line parsing with the plain line's count of words, not a line the scan of §49
doubted, and NOT a pizmon of the 32 the two test sets are made of — are 8,361, 16.1 hours (970 recordings, 385
pizmonim). Stage A took two lines of a recording: 1,500 clips of 912 recordings, 373 pizmonim, 12,613 vowels; per
clip the Arabic model's layer 12 (for a head), each vowel's pooled frames in the three ears' layers (a9, h18, w6;
placed by the shipped head's forced path), the head's own five posteriors by substitution, and how well the pointed
line fits the clip (the path's mean log-probability). 3.2 s a clip. The shipped head hears 74.5% of these vowels as
pointed. The 80% of clips the line fits best — 1,200 clips, 9,911 vowels — are what is taught from (the rest: a
line time or a text that is off).

**A first look** (`sp_curve.py ears`; the site's labels as they are; the three small ears taught on the first set
plus N archive clips, judged on the second set's 418 ticked right words):

| taught on | a9 / h18 / w6 (ticked words) | the four together | family | false notes | told |
|---|---|---|---|---|---|
| the first set alone (§57) | 76.4 / 76.9 / 76.5 | 84.3 | 89.4 | 5 | 38% |
| + 500 archive clips | 80.0 / 78.4 / 77.8 | 86.0 | 90.5 | 4 | 40% |
| + 1,200 | 79.5 / 78.7 / 81.6 | 86.5 | 90.4 | 8 | 43% |
| + 1,200, ridge 10 | 82.3 / 82.0 / 83.8 | 86.7 | 90.2 | 9 | 50% |
| the archive alone (1,200) | 77.1 / 75.6 / 80.1 | 87.1 | 91.3 | 4 | 40% |

The ears get better, and a heavier ridge suits the larger set. The check tells more AND gives more notes on right
words: it has no bar, so ears that agree more often fire more often — to compare two sets of ears they must be read
at the same number of false notes.

**The check's whole curve** (`sp_curve2.py`). Ears taught on the archive ALONE have heard neither test set (other
pizmonim), so both judge them: 972 ticked right words. Each note now carries its margin (the lesser of: the
hazzan's family over his next one, the take's heard family over the page's), and a bar on it walks the curve. With
the site's labels, the two sets as one: ridge 1 — 9 false (0.93 per 100), 43% told; ridge 10 — 14, 50%; ridge 30 —
17, 52%; at most 8 false: 42 / 47 / 50%.

**The kamats katan** (`site_nikud_kk.py`). The Nakdan leaves every kamats a plain one, and `nikud.py` reads a plain
kamats "ah": כָּל alone is 526 of the file's 40,642 words taught to an ear as "kal". Rules, kept to what is sure,
write U+05C7 where "o" is said: the word כל with its prefixes (not מֻשְׂכָּל, הֵיכָל); a kamats before a hataf
kamats (צָהֳרַיִם, פָּעֳלוֹ; not the article's כָּאֳנִיָּה); stems with a kamats and a sheva (קָדְשׁוֹ, מָרְדְּכַי,
חָכְמָה, חָפְשִׁי, קָרְבָּן, עָנְיִי, אָזְנוֹ, אָרְחוֹת, יָפְיוֹ, עָרְלָה, יָחְנְךָ …; גָּדְלוֹ, גָּבְהוֹ, תָּקְפּוֹ but not
גָּדְלוּ, גָּדְלָה); an imperative with its object (שָׁמְרֵנִי, זָכְרֵם; not בָּרְכֵנִי); an infinitive with its
object after בְּ לְ כְּ מִ (לְעָבְדוֹ, בְּשָׁכְבִי; not בְּיָדְךָ, לְעָלְמֵי, לְלָיְלָה). **866 words in 40,642 (2.1%),
156 different**; the list was read word by word and two first-draft mistakes taken out (יְקָרְבוּ, מְחָרְפִים: a
pi'el's long "a"). Left as "ah" for want of a sure rule: חָרְפִּי, נָכְרִיָּה, גָּפְרִית, עָצְמָה, כָּזְבִּי and
their like, a handful. Against the 292 lines pointed by hand (`sn_cmp2.py`, through the module, which knows all
six spellings of the Name — hence 1,192 and not §57's 1,189): words the same **93.2% → 95.4%**; vowels of another
class **54 → 25 of 2,537 (2.1% → 1.0%)**, the "o read as a" 30 → 1. Not a fault of the site's: books print כָּל so.
In the teaching set 151 of 12,613 vowels changed their name (`sp_kk.py`); the two test sets were placed again with
the mended page (`slots_kk.npz`, `slots8_kk.npz`).

**The vowel head itself** (`sp_head.py`: CTC on the archive's clips from the shipped `full_head.pt`, LR 3e-4, judged
by substitution on both sets; vowels of ticked words heard as pointed):

| the head | first set | second set | weakest classes (I / U), first · second |
|---|---|---|---|
| shipped (read speech only) | 75.8 | 75.5 | 42 / 58 · 46 / 51 |
| + 300 sung clips, 6 epochs | 78.7 | 81.0 | 63 / 60 · 68 / 57 |
| + 600 | 78.5 | 82.8 | 61 / 60 · 70 / 55 |
| + 1,200 | **81.2** | **83.3** | 69 / 63 · 71 / 63 |
| + 1,200, 12 epochs | 79.6 | 82.2 | 66 / 64 · 73 / 67 |

(All vowels: 71.9 → 76.8 and 73.2 → 79.1; the family 86.6 → 89.6 and 84.8 → 90.2.) **§54 is overturned.** It taught
on 302 clips in five folds — about 240 to learn from — found +2 and called it flat; the curve says +3 to +5 at 300
clips, +5 to +8 at 1,200, still rising, and twice the epochs on the same clips is WORSE: what limits it is how much
singing it has heard, and six in seven of the usable clips are not used yet. It makes sense in hindsight: the letter head was
raised on the archive's sung lines in October (§11, §19), the vowel head never — pizmonim had no nikud.

**The check with all of it** — the mended page, the three ears taught on the archive alone, and the taught head
(1,200 clips, 6 epochs) as the first ear in the shipped one's place; the two sets as one, 972 ticked right words:

| ridge | false notes (per 100) | told | told at no more than 4 false (0.4 per 100) |
|---|---|---|---|
| 1 | 10 (1.03) | 48% | 32% |
| 10 | 14 (1.44) | 55% | 38% |
| 30 | **10 (1.03)** | **58%** | 40% |
| 100 | 11 (1.13) | 60% | 42% |

With the shipped head as first ear: 9 to 17 false and 47 to 56%. Against §55 / §57 (1.2 to 1.4 per 100, 38 to
42%): the same false notes and half again as many mistakes told. The four ears together hear 88% of the vowels of
ticked words as pointed, their family 93%.

**What this is not.** The ridge was chosen, and the notes were read, on these two sets: they are DEV sets now, and
58% is too kind. A number to give David needs lines nobody tuned on — and there are plenty
(`week50/pairs_all.json`): outside the 32 pizmonim the archive has **561 pairs** of a main recording and another
singer's, **3,612 shared usable lines in 241 pizmonim** (in the 32 only 35 lines are left unused). The plan: hold
some 60 of those pizmonim out of the teaching altogether; freeze the recipe BEFORE their takes are looked at (the
kk rules as they are; ridge 30; the head on every good clip outside the held-out pizmonim, 6 epochs; the three
guards of §55; reported both with no bar and with a bar of 4.0); one run. The server's own answers for those takes
give, on the side, the word rule's "missing" on a few thousand more sung words.

**The notes that are left** (ridge 30; `week50/show_kk_sung_30.log`; the page and my hand agree on every one of
these words, so none is the nikud's): three are a patah the take is heard to sing "eh", on long vowels —
גַּדְּלוּהוּ, מַלְאֲכֵי, לְזַמֵּר (0.18 to 0.80 s). That may be the Aleppo accent (a toward e), and then it is not a
false note but a question of what the checker should call a mistake — David's ear and David's call. Four are "the
take heard ah" on a vowel placed for 0.06 to 0.12 s (וְיוֹם, אִישׁ, כְּאִישׁוֹן; וְתִנְקוֹם hidden by the
more-than-one rule): a longer least duration would drop them — not tried, it would be tuning on the dev sets.

**Elsewhere, read Dec 20.** Mac and Space both answer v6.5.2 at ab3b9fb with Whisper loaded (David rebuilt the
Space: `commit_from: build`); the hole of §56 is closed on both. The site's chat has since read the Red Book against
the file (project doc `claude/nikud-check.md`: builds 82 and 83 mend 14 words); the bench's copy is Dec 12's. The
scheduled task "Dikduk Mac watch" of §56 is no longer in David's list — not removed from here; asked. The ten
suspects of §49 have no taps yet; the six takes of §56 are not recorded yet.

Bench (`lab/w`, copies in `dikduk_bench/`): `sp_arch.py`, `sp_curve.py`, `sp_curve2.py` (`SP_VAR=kk`,
`SP_GOP=<head>`), `sp_head.py`, `sp_kk.py`, `site_nikud_kk.py`, `sn_cmp2.py`; `week50/`: the logs, the list of the
866 words, the pairs, and the taught head (`head_kk_n1200_e6.pt`: a lab file, not a shipped ear).

## 59. The third set: the plan, written down before a take of it is scored (Dec 20, 01:35)

*(Dec 20, night: the results below — 4 and 6 false hints, 45% and 47% told — were measured with the placing noise §61 found. Without it, the same ears and the same bar: 7 false hints in the same 2,318 words, 47% told. Read §61's table as this section's result.)*

§58's numbers were tuned on the lines they were counted on. This section fixes the recipe and the set FIRST; the
result goes below it when the run is done, whatever it is.

**The set** (`lab/w/set3.py pairs`; the bench now works in `/home/claude/dklab`, the old scratch folder is read
only). Outside the 32 pizmonim of the dev sets: a pizmon's main recording — the hazzan the site would give a
visitor, whatever it is — and ANOTHER singer's solo recording (the exam's own SOLO names) sharing three or more
usable timed lines (3 to 8 words, 3 to 16 s in both, the two durations within a factor of two, the site's line
parsing, not a line the scan of §49 doubted); one pair a pizmon, the solo recording sharing most lines; up to 10
lines of it, chosen as `exam_pizmon.py right` chooses. **99 pizmonim, 766 shared lines, 656 takes** — by the take's
singer: Shrem 328, Menaged 155, Cabasso 70, Archives 41, MKairey 35, Sayegh 27. In all 99 the hazzan is a main
recording that is NOT one of the solo names (CD tracks and the like): nearer the site than the dev sets, where
both sides were solo voices, and harder.

**How it is run.** The takes through a dev server of v6.5.2 (`exam_pizmon.py right … pz9_right 10`) for the
server's own ticks; the main recordings are put into its cache from the bench's copies and the lyrics are served to
it from the bench (`set3.py cache`; nothing is fetched from the archive or the site). Every take and hazzan clip
through the three models exactly as a teaching clip is made (`sp_arch.run`).

**The recipe** (`set3.py judge`; in the file's head, word for word):
- the page: the site's nikud (the bench's copy of Dec 12) with `site_nikud_kk.py`'s kamats katan, as committed;
- four ears: the vowel head taught on sung clips (CTC from the shipped head, 6 epochs, LR 3e-4, batch 12), by
  substitution; three ridge-logistic classifiers (ridge 30) on the vowel's pooled frames (Arabic layer 9, the phone
  model's 18, Whisper's 6);
- taught on the archive's teaching clips of §58 (the 80% the pointed line fits best) — and for each fold WITHOUT
  the fold's pizmonim and WITHOUT any recording of the fold's singer: a new pizmon and a voice never heard, as a
  visitor is. Folds by the take's singer; a singer with fewer than 40 takes joins "the rest", all of whose singers
  are left out together;
- the check of §55 unchanged: the hazzan heard in the page's family and the take in another (the four ears'
  averaged log-posteriors; ah / eh-ee / oh-oo); both vowels placed 0.06 s or more; each ear alone agrees on both;
  a take with more than one note shows none; counted on ticked words of takes the server did not call unusable;
- the numbers: false notes per 100 ticked right words, and the share told of a simulated mistake (the same
  singer's posterior at another vowel of another family, 8 draws); both again with a bar of 4.0 on the margin;
- beside it: the shipped head as first ear; and the ears of Dec 12 (taught on the first dev set, ridge 1).

**How it will be read.** The dev sets said 1.0 false note per 100 and 58% told. I expect worse here (a voice
never heard, a hazzan with music behind him). At 1.5 per 100 or under and 45% told or over, §58's picture stands;
over 2 per 100, the check is not fit to show without the bar. No knob is turned after the run; a second run of the
SAME recipe with a larger teaching set (stage B of `sp_arch.py`) is allowed and will be reported beside the first.

A rehearsal of the code ran on two pizmonim of the OLD 32 (`SET3=dry`: 11 takes); its numbers mean nothing and
were not used.

**The result (Dec 20, 04:20).** Run as planned; the recipe untouched. (The chain was stopped once by the bench's
two-hour limit on a background command, at 440 takes; the rest of the exam and the judging were done as shorter
commands. Nothing was scored before the exam was whole.)

The server on these 656 right takes (v6.5.2, the hazzan a main recording of another kind): 28 takes called "can't
hear" (4.3%); of 2,681 marked words **2,345 ticked (87.5%), 318 "couldn't hear" (11.9%), 18 marked wrong (0.67%)** —
Menaged 0 of 663, Sayegh 0 of 122, Cabasso 1 of 292, Archives 1 of 154, Shrem 12 of 1,300, MKairey 4 of 150. Of the
18, ten are the line's FIRST word and three its last: a line time that cuts the word off would look just so (to be
heard, not assumed — they are on the listening page below). The table: 10,746 vowels, 4,606 of them in 2,318 ticked
words of 626 takes.

Folds (the teaching without the fold's pizmonim and singer): Shrem 328 lines, taught on 917 clips; Menaged 155, on
1,063; Cabasso 70, on 1,098; Archives 41, on 1,149; MKairey + Sayegh 62, on 1,122.

| on 2,318 ticked right words | the four ears (family) | false notes, per 100 | told | with the bar of 4.0 |
|---|---|---|---|---|
| **the frozen recipe** | 89.7% (94.2%) | **32 = 1.38** | **64%** | **4 = 0.17 per 100, 45% told** |
| the shipped head as first ear | 88.0% (93.6%) | 38 = 1.64 | 60% | 11 = 0.47, 46% |
| the ears of Dec 12 | 87.3% (92.7%) | 21 = 0.91 | 41% | 18 = 0.78, 38% |

The ears alone, vowels of ticked words: the taught head 85.2% (shipped 79.6%), the three classifiers 84.8 / 86.2 /
87.2 (Dec 12's: 78 to 79); by class A 96, E 87, I 86, O 85, U 76. By singer, false notes of ticked right words:
Menaged 12 of 519, Shrem 14 of 1,159, MKairey 3 of 137, Sayegh 2 of 93, Archives 1 of 145, Cabasso 0 of 265.

**Read as the plan said:** 1.38 per 100 and 64% — under 1.5 and over 45: §58's picture stands, on pizmonim nobody
tuned on and a voice the ears never heard. (32 notes: between 0.9 and 2.0 per 100 at 95%.) The bar, fixed
beforehand, is the better half of it: **4 false notes in 2,318 right words (between 0.05 and 0.44 per 100) with
45% of a simulated mistake still told** — Dec 12's ears at the same bar give 18 and 38%. If one sung word in fifty
has a wrong vowel family, a hint with the bar is right about five times in six; without it, one in two.

What this does not show: a REAL mistake. The simulated one is the singer's own sound of another vowel put in the
place; a real slip may be nearer the right vowel than that. David's six takes (§56) are the first real ones. And
a "false" note may be a true difference of that singer's (accent, a variant): of the 32, eighteen are "the take
heard ah" on a page's o, i, e or u, six are a patah heard "eh".

**For David's ear** (`lab/w/notes_page.py`; the artifact "Vowel Note Check", private to him, taps kept in its
`marks`): the 32 notes of this set and the ten of the dev sets, strongest first, each with the marked word cut
from both recordings; and the 18 words the server marked wrong, each with both whole lines. His taps say which
notes are false, which are an accent, and which of the 18 words were really sung.

Next, in order: David's taps; the same recipe with a larger teaching set (`lab/w/stageb.py`: stage B, allowed by
the plan); then, on his word, a build — the server reading the site's nikud for a pizmon line and giving at most
one vowel hint a take, with the bar.

**A look at the run, after the fact** (`lab/w/set3_look.py`; descriptive — the recipe's bar stays 4.0). The bar's
whole curve is smooth, no cliff either side of the 4.0 chosen beforehand: no bar 32 false notes and 64% told; bar 2
— 24 and 62%; bar 3 — 13 and 56%; 3.5 — 8 and 52%; **4 — 4 and 45%**; 4.5 — 3 and 37%; 5 — 2 and 29%; 6 — none
and 12%. A simulated mistake is told alike whichever families are swapped (44 to 50% at the bar). For 19 in 100
ticked vowels the check is blind by its own rule: the hazzan is not heard in the page's family (6), an ear
disagrees about him (7), or his vowel is placed for under 0.06 s (6). The taught head hears every left-out singer
better than the shipped one (vowels of ticked words: Shrem 84.8 against 79.1, Menaged 83.9 / 76.9, Cabasso 90.8 /
85.7, Archives 85.9 / 82.2, MKairey 86.3 / 80.5, Sayegh 79.2 / 76.3). The hazzan's clips — CD tracks and named
hazzanim alike — are heard as well as the takes (the four: 89%, the family 93%): the music behind a main recording
is not what limits this.

**The second run: a teaching set more than twice as large changes nothing** (Dec 20, 06:40; `stageb.py make 2000`,
`collect`; `set3.py judge _B`). Stage B: 2,000 more lines of the same recordings (of the 6,861 usable ones stage A
left), the kamats katan in the page from the start: with stage A's, **3,500 clips, 28,805 vowels, 381 pizmonim,
960 recordings, about 7 hours**. The same recipe, the same folds (taught on 2,013 to 2,657 clips a fold):

| the same 2,318 ticked right words | the head / a9 / h18 / w6 | the four (family) | false notes, per 100 | told | with the bar of 4.0 |
|---|---|---|---|---|---|
| run A — 1,500 clips | 85.2 / 84.8 / 86.2 / 87.2 | 89.7% (94.2%) | 32 = 1.38 | 64% | 4 = 0.17, 45% |
| run B — 3,500 clips | 85.6 / 85.3 / 87.0 / 87.2 | 89.8% (94.4%) | 29 = 1.25 | 66% | 6 = 0.26, 47% |

Half a point on the ears and the same curve (B at 4.5: 4 false and 39%); 22 of the shown notes are the same notes
in both runs. **So §58's "what limits it is how much singing it has heard" was wrong beyond the first thousand
clips** — its curve of 300 / 600 / 1,200 clips rose by less than its own noise on sets a fifth the size of this
one. The first 1,500 lines gave the gain (the head 79.6 → 85.2 on voices never heard); the next 2,000 gave 0.4.
The other 4,861 usable lines are not worth their five hours. What is left in the way is not the amount of
teaching: a machine's nikud (one vowel in a hundred another class against a hand), how a sung vowel really sounds
(the "ah" a long note opens into, the patah toward "eh"), and what frozen models of read speech can tell — a
base taught on singing is a GPU's job (§41), not this bench's.

Either teaching set serves a build; nothing here says to prefer one.

## 60. Through a phone line: the words hold, and so do the vowels — on grown voices; a child's is not in this test (Dec 20, evening)

David, Dec 20, 13:32: "i want to build this into the kids hotline singing checker thing also how can i do that" —
and, asked which part, "Both" (the word-by-word check and the vowel hint). The hotline is a telephone: a kid calls,
sings, and the recording is what a phone line carried. Nothing on this bench had ever been through one (§40's
"phone" is a phone's microphone in a room, sent as Opus — not a telephone call). So, before anything is built for
it, the question a build would stand on: **can these ears hear words and vowels through a telephone line at all?**
He said run it.

**The line** (`tools/bench/degrade.py`, the new kind `tel`; `DEGRADE=tel`): the telephone band (300 to 3,400 Hz,
fourth-order skirts), 8 kHz, a mobile codec (GSM 06.10 full rate, 13 kbit/s — ffmpeg's libgsm; no AMR encoder is at
hand), then G.711 mu-law as the network and a call recording carry it, and back to 16 kHz for the models. The line
alone: no room, no noise, no handset's own microphone. On a clip: 0–300 Hz 167 → 158 dB, 300–3,400 Hz 179 → 177.
**The takes**: the third set (§59) — 656 right takes of 99 pizmonim, grown singers, never tuned on — each through
the line; the hazzan's side as it is (on the hotline the model recording is a clean file too). **Not in this test:
a child's voice** (higher, breathier, less steady — nothing here stands in for it), a real handset, a real room.

**The words** (the server as it runs, v6.5.2, each take sent to it; `tools/bench/compare_marks.py pz9_right
pz9tel_right`; 0 errors in 656):

| the same 656 right takes | as recorded | through the phone line |
|---|---|---|
| takes it could not use ("couldn't make out the words") | 28 | 52 (50, and one "no singing", one "not this line") |
| words ticked (of 2,681 marked) | 2,345 = 87.5% | 2,228 = 83.1% |
| "couldn't hear" | 318 = 11.9% | 441 = 16.4% |
| **marked wrong (every one false: the takes are right)** | 18 = 0.67% | **12 = 0.45%** |
| the hazzan's clip set aside | 10 | 10 |
| medians: the letter head over the line · a word's 'said' · Whisper, what the sound adds to a word | .52 · .98 · 2.44 nats | .46 · .95 · 2.18 nats |

Word by word: 2,168 ticked in both; 176 ticked as recorded and "couldn't hear" through the line; 59 the other way;
of the 18 false "wrong", 11 stay, 6 become "couldn't hear", 1 a tick; **one word is newly marked wrong** (554:10,
its first word). So the line costs the word check four ticks in a hundred and twenty-four takes in 656, all of them
turned into "couldn't hear" — and it does not make the checker accuse: that is the answer v6.1 was built to give
("only tell me I didn't say a word if you know"). One take in 656 is told "this does not sound like this line".

**The vowels** (`lab/w/set3.py` with `SET3=tel`: §59's frozen recipe as it stood — every fold's ears taught on the
archive's CLEAN singing, without the fold's singer; only the takes went through the line, exactly as the server was
sent them; the hazzan's clips as they are). The numbers are those of the night's second measurement: the first was
made with the bench's placing noise (§61 — it gave 6 false hints as recorded and 8 through the line, 47% and 45%
told); both rows below are with the placing as the server does it, the same ears scoring both
(`set3.py score`, `SET3_EVAL=1`), so the two rows differ by the line and nothing else.

| ticked right words | the head / a9 / h18 / w6 | the four (family) | false notes, per 100 | told | with the bar of 4.0 |
|---|---|---|---|---|---|
| as recorded: 2,318 words of 626 takes | 85.6 / 85.4 / 87.1 / 87.2 | 89.5% (94.3%) | 36 = 1.55 | 66% | 7 = 0.30, 47% |
| **through the phone line**: 2,175 words of 603 takes | 84.6 / 84.7 / 85.4 / 87.0 | 89.1% (94.0%) | 33 = 1.52 | 64% | **7 = 0.32, 45%** |

Each ear loses a point or less and the four together 0.4; the check itself loses nothing these counts can show
(seven false hints either way). The bar's curve is the same curve (0: 33 false and 64% told · 2: 21, 63% · 3: 15,
58% · 3.5: 11, 52% · **4: 7, 45%** · 4.5: 5, 37% · 5: 3, 28% · 6: 1, 13%), the hazzan's side passes for 83 ticked
vowels in 100, and a simulated mistake is told 37 to 53 times in 100 at the bar, by the pair of families swapped
("ah" sung "eh" the least; as recorded 43 to 54). Ears that never heard a telephone hear a sung vowel through one
about as well as without: a vowel is mostly its first two formants, and on a grown voice both lie inside the band.
(The shipped head as the first ear: 77.5% on these vowels and 10 false at the bar.)

**With fewer ears** (`lab/w/ears_subsets.py`: the same rule over a subset of the four, from the saved scores — a
look after the fact, made for the hotline's size question: its server is a small one — a checker there has under
2 GB — and the three models need 3.5):

| the ears asked | models to load | as recorded: bar 4 · bar 5 | the phone line: bar 4 · bar 5 |
|---|---|---|---|
| the four | three | 0.30 / 47% · 0.13 / 30% | 0.32 / 45% · 0.14 / 28% |
| the head, Arabic 9, Whisper 6 | two (no phone model) | 0.43 / 49% · 0.17 / 33% | 0.41 / 47% · 0.18 / 31% |
| the head, Arabic 9, phone 18 | two (no Whisper) | 0.47 / 50% · 0.13 / 33% | 0.37 / 47% · 0.18 / 31% |
| the head, Arabic 9 | ONE: the Arabic model | 0.65 / 52% · 0.26 / 38% | 0.51 / 51% · 0.23 / 36% |
| one ear alone (the head · Arabic 9 · phone 18 · Whisper 6), bar 4 | | 1.47 / 55% · 0.56 / 36% · 0.43 / 36% · 0.39 / 35% | 1.43 / 54% · 0.41 / 36% · 0.37 / 34% · 0.18 / 35% |

(false notes per 100 ticked right words / simulated mistakes told; a tenth of a point is two or three notes, so
the rows with three ears are not to be told from the four.) What the table does say: ONE model, the Arabic one
(the taught head and its layer-9 classifier), with the bar at 5 gives about the four ears' false-hint rate and
tells 36 to 38 in 100 instead of 45 to 47, as recorded and through the line alike. That model alone, hearing a
12 s line on one core: 5 s, and **1.9 to 2.2 GB of memory at its peak** (measured beside a running exam) — still
over what the hotline's server can give. An 8-bit copy of it is 355 MB on disk and 3.1 s a line; what an 8-bit copy HEARS is not
measured (its frames are not the frames the ears were taught on).

**What this section does and does not say.** On grown singers, through an imitated line, with the hazzan clean:
the word check keeps its caution and the vowel check keeps its numbers. It says nothing about a child's voice, a
real handset in a real room, a speakerphone, or a call's own noise; and nothing here cuts a call into lines or
knows which line a kid is singing — the dikduk checker is handed one line and its words. Those are the hotline
checker's to supply and to test, on real calls, in its own workspace (a hand-off note for that chat was given to
David, Dec 20; it is not kept in this repo, which is public).

## 61. v6.6: the vowel hint in the server, on a branch — held against the bench, which turned out to have a mistake of its own (Dec 20, night)

David, Dec 20 (asked whether to build §59's check): "Build it on a branch". Branch `v66`; nothing merged, nothing
on the Mac, the Space or the site.

**What was built.**
- `pznikud.py` — the site's pointed lines as the checker reads them: `site_nikud_mod.py`'s Name and
  `site_nikud_kk.py`'s five kamats-katan rules, ported; the file gzipped or plain; a line found by its pizmon and
  its own words, and only when the pointed line's letters are the plain line's. Against the lab's modules on the
  bench's copy of the file: **all 9,492 lines the same text** (40,642 words, 866 kamats katan), and every line
  found by its pizmon and words (two repeated lines of pizmon 504 are pointed יוֹחַאי in one place and יוֹחָאי in the
  other — the same family; the first is taken). `tools/t_pznikud.py`, 175 checks, no models.
- `sunghint.py` — the placing (the shipped head's best path through the pointed line), the substitution score, the
  ears' files, one audio's side (four ears × the line's vowels × five scores, and how long each vowel is placed),
  and the rule (`decide`). `tools/t_sunghint.py`: every guard of the rule by a made-up case, and **3,000 random
  takes against set3.py's own arithmetic — the same vowels found, the same margins, the same one shown** (one
  difference turned up on the way and was mine: the bar was held against the margin's two decimals, so 3.996 passed
  a bar of 4; it is held against the margin itself now).
- The ears (`lab/w/ship_ears.py all`: §59's frozen recipe, once, on every teaching clip): `sung_head.pt` (10.5 MB:
  CTC from `full_head.pt`, 6 epochs, LR 3e-4, batch 12) and `sung_ears.npz` (84 KB: the three ridge-30 classifiers)
  — taught on the 2,800 of the 3,500 teaching clips the pointed line fits best: 22,677 vowels, 373 pizmonim, 905
  recordings. These ears have heard the third set's pizmonim and singers; **no number of theirs on that set is
  honest**, and none is given. The honest numbers are the third set's, each fold taught without its singer — as
  measured again below.
- `app.py` (VERSION 6.6), `wh.py`: a check that ASKS (`hint=1`; `DK_SUNG_HINT=all` for the bench) gets
  `vowel_hint` — or `vowel_hint_off` and why. The take's side comes from the pass that analysed it (the Arabic
  model's layer 9 and the phone model's layer 18 are now kept beside the layers already kept; Whisper's layer 6 from
  the pass that heard the take); the hazzan's side is one more pass over his line with a quarter second on either
  side, as a take is recorded and as the bench cut both, kept beside his analysis. It speaks only of a ticked word,
  after the marks and the score are made, and is in neither. A hazzan clip the guard set aside (§50) gets no hint —
  stricter than the bench, which held 10 such takes against their clip all the same: 25 of the 2,318 ticked words
  and none of the notes of either run, so the bench's counts are the server's in this.
- The server's own page shows the hint as one soft line; `embed.js` is untouched (`SITE_HANDOFF.md`, v6.6).

**The server cuts the hazzan's line by decoding his file and slicing it; the bench cut with ffmpeg's seek.** Held
against each other on 14 main recordings of the third set: the same samples to within one (correlation .985 to
1.000) — the same audio to the ear, and a sample apart to the models (what that does to a score: below).

**What it costs** (`lab/w/hint_cost.py`, this bench's two cores, takes of about 5 s): a check 3.2 s without the
hint and 3.0 s with it — the take's side is free, its frames are already there; the first time a hazzan line is
asked a hint for, 2.7 s more, once (his own first analysis is 3.0 s). A check that does not ask pays nothing.

**The server's own path against the bench — and what it found in the bench** (`tools/bench/hint_parity.py`). The
test's judge now keeps each fold's ears as the server reads them (`SET3_SAVE`: taught again tonight they are run
B's ears to the last digit — the 5,373 hazzan vowels get the same scores); a v6.6 server started with ONE fold's
ears (Menaged's: taught without him and without his pizmonim) was sent his 155 takes (`exam_pizmon.py right`),
asked for every vowel that passes the guards (`DK_HINT_ALL=1`), and its answers laid beside the bench's scores:

- **The check itself is untouched**: on all 155 takes (and the 27 of a first trial) the word marks are the marks
  the v6.5.2 server gave; the whole answer but the hint is the same, to a last rounded digit here and there (6 of
  27 answers: 0.723 for 0.722 — the models' own run-to-run noise).
- The hint was made for 130 takes (12 were not heard well enough, 3 had their hazzan set aside, 10 had no hazzan
  at all — next paragraph). Vowels that pass the guards at any margin: the bench 10, the server 12, **9 the same
  vowel, their margins the same at the median and within 0.38**; one only the bench found, three only the server,
  all four under the bar. At the bar: the bench 2, the server 3 — the same two, and one the bench had at 3.97 and
  the server at 4.14.

Close, and not the same — and the take is the same audio on both sides, so it should have been the same to the
last digit. With the server's own scores in the answer (`DK_HINT_ALL=2`) the difference was found in a minute: the
taught head's scores for the take agree to 0.001, and **a third of the vowels are placed on other frames**. The
bench's placing head had its DROPOUT ON. `sp_lib.shipped()` returned the shipped head in training mode;
`sp_slots.py` (§54, §55) and `log_probs()` switch a head to eval themselves, `sp_arch.py` (Dec 12) did not — so
every clip `sp_arch.run` made, the 3,500 teaching clips and the third set's 1,312 and tonight's 656 through the
phone line, had its vowels placed by a head with random noise in it (the same clip twice gives other frames for
two or three of its eight vowels; in eval mode it gives the same frames every time, and they are the server's).
**So the vowel numbers of §58, §59 and §60 were measured with a noisier placing than the server's**, in the
teaching and in the test alike. The word numbers do not pass through any of this. `shipped()` now returns the head
in eval mode; the third set was made again (`SET3_EVAL=1`) and scored with the same ears (`set3.py score`: each
fold's kept ears, no teaching — on the old tables it gives run B's numbers to the digit):

| the third set: 2,318 ticked right words of 626 takes; run B's ears | the head / a9 / h18 / w6 | the four (family) | false notes, per 100 | told | with the bar of 4.0 |
|---|---|---|---|---|---|
| as §59 measured it (the placing head's dropout on) | 85.6 / 85.3 / 87.0 / 87.2 | 89.8% (94.4%) | 29 = 1.25 | 66% | 6 = 0.26, 47% |
| **the placing as the server does it** | 85.6 / 85.4 / 87.1 / 87.2 | 89.5% (94.3%) | 36 = 1.55 | 66% | **7 = 0.30, 47%** |

**The numbers hold.** One false hint more at the bar (7 in 2,318: one in 330 right words), the same 47 in 100 of
a simulated mistake told; without the bar seven notes more (the noise made the ears disagree a little more often,
and a note needs them all to agree). The bar's curve: 0 — 36 false and 66% told · 2 — 28, 65% · 3 — 16, 59% ·
3.5 — 12, 54% · **4 — 7, 47%** · 4.5 — 5, 39% · 5 — 3, 30% · 6 — 1, 14%. By singer, no bar: Menaged 13/519, Shrem
16/1,159, MKairey 4/137, Cabasso 2/265, Sayegh 1/93, Archives 0/145. (I told David the noise had "most likely made
the ears look a little worse than they are". It had not: it made them look the same.) What is NOT re-measured: the
ears themselves were taught on clips placed with the noise on (all 3,500; §58's curves too). They are the ears
this test tested and the ears that ship, so the numbers above are theirs; ears taught on clips placed without the
noise might hear a little better, and making those clips again is four hours of this bench — not done.

**And now the server's own path IS the bench's**, held against the corrected tables: on the 47 takes that carry
their scores, **the take's side agrees to the last digit — all four ears, 326 vowels, every vowel on the same
frames**; the hazzan's side differs by where his line is cut (next paragraph: a vowel's scores by 0.1 to 0.4 at
the median, 47 of 326 vowels a frame or more otherwise). On Menaged's 155 takes: of the bench's 13 vowels that
pass the guards the server finds 12, with the same margins (within 0.17), and none the bench does not have; at the
bar each shows 3 hints — two the same, and one each that the other has just under the bar or not at all (144:12:
3.97 in the bench, 4.14 in the server; 555:16: 4.93 in the bench, and in the server the vowel does not pass the
guards on the hazzan's line as the server cuts it). By the server's own path: **3 hints on 480 ticked right words of a singer its ears never heard** (the
bench on the same takes: 3). The other four folds (501 takes) were not sent through the server: the bench's count
is the measurement, and this is the check that the server computes what the bench counts.

**How much a hazzan's scores move with where his line is cut** (found on the way; it bounds how alike two honest
runs can be). The server decodes his file and slices it; the bench cut with ffmpeg's seek: the same samples to
within one, correlation .995 to .999 — and a vowel's five scores from the taught head differ by 0.3 to 0.6 at the
median, the best vowel another for one or two vowels in eight. Moving the server's own cut by ONE sample does as
much (0.2 to 0.4; a flip in two lines of three), by 10 ms twice that. The models' frames are 20 ms wide and a
vowel near a tie falls either way with the frame grid: a hint at the bar's edge comes and goes with a thousandth
of a second. That is the method's own grain, the same on the take's side; no count of hints can be repeated more
exactly than that, and the bar is what keeps most of it out.

**A recording the server could not read** (found by the same run: 10 of Menaged's takes had no hazzan). Pizmon
283's main recording, `ma neimu.mp3`, was refused by the server's decoder: "Format not on whitelist". It is an
mp3. `decode_audio` wrote the bytes to a temp file named `….bin`; ffmpeg breaks a tie between its probes by the
file's name, `.bin` names a format of its own (binary text), and an mp3 whose tag leaves the content probe at 50
loses the tie. Of the archive's 1,121 recordings at hand **five** are read so (`318pizmon.mp3` — the main
recording of 391.01 — `ma neimu.mp3`, `halelu et.mp3`, `dm hekhali.mp3`, `melekh sur olamim.mp3`): on the site
those recordings have never worked as the hazzan (before v6.5.2's whitelist they failed another way), and a
student's upload of that kind would not decode either. v6.6 writes the temp file with no suffix: all 1,121 decode
by the server's own command, and 283's ten takes get their hazzan and their hint.

**The page** (`lab/w/hint_page.js`, headless, 400 px, light and dark; a kept answer with a hint put in): the line
shows, names the hazzan's vowel from the page and the take's by its family, and its link plays the word; nothing
shows for an answer with no hint, with `vowel_hint_off`, or from a server before v6.6; no script error, no
sideways scroll. One thing it turned up: on a take the page calls noisy the line above said "your vowels were not
checked this time" right over a hint — beside a hint it now keeps the advice and drops that clause.

*(Dec 21, morning: David — "Merge". `v66` fast-forwarded into `main`. Live on the Mac once `mac/update.sh` runs there, on
the Space at its next Factory rebuild. He also asked for the ears to be taught again on teaching clips placed without
the noise: §62.)*

## 62. The ears taught again, on teaching clips placed without the noise — the plan, written before a take is scored (Dec 21, 07:45)

David, Dec 21 (a tappable choice: "Re-teach the ears (~5 h)"), after §61 found that the bench placed every teaching
clip's vowels with the head's dropout on. The ears that ship were taught on those clips; the test of §61 measured
them as they are (7 false hints in 2,318 ticked right words, 47% of a simulated mistake told; through the phone
line 7 in 2,175, 45%). This asks whether ears taught on clips placed as the server places them do better.

**What is made again, and nothing else.** The 3,500 teaching clips — the same lines of the same recordings (stage
A's 1,500 and stage B's 2,000, all found again by their keys: 960 recordings, 381 pizmonim) — each made by
`sp_arch.run` with the placing head in eval mode (`lab/w/remake.py` → `sp/arche`), with the kamats katan in the
page from the start (stage A's had it added after, §58). The frozen recipe of §59 as it stands: the 80% of the
clips the pointed line fits best; the head CTC from `full_head.pt`, 6 epochs, LR 3e-4, batch 12; the classifiers
ridge 30 on z-scored pooled frames; folds by the take's singer, each taught without the fold's pizmonim and
without the fold's singer's recordings. The test as §61 made it again: the third set (`set3e`) and its takes
through the phone line (`set3tele`), the rule, the bar of 4.0.

**The reading, fixed now.** The new ears replace the shipped ones if, as recorded AND through the phone line, their
false hints at the bar are no more than the old ears' (7; 7) and they tell no fewer simulated mistakes than the old
ears' less one point (46%; 44%). Otherwise the shipped ears stay. With seven false hints a side a difference of one
or two is noise either way: this keeps a change only when it makes neither number worse, and the four ears'
accuracy on the vowels of ticked words is reported beside it.

**The result** (Dec 21, 11:00; `set3.py judge` with `SET3_TEACH=e`, each fold taught on the re-made clips; then
`score` through the phone line with the same folds):

| ticked right words | the head / a9 / h18 / w6 | the four (family) | false notes, no bar | told | **at the bar of 4.0** |
|---|---|---|---|---|---|
| as recorded, the shipped ears (§61) | 85.6 / 85.4 / 87.1 / 87.2 | 89.5% (94.3%) | 36 = 1.55 | 66% | 7 = 0.30, 47% |
| as recorded, **taught again** | 85.9 / 85.2 / 86.8 / 87.1 | 89.5% (94.4%) | 43 = 1.86 | 65% | **7 = 0.30, 48%** |
| the phone line, the shipped ears (§60) | 84.6 / 84.7 / 85.4 / 87.0 | 89.1% (94.0%) | 33 = 1.52 | 64% | 7 = 0.32, 45% |
| the phone line, **taught again** | 84.4 / 84.3 / 85.3 / 87.2 | 88.9% (93.8%) | 29 = 1.33 | 64% | **7 = 0.32, 45%** |

**By the rule written before, the new ears replace the shipped ones**: at the bar neither number is worse, as
recorded or through the line. **Honestly, it is a tie.** Every ear within half a point; without the bar seven more
false notes as recorded and four fewer through the line, which is the noise of a few dozen notes; at the bar the
same seven false hints each way and one point more told as recorded. The noise in the teaching clips' placing cost
the ears nothing this test can measure. The re-taught ears ship because they were taught as the server places
vowels, which is what the rule was written to keep, not because they hear better. Their bar curve, as recorded:
0: 43 false, 65% told · 2: 32, 64% · 3: 20, 59% · 3.5: 15, 54% · **4: 7, 48%** · 4.5: 4, 40% · 5: 3, 31% · 6: 0,
15%. Through the line: 0: 29, 64% · 2: 19, 63% · 3: 15, 57% · 3.5: 11, 52% · **4: 7, 45%** · 4.5: 4, 37% · 5: 2,
29% · 6: 1, 13%. By singer, no bar, as recorded: Menaged 15/519, Shrem 21/1,159, MKairey 4/137, Cabasso 2/265,
Sayegh 1/93, Archives 0/145.

The clips: all 3,500 made again in 2 h 58 m on this bench (two runs: the first was stopped at the bench's two-hour
limit after 2,298 clips, the second made the other 1,202), 28,805 vowels as before. 10,210 of them (35%) are placed
otherwise, by one frame at the median; of the 2,800 clips the recipe keeps, 2,760 are the same clips.

**The ears that ship** (`lab/w/ship_ears.py all` with `SET3_TEACH=e`, 501 s): the same recipe once on every re-made
clip: the 2,800 the pointed line fits best, 22,731 vowels, 372 pizmonim, 903 recordings. `sung_head.pt` (10.2 MB) and
`sung_ears.npz` (82 KB) replace v6.6's; VERSION 6.61. As with v6.6's, these ears have heard the third set's pizmonim
and singers, so no number of theirs on it is honest; the honest numbers are the folds' above.

*(Dec 22, morning: David — "Merge". `v661` fast-forwarded into `main`. Live on the Mac once `mac/update.sh` runs there
(it was still on 6.52 that morning: one run brings v6.6 and v6.61 together), on the Space at its next Factory rebuild.)*

## 63. The taps come late: the hazzan's line cut where he begins it, and a take cut at its own edge (Dec 25)

David, Dec 25: "Keep cooking". His standing complaint is a word called missing that was sung (Nov 26, Nov 29), so this
began with the 18 words the checker still calls missing on the third set's 656 right takes (0.67 in 100): 10 are a
line's first word, 3 its last.

**The 18, one by one.** Each was looked for on a wider cut of the same recording (the line before it checked with it, or
3 s more of sound). **Thirteen were sung before the exam's own cut**: the ten first words, and three second words whose
line opens with a word that has no letters to hear (הוא, יה, ואין): sung .25 to 2.8 s before the archive's time, and
found and ticked as soon as the cut lets them in. One last word (208:6) was sung after the cut's end. Of the other four,
three are words the singer seems not to sing as the page has them (205:12, 302:6 twice) and one is not made out
(200:11). So the checker was right about at least thirteen of the eighteen: the word was not in the sound it was given.

**Why the cut is late, and why that matters outside the exam.** The site's line times are taps: a hand hears the line
begin, and taps. §49 looked at this and put it aside ("Not a finding: the first word": the sound added nothing to the
first word 13% of the time, "but the sung exam's takes, cut a quarter of a second BEFORE the time, show the same").
**That reading was wrong**: a quarter of a second is not enough. The server cuts the HAZZAN's line at exactly that
time, with no margin at all — so a student who sings the first word is held against a clip in which the hazzan does
not. And the ▶ on both pages plays his line without its beginning.

**How late.** Both letter ears heard each line from up to 4 s before its time (never from before the line before it
began), and the line's words were laid over the sound with the start left free (`edges.py`): before the first word a frame
may be anything, at the price of its best symbol, so the end of the line before it need not be explained by this one.
The phone ear and the letter head do it apart; where the line is well heard they put the same letter within .02–.06 s
of each other. A line counts as placed when they agree (within .15 s) on 60% of the consonants of its first two words
and half of the line's.

| of the lines both ears place | first letter before the time by .1 s or more | .3 s | .5 s | 1 s | 2 s |
|---|---|---|---|---|---|
| the third set's takes (second recordings; 374 of 656 placed) | 54% | 30% | 23% | 16% | 7% |
| main recordings, drawn at random (145 of 210 placed) | 49% | 21% | 15% | 12% | 2% |

On the lines late by .3 s or more the letter head gives the first word .06 with the tap's cut and .59 from its true
beginning (medians, main recordings), and the whole line fits better by 45 nats.

**What is built** (branch `v67`).

1. *His line is cut where he sings it* (`app.line_span`, `edges.span`; once a line, kept beside his analysis). His first
   letter earlier than the time, or within .15 s of it: the cut goes to the quietest moment of the half second before
   that letter. His last letter before the next line's tap: the cut goes to the quietest moment of the 1.2 s after it (the
   clip ran on into the next line's first word). A move of more than .6 s must be worth 20 nats on the two ears together
   (the line laid over the sound from the tap, against the line laid over it freely): one letter found alone, long before the
   rest, moved eleven lines of 188 and made his first word WORSE to a third ear on five of them; with the bar they
   keep the site's time. A pointed line (Tehillim) keeps its own times, and the vowel hint his old clip, as measured.
2. *A take cut at its own edge* (`edges.take_edges`, `words.edge_guard`). The singing is there within .16 s of the start (or
   of the end), and stands 5 dB over the take's own quiet: the words of that edge that no ear heard are "couldn't hear", with
   a line on the page that says the recording is cut there. The two bars were chosen on takes made for it (58 lines, with
   a third or a fifth of a second of quiet before and after, or a clipped beginning or end; as recorded, through an
   imitated phone in a room, and with noise 10 dB under the singing): a clipped start is seen 83 / 83 / 38 times in 100, a
   clipped end 91 / 93 / 86, and quiet is taken for a cut 0–3 times in 100. In the noise it seldom says so, on purpose: what
   it hears at the start there is mostly the room.
3. *The pages*: Record waits for the microphone and then says "Sing now"; Stop keeps listening .35 s more; ▶ and a tap on
   a word play him from the right place.

**Is the new cut right?** Whisper had no part in placing it, so it can judge: what the sound adds to his first word (nats),
in his clip cut at the tap and in his clip as it is cut now, on the lines that moved (half A of the third set, 188 lines).

| his beginning moved by | lines | median, tap → now | his first word heard (+1 nat or more) | worse by .5 or more |
|---|---|---|---|---|
| up to .3 s | 64 | +2.08 → +2.87 | 78% → 94% | 8% |
| .3 to .6 s | 46 | +1.96 → +3.33 | 72% → 98% | 0% |
| over .6 s (with the bar of 20 nats) | 34 | — | 29% → 76% | 9% |

His last word, on the lines whose end moved: heard as before (92% / 94% / 98% by the size of the move, both ways): the
earlier end does not cut into it. Clips set aside as "not this line" (`hazzan_doubt`) fell from 3 of the 188 to none.

**Does it change the marks? On words that were sung right, no.** The same 188 takes, cut where the words were sung, against
his line cut at the tap and as it is cut now: 90.4% of the words ticked both ways (717 words; 9 went from "couldn't hear" to a
tick and 11 the other way), 3 called missing both ways, the first word 88.0% and 87.0%. (A first look at 29 takes had said
76% → 93% for the first word, and David was told so with the warning that part of it was the test's own repair. All of it
was.) The other ears carry a first word whose hazzan is missing. **Where it does help is the word that was NOT sung**: 117
of these takes with the first word left out and a quiet beginning: ticked all the same 5 → 2, called missing 42 → 46.

**A clipped recording** is where words were called missing for nothing. The first .4 s of the first word gone and no quiet
before it (110 takes): that word "missing" **14 times without the guard, 3 with it**; the page says 51 times that the recording is
cut at its beginning. The last .3 s gone (110 takes): 2 → 0. On whole takes nothing changes (none of 328 seen as cut), and a
first word that was left out after a quiet beginning is told as before (46 of 117 both ways).

## 64. An ear whose BASE is taught on singing — the plan, written before a take of the third set is scored by it (Dec 25, 18:00)

**Why.** §45 said it in December and it still stands: every ear the word check has hears singing far less well than reading
(a sung word's middle score .50 / .44 / .53, a read one's .85–.97), and more sung lines under a small head did not mend the
letters: "what is left for pizmonim is an ear whose base knows singing (Whisper), or the base itself taught on sung lines (a
GPU job, not this bench's)". Whisper came with v6.4. The second one turns out to fit on this bench after all: the heads read
layer 12 of the Arabic model, so only its first twelve layers matter; with LoRA (a small matrix beside each big one,
the big ones left as they are) teaching costs a pass forward and a pass back; the processor multiplies matrices of half-size
numbers fast; and the model's sound part, which took a third of the time, can be written as plain matrix products (the
same numbers to the sixth decimal, 4 times faster here). A line of 7 s takes .8 s to teach from: the archive's 12,000 lines,
about two and a half hours a pass.

**What it is taught on** (`items.py`). Every timed line of the archive's recordings with 2 to 14 words and 1.2 to 16 s, with the
site's nikud and `pznikud.py`'s kamats katan as its words: 12,057 lines, 20.6 hours, 852 recordings, 388 pizmonim. **Never taught
from**: the 32 pizmonim of the two older test sets, in any recording (1,469 lines: a text it has never met); the 99 recordings
the third set's takes are cut from (1,303 lines); and everything of two singers, Menaged and Sayegh, 182 of the third set's 656
takes (voices it has never met). The third set's words it does know from other recordings, as it will know the words of every
pizmon a visitor sings.

**How** (`train.py`). The target is the line's letters and vowel classes, as the vowel head's. The times are late taps (§63), so
a line is taught from a window that begins .3 to 1.8 s before its time, with a free symbol at each end of the target (any sound, .1
nats a frame). LoRA of rank 32 on the six matrices of each of the twelve layers (7.1 M numbers) and the head of v6.61 on top
(2.6 M); AdamW, 6e-4 and 4e-4, eight lines or so an update, the rate falling along a cosine over eleven hours by the clock;
the running average of the weights is what is kept. The 7% of lines that fit their words worst are skipped as they come
(wrong times, wrong words). Sound changed by chance: pace and pitch together (±13%, now and then as high as a child), an old
tape's or a phone's tone, a small room, noise. **From its second time on, a line may be taken apart at its words' edges** (4 in
10): some of its words only, a word left out, or its half joined to half of another line, and the target changed with it — so that
the ear writes what is SUNG and does not complete a pizmon it knows. That is the danger of teaching an ear the very texts it
will check.

**How it is judged.** (1) By itself, on the third set's 656 takes (`measure.py`, against the v6.61 sung head, which reads the same
layer untaught): errors in its own free writing; vowels heard as the page's; and the question the check asks: does a word that was
sung stand over a word that was not — the share of sung words that clear the bar which 2% and 1% of the not-sung ones clear.
The two never-heard singers apart. (2) In the check: its word facts beside the server's, the rule for them chosen on the two older
sets ONLY, then once on the third: words sung right, ticked and called missing; the same takes with a word cut out, and with another
word sung in its place. It ships only if words sung right are called missing no more often than now, more of them are ticked,
and a word that was not sung is not ticked more often.

**The teaching, as it went** (Dec 25 17:51 – Dec 26 02:28; 8.5 hours by its clock, not the 11 planned: the curve had flattened). 38,950 lines
taught, a little over three passes. Two things were changed at 2.3 hours, before any test: a line is left out of the learning
over a loss of 2.5 a symbol (about one in ten: the words are not what is sung, or nothing can be heard), and from the second
pass on such a line is asked again only one time in seven, one that is known already (under .3) half the time. On fifty takes of the
older sets (words it never read), its own free writing: 57.0 units wrong in 100 before, 50.7 after 2,300 lines, 47.1 after
5,500, 44.1 after 15,700, 43.0 at the end. A fifth of those takes hold no line at all as the page has it (line times that are off);
on the 79 of 101 takes in which the line is there: 34.4 after 6,300 lines, 30.1 at the end (the middle take 28.6).

**What is asked of it** (`sungear.py`). The line is laid over the sound, any sound allowed before and after it, and each word is held against
a free place (`lr`: the best any symbols could do there, or nothing) and against its own absence (`need`). Other ways were tried on
a hundred takes of the older sets and told less: the consonants alone, any vowel allowed, a chain in which every word may be sung or not, the
hazzan's own score taken off. One thing had to be added: in a line with a word cut out, that word's units have to go somewhere and
its neighbours paid for it (23 of 48 fell under the bar); so the word that falls furthest steps out and the others are asked again (2 of 48).

**The test's own scissors, once more.** The takes are cut where the words are sung, and the first plan let the v6.61 head say where. Of
33 words of right takes the new ear did not find in lines it hears, ten were there in the recording and not in the take: cut off by the
plan. The takes were cut again with the help of both (the wider of the two, the new one only where it hears the word; looked for up
to 4 s before the line's time and 3 s after its end), and a word is cut out or replaced only where both ears put it at the same
place. 42 of the 301 takes moved, then 28 more.

**The rule, frozen on the two older sets (Dec 26, 05:05), before a take of the third set is looked at.** Two logistics for a sung line that this ear
has heard, over everything the old one read plus `lr` and `need` of the word and of the take's other words: the tick (`sungs`; its bar lets
2 not-sung words in 100 through) and "missing" (`sgone`; its bar calls 3 sung words in 1,000), and the same pair for a line with no hazzan.
"Missing" is said only where the ear hears the line (the middle of the other words' `lr` at -1.5 or more), and such a take is never called one
that could not be heard. The bars were chosen from a small grid; stricter and looser ones move the words told and the words called for nothing
together (.1%: 50% of the cut words told and 4 right words called; .5%: 72% and 17). Each pizmon judged by a rule fitted without it, page marks, words of
two consonants or more:

| the older sets (words this ear never read) | v6.7 | with the sung ear | v6.7, no hazzan | with the ear, no hazzan |
|---|---|---|---|---|
| words sung right (1,016): ticked | 83.9% | **89.1%** | 80.2% | 88.4% |
| ... called missing | 2 | 10 | 3 | 11 |
| ... in a take called unusable | 7.3% | 5.9% | 8.2% | 5.7% |
| a word cut out (230): told | 26.5% | **66.5%** | 23.5% | 43.0% |
| ... ticked | 3.0% | 2.6% | 2.6% | 2.2% |
| its neighbours, sung: ticked | 64.6% | **78.5%** | 57.3% | 74.4% |
| another word in its place (239): told | 15.1% | **45.2%** | 13.0% | 20.9% |
| ... ticked | 4.6% | 4.6% | 7.5% | 4.6% |
| another line's words (200 takes): ticked | 2.8% | 2.2% | 2.2% | 2.6% |

The ten right words called missing were gone through one by one, with what the ear itself wrote there. Six are the last words of five lines of one
recording (42 Archives, lines 0, 4, 6, 7, 8): what it writes stops before them; the takes end too soon. In 153's third line it writes
"ushme'i" where the page has "ebyon". The other three are first words (58 line 0, 389 line 0, 4 line 47) of lines it hears from the second
word on. As far as reading what the ears wrote can say, none of the ten is in its take. (I cannot listen; the takes are named, and a
person can.)

**The third set, once (Dec 26, 07:42), with the rule as it was frozen.** 656 takes of second recordings; the same answers rated by v6.7's rule and by the
new one, words of two consonants or more; the spread is that of 2,000 draws of the pizmonim.

| the third set | v6.7 | v6.8 as frozen | change (95%) | no hazzan: v6.7 → v6.8 |
|---|---|---|---|---|
| words sung right (2,117): ticked | 90.5% | **95.8%** | +5.3 (3.5 to 7.4) | 88.9 → 95.6% |
| ... "couldn't hear" | 7.2% | 2.7% | | 8.3 → 3.1% |
| ... in a take called unusable | 1.9% | 0.8% | | 2.5 → 0.9% |
| ... called missing | 9 | 16 | +.3 (−.0 to .8) | 8 → 9 |
| a word cut out (330): told | 26.1% | **64.2%** | +38 (31 to 46) | 24.2 → 42.1% |
| ... ticked | 3.6% | 2.1% | −1.5 (−4.0 to .6) | 2.1 → 2.4% |
| its neighbours, sung (349): ticked | 62.5% | 75.9% | | 57.0 → 77.9% |
| ... called missing | 7 | 7 | | 7 → 7 |
| another word in its place (330): told | 22.7% | **46.4%** | +24 (18 to 29) | 20.0 → 20.6% |
| ... ticked | 6.7% | 5.2% | −1.5 (−3.6 to .6) | 6.1 → 5.5% |
| its neighbours, sung (359): ticked | 77.2% | 91.4% | | 73.8 → 92.8% |
| another line's words (200 takes, 606): ticked | 3.1% | 2.1% | −1.0 (−2.0 to .0) | 2.1 → 2.5% |

The two singers the ear never heard (Menaged and Sayegh, 607 words): ticked 83.7 → 92.1%, a cut word told 16.3 → 46.7%, a replaced one 9.8 → 32.6%. Everyone
else: 93.2 → 97.3%, 29.8 → 71.0%, 27.7 → 51.7%.

**The plan's condition, held to its letter, is not met**: words of right takes are called missing 16 times and not 9. So each of the 22 words that either rule calls
missing, with the hazzan or without, was looked for in the take and in a wider cut of the recording (2.5 s before, 2 s after), by the new ear and by the
v6.61 head on the untaught model, beside Whisper's opinion (`badwords.py`):

- **Fifteen of the 16 are not in the take.** What the ears write there, both of them, is the line without the word: 200 line 11 "el habib gale" and then
  nothing (ידידי); 300 line 15 begins at "el nora" (בך אשמח יחיד); 302 line 6 "retzeni, retzeni habibi ... habibi" (יסד זבולי); 302 line 8 "garesh ben ... garesh ben
  hagar" (ועמך רחם); 515 line 11 "hamtzi lehaye besarim" (למזון); 205:12, 274:8, 360:0, 522:8 and 602:9 end before their last word or begin after their first; in 314 line 9 he
  sings other words. In the wider cut the words are not there either. Whisper adds .8 nats or less to every one of them (2.5 to a sung word).
- **One was sung: גלה of 200 line 11**, which the server itself was sure of (.998) and the page turned red all the same: the old test for two swapped neighbours
  spoke, because the word AFTER it is missing.
- v6.7's nine hold the same fault, and one more word that was sung: נטה of 70 line 1 ("nete aleinu", Whisper +1.9), ticked now.

**Whisper, left to write what it hears** (`whisper_free.py`; it had no part in cutting the takes and was never taught on this archive), writes the same lines without the same words: "אל חביב
גלה" (200:11); "איבן ונורא, נזרבן ובורה" (300:15, which begins at "el nora ne'ezar"); "רסל, רסל, חביב, איוחבי" (302:6); "יגרס מן, יגרס מן אגה" (302:8, garesh ben hagar, sung twice); "עמסי לי
חייבשרים" (515:11); "איש אל עני" (602:9, esh'al aneni); "פדמה בורש המייק" (360:0, [a]dama bore shamayim); "שיר אושבחה הלב זמרה" (314:9: he sings "shir ushvaha hallel vezimra"). Only 522:8 it cannot make out at all.

So by what three ears can say, words called missing that were in the take: v6.7 two of 2,117, v6.8 one, and with the repairs below none that we know of. (No person
has listened. The takes are named.)

**After the third set was seen, three repairs** — none moves a bar of the rule; they are shown apart from the frozen numbers above.

1. *The swap test does not outvote the server.* It compares the line with two neighbours changing places. Beside a word that was left out, the neighbour seems to gain by moving
   into the hole. On the OLDER sets' sung takes it spoke six times, each time beside a word that had been cut out, never at a real swap. In a line that the sung ear hears,
   a word the server is sure of now stays as it is (`rule.marks_of`, both pages). Neighbours of a cut word called missing: older sets 7 → 4 of 246; third set 7 → 2 of 349; right
   words 16 → 15. Pointed lines (Tehillim), where the test was measured on real swaps, keep it as it was.
2. *The Name, sung "Hashem".* Somebody who is only practicing says "Hashem", and every ear was asked for "Adonai". The line is now asked both ways (`pznikud.hashem`,
   `app.sung_facts`). On the 30 lines of the older and the third set that hold the Name and are heard: sung "Adonai", the other way is never taken; with "hashem" as
   other singers sing it in the archive (7 of them) in its place, it is taken 27 times of 30, and the word is ticked 17 times and left "couldn't hear" 10 (as "Adonai" it stood under
   −3 a unit in all 30: "missing", or near it); with the Name cut out it is never taken, and the word is missing as before. The joins in these made takes are rough; nobody who really
   practices that way has been heard yet.
3. *Half of its letters.* "Missing" is not said of a word half of whose letters the sung ear itself WROTE where the word should be (`sungear.wrote`): it was begun and cut off, or sung another
   way, and that is "couldn't hear". On the older sets the guard costs 1 of the 147 cut words told and 5 of the 104 replaced ones; a word that is not there has on average 4 letters in 100
   written in its place, a sung one 61. It came from a phone take of 356 line 12, whose "dukhano" ends in the middle ("dukhu").

**As phones send it.** All of the above is archive sound. 200 of the third set's right takes and 165 with a word cut out were asked again as a phone in a room sends them
(`degrade.py`: early echoes, noise 20 dB under the singing, Opus 24k), with the noise at 10 dB, and with the voice four semitones higher. There the gain is larger still, but the rule, fitted on clean sound,
called a word or two in each set missing that was there (171 line 3 "ye'erav" in the noise). So the older sets were asked the same way (each take in one of the three), and **the rule was fitted a second
time on both**, with the same settings and with what the ear wrote among its facts (`refit.py`, `freeze2.py`; chosen on the older sets by rules fitted without the pizmon judged: ticks on phones 80.5 → 82.7%, neighbours of a cut
word 61.5 → 68.0%, cut words told 49.8 → 50.2%). That second fit is what ships. The third set had been seen when it was made, though nothing in it was chosen by the third set.

| the third set, v6.7 → v6.8 as it ships | as recorded | a phone in a room | ... much noise | ... a higher voice |
|---|---|---|---|---|
| words sung right: ticked | 90.5 → **96.1%** | 80.7 → **94.4%** | 63.5 → **89.9%** | 63.5 → **87.9%** |
| ... in a take called unusable | 1.9 → 0.8% | 6.8 → 0.4% | 22.2 → 3.1% | 21.0 → 3.5% |
| ... called missing | 9 → 13 of 2,117 | 1 → 2 of 680 | 0 → 3 of 680 | 0 → 3 of 680 |
| ... of those, in the take | 2 → **0** | 0 → 1 unclear (555:1) | 0 → 1 (171:3) | 0 → 2 (171:3; 356:12, half) |
| a word cut out: told | 26.1 → **60.6%** | 9.7 → **58.8%** | 3.0 → **46.7%** | 3.6 → **49.7%** |
| ... ticked | 3.6 → 1.8% | 0.6 → 0.0% | 0.0 → 0.6% | 0.0 → 0.6% |
| its neighbours: ticked | 62.5 → 81.4% | 50.3 → 72.8% | 32.9 → 62.4% | 33.5 → 55.5% |
| another word in its place: told / ticked | 22.7 → 41.8% / 6.7 → 5.5% | | | |
| another line's words: ticked | 3.1 → 2.6% | | | |

(With no hazzan for the line, as recorded: ticked 88.9 → 95.9%, called missing 8 → 6, a cut word told 24.2 → 35.2%, a replaced one 20.0 → 17.0%.) All 13 words still called missing as recorded are among those that three ears do not find in
the take. The older sets say the same: of the 13 words of right takes that the rule calls missing there, in either sound, none is in its take (the last words of 42 Archives lines 0 and 7 are sung just AFTER the cut, where the wider cut finds them).

**The real server.** Everything here ran in the bench's half-size number format. 34 takes through `app.py` as it is (full format): 126 of 127 marks the same. A check of a 6-second take on this box's two cores: 3.5 s with v6.61, 4.0 s with v6.8; a hazzan line
asked for the first time 8.7 s and 14.1 s (4 s of the difference is v6.7's search for where he begins). Memory: 40 MB more.

**A lesson for the bench.** The exam server sat at this box's 6 GB limit and read its models from the disk over and over (1.2 TB in three hours; 16 s a take). `torch.autocast(cache_enabled=False)` and
`MALLOC_ARENA_MAX=1` brought it to 4.2 GB and 6.5 s a take.

## 65. The vowel hint with the sung ear in it — "we will be turning them back on if this make it way better" (Dec 26)

David, Dec 10, when the vowel notes on sung lines went off (three of four were wrong, §52): "turn them off but we will be turning them back on ifx this
make it way better". Since v6.6 the lab page shows ONE hint a take at most, made by four ears, which told 47% of a simulated wrong vowel at one false hint in
330 right words. The site's page never asked for it.

**The sung ear hears vowels far better than the four.** Asked the same way (§59's table: 656 right takes of the third set, 2,318 ticked words; each vowel of the line scored five ways):

| | vowel as the page's | its family | of the two singers never heard: family |
|---|---|---|---|
| sung head (v6.61) | 85.9% | 92.2% | 89.9% |
| Arabic model, layer 9 | 85.2% | 92.5% | 90.2% |
| phone model, layer 18 | 86.8% | 92.7% | 90.3% |
| Whisper, layer 6 | 87.1% | 93.0% | 91.0% |
| **the sung ear** | **93.3%** | **96.5%** | **94.1%** |

| the hint, false ones (per 100 ticked right words) and simulated mistakes told | at 3 | at 4 | at 5 |
|---|---|---|---|
| the four ears of v6.61 | 20 (.86), 61% | **5 (.22), 49%** | 2 (.09), 31% |
| the sung ear in the sung head's place | **5 (.22), 65%** | 4 (.17), 50% | 2 (.09), 30% |
| all five | 7 (.30), 64% | 3 (.13), 54% | 2 (.09), 36% |
| the sung ear alone | 22 (.95), 79% | 10 (.43), 73% | 4 (.17), 56% |

**What is built** (branch `v69`, on v6.8). The sung ear takes the place of the sung head: same rule, same three other ears, every ear must hear it so on both sides. Its scores are flatter, so the bar moves from
4 to 3: the lowest whole bar that lets no more false hints through than v6.61's does on that table. (So the bar was chosen on the table that measures it; one number, by a rule that looks at false hints only.) It
costs nothing on the take (the ear has heard it already) and one more listen on the hazzan's line, once.

**Through the server** (`HINT=1 planned_run.py`, `DK_HINT_ALL=2`; `hint_srv.py`): 330 of the third set's right takes, 324 with the hint asked, 1,274 ticked words: at the bar of 3 **no false hint**, 65% of 15,156 simulated
mistakes told (at 2: 3 and 72%; at 4: 0 and 50%). On 165 of them as a phone in a room sends them:
none in 642 words, 62%; with much noise: none in 602, 54%. Together 2,518 right words and no false hint; the bench's own table (all 656 takes, its windows cut a little otherwise) has 5 in 2,318, so one in 500 is the safer thing to say.

**On the site's page.** `embed.js` asks for the hint on a sung line with a hazzan when the person has the vowel notes on, and shows it as the lab page does: one soft line under the notes, on a word that is ticked, with a button
that plays the word (`data-hint="0"`: never). It is a hint and not a mark, and it is not in the score. Whether it goes on is David's to say: v6.8 without it, v6.9 with it.

**The new pages before the server that runs today** (6.52, on the Mac and the Space, until they are updated): a merge changes the Space's pages at once and its server only at a rebuild, so 50 real answers of 6.52 (as recorded and through the
telephone) were put before both pages in a browser, beside the pages of its own time: the same marks and the same sentence in 50 of 50, on the lab page and in the embed, no error; it is asked for the hint and does not mind.

## 66. A whole recording laid over its words, with nobody tapping (Dec 26, afternoon)

**Where it came from.** §63 found that the site's line times are taps and come late, and that some are plain wrong. The question was which lines to repair. The sung ear answers a larger one: given a whole recording and
the pizmon's words, it can say by itself which line is being sung, from when to when, and when each word is.

**How** (`linesync.py`, numpy; `sungear.Alone`, the ear with no server around it). The ear writes the recording in windows of 24 s (3 s of each end thrown away). One walk over that writing then takes every line of the pizmon, in any order: a line costs
what its letters and vowels are worse than what the ear itself wrote; sound that is nobody's costs .02 nats a frame and, for each letter the ear wrote in it, what any letter at all costs (3.3: ln 27); going back to a line costs 12, singing one again 4.
A minute of sound takes about ten seconds of one core.

Two things had to be learned on the way (30 older recordings, their words never read by the ear):
- *Nobody's sound is priced by the letter.* Priced by the second, lines that were heard poorly were skipped: 34 of 100 tapped lines found. By the letter: 56.
- *Somebody who sings a pizmon sings its lines.* Where the ear hears badly it writes little, and nobody's sound was still the cheaper reading: whole lines were left out that Whisper hears. A premium of 1.5 nats for each unit of any line, and .5 more for the line
  after the last one: 97 lines more on 388, and of the 134 that are new or moved, Whisper hears 99%. (The whole premium on the next line alone finds as many and drops the refrains: a made-up song with a refrain, in `tools/t_linesync.py`, showed it.)
  Around these numbers nothing moves: the others tried (some fifty) are within a few lines.

**Parts of a line** (v7.0). Two things that singers do, and the walk at first could not: the second half of a line sung again, and a refrain that is written in every line and not sung each time (74, "ISM": twenty lines that end in the same four words, sung in the first; every line was stretched over three). So each
line is in the walk twice, once to be left after two of its words or more, once to be come into before its last two or more; a part costs 18 nats, and is trusted to 1.5 nats a unit (Whisper hears the words of all 28 such parts in the 30 older recordings; of those that cost more, of five in eight. At a lower price, 12, lines
that are heard badly in one place were cut in two). A line's beginning and then its end, with a word between them that was not heard, is the line, sung once. A middle alone is not a thing that is sung.

**On whole recordings it had never heard** (99 of the third set, four and a half hours, with everything above settled on others; three of these had been opened on the way, to see what goes wrong). 1,745 lines are tapped in them; it finds 2,123 lines it can stand behind, and 1,387 of the tapped ones (79%) where they are tapped (from 2.5 s before the
tap to 1 s after it: the first letter is .1 s before the tap in the middle, within half a second of it 72% of the time, within a second 92%; one tap in six is more than half a second late). In 55 of the 99 it finds lines that have no tap at all (185 of them). Who is right about the rest? Whisper was asked, which had no part in the
ear and knows nothing of taps, on 24 of the recordings drawn by chance: does the sound of this window add to the words of this line (2.6 nats a word when it does, −.1 for another line; under .5 the line is not there)?

| lines of 24 recordings | the line is there |
|---|---|
| the site's taps, each to the next (368) | 89% |
| the lines the ear stands behind (441) | **96%** |
| ... of them sung in part (21) | 95% |
| ... of them where the site has no such line (98) | 92% |
| the lines it is not sure of (39) | 13% |

And the other way round: of the 327 lines that Whisper hears at their tap, the ear has 313 there (96%). So a recording that nobody has tapped can be timed by itself, better than the taps we have. What it cannot do: tell a line from another with the same words (it goes by the order), times inside a choir singing over each
other, words that are not in the text. (The first walk, with no premium: 98% and 85%; with it and no parts: 97% and 96%.)

The site's earlier automatic timer was held against the taps by two numbers (its notes, Nov 6: 60 recordings; lines found within one second .42, F1 within half a second .354; the archive's own word timings, on 28 of them, .53 and .370). By the same two, on these 99: **.73 and .52**.
Not the same recordings, and the taps are no truth (above); but the bar that timer missed is behind us.

**The words' times** inside a line: the phone model, aligning the hazzan's lines for the checker, puts a word's beginning within .1 s of the sung ear's 56% of the time, within .5 s 82%, neither early nor late in the middle. Two ears that disagree by that much on held notes: good enough to light a word, not to cut one out.

**A page to look at it** (`tools/bench/sing_page/`, private to David): six of those recordings, drawn by lot among the old texts, 75 seconds of each, the words lighting up as they are sung, a switch to the site's own times, and yes / mostly / no under each.
In two of the six the taps are plainly off (448: 7 taps for 11 lines sung; 74: 6 for 10, two of them 6 and 11 seconds early, where the found lines come every 7.2 to 8.2 seconds, as the tune does). His answers are the first of a person's.

**The tool.** `python tools/autosync.py <recording> --pid 313` (or `--text lines.txt`, any song with pointed lines) → the site's own `t` string, and for every line its words' times, what it cost, and whether to trust it.
Nothing of the site is changed by it.

## 67. One ear alone: a whole song checked word by word with one model (Dec 26, afternoon)

The word check needs three models, and the server 4 to 5 GB. How much of it is the sung ear? A rule of its own facts alone (nine numbers a word: `lr`, `need`, what it wrote, the same of the line's other words, how many consonants), fitted on the older sets as recorded
and as phones send them, on the third set:

| words of two consonants or more | v6.7, three models | **the sung ear alone** | v6.8, all of them |
|---|---|---|---|
| sung right, as recorded (2,117): ticked | 90.5% | **94.2%** | 96.1% |
| ... called missing | 9 | **3** | 13 (none of them in the take) |
| a word cut out: told / ticked | 26 / 3.6% | **39 / 1.8%** | 61 / 1.8% |
| another word in its place: told / ticked | 23 / 6.7% | 2 / **3.9%** | 42 / 5.5% |
| another line's words: ticked | 3.1% | 1.7% | 2.6% |
| on a phone in a room: ticked, called missing | 80.7%, 1 of 680 | **91.8%, 1** | 94.4%, 2 |
| ... in much noise | 63.5%, 0 | **84.7%, 1** | 89.9%, 3 |
| ... a higher voice | 63.5%, 0 | **84.0%, 1** | 87.9%, 3 |

One model, no hazzan, no line times: better than everything the checker had until yesterday, but for a word sung in another's place, which it leaves "couldn't hear" (the hazzan and Whisper tell that one). With §66 it takes a WHOLE song: `tools/one_ear.py`
finds the lines and marks every word of each.

**On a telephone** (the band of a phone line, its codec, §60's degrade): sung right 92.9% ticked, 1 of 674 missing, a word cut out 38% told and 1.8% ticked (the checker of §60 with its three models ticked 83% of the same takes' words). The same with a voice raised by five semitones, a room and noise, as near to a child on a phone as can
be imitated: 71.8% ticked, **none** missing, the rest "could not hear"; a word cut out 18% told, never ticked.

**Memory, measured** (`tools/one_ear.py` on a recording of 85 seconds, the whole program): 1.6 GB at the peak; with `--half` (its numbers in the half-size format) 1.25 GB, the same marks, 0.6 GB between recordings. (An earlier line of these notes, and v6.9's README, said 0.7 GB: those were
the model's own numbers on paper, not the program.)

Grown singers all; no child's voice was in it.

## 68. The hazzan's line cut where the ear found it, not where somebody tapped (v7.0; Dec 26, afternoon)

**The question.** §49: one in eighteen of the checker's own clips of the hazzan holds another line, or is too short. §63: the taps come late. The cure for the first was to be a human ear on 343 lines, and no ear came. §66's walk gives every line a place without one: does
the student get a better hazzan from it?

**How.** `tools/ear_times.py` (the walk over every recording the site has times for) → `ear_times.json`: one place a line in each recording (`linesync.places`) — where it is sung whole, the time the ear is surest of, from .15 s before its first letter to the beginning of
the next line, or 2.5 s after its last letter. Over 1.5 nats a unit the ear's place does not take a tap's: found on one recording (74, "ISM"), where the refrain that is written in every line is sung once: a walk that did not know parts of a line stretched each over three (§66). A tapped line
with no such place keeps its tap, unless the ear is sure of another line there: then it has no hazzan. Two lines of the same words share a place. And a line that he breaks off for more than eight seconds in the
middle (an instrument plays, or he sings something else there) is not the one to hear: the longest lines, listed at the end, were such (one of twelve words was 97 s long); the next surest time he sings it is taken, or the tap: 61 lines moved by that and 17 lost
their place. `eartimes.py` puts the strings into what `/lyrics` gives the pages, in the site's own format, and only while the site's own
string is still the one they were held beside (its mark): times that somebody mends on the site are the site's. No page changes; `DK_EAR_TIMES=off` brings the taps back; `/health` says how many recordings have them.

**Is the line there?** Whisper, on forty main recordings drawn by lot (963 lines of words, 589 of them with a tap). 335 lines have the place they had (within .7 s where they begin, 1.5 s where they end). 248 moved: at the site's place the line is there for 92% of them (21 are not), at the ear's **for all but one**, and what the sound adds to
its words goes from 2.6 to 3.2 nats a word. 117 lines have a place that had no tap: 116 are there. Six lost their hazzan (four of the six were there). So of the 589 lines a student could hear, 21 were played from a place where the hazzan sings something else: one in 28.

**What a student gets.** In the 445 main recordings 6,782 of the 9,492 lines have a hazzan to hear; 6,063 had one. 785 are new and 66 have lost theirs; 175 pizmonim have one for every line (109). (What is left is mostly not sung: many recordings have a few of a pizmon's stanzas.)

**The marks do not move.** Sixty takes of the third set whose hazzan's line is now cut elsewhere (twenty of them at another place altogether), through the server with the site's cut and with the ear's: 188 and 187 of 197 words ticked, 0 and 1 "missing" (206 line 11, whose word is not in the
take: §64); with a word cut out, 41 and 40 of 60 told, 2 and 2 ticked. Since v6.8 the marks lean on the ear, not on the hazzan. What changes is what he HEARS when he taps ▶, and that more lines have somebody to hear.

**The first check of a line** makes the hazzan's analysis anew, once a line (its times are another's): the seconds that every line's first check takes.

**His words light up.** The same walk knows when each word begins, so the file carries that too, and `/him` hands it to the page when a line is picked (2 ms, no model): 1,720 of 1,854 lines of 120 main recordings have it, every one in order and inside its line. While he sings, the words turn gold one after another; when he is done
the line is as it was (`tools/t_him_ui.py`, both pages). How well it fits is §66's word times: good enough to follow, not checked by a person. On the way: nothing had ever stopped the hazzan when the student tapped Record. A student who did not wait had him in his take. Now Record stops him.

**Held against the pages and the real server.** Both pages opened on every line of five pizmonim (248 openings; two lines of the same words among them, and lines with no hazzan): the place they ask the server for is the file's, every time. The server itself, in its full format, on eight takes with
the places its own `/lyrics` gives: 31 of 31 words ticked; with a word cut out, 6 of 8 told and none ticked.

**Every recording.** By 18:12 the ear had heard all 1,121 recordings that have times (the main ones first): 16,090 lines have a place where 14,014 had a tap, and `tools/site_times.json` holds 20,543 line times (the site: 16,649) and 81,984 words' beginnings.

**On an Apple chip.** The Mac mini runs the server on its graphics chip, and v6.8's ear had never been on one. GitHub lends Macs to a public repository, so the branch `mactest` (never to be merged: `mactest/both.py`, a workflow that runs on that branch only) ran the
real server there, torch 2.4.1 on an Apple M1 with its graphics (MPS), and then on the same machine's processor: ten lines sung by another singer than the hazzan, Whisper and the vowel hint with them. **The same marks on all ten (40 words), the same hints, and the sung ear's
numbers the same to the third digit.** No error in the log, and `mac/ears.py` says all three ears are ready. Its seconds say nothing (a shared machine with 7 GB of memory: 26 s a check on its graphics, 7.5 on its processor; the mini itself read a pasuk in .4 s when it was measured, before this ear). To run it again
before a new version goes to the Mac: merge the version into `mactest` and push.

## 69. Sing the whole pizmon (v7.1, branch `v71`; Dec 26, evening)

**The question.** The checker asks for one line at a time: pick it, hear it, sing it, read it. Nobody sings a pizmon that way. §66's walk finds by itself which line is being sung. Can somebody sing the whole of it into the phone, and be told word by word?

**How.** `POST /sing` takes one recording of eight minutes at the most. The sung ear hears it window by window, the walk (`linesync.track`) finds the lines, and each line that was found is cut out (from .25 s before its first letter to .45 after its last, never into a
neighbour's letters) and goes through the whole check as a line does: every ear, and the hazzan's line beside it. The page shows what was sung, in the order in which it was sung (`sing.py`; `embed.js`: "Sing the whole pizmon"; a page of its own at `/sing`). The recording
is not kept.

**What it does not claim.** Four rules, each from something the first twenty recordings showed:
- A line that was not found is not called left out. People sing a few of a pizmon's stanzas, and the ear loses a line now and then. The page names the lines between the first and the last that it did not find: "If you did sing them, I lost them."
- Half a line can be a refrain. When the walk found only the end of a line (or only its beginning) and the check hears no word of the rest either, that half is what was sung, and the rest is not judged. When the check does hear a word of the rest, the line has a hole in it, and the hole
  is told. The end of the line that was just sung, sung once more, and a line broken off and begun again, are shown and not judged.
- A stretch in which the ear wrote eight letters or more in four seconds or more and no line was found is said as "I could not follow you here", with a button to hear it.
- **A short line that lost a word can be lost altogether** (14 of the first 60 holes): what is left of it explains too little for the walk. But its place is known, between its neighbours: where something is written there, the line that belongs there is tried (`sing.holes`), and taken when half
  of its words stand in the sound. That brought back 7 of 11, and added no line to the same twenty recordings as they were.

**Twenty whole recordings** by singers the ear had never heard in them (the test side of §66, 45 s to 7 minutes, drawn by lot), sent as a student's recording with the pizmon's main recording as the hazzan. In each, up to three lines had one word cut out of the sound.

| | as recorded, 20 recordings, 60 minutes | as a phone in a room sends it, 14 recordings, 44 minutes |
|---|---|---|
| lines checked | 418 | 289 |
| words that were sung | 1,567 | 1,026 |
| ticked | **95.2%** | 91.7% |
| "couldn't hear" | 4.7% | 8.0% |
| called missing | **2 (.13%)** | 3 (.29%) |
| words cut out | 60 | 42 |
| told as missing | 52% | 45% |
| "couldn't hear" | 9 | 10 |
| in half a line, or a line, that was not found (the page says which) | 14 | 8 |
| ticked all the same | 6 | 5 |

(One line at a time, §64: 96.1% ticked, 13 of 2,117 called missing, 61% of holes told.) Of the six holes that were ticked, three are no mistake: the word is sung twice there (448 line 0, 208 line 0), or the hole was in the line's end sung once more (575 line 1).
The two words called missing have not been listened to by a person.

**What it takes.** On this box's two cores .41 s for a second of singing once the hazzan's lines are known to the server (.6 to .7 the first time); the lines are on the page after a tenth of the recording's length, and fill in one by one. The Mac's graphics chip should do it several times faster
(not measured). The work is cut into pieces (a minute of hearing, or one line), and between two pieces whoever is waiting with a single line goes first. Three whole pizmonim at most are in work at once on a processor, six on a graphics chip; a new recording from the same page takes the place of the one before it.

**Not tested**: a student, a child, a real phone's own recording, two people singing together.

**Where the hazzan's recordings come from.** The old site refuses programs that do not call themselves a browser (406), and the server has always asked with a browser-like name that says what it is. The project's other chats treat that as closed, and rightly ask that nobody lean on it. `DK_ARCHIVE` (v7.1) lets
the server read them from another address, or from a folder on its own disk, as soon as there is one: Sam's new site, or the files themselves. Nothing is changed until it is set.

*(David, Dec 26, in the evening, on a card that named both: "Merge both, 7.0 and 7.1". v6.7, v6.8, v6.9, v7.0 and v7.1 went into `main` together. The Space's pages change with that; its server at its next Factory rebuild; the Mac when his agent runs the steps he was given.)*

*(The merge, and what it taught. The lab page of v7.1 looked for its new link by a wrong name (`$('wholeP')` for `$('#wholeP')`), and the error it threw was read as "Server not reachable". Every browser test passed: the lab page still worked once a pizmon was opened by hand, and no test looked at the word beside the
title, or opened the page by its address. The built-in browser on the Mac showed it on the live Space two minutes after the merge; mended and live on both servers eight minutes after it (826b1f3). `t_sing_ui.py` and `t_him_ui.py` now look. And: the Mac's pages, too, come from `main` at once, not only the Space's.)*

## 70. A read of the whole project, and v6.62: the pages mended first (Dec 25 and 26)

David asked for the whole project to be read once more. Every file was read, the pages and the server were tried on
this bench (the v6.5.2 that ran then, and v6.61), and each finding was given to somebody else to disprove. **103
faults stood; 61 of them could reach a singer then, 5 were serious.** The list, with what was seen for each, is a page of
David's, not a file here. The 59 that sit in the pages are mended in v6.62; `app.py` is untouched, so they need no
update of the Mac or the Space. What is left is below.

**Three things were measured before they were written.**

*A note under a word it could not hear* (grey). On 152 right takes with 656 vowel mistakes planted in the nikud, the
page tells 494; 32 of those stand on a grey word (6.5%, one in 15). On the words left alone there are false notes on 32
of 773 ticked words and on 6 of 54 grey ones; and in the takes with a word skipped, swapped or replaced, 32 notes stand on
grey words, every one of them on a word that was not said. So such a note is a guess: it stays, because one told mistake
in 15 is there, and it now begins "I could not hear this word well, so I may be wrong". Nothing in the marks or the score
moved.

*Another line of the same text.* The server has long sent the line that fits the take best (`take.rival`), and the page
used it only to say "this does not sound like this line". It now names the line where the rival gains .03 or more, comes
within .05 of the best any text could do, and is itself heard (letter head .3). On this bench's stored answers it spoke
on none of 776 right takes; on wrong lines it spoke for 4 of 5 sung ones, 3 of 4 neighbouring pesukim, 4 of 15 twin
pesukim and 2 of 10 lines much like each other. It is a sentence only: no mark changes. A take whose words all came
through is told so too (a twin pasuk used to be praised "as the hazzan sings it").

*The doubtful hazzan clips* (§49: 343 of the 6,063 lines have a main-recording clip that is another line, or under 1.5
seconds: 145 surely, 137 less surely, 61 only too short). Nobody has been through that list by ear, so nothing was
corrected: the pages leave such a clip alone. In all recordings 803 clips, 233 pizmonim (`tools/doubt_list.py`). There is
no ▶, the check goes without him (`ref`, `t0` and `t1` are not sent), and the page says so. For 178 of the 343 another
recording has the line, and the page names it; 85 have only the one recording. All 803 still match today's line times:
the list is of the site as it is. When a time is mended there, its entry stops matching and the line is back.

**Nine readings.** Five readers who had not written the change went over it, and others tested what they claimed: 54
points, 52 held up. 23 of the 52 had come with the change itself; the worst dropped a running recording without a word
when a slow answer arrived, or, in a widget mounted twice on one element, checked the singing against another pizmon's
line. Four fresh readers then read only
the mending of those 52: 28 more faults, 13 of them brought in by the mending, each run before and after. The worst: a
checker mounted again while the visitor's Open still waited for the words opened the old text inside the new one, and
another line was judged. (Each mount now keeps its own parts, `EL`, and cannot reach the next one's.) Three more read only
the mending of those 28: 16 faults, smaller ones, 12 of them brought in by it. The first tap on Start was lost after
another name was typed, because the last person's results closed under the finger and the page got shorter; the hazzan's
list was drawn anew after a Send, so the cards moved and a name being typed was wiped; the widget's `open(id)` threw away
a recording that had been begun meanwhile. All 16 were tried before and after. Two more read only the last
60 changed lines: 10 faults, 7 of them from those very lines, and the worst of them lost a half-written answer of the hazzan's
when a tap on "Show 1 new question" drew the list anew and somebody else had answered that question meanwhile. Five of the
10 had one cause, so that list is now only added to and never drawn again: less code, not more.

A fifth reading, of those lines alone: 8 faults, all 8 brought in by them. The hazzan's list trusted what it had last
heard, so a question answered or removed elsewhere was offered as open; and the widget began the 1.1 MB of words again
every 12 s, so that on a weak line the downloads shared it and none of them ended. A sixth: 5, of which 4 new. The worst:
when a Remove failed, the new question slid under the finger, and the same tap again removed that one. A seventh: 6, of
which 3 new. Two were older than this version: on a slow line a second tap on Remove took the next question away unread,
and words added to an answer while it was being sent were lost. An eighth: 3 small ones, 2 new: a box that was locked
looked open. A ninth, of the last eight lines: nothing that they had broken, and two small remainders, which
are left because a cure would be more code than they are worth: when two Removes overlap, the next tap on Remove can be
ignored for a second; and at a computer a space typed just after the answer has gone through still scrolls the page.

In all 130 faults, and **73 of them had come with the change or with its own mending**. Three small ones are left: those
two, and one that was there before: words that stall while a page opens, when nobody taps Open again, wait for the
browser's own time limit.

What helped from the fifth on was not only reading but **tests in random order**: more than 30,000 orders of what can happen
on the hazzan's list, and some 200 of opening a text in the widget. They found two faults in the mends before anybody had
read them: two lists that crossed on the way told a hazzan that a question had been removed, and a message that went away
between the finger and the click cost the tap on Record in Safari's engine. `tools/t_hazzan_ui.py` is what stays of them. A
reader showed that its first form passed on pages broken in ways it claims to watch, so it was tried on 28 copies of the page
with one planted fault each: it tells every one. A test that has never been seen to fail proves little.

So: a mending is a change like any other. Have it read by somebody who did not write it, until a reading finds nothing that
it brought; when the same place comes back a second time, take the cause away instead of mending the case; and where the
order of events matters, let a test shuffle it, for no reader thinks of all of them.

**A rule of Safari's engine, learned that way.** A click whose button gets a new text node between the press and the
release is dropped (Chrome's engine clicks all the same). The booth's name box did that when it lost the focus to the tap
on Start. And Stop's running clock did it five times a second on every page, the live ones too: with a mouse in that engine
Stop answered the first click 5 or 6 times in 12, now 12 in 12. (A finger's tap sends press and release together, so a
clock cannot come between them; a `change` or `blur` handler can.) So a running label, and a handler that can run during a
tap, changes a label with `relabel(el, text)`, which writes into the piece of text that stands there. (Chrome's page
translation wraps every text in `<font><font>`, and Chrome sends no click when the pressed `<font>` itself is gone: so
`relabel` writes into the innermost piece, whatever stands around it.) For the same reason nothing above a button may close or
grow while a finger is on it.

**Tried.** The project's own checks (14, no models) and its browser tests against this branch's server; every changed
path in Chromium with a microphone that plays a file, and the same in Safari's engine with a stand-in for the microphone
(WebKit on Linux has none); the pages of this version against the v6.5.2 server; 1,540 drawings of stored real answers on both pages,
before and after. Sound was measured, not only looked at: what plays, from where, for how long, and that never two voices
sound at once or while the microphone is open. In Safari's engine the first tap on the hazzan now and then still sounds up
to .2 seconds of the start of the file before the place is set again; before, it played on from there. **Not tried: a real
iPhone.**

**Left for the server** (mended in v7.2, §71): a line begun again, or a recording that runs into the next one, gets false vowel
notes on words read well; a similar word passes as right; stopping half-way, doubled words and two skipped words are told badly;
an error page can be kept as a hazzan's recording; a few pesukim are held to slightly wrong vowels (39:3–4 and 150:5 also run
into the next pasuk's sound); of two hazzanim who answer one question the later one replaces the first; the words, times and
vowels are read from the site's preview address (**this one first, before any line time is corrected on the site**); and learned
voices lose unfinished work at a restart. **Left in the guides and scripts**
(mended in v7.2): an update that puts the last good version back when it fails, a check that really starts the server, a watch
that reads everything `/health` reports, and several sentences that are out of date. **For David**: one line of credits on the
pages (it came with v7.2), the doubtful clips by ear, and whether `~/dikduk/cache` (the booth's recordings) is in the Mac's Time
Machine.

## 71. v7.2: the other faults of the read — the server, the vowels, the Mac's scripts, the guides (Dec 26 and 27)

§70 mended the pages. What was left of the 103 faults sat in the server, in what a word's vowels are held to, and in the
scripts, checks and guides around them. Four parts, each made in a copy of its own from v6.62 and then read by somebody who
had not written it; then all of it was joined with v6.7 to v7.1, which had been made meanwhile, and tried again. Three of the
faults stay open, for they need David's hand: the update of the two servers, a look whether the Mac's backup takes in
`~/dikduk/cache` (the booth's recordings), and a rule on GitHub for the branch `main`. Of the doubtful clips 17 of the main
recordings still want somebody's ears.

### What a singer does beside reading the line

**What was wrong.** Until v7.1 every word of the line had to be found somewhere in the take, and every sound in the take had
to belong to one of the words. So a line started again, a line sung half-way, a word said in place of another put false notes
on the words that were read well. On 48 takes made from Rabbi Alouf's own reading in which every word is right and something
stands beside the line (the line or its first words twice, a word twice, two seconds of another pasuk before, after or inside
it) v6.61 wrote 88 vowel and shva notes and took the tick from 3 words. Now: none of either, and all 48 are told. On 40 with
words left out, 24 of the 200 words he did read had no tick, 6 of them red; now it is one.

**One question, asked first** (`order.heard_line`; Tehillim and pasted lines with nikud: the pizmonim are judged as in v7.1).
One pass forward over the letter ear's frames and one pass back answer at once, for every pair of places p, q in the line:
what is it worth to leave out the words between them, to hear them once more, or to let anything at all be said there. On
small lines it gives to six decimals what a pass of its own for every possible line gives (`tools/t_read.py`).

**Then step by step** (`order.read_as`): the clearest answer is taken (a piece is cut out of the recording, or a run of words
out of the line), and what is left is asked again. At the end the whole line is put once against the recording with anything
before it and anything after it: several pesukim read on end, of which one is picked, are told by that alone. The whole
explanation is believed only when a free stretch anywhere would gain almost nothing more (30 nats; from 10 words on 3 a word,
for so does what any reading leaves over: at 30 the lines of 25 words and more stayed unsaid). The words that were read are
then looked for in the frames that stay, by all ears, and the times are put back at the end (`put_back`).

**A jump into another pasuk** needed a search of its own. One word that is not in the line is best told word by word; a line
that goes over into another one is a long run "in whose place something else was said", and the first search never got there:
each of its steps gains too little. So the search is made twice, for one or two words and for a run of up to half the line,
and the answer that explains the recording best is taken. On 1,398 jumps (into another perek or into the next pasuk, begun in
one, three words of one in the middle) it tells 878 to the word, five of eight, where the first search had 39 of 210; it says
nothing about 239, and blames 12 words that were read. At first the second search blamed too much elsewhere, 41 read words in
2,880 altered takes where it had been 20: a run of fewer than five words "in whose place something else was heard" is now also
asked for with one of them said before or after the others (`out_of_place`), and it is 26; with the rule for the word beside
it (below) it is 20, and 1,709 takes are told where it was 1,733.

**The word beside a gap.** Whoever left out one word could be told that the one beside it was missing too: the letter ear does
not hear every word well, and a run of two "left out" explains the recording a little better than one. Of 577 takes of Rabbi
Alouf's with one word cut out, 6 blamed the neighbour (15 before the rule for replaced words, below). A word beside the gap
that stands in its place in the line without the gap ('stands', half of its letters) has now not gone with it: 1 of 577, and 5
more are told exactly. That holds only while the wider run wins no more than 25 nats ('beside'). Without this limit 76 of the
1,398 jumps above were no longer told to the word: in a run of foreign words one of them stands in its place by chance, but
there the wider run wins 58 (the middle one of 169), where a word really was read 17 to 23.

**And a slip right after that word.** Whoever left out בעזך of 21:14, read נשירה well and then slipped was still told that
both were missing: the wider run explains the slip too, and wins 35 to 55 nats by that. What a piece beside the word wins is
not to the wider run's credit now, where the word stands well in its place ('well', .7 of its letters) and the words around
the run in theirs. Two readers, 453 takes with one word left out, the next one read and a slip beside it: a read word is
blamed in 28, it was 54; of 150 such takes of Rabbi Alouf's in 56, it was 105 (v7.1: 130). That lessens the fault and does
not end it. With .5, the bar beside a gap, it was 23, but of the 1,398 jumps above 25 fewer were told to the word (with .7 it
is 7): of three words that were replaced by three others one often stands in its place a little.

**The last question** (the whole line against the recording) could also take a word away: a slip put right in the middle of
135:21, and its last word, יה, was gone, 29 times in 500. A story with fewer words must now also beat the line in full with
its best piece in it: none in 500, and as many slips are told. The first form of that rule asked it of every story, and
136:1-8 read on end with the first pasuk picked was found in the second one (5 of 24 windows): the recount found that, not the
tests. They have a case for both now.

**On two other readers.** Whole perakim read by Abraham Shmuelof (no ear was trained on him; §31, §47) and Rabbi Dan Be'eri
(68 other perakim of his went into the vowel ear, §32; the letter ear, the one asked here, does not know him), from
archive.org (`HebBible_AShmuelof`, CC BY-NC-ND 4.0, and `Tanakh_Cantillation_Beeri_14Psalms`, CC BY-SA 3.0: for testing only,
not in the repository): 629 pesukim as they read them. The bars were set on other draws of the same two voices, so the counts
may be a little kind. It spoke up twice, and both times it was so: Be'eri says three words of 1:3 twice, Shmuelof the perek's
number before 62:1. Then the same pesukim with things done to them (three draws; "exact": the very words, and nothing else
said):

| what was done | takes | exact | told, but not exactly | told nothing | read words blamed |
|---|---|---|---|---|---|
| stopped half-way | 180 | 175 | 1 | 4 | 1 |
| two words skipped | 180 | 165 | 7 | 8 | 1 |
| words skipped in two places | 115 | 107 | 3 | 5 | 6 |
| begun late and stopped early | 115 | 63 | 9 | 43 | 4 |
| one word left out | 180 | 133 | 3 | 44 | 1 |
| begun, and started again | 180 | 164 | 6 | 10 | 0 |
| something said before the line | 180 | 161 | 0 | 19 | 0 |
| read on into the next pasuk | 180 | 163 | 2 | 15 | 0 |
| something before and after | 180 | 155 | 13 | 12 | 0 |
| something before, then stopped half-way | 180 | 164 | 14 | 2 | 0 |
| started again, then stopped half-way | 180 | 155 | 21 | 4 | 0 |
| started again, two words skipped | 180 | 109 | 44 | 27 | 8 |
| went over into another pasuk | 180 | 95 | 41 | 44 | 0 |

Where nothing should be said: of 180 lines with two neighbouring words swapped it spoke up in one (and blamed a word), of 180
with two words far apart swapped in none, of 1,313 takes of another pasuk altogether in 4 (13 words called left out).

"Told nothing" is not a pass: the words are judged as in v7.1, by the ears that know each word (`words.gone`).

**Several pesukim read on end**, one of them picked: of the two readers' first, last and middle ones it tells 117 of 124, 129
of 135 and 98 of 101 (the middle ones: 50 of 101 before the question about the whole line), of Rabbi Alouf's 20 of 24, 23 of
24 and 20 of 20 (his middle ones: none before).

**Another word in a word's place.** A word (or two) of a pasuk cut out, or another one of the same reader's put in its place,
1,687 takes of each: cut out, 1,423 are told to the word and nothing is said of 257; replaced, one word is told in 308 of
1,135 and two in 370 of 552. The rest is left to the ears that judge each word. A word that was read is blamed in 12 of the
3,374 takes. It was 31, until Rabbi Alouf's takes showed how: a word read less clearly right beside the foreign one was taken
along with it (ונשמחה of 118:24, מוקשי of 18:6). Now the word at either end of such a run must cost 5 nats a letter as well,
as in `settle`; those two cost 2.6 and 3.2, the word that was replaced 9 and 10. With the word beside a gap (above) 18 fewer
are told to the word, and of the jumps above 50 fewer: silence is the cheaper mistake. On Rabbi Alouf's own reading with a
word of his from elsewhere put in (8 takes) the replaced word is red in 7 and grey in one, as before, and 48 of the 49 words
that he read keep their tick (the one that is red, ישרי of 32:11, was so in v6.61).

**A word from a pasuk that is nearly this one** (`order.twin_words`). 60:7-14 stands again in 108:7-14 with מצור for מבצר; 14
and 53 are twins; psalm 18 has its lines again in others. A singer who knows the other one says its word. Where a word of such
a twin fits the recording 5 nats better than the line's own, the page says "it sounds more like מצור, as in Tehillim 60:11"
and the word gets no tick. Three readers: none of 362 right readings that have a twin; of 131 readings of the twin 95 are
told, by 102 names, 100 of them the word that was read and two nearly it. A third thing was needed for that: any word at all
put in the place fits most twins a little better than the line's own, so the twin's word must also leave little over there (14
nats; right names leave 12 at most, wrong ones 16 and more). Without it 27 of 127 names were wrong; with it another word said
in the twin's place was named wrongly 2 times in 150, and a word said elsewhere never. Its notes on vowels, throat letters and
shvas are that other word's: they stay in the answer, and the new pages and `rule.summarize` leave them out. An older page (a
site's own copy of `embed.js`) does not know the field, and `said` 0 alone left 15 of 30 such words the tick that the older
signs give; with `kept`, the share of the word's letters that were heard, set under a half as well it is 1 of 30. Rabbi Alouf
reading the twin while the page asks for this one, 25 takes, 33 words that differ: 17 of them got a tick, now 1; 30 are named;
no word that is the same in both is touched; 33 notes on their vowels and throat letters, now 3.

**With v6.7's edges.** A recording that begins or ends in the middle of the singing (`take.edge`) has words that nobody could
hear, and v6.7 took their red away. Words that this step finds left out at such an edge are "couldn't hear" too (`cut`),
unless something else was said in their place (`left: 'else'`): then they were not cut off.

**The bars** (`order.READ`), each with what it was set against: 'out' and 'gap' 40 nats: the 629 pesukim as read never passed
23 at any gap; at 30, three claims on Rabbi Alouf's takes were wrong (a child's voice, humming, a swap), at 40 none. 'letter'
5: a word that is not there costs 7 to 17 nats a letter to say it is, one that was read next to nothing. Each further word of
a gap must win 12 nats of its own (it was 30): on 1,440 altered takes that the bar was not set on, 839 are told where it was
784, and 16 have a read word blamed where it was 12.

**"Hashem" for the Name.** Whoever only practices says "Hashem", and in a pointed line all ears were asked for "Adonai": the
Name was "missing", in 634 of Tehillim's 2,527 pesukim (sung lines know it since v6.8). Where a Name does not stand as it is
written, the line is now asked for both ways (`app.name_said`). Nobody was recorded who really reads so: Rabbi Alouf's own "ha"
(of הַשמים) and "shem" were put in the Name's place, 70 pesukim of the two readers. With them the line fits better by 29 to 66
nats and the word's letters stand at .60 or more; as the 70 were read, it fits worse by 21 to 54; with the Name left out .29 at
most, with another word there .35. The bars are 10 nats and .5. On all 169 pesukim of the two readers that have the Name (191
times) nothing is taken for "Hashem". Twenty of Rabbi Alouf's pesukim put together so and sent through the real server (22
Names): 20 ticked, 2 red (v7.1 ticked none); of the 153 other words that v7.1 ticks one is grey now (מטה of 110:2). Such a word
is ticked and has no notes on its vowels, and "Learn my voice" is taught "Hashem" for it. Whoever stops at the Name, or begins
with it, does not read the whole line, and the whole line is a bad judge then: 24 of 118 were not known. Where the words that
follow (or come before) are heard as left out, the Name is asked for once more in the part that was read (`app.name_again`): 116
of 118, and begun with it 150 of 150 (138 before). "Adonai", stopped there, is never taken for it (118 times); another word said
there is in 13 of 244, as before (משמים, שמעה and המלוכה, which sound like it).

**The first half taken for another line.** Whether a take fits another line of the list better is asked of whole lines, and
half a pasuk can fit the whole of a shorter one better: 7 of 881 lines stopped half-way were answered "It sounds like another
line", though the step had heard rightly where he stopped. A line that was only begun late or stopped early, with nothing
beside it, is now that line (`app.this_or_other`). Another pasuk of the perek read whole is still told as such: the step finds
something to say in 6 of 426, and 4 of them are dropped.

**All of Rabbi Alouf's takes together** (300 that v6.61 had been asked too, with everything done to them that a phone and a
singer do): of the words he read 2 are red where it was 9, 65 grey where it was 91, 1,586 ticked where it was 1,553; of the
words that he did not read 7 have a tick where it was 28. (The two red ones, הגדיל of 126:3 and ישרי, were red before too.)

**What it costs.** On one processor a pasuk of ten words costs a twentieth of a second, a line of 18 to 30 words a tenth or
two; the worst of 252 such takes, with things done to them, took 2.2 seconds, and one reader found a line that took 6. Lines
of more than 30 words are not asked. The answer's own words read below half (hums, another language, a line that is not this
one) are left alone, and so is a line in which a siddur cuts the Name short in a way that nobody can hear.

**What did not work.** Asking for "something else in its place" as one step from the start (bar 25): it blamed words that were
read, in swaps above all. Choosing the words of a gap all at once by an exact search over every choice (`best_words`, tried on
720 takes, with care for the word beside the gap): 324 exact against 341; a line begun late and stopped early 27 of 90 against
46. Asking a trade of a gap's word with its neighbour to win 6 nats: 770 exact of 1,440 against 767, a tie. Taking the test
for words said elsewhere in the line out of the way: seven answers lost. All were left out.

**What stays.** One word left out is told by this step in three of four (889 of 1,135); a line without nikud (the pizmonim) is
judged as before: the step was not tried on enough sung lines. One foreign word put into a line is now and then heard as a word
of the line said twice (27 of 2,657). In a pasuk of the usual length a skipped word costs two or three points of the hundred, in
a sung line three to ten, as before: how much a missing word should cost is David's to say.

### The vowels a word is held to

**A pasted pointed line** ("Any line") was held to the signs as they were typed. A siddur writes both kamats signs alike, so
whoever read its "oh" rightly (קדשו, חכמה) was told "oh where the nikud says ah": 3,777 places on 1,906 of 9,138 siddur lines,
now none. `pznikud.any_line` mends such a line as a pizmon's text is mended, and where the text does not tell the two apart
(one kamats in 100) both are right; of the 7,434 short ones of the Tanakh printed so, 7,419 are taken as "oh". Sixty right
readings through the server: 48 false notes on vowels, now 3. What it costs: "oh" said for an open kamats on such a line is no
longer told (4 of 4 before, now none). A text that writes the katan with its own sign is taken at its word: of 144,580 plain
kamats signs of the whole Tanakh none is read as "oh". A list of 101 words (`pznikud.O_WORD`) names the short ones that no
rule finds (חק עולם, טהר לב, יגמר נא); 15 of them all are left, in ten words that are an "ah" more often. Of the plain signs
1,117 take "oh" as well (1,107 without the list).

**"Kal" for the word kol** is told on 310 of Tehillim's 311, with a meteg too (293 before). The one left is 35:10, "kal
atsmotai tomarna", where Rabbi Alouf says "kal", and so do siddurim in Nishmat: there both are right (`nikud.KAL`; 22:15, "kol
atsmotai", is not one of them). The introduction to the siddur Rinat Yisrael gives the reason: the masoretes and the early
grammarians testify that this kamats is a long one. David had said that only "kol" is right, so this one is for him to confirm. **A wrong vowel
before a furtive "ah"** (רוח, למנצח) is called by its own name: 1,467 of 2,736 such notes had said "ah". It is heard no more
often than before: that needs teaching the ear. **A vav after a letter that has its own vowel** is a letter (עון, מצות, הוות),
ירושלם has its "a" and its "i", and the Name after me- and she- keeps its "a": 94 of Tehillim's 19,586 words are read
otherwise. (The sung lines' ears were taught without that vav, and are still asked without it, 48 of the site's 9,492 pointed
lines: with it a word sung right stood up to .54 lower.) "Yerushalim" is told only where both ears agree (23 of 36 cut from
recordings; 29 before, with false ones). **The stress** is the one of the word's own last accent: it was on a wrong letter in
981 of 22,953 words of the poetic books, now 542, and in 16,984 of 207,076 in prose, now 272.

**Three pesukim** (39:3, 39:4, 150:5) ran into the next one's sound: they now play 15.9 to 21.1, 21.1 to 28.8 and 24.7 to 30.9
s. Of the 2,364 timed pesukim none is now read more than 1.7 times as slowly as its perek, letter for letter; the two of perek
39 were over 8 times. Only the bench's ears have heard the three.

**Nothing was lost by it**: 202 right readings of three readers (1,713 words) have 9 false vowel notes before and after; of
2,365 planted words 2,160 are told before and after, 2,150 of them by the right name (2,133). The words that "Learn my voice"
is taught with: 45 of 8,570 had a wrong vowel written down, now 9.

### Waiting, limits, and "Learn my voice"

**The length of a line** is limited wherever a line comes in: 60 words and 600 letters at most, and anything longer is refused
before any work. **A site that hangs** (the archive of recordings, the site's words, Sefaria) held a check for 143 seconds, again
with every new recording. Now one that falls silent is given up after 15 to 30 seconds and then left alone for a minute, and one
that goes on sending slowly after 120 in all. **A file cut short on its way** was kept as the hazzan's recording for good; now the
whole file or none.

**The queue** says how many come before you (`ahead`); it said how many wait in all. Of somebody's whole pizmon, which is done
in pieces with other people's checks between them, the next piece is counted, not the whole. Four checks at once from one
network, as before; the fifth (of a family, of a class) was told that he had several waiting himself, now that they come from
his network. A letter's check, or one without the queue, waits a minute at most for the pages' checks, and not at all for a
whole pizmon.

**Two hazzanim who answer the same question**: the later answer took the place of the first, without a word to either. The
second one is now told who answered meanwhile, and his goes in its place only when he sends it once more, knowing of that very
answer (`over`); the one that stood there stays in the question's file (`before`).

**"Learn my voice"** kept takes without a word and left some out without a word. Now each take says whether it was kept and
why not (twelve reasons: no nikud, not clear, another line, the same recording again, enough, ...); learning that a restart broke
off goes on by itself, and what it had heard is kept line by line; a voice learned with an older vowel ear is offered to be
learned again.

**The words of the pizmonim** come from the live site and not from its preview address. The two were compared (Dec 27): the
lines and their times are the same, and the live nikud differs in 14 lines, each of them a correction.

### The Mac's scripts, the watch, the checks

**The update** (`mac/update.sh`) said "not up after 4 minutes" and stopped there, and the Mac went on starting a broken
version over and over. Now it waits up to six minutes for the first answer, watches the new version for a minute, lets it
check a known recording, and says in plain words whether it runs. One that does not is taken back and the one from before is
started again. No password, as since v6.7. `tools/t_update.py` rehearses 70 situations with made-up `launchctl`, `sudo` and
server (the script before: 1 of 33 as it should be). On a stand-in Mac (Linux with the Mac's old bash and a made-up
`launchctl`, the real models on the processor) the whole way was gone as the guide says it: from 6.5.2 and from 7.1 to this
version in about two minutes, back to the old one in seconds, and forward again. No real Mac has seen it yet, nor its graphics
chip.

**GitHub's checks compiled the server, and never started it**: four planted mistakes at once (a name that does not exist, a
function renamed in one file, a route that fails) went through green. `tools/t_start.py` (job `start`) loads the real `app.py`
with the big listening models made up, asks every route, sends a line read, a line sung, a whole pizmon and a booth take
through, and carries an answer with words left out and pieces beside the line through all that stands behind that step. Of 22
mistakes planted in the server it sees 22.

**The watch** read of `/health` whether it answers and Whisper; it now reads the rest, and asks the Space: two new issues,
"Mac checker is up but not whole" and "Space checker is down". 35 situations are rehearsed (`tools/t_watch.py`), and 43 of 43
mistakes planted in it are seen. It is still no pager: GitHub runs it hours apart.

**Tests that could not fail.** Nine of the project's own tests only printed; each now ends with a fault (20 of 20 planted
mistakes seen). `mac/bench.py --mps` compared the graphics chip with itself. The guide for the Space named a page for saving
the booth's recordings that has only the drill: `tools/save_takes.py` saves them (3 of 3; the old address 0 of 3). The
hand-off's rule for a word's mark was the one from before v6.1, by which some 60 of 677 words sung right are "not heard" (the
checker: 3).

### What the readings found

Five readers who had not written it (AI, as the writer is) went over the joined version, each with one part of it (the join, the server, the listening on
real sound, the pages, the Mac and the checks): 39 points, 2 of them grave. Then the mends were read again. What they found,
and what is mended in what they read:

- **Marks without end on one letter** kept a new step busy for minutes, and with it everybody: new in this version, never on a
  live server. Such a text is now cut to what a letter can carry before anything looks at it.
- **"Check again" beside a whole pizmon that is being recorded** took the Stop button away and left the microphone open. It
  goes while a recording runs.
- **A letter's check and a new line of the hazzan's waited for a whole pizmon** for their full minute, and the
  number in the queue counted all its pieces. The booth graded a sung line without the sung ear: David would have been shown a
  weaker checker than the singers get.
- **The ears of the sung lines** were taught words like עון without the vav that this version hears as a letter; asked with it
  they heard a word sung right up to .54 lower. They are asked what they were taught.
- **A page from before this version** ticked half of the words from a pasuk that is nearly this one; see `kept` above.
- **The word beside a gap, "Hashem" where he stops, the first half taken for another line, the lost last word**: above. On the
  full server, with 147 real recordings that this reader had made (1,064 words that were read): red 16 before these mends, 1
  now; grey 75, now 19; of 51 with words left out 43 are told to the word (18 before); "It sounds like another line" 7 times,
  now never.
- **A commit made on the Mac** was taken off the branch by the update, without a word. It stays, and the update stops, names it
  and gives the line that puts it aside under a name of its own and goes on.
- Mistakes planted on purpose went through the server's tests in seven places: six have a check now, the seventh was a line
  that did nothing and is gone.
- **The mends themselves were read by two more**, and four of their eleven points were side effects of a mend: two checkers on
  one page ended each other's whole pizmon (each has a name of its own now); a question to the hazzan that could not be sent
  was lost when the singer had gone on to the next line; the line that the update told the Mac's owner to type could not work;
  and `name_again` went on asking lines that are too long for the step after it, where a made-up text of 60 Names held the
  server for 47 seconds (never on a live server; such a line is not asked now). On a page laid out from right to left the
  numbers of an English sentence stood in the wrong place, and swapped words were called "missing" by the key and to a screen
  reader; both are older, and mended.
- **Those mends, and the steps for the Mac, were read by one more**: nine points, none of them in the listening. An update
  that was started in the background and needed the password would have stood there for ever without a word; it asks only
  where somebody can type, and otherwise says what is missing. After an update that was cut off and started again much later
  the way back led nowhere. A question to the hazzan was still lost when the singer sang the same line again. And
  `save_takes.py`, run a second time into the same folder, put an empty list in the place of the drill it had saved.
- Left as it is: a word read well between one that was left out and a slip can still lose its tick (above), mostly as "out of
  order", because the wrong word is taken for the missing one said later; a false start that nobody notices can put a false
  vowel note on the word before it (34 of 112 half words that were begun and said again are noticed; so in v7.1); a word that
  was left out can keep its tick when the letters around it look like it (12 of 577 takes, 17 in v7.1); a pasted line that
  prints הַשֵּׁם for the Name and is read "Adonai" is red there.

A rule that is right on the takes it was made for can be wrong elsewhere. Three times a mend of ours was, and each time only
the recount of everything showed it; and the counting has to ask the code exactly as the server does (for some hours it did not
hand over `place`, and gave the old numbers).

## 72. Times for the recordings that nobody tapped (`tools/more_times.py`; Dec 29; nothing on a server changes)

**The question.** On the sites the words light up only in a recording that has line times: 1,121 of the 2,395 recordings of the
445 typed pizmonim. Pizmon 110 has ten recordings, and one of them had times. Of the other 1,274 two cannot be played; by their
labels 588 sing the pizmon, 630 are prayers sung to its tune and 54 are songs in Arabic. And 232 more pizmonim have words
without vowels: 177 of them have recordings that are not songs in Arabic, 831. §66's walk needs no taps, but it needs the right
words, and a label does not say whether they are sung: many "prayers" begin with the pizmon itself (35 of the tapped recordings
have such a label).

**How.** The walk of §66 over the pizmon's words, and then one question (`judge`): of all the letters that the ear wrote, how
many stand inside a line it is sure of? Three different lines (or all, where there are fewer) and .15 of the letters: he sings
these words. Under .60 they are only a part of the recording ("in part"), and nothing is lit where he sings something else; from
.60 on he sings little else, and two lines will do. Only lines that are clearly heard decide (`clear`, below). What the sites
could not read (times that do not go forward, words that do not fit their line) is left out (`odd`).

**Scraps** (`beside`). Where he sings something else, two or three words of it are easily taken for the beginning or the end of
a line. Such a piece counts only when the line before it, the line after it or the same line again stands fifteen seconds away
at the most, among all the lines the ear is sure of; and so does a whole line that is not clearly heard. When the walk has
joined a beginning and an end into one line and more than two words between them were not heard, that is a piece too.

**Refrains that are written out more than once** (`copies`). The ear cannot hear which of the copies is sung. Where two are as
good the walk takes the first, and the page would go back to its top (110, 3:18: line 3 for line 17). So the lines go to the
copies that make the fewest and the shortest jumps on the page. In the 1,121 recordings with taps that moves 63 lines in 28
recordings, 42 of them by five lines or more. A tap of the same words stands near 27 of them: 23 times it has the new copy, 4
times the walk's own.

**Measured** on whole perakim of Tehillim, Rabbi Alouf's, with the real ear:

| 30 perakim, 38 minutes | tries | share of the letters | clear lines |
| --- | --- | --- | --- |
| their own words | 30 | .987 to 1.0 | every line, 293 of 293 |
| another perek's words | 90 | .000 | none |
| a pizmon's words | 120 | .000 to .041 | none or one |

A pizmon with fewer lines has less to go by: 120 has one, 244 two. 1,120 pieces of other words as long as their recordings:
without the rule for joined lines 17 were taken for them, with it none.

**Bad sound** (`clear`). Ten perakim were made to sound bad: five like an old record (200 to 3,200 Hz, hiss, crackle, a drone),
five like a loud hall (noise at 3 dB, an echo). Each was tried with the words of 40 pizmonim. The walk is sure of a line at 3.0
nats a unit, and of a piece of one at 1.5; three such lines were found in 16 of the 400 wrong tries, 15 of them in the hall. The
first version of this tool had seen only twenty such tries and none taken: twenty were too few. Now the lines that decide have
to be found at 2.0 and 1.0, and none of the 400 is taken. With their own words all ten are found (in the hall one only "in
part").

**A recording that sings the words only for a while** (60 made of the same perakim: one of them, or its first three lines, among
three others; 280 minutes). A whole perek is taken "in part" in 26 of 30; three lines are too few in all 30, and nothing is lit.
In the 26 that were taken 262 lines are right. In their 98 minutes of other words five pieces light up: three are the very same
words in another perek, two nobody sang (without `beside` it was fourteen). In eleven the first line took a letter or two from
what was sung before it, and lights 4 to 8.5 seconds too early; none ends too late. What `beside` costs in real singing: of the
20,543 lines of §66 it would drop 31, and by the taps 7 of those are really sung there.

**The first words of a recording** (`woken`, `front`). In 30 of 70 perakim the first line lacked its first words, mostly the
heading: Rabbi Alouf reads "שיר המעלות לדוד" for three seconds and pauses, and the ear wrote nothing until he went on. With two
seconds of the recording's own sound and a pause of .3 s put before it, it writes them (48 beginnings: whole in 33 before, in
all 48 after; silence alone did much less). Two other readers: one of 30 beginnings mended, and in 48 of a reader who says the
perek's number first one became worse. So a recording is heard as before, and only where its times do not begin with the
pizmon's first word the beginning is heard a second time; what is found counts when it begins earlier and nearer to the first
word. Only the beginning is taken from it: no line that was there before is moved or lost (60,000 pairs made from the times of
§66). With the whole tool 28 of the 30 begin with their first word now, all their other lines stand where they were, and no
other recording changed. Beside the perakim's own line times (`lyrics_tehillim.json`, made in v4 with the ears for reading) 996
of the 1,001 lines begin within half a second; of the 70 first lines 68 do, and 40 did without the second hearing. Inside a
recording nothing is lost where one window ends and the next begins (the 81,984 word times of §66 are as dense in the first
seconds of a window as anywhere). In §66's own times 95 of the 1,121 recordings do not begin with the first word: 49 begin
inside the first line, 46 with another one. Some singers do that. The tool hears these 95 first of all, and one goes into its
file, with the mark of its taps, only when its beginning is better and the ear finds four in five of its other lines where they
were. Whether that cures singing too, the first night on the Mac will say. The checker itself does not lose such words: in 209
single verses by two other readers, who begin at once, the sung ear alone missed the first words of six; `/check` marked every
one of those words as said, by its other ears, and so did `/sing` in the first four lines of nine perakim (299 of 299 words).

**A line that begins too early** is in the times of §66 too, and there the hand taps can be asked. In 74 lines (60 of the 1,121
recordings) the first word stands more than twelve seconds, and more than three usual steps, before the second one. Where the
site has a tap of the same line near by, it stands beside the second word 13 times and between the two 10 times (the ear took an
earlier sound for the first word), beside the first one 8 times (he does hold it that long), and once at both; near the other 42
there is none. So the times alone cannot tell, and nothing is changed here: the list for people names every such line with both
times (`early`), and somebody listens. The 23 can be mended where the site makes its own file of these times: it has the taps.

**Lines as long as a paragraph** (`follow`). Three texts that are really prayers, and pizmon 18, have lines of 150 to 430
sounds. The walk gives a premium for the next line, half a point for each of its sounds, and takes 18 for a piece of a line: two
words of such a line paid for themselves, and it went round and round in pieces of all of them (made-up sound: 628 pieces where
three lines were sung). In a text with a line longer than 72 the premium is now held at the price of a piece, and all of them
are found. The others keep the walk as it is: held everywhere, it made 16 first lines of the mixed recordings begin too early
instead of 11, and nothing better. The finished times of §66 were made before this, and 35 of those recordings (22 pizmonim)
have such lines; beside the taps one of them is bad (426, four lines in six seconds, and nothing after that).

**Words without vowels** (`--words`). A page without vowels does not say how it is sung, but its consonants do not change: only
the strong letters are looked for, all but alef, he, vav and yod (they may be vowels; ש counts as ס), and what the ear wrote
besides them becomes one blank (`bare`, `thin`). A line has to have three: a line of one strong letter was found 12 of 73 times
where nobody sang it, one of two once, one of three to nine once in 511. Every line has to be a clear one here.

Then each word needs its beginning (`begins`, `spell`). Many words begin with one of the four, before their first strong letter,
and one in 35 has no other letter: הוא, יה. The ear wrote something for them too, vowels and soft letters between the strong
ones, and `spell` finds the cheapest way to read that as the letters of the words that stand there. What each step costs was
counted in 51 perakim whose words and times are known (5,084 words): the ear leaves out the first alef, he, vav or yod of one
word in eight and the space between three neighbours in ten, and one word in thirty has a space inside. Over a break (another
line, an interlude) nothing is looked for further than three seconds from the strong letter, or a hum becomes the first letter
of the next line, up to 19 seconds too early.

Beside the times that the same walk gives with the vowels, 70 perakim (in brackets: before `spell`):

| | within .3 s | within 1 s |
| --- | --- | --- |
| 1,002 lines: where they begin | 98.6% (96.7%) | 99.8% |
| where they go out | 98.5% (95.0%) | 99.9% |
| 4,601 words that begin with a strong letter | 100% | 100% |
| 3,046 that begin with one of the four | 98.7% (97.2%) | 100% |
| 123 with no strong letter | 99.2% (71.5%) | 100% |

19 of the 70 were heard for the first time when the rule was finished: there 28 of 29 such words stand right, and 18 did before.

| the 30 perakim of the first table, without their vowels | |
| --- | --- |
| their own words | all 30 taken, share .977 to 1.0; 295 of the 295 lines that the vowels give |
| other texts (120 of the 232) | none taken |
| ten in bad sound, 60 other texts each | old record: none of 300 (but pizmon 0.15, which is perek 23 itself); loud hall: 2 of 300, "in part" |
| their own words | 5 of 5; in the hall 4 of 5 (the fifth: only two clear lines, .23 of the letters) |
| mixed, 60 recordings | a whole perek in part in 26 of 30, three lines in 1 of 30; 255 lines right, 21 begin too early; in 101 minutes one line lights with a word at its end that nobody sang |

These words were typed from the page by a program and nobody has proofread them. A wrong letter costs little; a line that is not
there is not found.

**The whole tool** was run over the sites' real lists with made-up sound in place of the recordings, all 2,049 of them: every one that
sings the pizmon by its label was taken, but for four files that are listed under two pizmonim (the sound was made of the other one's
words). Not one entry was left out as unreadable, and the site's own import code read them all.

**What is not known: singing.** No recording of a pizmon was at hand here. So the tool tries itself where the recordings are,
before it writes anything: thirty recordings that have the ear's times already are heard again, each with its own words and with
another pizmon's. It stops when fewer than 80% are taken or fewer than 80% of their lines are where they were, or when more than
one in ten is taken with the wrong words too. For the words without vowels the same thirty are tried by their strong letters
alone, and what is held beside the known times is what would be written; 90% of the lines have to stand within a second of the
known time, or only these pizmonim are left out. That says whether the tool works there as it did here; it does not say that
every line is right (§66: 96 in 100).

**A recording is its exact name.** On a Mac's disk "Hadesh Sesoni.mp3" (68) also answers to "hadesh sesoni.mp3" (77): the names are
taken from the folder's own list (`places`).

**What it writes** is read by nothing here. It has the form of `tools/site_times.json`, and a list for people beside it (.tsv):
what was made of every recording, and why. Both are written after every recording: a run that is stopped goes on where it was,
and two runs never write to one file.
