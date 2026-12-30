# Dikduk checker → thepizmonim.com — handoff to the site chat

From the dikduk chat, Oct 22, 2026. David asked for the checker to ship on the site. The checker is a separate
server; the site only links to it. **The dikduk chat never touches the site or its deploy chain — everything below is
for the site chat to do in its own way.**

## What it is

A page where a person picks a pizmon line (or a Tehillim pasuk), hears the hazzan, records themselves singing or
reading it, and gets, word by word: did each word come through, did each ע and ח come from the throat, and (as a
hint) whether the vowels matched the hazzan / the nikud. Phone-first, iPhone Safari tested. A check itself keeps
nothing; what is kept, and where (updated Dec 11, v6.5.2):
- **In the visitor's browser** (localStorage, keys `dk.*`): the strict and notes switches (`dk.strict`, `dk.notes`),
  the voice card (`dk.vc`), the last tries per line (`dk.hist.*`) and each question sent to a hazzan (`dk.reviews`:
  its id and token, to show the answer). Until the tab is closed (sessionStorage, `dk.me1`, v7.2): a made-up name that
  goes with a whole pizmon, so that a new recording takes the place of the one before. Nothing needs an account; the
  site's own keys are never touched.
- **On the checker server, only what the visitor chooses to send**: "send it" after hiding a note (`/feedback`: the
  recording and the note), "Ask a hazzan" (`/review`: the recording, the question and the contact they type, until the
  hazzan removes it). Both are offered only by a server that keeps them on its own disk (the Mac; not the Space as it
  is). The lab page's "Learn my voice" keeps a student's takes when he turns it on; the booth keeps its recordings.

It runs on David's Mac mini at home (`https://dikduk.thepizmonim.com`, behind a Cloudflare Tunnel; the server to
list first). The Hugging Face Space David owns (`davidsitt/pizmonim-dikduk`, PRO account, CPU) is the backup: slower,
with temporary storage (`tools/SPACE_SETUP.md`). Which version each server runs is in its `/health`. **The pages of both come from
GitHub's `main`, within a few minutes of a push** (`DK_PAGE_BASE`; on Dec 26 a wrong name in the lab page was live on both for eight
minutes); the Mac's server changes when its `update.sh` is run, the Space's at a Factory rebuild. The site needs
no server work and no keys.

## Addresses

| | |
|---|---|
| Public page (use this one) | `https://dikduk.thepizmonim.com/try` (the Mac) |
| The backup (the Space: slower) | `https://davidsitt-pizmonim-dikduk.hf.space/try` |
| Open on a pizmon | `…/try?pz=200` |
| The whole pizmon in one recording (from v7.1 on) | `https://dikduk.thepizmonim.com/sing?pz=200` |
| Open on a pizmon **and a line** | `…/try?pz=200&line=3` (1-based line of the site's lyrics for that pizmon) |
| Open on a Tehillim pasuk | `…/try?th=23&line=1` |
| Pick which hazzan recording to compare with | `…&rec=200%20Dodi.mp3` (an archive file name; default = the site's main recording `b`) |
| Health (JSON) | `https://dikduk.thepizmonim.com/health` (the Space's: `…hf.space/health`) |

Pizmon ids and line numbers are the site's own: the checker reads the site's `lyrics.json` (`s[id].l` lines, `t`
sync events, `b` best recording) from thepizmonim.com itself (v7.2; the `holiday` preview is asked only when that one does
not answer and the server has no words yet), so what the site calls line 3 is line 3 here.

## Two ways to put it on the site — David wants the second

**A. A link** (five minutes): a button "Check my singing (beta)" on each pizmon page opening `…/try?pz=<id>`
(or `…/try?pz=<id>&line=<k>`) in a new tab. The visitor sees the checker's own page on the Mac.

**B. Part of the site itself** (what David asked for): the checker rendered inside a page of thepizmonim.com —
e.g. `thepizmonim.com/dikduk`, or a panel on each pizmon page — in the site's own fonts and colours. One script and
one `<div>`; the script draws the whole guided flow (what to sing → pick a line → record → how it went) and talks
to the brain over the network (CORS is open): the Mac first, the Space as the backup. Nothing of the servers is
visible to the visitor.

```html
<div id="dikduk" data-dikduk data-api="https://dikduk.thepizmonim.com https://davidsitt-pizmonim-dikduk.hf.space" data-pz="200" data-line="3"></div>
<script src="/dikduk/embed.js"></script>
```

- Get `embed.js` (about 141 KB, no dependencies) from `static/embed.js` in github.com/davidsitt810-ops/dikduk-space
  (the source of truth) or from `https://dikduk.thepizmonim.com/embed.js`, and copy it into the site's own files —
  or load it from jsDelivr (below), which follows GitHub main; not live from a checker server (when that server is
  down the script would be too). The dikduk chat says when a new version is worth copying over.
- With two servers in `data-api` the embed uses the first (the Mac) when its `/health` answers within 1.5 s, the
  second only after that or once the first has failed (v6.5.2). List both: with the Mac alone, every restart of it (one
  to three minutes at an update) leaves the site without a checker. The Space is slower and offers no "Ask a hazzan"
  (it does not keep recordings).
- `data-pz` / `data-th` + `data-line` open it on a text and a line (omit them for the full chooser);
  `data-rec="200 Dodi.mp3"` picks the hazzan recording. Or mount from code:
  `Dikduk.mount(el, {api, pz, line, rec, lyrics, onResult})` — pass the site's already-loaded `lyrics` object to
  save a fetch; `onResult(result, {pid, line, rec})` fires after each check if the site wants to do anything with it.
- Styling: everything lives under `.dk`; set CSS variables on the container — `--dk-bg --dk-panel --dk-line
  --dk-fg --dk-mute --dk-accent --dk-good --dk-warn --dk-bad --dk-ink --dk-he --dk-ui`. The site's fonts are
  inherited unless `--dk-he` (Hebrew) / `--dk-ui` are set. Every piece of text is in `Dikduk.strings` (override
  before mounting) — a Hebrew UI is a strings file away.
- Its only storage is its own `dk.*` browser keys (above); it never touches `PZ_JT9` / `PZB9_SRC`. The microphone works because the page is on
  the site's own HTTPS origin (no iframe, no `allow` attribute). Tested on a demo page with a different theme and
  fonts: `site_demo.html` in the dikduk chat (screenshot attached to the handoff message).
- Label it **beta**. Suggested line above it: *"Sing a line into your phone; it tells you which words came through
  and whether each ע and ח came from the throat. New — tell us when it's wrong."*

If you'd rather write the page yourselves, the API is five calls (appendix). The script is the reference
implementation of exactly that, and the word-verdict rule (`marksOf`) is in it.

## Things to know before it faces people

- **Beta accuracy** (v4.6, Oct 24; measured on hazzanim and on Israelis reading, not yet on students). Clean
  a-cappella reading (Rabbi Alouf's Tehillim, 150 pesukim, 4,140 right words): no right word marked "not heard"; a
  skipped word caught 97–98%, swapped words 96–99%, a replaced word 70–77%, the wrong pasuk 149 of 149 ("This does
  not sound like this line") and never a right one. Voices the ears never heard (Israelis reading, no hazzan): a
  right word red about 1% (mostly words the transcript writes in digits or Latin letters), "not sure" a fifth, no
  right sentence called the wrong line, the wrong sentence called 3 times in 4. Another hazzan singing a pizmon
  with instruments against the site's reference (the archive's second recordings): a right word red 2% — words the
  singer does not sing as written — and "not sure" about half. ע said like alef caught ~2/3 (a third "not sure"); ח
  better; vowel notes only on a clean take, and a hint only. It says "not sure" rather than accuse. Two more
  headlines it can give: "I did not hear any singing" (silence, noise) and "I could not make out the words of this
  line" (far from the phone, music, or the wrong text) — both flag nothing.
- **Speed** (Dec 11): on the Mac (its GPU) the ears hear a pasuk in about 0.4 s, and a sung pizmon line takes a few
  seconds more (Whisper); on the Space (CPU) a check takes 15–30 s. One check at a time on each: two people at once,
  the second waits.
- **Sleep**: the Mac does not sleep. The Space sleeps after 48 idle hours (the first visitor then waits about a
  minute, "Waking the server…"); the repo's watch workflow pings it a few times a day, so it seldom does.
- **Nothing to configure on the site**: the pages update themselves (served from GitHub); a server update is
  `mac/update.sh` on the Mac (a restart of 1–3 minutes, during which the embed uses the Space if it is listed) and a
  Factory rebuild of the Space.
- **Do not** proxy or copy the page into the site; link to it. Its API (`POST /check`, `GET /lyrics`, `GET /ref`,
  CORS open) exists for a deeper integration later — a site-native page calling the checker — once it has proven
  itself. Ask the dikduk chat for the API note when that day comes.
- The checker keeps its own browser storage keys (`dk.*`); it never touches `PZ_JT9` or `PZB9_SRC`.

## Also in this handoff: Rabbi Alouf's Tehillim

`tehillim-alouf-site-package.zip` (in David's `Downloads/dikduk-v4/`): 144 perakim of Rabbi Alouf's reading with
pasuk and word timings, `lyrics_tehillim.json` in the site's lyrics shape (all 150 perakim with words and nikud; 6
have text only), `tehillim_songs.json` records for the index (section Tehillim), the renamed mp3s already on
David's Mac (`~/Downloads/Tehilim/tehillim/`, 203 MB), and a README with the merge steps. The checker already
serves all 144 with audio and all 150 as text; when the site hosts the audio, the checker can point at
the site's copy instead (one setting), so there is one source of truth.

## Who to ask

Anything about the checker's behaviour, numbers, or API: the dikduk chat (David's). Anything about where the
button goes and how it looks: yours.

## Appendix — the brain's API (for a site-written page; `embed.js` is the reference)

Base: `https://dikduk.thepizmonim.com` (the Mac; the Space, `https://davidsitt-pizmonim-dikduk.hf.space`, is the
backup). All JSON, CORS `*`. No keys.

- `GET /health` → `{ok, version, ears:{letter_head, vowel_head, whisper, tehillim_audio, tehillim_perakim:[…]}, storage,
  reviews, caps, …}`. `caps` (v6.5.2) lists what a server can do beyond v6.5.1 — test it, never `version`. On the
  Space the first call after a sleep takes up to a minute; show "waking the server…".
- `GET /lyrics` → the site's `lyrics.json` plus Tehillim entries `t1…t150` in the same shape (`l` lines, `ln` pointed
  lines, `t` sync events per recording, `b` main recording). The site already has its own copy for pizmonim; line
  times come from the sync events exactly as the sing-along does (deciseconds,lineIndex; the next event's time
  ends the line).
- `GET /ref?f=<recording file>&words=<line>&t0=&t1=` → analyses and caches the hazzan's line. Fire it when the
  visitor picks a line (while they record) so the check only has to listen to them.
- `POST /check?words=<line>&job=1[&ref=<f>&t0=&t1=][&nikud=<pointed line>]`, body = the audio blob as recorded
  (`audio/mp4` from iPhone Safari, webm from Chrome; any ffmpeg format), ≤ 40 s → `202 {job}`.
  Then `GET /job/<job>` every 1.5 s → `{state: queued|running|done|error|gone, stage, queued, ahead, result, err}`. `gone` (with a
  404): the server was started again meanwhile and has lost the check; send it again. `ahead` (v7.2): how many come before this one.
- `result`: `{words:[…], take:{words:[{w, n, said, gone, left?, cut?, twin?, skel, hskel, kept, pw, miss:[letters not heard],
  throat:[{c, k, v: throat|plain|unsure}], vow:[…], t0, t1, phones}], left?:[[i, j]], more?:[{at, t0, t1, twice?}]},
  ref?:{words:[{t0, t1, throat…}]}, fit?:[{fit, t0, t1}], vowels?:{i:[{k, you, ref}]}, vowels_nikud?:{…}, vowel_names:{…}}`.
- **A word's mark**: best copy `markOf`, `ratedMark` and `marksOf` from `embed.js`, and copy them again when they change:
  they also know a swapped pair, another line and a take too weak to judge. In short: "missing" when the word has `left`
  and no `cut` (v7.2: he left it out; its `t0` and `t1` are null). With `cut` too the recording begins or ends just there, and
  the word may only not be in it: grey. Else, since v6.1, by its `said` and `gone` (0 to 1): ✓ when
  `said ≥ .5`; "missing" only when `gone ≥ .9` and `n ≥ 2` (`n`: its consonants); else ✓ when nothing speaks against it
  (`n ≥ 2`: `skel ≥ .4`, `fit ≥ .2` or no `fit`, `kept ≥ .5`, `pw < .8`; `n = 1`: `skel ≥ .2`), otherwise grey, "couldn't
  hear it"; `n = 0`: no mark, too short to check. Where a word would get its ✓ and has a `twin`, it gets none (v7.2: grey,
  "another word?": `twin.w`, the word of the nearly equal pasuk `twin.at`, fits better in its place). Never tell him that
  he left a word out on `skel`, `fit` or `pw` alone: that was the rule before v6.1 and stood here until v7.2, and it
  says so of some 60 of 677 words that were sung right (the checker: of 3).
- `take.more` (v7.2) is what the recording holds beside the line's own words: before it, after it or inside it (`at`: how
  many of the line's words come before that place), or words said once more (`twice`). It is not judged: say it, blame
  nobody. `take.left` and `twice` name words as `[i, j]`: from word i up to j, j itself not (from 0).
- **Two servers, the Mac mini first (v4.7; live since Oct 29)**: David's M4 Mac mini runs the same server at home behind a
  Cloudflare Tunnel at `https://dikduk.thepizmonim.com` (on its GPU: ~0.4 s a pasuk; `mac/README_MAC.md` in the repo).
  A GitHub workflow opens an issue in the repo when it stops answering (best effort: GitHub runs it late, often hours
  apart). The embed takes several servers: from v6.5.2 it uses the first one listed when its `/health` answers within
  1.5 s, another one only after that or once the first has failed (before, whichever answered first, so a quick Space
  could beat a working Mac), re-asking the others if a check cannot reach the chosen one: `data-api="https://dikduk.thepizmonim.com https://davidsitt-pizmonim-dikduk.hf.space"`
  (or `api: [..]` in `mount`). Load the script from a CDN that is up even when a server is not:
  `<script src="https://cdn.jsdelivr.net/gh/davidsitt810-ops/dikduk-space@main/static/embed.js"></script>`
  (jsDelivr keeps its own copy of the branch for up to 12 h, and a visitor's browser its own for 7 days, which no purge
  reaches. For a fix that matters, in this order: open
  `https://purge.jsdelivr.net/gh/davidsitt810-ops/dikduk-space@main/static/embed.js`; look that the script's address gives
  the new file (its last line names its version); only then change the address on the site, e.g. `…/embed.js?v=7.2`. The
  other way round browsers keep the old file under the new address).
- **Strict check (v4.8)**: a switch under each result ("Strict check: only what is clearly right counts"). Off by default;
  `data-strict="1"` or `data-strict="true"` (also `on` / `yes`; or `strict: true` in `mount`) starts it on. The person's
  own last choice wins over that: once they switch it, it stays their way on that browser (`localStorage` key
  `dk.strict`). (Before v6.5.2's embed only `"1"` worked, and the site's setting overrode the person's choice.) On a clear
  take, "not sure" words become ✕ "not clear"; on an unclear take the marks stay and the summary asks for a clearer
  recording. `onResult(result, {pid, line, rec, strict})` says which mode was on. Nothing to do on the site unless you
  want it on by default somewhere (a teacher's page, say) — and then know that its "0.4% of good words marked" is Rabbi
  Alouf checked against his own recording: on clear takes by other voices it marks about a fifth (the archive's other
  hazzan, 17 of 86) to a tenth (Israelis reading, 50 of 537) of right words ✕ (the committed exam rows, Dec 11).
- **v4.9**: for Tehillim lines (pointed text) the result can now
  say "say a short “e” after the ב (shva na)" or "no vowel after the ר — its shva is silent (shva nah)", each with the
  rule in a few words. ע / ח / ת notes end with a "practice ע ›" link to the letter checker; by default it opens the
  checker server's `/letters?c=ע` in a new tab — `data-letters="https://…your letters page…"` (or `letters:` in
  `mount`) sends it to the site's own letters page instead (it gets `?c=ע`), and `data-letters="false"` hides it.
  Nothing else changes for the site; an older server simply sends no shva notes.
- **Letter checker** (v4.7): `GET /letters` is a ready page (one letter at a time: hear Rabbi Alouf, say it, ✓/✕/not
  sure); for a site-written version, `GET /letters.json` lists the letters, their variants and his example words
  (audio at `GET /letters/audio/<name>.mp3`, ~5 KB each), and `POST /letter?c=<letter>[&want=b|v|k|kh|p|f|sh|s]
  [&strict=1]` with a 2–3 s take as the body → `{v: right|wrong|unsure|no_speech, say, more, heard:[IPA], alouf,
  why, peak, ar_peak, win, dur, ms}`. The server judges only the take's opening sound. Measured numbers are in the
  README (v4.7) — roughly: Rabbi Alouf's own letters called right 80–98% and wrong 0–5%, Israeli-style ע ח ק caught
  74–89%.
- Hazzan audio: archive recordings play straight from `https://www.pizmonim.org/MP3/<file>` (seek to `t0`, stop at
  `t1`); Tehillim from `GET /tehillim/audio/tehillim-023.mp3` (144 perakim since Oct 23; when the site hosts the package's
  mp3s, the checker can be pointed at the site's copy).

## v5.0 (Oct 31) — for the site
- New `mount` options / data attributes: `notes` (`words` | `letters` | `all` — which notes show at first; the person
  can switch), `follow` (true: words light up while recording even on a slow server; false: never; default: only on a
  fast server, and since v6.62 only on Tehillim), plus `letters` and `strict` from before.
- New in the result: × on each note (hide it; with a yes the take is sent to `/feedback` for training), "Ask a hazzan to
  listen" (a review queue answered at the checker server's `/hazzan?key=…`; answers show at the top of the checker),
  "The hazzan, then you", the last tries on the line, and "Tune the checker to your voice" (one minute, Tehillim 23).
- Storage: the visitor's settings, the last tries, the voice card and each question's id + token are kept in the
  visitor's browser (localStorage keys `dk.*`); nothing needs an account. What the visitor chooses to send is kept on
  the checker server: with "send it" (`/feedback`) the recording and the note they hid; with "Ask a hazzan" (`/review`)
  the recording, their question and the contact they type, until the hazzan removes it (an answered question stays, so
  the person's page can show the answer; a copy already pushed to a GitHub mirror stays there). From v6.5.2 the
  recording is kept as the server's own 16 kHz wav (no longer the upload as it came, which could be a phone video), the
  question and contact travel in a request header (out of the server's access log) to a server that reads it there,
  and both buttons are offered only by a server that keeps recordings on its own disk (`/health` → `reviews` true and
  `storage.takes` `persistent`: the Mac; the Space only with its `/data` storage).
  If the site later has accounts, the reviews' id + token and the voice card are the things worth moving into them.
- Nothing to change on the site for any of this; an older checker server just doesn't offer the new buttons.

## v5.1 (Nov 1)
- The embed shows a score line under the summary: "Score 92/100 · how sure: 85%" (string `scoreLine`, element
  `data-r=score`, class `dk-score`); the tries history shows the scores. Nothing to change on the site; with a server
  older than v5.1 the line stays hidden.
- Server: the Name with a prefix is read as adonay (ליהוה, ביהוה, ליי…); a hazzan vowel note is dropped when the student
  said the nikud's vowel.

## v5.2 (Nov 1)
- Server only: the vowel ear is raised on 17 more correct readers of the community, so fewer false vowel notes for a
  voice it never heard. Nothing to change on the site.

## v5.3 (Nov 2)
- Server only: vowel notes catch more real mistakes (the take's vowels are lined up with the nikud's by letter).
  Nothing to change on the site.

## v5.4 (Nov 2)
- Server only: the vowel ear is raised on 23 readers (the Torah, Mishle and Iyob added), so fewer false vowel notes
  for a voice it never heard. Nothing to change on the site.

## v5.5 (Nov 6)
- Server only: half as many false vowel notes for a reader whose "eh" the ear takes for "ee" (the note "ee where the
  page says eh" now needs the ear to hear no eh at all). Nothing to change on the site.

## v5.6 (Nov 7)
- Server only: no more false "ah where the page says eh" on a furtive patah (לַמְנַצֵּחַ, רוּחַ, בֹּטֵחַ…). Nothing to change
  on the site.
- Server and embed: a word is marked red as "not heard" only on stronger evidence — on a reader the checker never
  heard, four of every five right words it marked red are no longer red, and a skipped word is still caught. **The
  site's copy of `embed.js` needs copying again** (one number in its rule); if the site loads it from jsDelivr
  `@main`, it updates by itself once v5.6 is merged.

## v7.2 (Dec 27) — what a visitor does beside reading the line; copy `embed.js` again

- **Copy `embed.js` once, now** (about 141 KB; then its address on your page, `embed.js?v=7.2`: first the new file, then the
  address): this copy holds v6.62's changes (next section) and v7.0's and v7.1's too. No new option. `Dikduk.version` says `7.2`. It
  works with the servers as they are; what follows shows only with a server of v7.2.
- **New for the visitor, on lines with nikud (Tehillim)**: a line started over, a word or the whole line said twice, something
  said before it, after it or inside it, a jump into another pasuk are said in a sentence behind the headline and no longer spoil
  the words that were read well. A line left half-way: "I heard you up to …". Of words left out only those are "missing", not the
  ones beside them. A word that sounds more like the one of a pasuk nearly the same (מצור of 60:11 in 108:11): "another word?", and no tick.
  "Hashem" said for the Name gets its tick, as in a sung line.
- **On most of the 343 lines without a ▶** (v6.62, below) it is back with a server of v7.0 or newer: the ear has found another
  place for 298 of them. 17 stay without ▶, and so do 28 for which it found no place.
- **The whole pizmon** (`data-whole="1"`): "Check again" goes while a recording runs; lines not checked yet are pale, and the legend
  says so; two words that changed places are "Out of order", no longer "Missing".
- **A line "Credits" at the foot** (class `dk-cred`): whose text and whose recordings the checker works with. Two of their
  licences ask for that; if you take the line out, say the same somewhere on the page.
- **Texts**, if you translate them. New, 17: `labelTwin`, `twin` (`{w}` `{x}` `{at}`), `twinOne` (`{x}` `{at}`), `twinSay` (`{w}`),
  `twice` (`{w}`), `twiceAll`, `wTo` (`{a}` `{b}`), `moreBefore`, `moreAfter` (`{a}`), `moreIn` (`{a}` `{b}`), `instead` (`{w}`),
  `upTo` (`{a}`), and for the whole pizmon `swSendAgain`, `swFound1`, `swPale`, `swOrder` (`{n}`), `swNoCheck`. `twinSay` and the
  ones from `twice` to `upTo` (but not `wTo`) stand behind the headline and begin with a space. One text has changed: `swKey` says
  "missing or out of order" for the red words of a whole pizmon.
- **Two checkers on one page** no longer end each other's whole pizmon. On a page that is laid out from right to left the numbers in an
  English sentence stand in their places.
- Your own page, if you wrote one: `take.left`, `take.more` and `twin` in the answer (Appendix). Without them it goes on as before;
  a word with a `twin` then shows as "couldn't hear" or "missing".

## v6.62 (Dec 26; on `main` with v7.2) — the page of the checker mended

- (One copy of `embed.js` brings this and v7.2: see there.) No new option.
- **What a visitor notices**: the hazzan never plays into the recording, and a second tap on any play button starts it
  again; another line, recording or file, or "Sing it again", drops the take before it with its answer; the headline counts only
  the words that were ticked, names those too short to check, and names the line of the text the take fits better; a
  note on a word marked "couldn't hear" says that it may be wrong; errors are in plain words and come into view;
  "how sure" no longer jumps up with Strict on (strict turns grey words red, but it hears them no better).
- **On some lines there is no ▶** ("I am not sure where the hazzan sings this line in this recording"): the lines of the
  scan below whose clip is another line or a scrap. **Correct the event in the site's timing data and the line comes back by itself**: the
  checker's list names the start and the end each clip was found at, so a mended time no longer matches it. A clip that
  you hear to be right: tell the lab chat (`tools/doubt_list.py`).
- **`data-follow`** (words light up while recording): by default now only on Tehillim, and only on a fast server. On most
  sung lines the light stopped after a word or two. `true` (also `1`, `on`, `yes`) asks for it everywhere, `false`
  (`0`, `off`, `no`) switches it off; before, only `0` did.
- **`lyrics`** given as your own object or address: your words are used at once. Where they have no Tehillim (`t1`…`t150`)
  the server's are fetched when a visitor asks for one. Before, a page that passed its own words had no Tehillim.
- **It never moves your page by itself**: it scrolls only after the visitor has touched it. On a light page its own ground
  (`--dk-bg`) is now painted behind the whole checker and 12 px beyond its two sides, with a little room of its own above
  and below, so the text stays readable; your `--dk-*` colours work as before.
- **Two checkers on one page** share one voice: a play or a recording in one silences the other. **Mounting again on the
  same element** ends the first one. The object `mount` returns has `stop()`: call it before you take the checker off the
  page (microphone, sound and a waiting answer end); shown again after that, it is ready to be used. It also has
  `open('200')` and `open('t23')`, for links of your own: that text opens at once when its words are there. If they are not
  (the server may be asleep at that moment), the checker says so, goes on looking for 5 minutes and opens the text by itself
  when they come, unless the visitor goes on with something else in the checker meanwhile. A text that is not in the list
  gives a message, and the one that is open stays as it was.
- **`onResult`** is not called for a take that was dropped (above).
- **Texts**, if you translate them (`Dikduk.strings`, or `strings` for one checker). New, 29: `doubt`, `doubtElse` (`{rec}`),
  `notHere`, `noHim`, `micNo`, `broken`, `longest`, `only40`, `badFile`, `tooShort`, `badAnswer`, `noNet`, `noAnswer`, `tapYou`,
  `typeTh`, `notFoundTh`, `willOpen`, `asideRef`, `fewOf` (`{n}` `{N}`), `short` (`{sh}`), `shortV` (`{sh}`), `labelShort`,
  `labelShortV`, `wrongLineIs`, `cantHearIs`,
  `other` (`{line}`), `maybe`, `askAway`, `vcAway`. Gone: `lyricsErr`. Changed in use: **`noRef` is now added after the
  headline** (it begins with a space and stands in brackets), it is no longer a sentence of its own, and it is said only
  where his recording could not be used; `ahead` (" in the queue") follows the number of checks that come before the visitor's
  (servers before v7.2: of everybody who waits, also those who came later);
  `noMic` shows only where the browser cannot record, `micNo` where the microphone is blocked; `downMsg` now says that the
  checker keeps trying by itself (it was "try again in a minute"). One that you do not pass shows in English.

## The archive's line times: a scan of all of them (Dec 9; merged with v6.4)

Every timed line of every synced recording was listened to (1,121 recordings, 16,649 line events), by two different
ears, each asked: do the words of THIS line fit this clip better than the words of the lines around it?
- **787 events (4.7%) hold another line** — 336 of them sure (both ears name the same line, and its words are
  clearly heard in the clip); mostly the line AFTER (an event set a line late, a first line sung before the first
  event), often several events in a row.
- **178 events (1.1%) are under 1.5 seconds** — too short to hold a line (the next event comes too soon).
- For the dikduk checker: **343 of the 6,063 lines (5.7%)** have such a clip as their hazzan (the main recording's
  first event of the line). On those lines a visitor heard, and was measured against, the wrong sound until v6.62
  (see there, and under v7.2).
- The list: `tools/sync_findings.json` (`findings`: `pid`, `f` = the recording, `e` = the event's index in its
  `t` string counting from 0, `k` = the line it is filed under, `t0`, `t1`, `kind` = `other` | `short`, `sure`,
  `like` = the line it sounds like — all line numbers from 0, as in `lyrics.json`) and `tools/sync_findings.md` (the
  same as tables, lines from 1). **Nothing is to be changed from the list alone:** each one needs an ear. David has
  a page of them (the clip one tap away, "scan is right / wrong"); what he confirms is what to fix. The usual fix
  for "another line" is the event's line index (`k` → `like`), not its time; for "too short", the time of the event
  after it.
- This replaces the short list under v6.3 below (those 32 pizmonim were the first look).

## v7.1 (Dec 26; on `main` since that evening) — sing the whole pizmon

- **What a visitor notices**: in a pizmon, above its lines, a button *Sing the whole pizmon*. He sees the words, taps Record, sings as much as he knows (up to 8 minutes) and taps Stop. The lines he sang appear, are checked one by one, and every word is there to see: missing in red, *couldn't hear* in grey, the rest plain.
  A tap on a word plays the hazzan and then him; *Practice* opens the line by itself.
- **Nothing to do for it**: the button is `embed.js`'s own, and is there only on a server that has it (`caps`: `sing`) and in a pizmon, not in Tehillim. `data-whole="1"` (or `whole: true`): a pizmon opens on it. `onWhole(result, {pid, rec})`: what came of it, for the site's own progress marks. New strings: `whole`, `wholeNo` and
  those that begin with `sw`.
- **How long it takes**: the lines are found within a tenth of the singing's length, and then come one by one. On the Mac a pizmon of four minutes should be done in well under a minute, on the backup in two or three (the first time a pizmon is sung there, longer). A visitor with a single line is not kept waiting.
- **What it does not say** is on purpose (LAB_NOTES §69): it never says that a line was left out, only that it did not find it.
- **The hazzan's recordings**: the checker's server reads them from pizmonim.org's MP3 folder, which refuses programs that do not call themselves a browser. When the new site has them, set `DK_ARCHIVE` on the server to that folder's address (and `data-archive` in the page), or to a folder on the Mac.

## v7.0 (Dec 26; on `main` since that evening) — the hazzan's line from the ear's own times

- **What a visitor notices** on a pizmon line: ▶ plays the line he is asked to sing (the site's taps play another one for about one line in 28), it ends where the line ends, and 12% more lines have a hazzan to hear.
- **And the line's words light up as he sings them**, in the colour the follow-along has (class `dk-fw`, `on`). Tapping Record stops him, so that his voice is not in the take.
- **`embed.js` changes** (a copy on the site needs copying again; loaded from jsDelivr `@main` it updates by itself once merged; `Dikduk.version` says `7.0`). No new string. An older server is not asked for what it does not have (`caps` in `/health`: `him`).
- The times come from the checker's server (`/lyrics`); a page of yours that hands its own `lyrics` to `mount` goes on with the site's taps. `GET /him?f=<recording>&t0=<the line's beginning there>&words=<the line>` → `{"him": [0.1, 1.4, null, 2.3]}`: seconds from `t0`, null for a word that was
  not heard; `{"him": null}` where the line has the site's own time.
- **If you mend times on the site**, yours win at once: the ear's string for a recording is used only while the site's is letter for letter the one it was held beside.
- The same times, line by line and word by word and with every repeat, are what "Line times without tapping" below can give the SITE.

## Line times without tapping (Dec 26; `tools/autosync.py` and `tools/site_times.json`, on the branch of v7.0)

A whole recording and the pizmon's pointed words go in; the site's own `t` string comes out (`"28,0;64,1;112,2;…;849,-1"`: tenths of a second, line, `-1` nobody sings a line), and the time of every word. No server, no tapping.
- **How right** (99 recordings it had never heard; Whisper, which had no part in it, as the judge of 24 of them): the line is there for 96 in 100 of the lines it stands behind; for the site's own taps, 89 in 100. It leaves out 4 in 100 of
  the lines that are sung. Half a line sung again, or a refrain that is written and not sung, is followed as it is sung. In 55 of the 99 it found lines that the site has no time for. A line's time is its first letter; the taps come .1 s after it in the middle, more than half a second late one time in six and early one time in eight.
  Words: the time is good enough to light a word up; no person has checked them.
- **What it needs**: words with vowels (`nikud.json`, line for line with `lyrics.json`), any sound file ffmpeg reads, about a sixth to a third of the recording's length on one processor core, 1.6 GB of memory (1.25 with `--half`).
- **What it is for**: the recordings of the typed pizmonim that have no times, the main recordings whose times are late or on another line (the scan above), word-by-word lighting where there is none.
- **What it cannot do**: a pizmon with no typed words; words that the singer adds; a choir whose voices cross.
- **What is ready**: `tools/site_times.json`, every recording that has times now (1,121: the 445 main ones and 676 others; 20,543 lines, 81,984 words with a time; the site has 16,649 lines for the same recordings): for each, its new `t` (every line each time it is sung) and `w`, the beginnings of the words of each of those lines (tenths of a second; null: not sung there), and `m`, the mark (the first 8 of the
  SHA-1) of the site's string of Dec 25 that it was held beside.
- **The recordings without any times** (v7.2; `tools/more_times.py <folder of the recordings>`): the other 1,272 of the same pizmonim that can be played (by their labels 588 sing the pizmon, 630 are prayers sung to its tune, 54 are songs in Arabic, which are passed over). The ear finds out which of them sing the
  pizmon's words, and writes `more_times.json`: `s` as in `site_times.json` with `m` null where the site has no string to stand beside, `lines` (how many lines each pizmon's words had then, and their mark), `of` (what was made of every recording). With `--words words-2.json,words-3.json` (`{"pizmonim": [{"number", "lines"}]}`) it takes 232 more pizmonim, whose words have no vowels: 177 of them have recordings that are not songs in Arabic, 831. Some of the 1,121 can stand in it too: their first words were missed before and are found now; there `m` is the mark of the site's string, and the entry counts instead of the one in `site_times.json`. It has to run where the recordings are; the file is not made yet.
- Nothing on the site was changed with it. Whether and where to use it is David's to say.

## v6.9 (Dec 26; on `main` since that evening) — the vowel hint back on

- **What a visitor notices** on a pizmon line with a hazzan: now and then one soft line under the result, *One vowel to listen for in ⟨word⟩: the hazzan sings “oh” there, and yours sounded more like “ah”. Hear him, then
  you. A hint, not a mark: listen and judge for yourself.* At most one a take, only on a word that is ticked, never in the score.
- **`embed.js` asks for it by itself** (`hint=1`, when the person has the vowel notes on) and shows it. A site that does not want it: `data-hint="0"`, or `hint: false` in `mount`. New strings: `vhint` (`{w}` the word, `{h}`
  the hazzan's vowel, `{y}` the singer's), `vhintPlay`, `vhintSoft`; new class `dk-vhint`. A copy on the site needs copying again; `Dikduk.version` says `6.9`.
- A server before v6.6 ignores the question; a v6.6 or v6.61 server answers it with the older, less sure ears.
- How sure it is: no false hint in 1,274 words sung right (none in 1,244 more on imitated phones), and 65 in 100 simulated wrong vowels told. A real singer's real mistake has not been measured yet.

## v6.8 (Dec 26; on `main` since that evening) — an ear taught on singing

- **What a visitor notices** on a pizmon line: far fewer words "couldn't hear", and a word that was left out, or another word sung
  in its place, is told about twice as often (on a phone, five times). Somebody who is only practicing and says "Hashem" for the Name is heard as he
  sang. The words and the look of the page do not change.
- **`embed.js` changes by one rule** (which takes it calls "couldn't make out", and that a word the server is sure of never turns red
  beside a left-out one): a copy on the site needs copying again; loaded from jsDelivr `@main` it updates by itself once merged. No
  new string; `Dikduk.version` says `6.8`. The rest is in the server.
- **It leans on two things the site already does.** A check must carry the pizmon's id (`pid`: `embed.js` sends it), and `nikud.json` must
  stay beside `lyrics.json`, line for line: the new ear is asked for the line's letters and vowels, and reads them there (once an hour).
  A line that has no pointed copy, or one whose letters differ, is checked as before — nothing breaks, and nothing is gained.
- For a page of your own: `result.se` = `{ear, lr, need, line, lrh, needh, lineh, wrote, name}`, or `result.se_off` with the reason. `lr` a word: near 0,
  nothing explains its place in the sound better than the word does; under −2 or so, something else does, or nothing was sung there.
  `result.take.words[].lheard` = 1: this ear hears the line in the take. Go by `said` and `gone`, as before: they already hold all of this.

## v6.7 (Dec 25; on `main` since Dec 26, evening) — where the singing really begins

- **`embed.js` changes** (a copy on the site needs copying again; loaded from jsDelivr `@main` it updates by itself once
  merged; `Dikduk.version` says `6.7`). What a visitor notices: Record says "Wait…" until the microphone is really open,
  then the line under it says "Sing now. Tap Stop when you are done."; Stop keeps listening a third of a second more; ▶ plays the
  hazzan's whole line (it used to begin after his first word on one line in five); a tap on the first word plays that word;
  and when a recording begins or ends in the middle of the singing, one line under the result says so, and the word there
  is "couldn't hear" instead of "missing".
- New strings (for a site that rewords them): `wait`, `opening`, `cutStart`, `cutEnd`, `cutBoth`; `recording` now reads "Sing now.
  Tap Stop when you are done." The three `cut…` lines mention “Sing now”: reword them together.
- For a page of your own: `GET /ref` and `result.ref` carry `from` and `till` (seconds in the recording: where he really begins
  and ends the line; `from` ≤ `t0`, `till` ≤ `t1`), and `result.ref.words[].t0` still counts from `t0` — the first word's can be
  under 0. `result.take.edge.hot` (`start` | `end` | `both` | null) and `result.take.words[].cut`.
- **The site's own line times come late** (they are taps): on about half the lines the first letter is sung before the time,
  on one in five .3 s or more before, on one in eight a second or more. In the sing-along that is a highlight that comes
  after the word, and a tapped line that plays without its first word. `tools/bench/line_starts.py` can list every such
  event of the archive with the time it should be; David decides whether the site's data is changed from it.

## v6.6 (Dec 20; merged Dec 21) — one vowel hint on a sung line

Server only. **Nothing for the site to do, and nothing changes for the site if nothing is done**: `embed.js` is the
file of v6.5.2, there is no new string, and a check the site's page sends costs what it cost. This section is for
the day David wants the hint on the site's own page.

- **What the server can add to a check** (a server whose `/health` `caps` lists `vowel_hint`; README v6.6). A check
  of a pizmon line sent with `hint=1` beside its usual `words`, `ref`, `t0`, `t1` and `pid` gets back, with
  everything else as before, either
  `vowel_hint: {bar, vowels, ears, hint}` — `hint` is `null` (nothing to say: the usual answer) or ONE vowel:
  `{i, k, page, haz, you, fam, margin, word, pointed}` — `i` the word (0-based), `page` the page's vowel class
  (`A E I O U`), `fam` the two families heard, the hazzan's then the take's (`"ah"`, `"eh-ee"`, `"oh-oo"`) —
  or `vowel_hint_off: "<why it was not made>"`. A server before v6.6 ignores `hint=1`.
- **How to show it, if it is shown** (the server's own page does it this way): one soft line under the notes, on a
  word the page ticked, never a red mark, never in the score, at most one a take —
  *One vowel to listen for in ⟨word⟩: the hazzan sings “oh” there, and yours sounded more like “ah”. Hear him, then
  you. A hint, not a mark: listen and judge for yourself.* Name the hazzan's vowel from `page` (A ah · E eh · I ee ·
  O oh · U oo) and the take's from `fam[1]` (ah · eh / ee · oh / oo): within a family a sung vowel is not told apart
  well enough to say which. Show nothing when the take was not made out, or word `i` is not ticked.
- **Do not show `pointed`** (or any of the server's pointed text) as words to read: a machine pointed it (Dicta's
  Nakdan — the site's own `nikud.json`, read by the server once an hour from beside `lyrics.json`), and it is the
  ears' target, not a text. It is right on about 95 words in 100.
- **How sure it is** (LAB_NOTES §59, §61): on 2,318 words that were sung right, by voices the ears had never heard,
  7 false hints — one in 330 right words; and it tells about 47 in 100 of a *simulated* wrong vowel (v6.61's ears:
  the same 7, and 48 in 100). A real
  singer's real mistake has not been measured yet. It needs the hazzan's line, a pizmon line of 3 to 8 words
  and 3 to 16 seconds, and Whisper loaded on the server.
- **What it costs**: the first check of a hazzan line with `hint=1` takes about 3 seconds longer, once; after that
  a check takes what it took.
- **Five recordings the checker could not read** (found while testing; fixed in v6.6, nothing for the site to do):
  `318pizmon.mp3` (the main recording of 391.01), `ma neimu.mp3` (the main recording of 283), `halelu et.mp3` (350),
  `dm hekhali.mp3` (568) and `melekh sur olamim.mp3` (345). They are good mp3s; the server's decoder misread them
  (a temp file named `.bin`), so a check against them said "No hazzan recording to compare with". With v6.6 they
  work as any other. Of the 1,121 recordings looked at, these five were all.
- **The site's `nikud.json` is now read by the checker** (the Mac and the Space, hourly, like `lyrics.json`) once
  v6.6 is merged and running. It must stay line for line with `lyrics.json`: a line whose letters are not the plain
  line's simply gets no hint. Nothing else is asked of it. (Dec 20's note on the kamats katan, below, still holds.)

## v6.5.2 (Dec 11) — and v6.5.1 (approved Dec 11)

- **The site's copy of `embed.js` needs copying again** (loaded from jsDelivr `@main`, it updates by itself once
  merged). No new option, no new string; `Dikduk.version` says `6.52`. What a visitor notices: with two servers listed
  the Mac is used whenever it answers within 1.5 s; a double tap on Record (or on the voice card's) no longer leaves
  the microphone on and every later take undecodable; in strict mode a word strict newly marks ✕ keeps its notes and
  throat colours, and a "not sure" ע/ח is not counted against him where the hazzan's own is not clearly from the
  throat either; `data-strict` also takes `true` / `on` / `yes`, and the visitor's own last choice wins over it; the
  live follow-along asks less often on a long take.
- "Ask a hazzan" and "send it" show only where the server keeps them on its own disk (`/health` `storage.takes`
  `persistent`: the Mac; the Space as it is does not, so there they hide). Their question and contact go in a request
  header, out of the server's access log, to a server whose `/health` `caps` lists `meta_header` (v6.5.2); to an
  older one in the URL as before. The question's private token, when the embed looks for the answer, goes in a header
  too where `caps` lists `review_token_header` (the recording's link still carries it). Past the server's limits (too
  many questions waiting, too many from one network, several checks of one visitor waiting) the visitor gets the
  server's own message.
- It works with a v5.5, a v6.4 and a v6.5.2 server: nothing breaks in either order, and a page never asks the version number for these (only `caps`).
- Server only: v6.5.1 tries the Whisper ear's load again when it fails (the Mac ran a day without it, Dec 9–10);
  v6.5.2 closes the holes an audit found (uploads must be sound, caps on what anyone can make the server keep or do,
  a hazzan key of its own; README v6.5.2). Nothing for the site to do.

## v6.5 (merged Dec 10: David said merge)

Server only — **nothing for the site to do**, `embed.js` is still the file of v6.1, and there is no new string.
- **A question for the site, from David (Dec 10):** does the site have the pizmonim's words WITH nikud anywhere — a
  pointed copy of `lyrics.json`'s lines, or a source they were typed from? Nothing needs switching on; the checker's
  side wants to know whether it exists and where. (Why: see the next point and LAB_NOTES §53.)
  **Answered Dec 12** (the site's chat, through David): yes — `app/nikud.json` on the live site (gzip, 142 KB;
  `{"v":1,"s":{"<pizmon>":[lines]}}`), all 445 pizmonim and 9,492 lines, line for line with `lyrics.json`; the vowels
  are Dicta's Nakdan's (a machine), "checked against the Red Book" with no record of who or how much; the Red Book
  itself is scans. (Since v6.6 the checker's server reads the file, see above; on Dec 12 it did not.) Measured on the
  checker's side (LAB_NOTES §57): the letters are the plain words' in every line; the vowels agree with 292 lines
  pointed by hand on 93 words in 100; the Name is written יְיָ, which the checker's parser does not know as written. **Nothing for the site to do.**
  **Dec 20, for the site's chat to know (nothing to do):** the Nakdan's file marks no kamats katan — 866 of its
  40,642 words carry a plain kamats where "o" is said (כָּל 526 times; קָדְשׁוֹ, מָרְדְּכַי, חָכְמָה, צָהֳרַיִם …).
  Books print it so and the Words tab is right as it is. It matters only to code that turns the signs into SOUNDS
  (a transliteration, a search by sound, the checker): such code needs rules, and the checker's bench has them
  (`site_nikud_kk.py`, LAB_NOTES §58; the list of the 866 is kept with it). The bench's copy of the file is Dec 12's,
  from before builds 82 and 83 mended 14 words against the Red Book.
- **Sung pizmon lines show no vowel notes any more.** They compared the visitor's vowels with the hazzan's sung
  vowels, and counted for the first time they were wrong about three times in four (LAB_NOTES §52). The result on a
  line without nikud now has no `vowels` and carries `vowels_off: "sung"`; the embed then shows no vowel note and no
  "vowels were not checked" line there, as on any line with nothing to compare with. Tehillim lines are as before.
- **A pizmon line with no hazzan** (no timed recording for it): the checker used to tick 63 in 100 of the words that
  were sung there, now 79 (with a hazzan: 83). What it needs from the site is what it had: the line's words, the
  pizmon's id, and NO `nikud` on a sung line. In the result such a take has `wh: {size, g, lp}` (no `gh`, no `like`).
- **A line whose hazzan clip is another line** (the scan's list, above): the checker now notices by itself, sets the
  clip aside for that check and rates the take as a line with no hazzan. The result then has no `ref`, `fit` or
  `like` and carries `ref_doubt: {mean, n}` (what Whisper made of the clip under the line's words). The embed
  says that it could not hear the line in his recording. Since v6.62 the clips on the scan's list have no ▶ either (a
  visitor still heard the wrong clip until then) — fixing the line's times in `lyrics.json` is the cure, this is the
  bandage.
- **Tehillim (lines with nikud)**: a few more vowel mistakes are told — "eh" said where the page has "ah" or "ee", in
  a place where the checker's vowel ear had nothing. The notes look like any vowel note (`vowels_nikud`, with
  `src: "ph"` and no `m`); the embed needs no change.

## v6.4 (merged Dec 9: David said merge)

Server only — **nothing for the site to do**, `embed.js` is still the file of v6.1. On a sung pizmon line the
checker gets a fourth ear, OpenAI's Whisper (the "small" model, on the checker's own server — no recording leaves
it): asked how likely each of the line's words is given the visitor's sound. Of the words a second hazzan really
sang, 83 in 100 are ticked (v6.3: 71); a sung word called "missing": 3 in 677, as before. A word that was skipped
is ticked a little more often than before (4 of 62 against 1). It needs from the site what v6.3 needs: the hazzan's
recording and the line's times with every check of a pizmon line, and NO `nikud` on a sung line.
- New in the result, on sung lines: `wh: {size, g: [...], gh: [...], lp: [...], like: [{like, c, st}]}`, one entry
  per word — `g`: what the sound adds to the word (nats; a sung word about +2.5, a word that is not there about 0),
  `gh`: the same in the hazzan's own line, `like`: the word against the hazzan on Whisper's frames. The embed does
  not read it. `wh_err` when Whisper failed on a take (the check is then v6.3's).
- `/health` → `ears.whisper`: `{size: "small", ...}` once it is loaded (a minute or more after the server's start,
  the first time longer: it fetches 1 GB), `{size: null, why: ...}` while it is not, or when it is off. In v6.4 a
  load that failed stays failed until the server restarts (the Mac ran so for a day, Dec 9–10); from v6.5.1 the
  server tries again for half an hour (`tries`, `again`), and the watch workflow opens an issue when it gave up.

## v6.3 (merged Dec 9: David said merge)

Server only — **nothing for the site to do**, `embed.js` is the file of v6.1. On a sung pizmon line the checker now
also compares the visitor's sound with the hazzan's own sound, moment by moment, and uses it for the tick: of the
words a second hazzan really sang, 71 in 100 ticked (v6.2: 64, v6.0: 44); a sung word called "missing": 3 to 5 in
677. What it needs from the site is what it had: the hazzan's recording and the line's times (`ref`, `t0`, `t1`)
with every check of a pizmon line — the better those times, the better the check (see below). A line counts as sung
when it comes with a hazzan and WITHOUT nikud; a line sent with `nikud` is judged as read text, as before.
- New in the result: `like: [{like, c, st, t0, t1}]`, one per word — the word against the hazzan's own sound
  (0 to 1; `st`: how long the visitor took over the word against the hazzan; `t0`, `t1`: where the word is in the
  take by that comparison). The embed does not read it; the lab page's details show it.
- **For the site's data** (line numbers count from 0, as in `lyrics.json`): the checker found lines whose times are
  off by a line. Checked both ways, in second recordings: pizmon 153 lines 3 and 4 (they hold lines 4 and 5), 389
  line 0 (line 1), 148 line 1, 34 line 18, 438 line 1, 69 line 0; 220 line 12 holds two lines. Probable, in MAIN
  recordings — the ears find almost none of the line's words in the hazzan's own clip: 220 line 3, 260 lines 1 and
  5, 69 line 17, 20 line 4, and 45 line 2 (a singer who has that line's words sounds like the hazzan's clip of line
  1). On such a line a visitor heard, and was measured against, the wrong clip until v6.62. Only 32 pizmonim were looked at; a
  scan of the whole archive is possible (a job of some hours on the checker's machine).

## v6.2 (merged Dec 9 with v6.3)

Server only — **nothing for the site to do**, `embed.js` is the file of v6.1. On a sung pizmon line a few more of the
words that were sung get their tick (154 sung lines of the archive, a second hazzan against the main recording:
words ticked 59 → 63 in 100; red "missing" 5 of 686 words, as in v6.1). Read Tehillim as in v6.1. What to expect of
sung lines either way: the checker hears singing much less well than reading, so a sung line shows more grey
"couldn't hear" tiles than a read one — and almost never a false "missing" (LAB_NOTES §45).

## v6.1 (merged Dec 9: David said merge)

David, Nov 26: *"only tell me i didnt say a word if u know i didnt say it your wrong with that alot"*.

What a person sees: far fewer words of a correct reading left unticked (a hazzan through a phone: a take with such a
word 37 in 100 → 14 in 100); no yellow "not sure" at all; red "missing" only where the checker heard the words
around the word and not the word (a said word called missing: 37 → 3 in 17,855); a real skipped word told more
often than before. Sung pizmonim were only re-scored from October's stored numbers (ticked words 45% → 60%, red
9 → 0): expect grey rather than red on a sung line the checker hears poorly.

- **The site's copy of `embed.js` needs copying again.** What changed in it: a word the checker could not hear is no
  longer yellow "not sure" / "not sure it was there" — it is a **grey, dashed tile, "couldn't hear"**, with no line
  of its own under the words; the summary says it once ("6 of 7 words came through. I couldn't hear דשא clearly.").
  On a v6.1 server red reads **"missing"** ("missing: I heard the words around it, but not this one"); on an older
  server, which sends no numbers, red keeps its old wording ("not heard", "not heard where it belongs") — the embed
  does not claim more than the server knows. Two swapped words are labelled "out of order" instead of "not heard".
- **Strings, if the site gives the embed its own wording (Hebrew).** Gone (no longer read): `notSure`, `unsureOnly`,
  `wUnsure`, `labelUnsure` — so the old "not sure it was there" cannot come back through a translation. New:
  `labelDim` ("couldn't hear"), `dim` (". I couldn't hear clearly: {uns}"), `dimOnly` ("{n} of {N} words came through.
  I couldn't hear {uns} clearly."), `dimMany` (the same with "try again with the phone closer to your mouth", when
  more than half the words were not heard), `fewDim` (" I couldn't hear {uns} clearly."), `someCame` ("{n} of {N}
  words came through"), `outOfOrder` (". Out of order: {sw}"), `labelSwapped` ("out of order"), and the three a
  v6.1 server's red uses: `labelGone` ("missing"), `wGone` ("missing: I heard the words around it, but not this
  one"), `someGone` ("{n} of {N} words came through. Missing: {off}"). Unchanged, and still used for an older
  server's red: `labelOff`, `wOff`, `someOff`.
- Styling: the grey tile uses `--dk-mute` (border, dashed, and its small label); nothing new to set.
- The score line: a word the checker could not hear is left out of the words part (it used to count as half a
  word), and "how sure" falls by the share of words not heard.
- **It needs a v6.1 server for the new marks themselves** (each word comes with two numbers, `said` and `gone`: how
  sure the server is that the word was there, how sure that it was not — given only where the rest of the line was
  heard as this line): a word keeps the tick v6.0 gave it and gets one wherever the server is sure it was said
  (`said ≥ .5`); red only where the server is sure it was missing (`gone ≥ .9`). A v6.1 embed on an
  older server shows that server's marks with the new words and the grey tile; an older embed on a v6.1 server shows
  v6.0's marks with its old words ("not sure") — nothing breaks in either order, but the old words are the thing
  David wants gone, so copy the embed.
- The marks' names in `onResult(result, …)` are unchanged (`ok` / `unsure` / `off`); `unsure` now means "could not
  hear", never "may have been skipped".

## v6.0 (merged Nov 26)
- **The site's copy of `embed.js` needs copying again.** Its rule object gained two numbers (`vp`, `vpu`), a small
  function (`noteShown`) and a second hint line; three new strings if the site gives the embed its own wording
  (Hebrew): `unclearVowels` ("Your vowels were not checked this time: the recording was not clear enough for that. Try
  again with the phone close to your mouth."), `partVowels` ("…were only partly checked this time…") and `noisyPart`
  (the noise line, saying "only partly checked").
- What a person sees on a pointed line (Tehillim): fewer wrong vowel notes on a clear take; on a take that is not
  clear overall — most phone takes in a noisy room — the vowel mistakes that two different ears both heard are now
  shown, with the line "only partly checked"; before, such a take showed nothing about vowels and did not say so.
  Pizmonim (no nikud): the notes as before, plus the line "not checked" when they were not.
- It needs a v6.0 server for the new notes (each vowel note comes with a number, `p`). A v6.0 embed on an older
  server, or an older embed on a v6.0 server, behaves as v5.9 — nothing breaks in either order.
- Tehillim only: the Name pointed for "Elohim" (אֲדֹנָי יֱהֹוִה, eight pesukim) is now heard as "Elohim"; before, a
  correct reader got "not sure" on it and a wrong vowel note. Server only.
- The red / "not sure" marks on the words are exactly as before (apart from that Name).

## v5.8 (merged Nov 9)

Server only: two vowel-note rules (a kamats katan said "a" accepted in some words; fewer "eh" notes on unstressed
vowels). `embed.js` is the same file as v5.7 — nothing to copy for this one.

## v5.7 (merged Nov 8)
- Server and embed: on a take of a pointed line (Tehillim, any line with nikud) recorded on a phone in a room, the
  vowels are checked again. A take the checker hears fairly well, whose line the recording follows closely, now gets
  its vowel notes; before, a third to a half of a good reader's phone takes got none. Pizmonim (no nikud): as before.
  The red / "not sure" marks are exactly as before.
- Server and embed: when background noise is why a take got no vowel check (or its words were hard to make out),
  the result says so in one line under the summary: "There is background noise in this recording… Try a quieter
  spot, with the phone close to your mouth." Two new strings in the embed, `noisyVowels` and `noisyWords`, if the
  site gives the embed its own wording (Hebrew).
- **The site's copy of `embed.js` needs copying again** (its rule object gained three numbers, and the hint line).
- The lab page only (not the embed): "Learn my voice", a student's own vowel ear made from his first 30 clear takes.
  Nothing on the site uses it.
