/* Dikduk checker — drop-in for a site page.
   <div id="dikduk"></div>
   <script src="embed.js"></script>
   <script>Dikduk.mount(document.getElementById('dikduk'), {api:'https://davidsitt-pizmonim-dikduk.hf.space', pz:'200', line:3});</script>
   or simply <div data-dikduk data-api="https://…hf.space" data-pz="200" data-line="3"></div> and the script mounts it.
   Options: api (the checker server — or several, an array or a space-separated string: the first one is used when its
   /health answers within 1.5 s (another one only after that, or once the first has failed), so a fast home server can come first and the Space second as the fallback; if a check cannot reach
   the chosen one, the others are asked once more), pz | th (pizmon id | Tehillim perek), line (1-based), rec (hazzan recording file),
   lyrics (the site's lyrics object or a URL — saves a fetch), archive (base URL of the archive mp3s), follow (true: words light up while recording, even on a slow server; false: never; default: on a fast server),
   notes ('words' | 'letters' | 'all': which notes show at first), strict (1/true/on/yes: start with the
   strict check on — data-strict="1"; the person can switch it under the result, and their own last choice wins over this), hint (v6.9; false or data-hint="0": no vowel hint on sung lines; default: one, when there is one), whole (v7.1; 1/true or data-whole="1": a pizmon opens on "sing the whole pizmon", not on its lines; the button for it is there in any case, on a server that can follow one),
   onWhole(result, {pid, rec}) (what was sung of a whole pizmon: the server's /sing), letters (where the "practice ע ›" links
   go: a URL — default the server's /letters page — or false for no links; data-letters), onResult(result, {pid, line, rec, strict}).
   Styling: everything is under .dk; colours and fonts are CSS variables on the container (--dk-bg, --dk-panel, --dk-line,
   --dk-fg, --dk-mute, --dk-accent, --dk-good, --dk-warn, --dk-bad, --dk-ink, --dk-he, --dk-ui); the site's own fonts are
   inherited unless --dk-he / --dk-ui are set. Browser storage (this browser only): the strict and notes switches (dk.strict, dk.notes),
   the voice card (dk.vc), the tries per line (dk.hist.*) and the questions sent to a hazzan (dk.reviews: id + token).
   v5 also adds: hide a note and, with a yes, send the take (POST /feedback); "Ask a hazzan" (POST /review, answered on
   the server's /hazzan page; both offered only by a server that keeps its takes on its own disk: /health storage.takes 'persistent'); "The hazzan, then you"; the voice card (Tehillim 23:1-2 read once: /check with vc=…). The same checker as the Space's /try page. */
(function () {
'use strict';
const CSS = `
.dk{--bg:var(--dk-bg,#2A1317);--panel:var(--dk-panel,#3A1C22);--line:var(--dk-line,#5A3038);--fg:var(--dk-fg,#F3E6CF);--mute:var(--dk-mute,#C9AE96);--gold:var(--dk-accent,#D8B060);--good:var(--dk-good,#9BD3A0);--warn:var(--dk-warn,#F2C230);--bad:var(--dk-bad,#EF7B6E);--ink:var(--dk-ink,#2A1317);--he:var(--dk-he,inherit);--ui:var(--dk-ui,inherit);
 color:var(--fg);font-family:var(--ui);font-size:16px;line-height:1.45;display:flex;flex-direction:column;gap:12px;max-width:560px;box-sizing:border-box}
.dk *{box-sizing:border-box}
.dk .dk-top{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.dk .dk-lede{margin:0;color:var(--mute);font-size:14px;max-width:34ch}
.dk .dk-pill{flex:none;font-size:12px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);color:var(--mute);white-space:nowrap}
.dk .dk-pill.ok{border-color:var(--good);color:var(--good)}.dk .dk-pill.bad{border-color:var(--bad);color:var(--bad)}.dk .dk-pill.wait{border-color:var(--warn);color:var(--warn)}
.dk .dk-err{color:var(--bad);font-size:14px;margin:0;padding:10px 12px;border:1px solid var(--bad);border-radius:10px}.dk .dk-err:empty{display:none}
.dk .dk-step{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px}
.dk [hidden]{display:none!important}
.dk h3{font:600 19px/1.25 var(--ui);margin:0 0 12px;display:flex;align-items:center;gap:10px;color:var(--fg)}
.dk h4{font:500 14px/1.3 var(--ui);color:var(--mute);margin:14px 0 6px}
.dk .dk-n{flex:none;width:26px;height:26px;border-radius:50%;background:var(--gold);color:var(--ink);font:700 14px/26px var(--ui);text-align:center}
.dk .dk-sum{display:flex;align-items:center;gap:10px;font-size:15px;color:var(--mute)}
.dk .dk-sum .dk-n{background:transparent;color:var(--gold);border:1px solid var(--gold);line-height:24px}
.dk .dk-sum .dk-txt{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--fg)}
.dk .dk-he{font-family:var(--he);direction:rtl;unicode-bidi:isolate}
.dk .dk-link{font:500 14px var(--ui);color:var(--gold);background:none;border:0;padding:4px 2px;cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.dk .dk-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.dk .dk-hint{font-size:13px;color:var(--mute);margin:8px 0 0}
.dk input[type=text],.dk select{font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:11px 12px;min-width:0;min-height:46px}
.dk .dk-seg{display:flex;border:1px solid var(--line);border-radius:999px;padding:3px;margin-bottom:10px}
.dk .dk-seg button{flex:1;font:500 15px var(--ui);color:var(--mute);background:transparent;border:0;border-radius:999px;padding:9px 10px;cursor:pointer}
.dk .dk-seg button.on{background:var(--gold);color:var(--ink);font-weight:700}
.dk .dk-btn{font:500 15px var(--ui);color:var(--fg);background:transparent;border:1px solid var(--line);border-radius:999px;padding:10px 16px;min-height:44px;cursor:pointer}
.dk .dk-btn:hover{border-color:var(--gold)}.dk .dk-btn:focus-visible,.dk .dk-ln:focus-visible,.dk .dk-w:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
.dk .dk-btn.gold{background:var(--gold);color:var(--ink);border-color:var(--gold);font-weight:700}
.dk .dk-btn.rec{background:var(--bad);color:#fff;border-color:var(--bad);font-weight:700;font-size:17px;min-height:54px}
.dk .dk-btn.wide{width:100%;display:block;margin-top:10px}
.dk .dk-btn:disabled{opacity:.45;cursor:default}
.dk .dk-chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.dk .dk-chips:empty{display:none}
.dk .dk-chips .dk-btn{padding:7px 12px;min-height:0;font-size:14px}
.dk .dk-lines{display:flex;flex-direction:column;gap:6px}
.dk .dk-lnrow{display:flex;gap:8px;align-items:stretch}
.dk .dk-ln{flex:1;min-width:0;text-align:right;font-family:var(--he);font-size:21px;line-height:1.3;padding:9px 12px;border-radius:10px;border:1px solid var(--line);background:transparent;color:var(--fg);cursor:pointer;direction:rtl}
.dk .dk-ln.on{border-color:var(--gold);box-shadow:inset 0 0 0 1px var(--gold)}
.dk .dk-hear{flex:none;width:44px;border-radius:10px;border:1px solid var(--line);background:transparent;color:var(--gold);font-size:16px;cursor:pointer}
.dk .dk-hear:disabled{opacity:.3}
.dk .dk-ptitle{margin:0 0 10px;font-size:14px;color:var(--mute)}.dk .dk-ptitle .dk-he{font-size:17px;color:var(--fg)}
.dk .dk-hero{margin:4px 0 12px;font-family:var(--he);font-size:30px;line-height:1.35;direction:rtl;text-align:right;font-weight:500}
.dk .dk-sv{color:var(--warn);text-decoration:underline dotted;text-underline-offset:5px}
.dk .dk-th{color:var(--gold)}.dk .dk-th.good{color:var(--good)}.dk .dk-th.bad{color:var(--bad)}.dk .dk-th.warn{color:var(--warn)}
.dk .dk-took{font-size:14px;color:var(--mute);margin:12px 0 8px}
.dk .dk-busy{margin:10px 0 0;font-size:14px;color:var(--mute);display:flex;align-items:center;gap:8px}
.dk .dk-spin{display:inline-block;width:14px;height:14px;border:2px solid var(--line);border-top-color:var(--gold);border-radius:50%;animation:dksp .8s linear infinite;flex:none}
@keyframes dksp{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion: reduce){.dk .dk-spin{animation:none}}
.dk .dk-say{font-size:17px;line-height:1.4;margin:0 0 12px}.dk .dk-score{display:inline-block;font-size:14px;font-weight:600;margin:-4px 0 12px;padding:4px 12px;border-radius:999px;border:1px solid var(--line);color:var(--fg)}.dk .dk-say.ok{color:var(--good)}.dk .dk-say.bad{color:var(--bad)}.dk .dk-say.warn{color:var(--warn)}.dk .dk-say.dim{color:var(--fg)}.dk .dk-say .dk-he{font-size:20px}
.dk .dk-words{display:flex;flex-wrap:wrap;gap:8px;direction:rtl;justify-content:flex-start}
.dk .dk-w{display:flex;flex-direction:column;align-items:center;gap:2px;min-width:68px;padding:8px 10px 6px;border-radius:12px;border:2px solid var(--line);background:transparent;color:var(--fg);cursor:pointer;font-family:var(--he);font-size:26px;line-height:1.15}
.dk .dk-w b{font-weight:500}
.dk .dk-w.ok{border-color:var(--good)}.dk .dk-w.unsure{border-color:var(--mute);border-style:dashed}.dk .dk-w.off{border-color:var(--bad)}.dk .dk-w.sel{box-shadow:0 0 0 3px var(--gold)}
.dk .dk-w small{font-family:var(--ui);font-size:12px;color:var(--mute);direction:ltr;min-height:1em}
.dk .dk-vhint{margin:12px 0 0;padding:10px 12px;border-left:3px solid var(--warn);background:rgba(127,127,127,.08);border-radius:0 8px 8px 0;font-size:15px;line-height:1.5}.dk .dk-vhint button{font:inherit;color:inherit;background:none;border:0;padding:0;text-decoration:underline;cursor:pointer}.dk .dk-vhint small{display:block;opacity:.75;margin-top:2px}
.dk .dk-w.off small{color:var(--bad)}.dk .dk-w.unsure small{color:var(--mute)}.dk .dk-w.ok small{color:var(--good)}
.dk .dk-notes{margin:12px 0 0;padding:0 0 0 18px;font-size:15px;line-height:1.5}.dk .dk-notes:empty{display:none}.dk .dk-notes li{margin:4px 0}.dk .dk-notes .dk-he{font-size:18px}
.dk .dk-tr{border-top:1px solid var(--line);padding:8px 0;display:flex;flex-direction:column;gap:2px;font-size:14px}
.dk .dk-tr>div{display:flex;gap:8px;flex-wrap:wrap;align-items:baseline}.dk .dk-tr .dk-lt{font-family:var(--he);font-size:24px;color:var(--gold)}
.dk .dk-tr .dk-k{color:var(--mute);flex:none;min-width:84px}.dk .dk-tr .good{color:var(--good)}.dk .dk-tr .bad{color:var(--bad)}.dk .dk-tr .warn{color:var(--warn)}
.dk .dk-sub{border-top:1px solid var(--line);margin-top:12px;padding-top:12px}
.dk .dk-prac{color:var(--gold);font-size:14px;white-space:nowrap;text-decoration:none;border-bottom:1px solid currentColor}
.dk .dk-fw{transition:color .25s}.dk .dk-fw.on{color:var(--gold)}
.dk .dk-opts{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;font-size:14px;color:var(--mute);margin:-6px 0 12px}.dk .dk-opts .dk-strict{margin:0}
.dk .dk-x{border:0;background:transparent;color:var(--mute);font-size:18px;line-height:1;padding:0 4px;margin-left:6px;cursor:pointer;vertical-align:middle}.dk .dk-x:hover{color:var(--bad)}
.dk .dk-share,.dk .dk-ask,.dk .dk-qs{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-top:12px}.dk .dk-share p,.dk .dk-qs p{margin:0 0 8px}
.dk .dk-ask{border:0;padding:0}.dk textarea{font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:10px 12px;width:100%;box-sizing:border-box;margin:8px 0}
.dk .dk-ask input[type=text]{width:100%;box-sizing:border-box;margin:0 0 8px}.dk .dk-qs h4{margin:0 0 6px}.dk .dk-q{border-top:1px solid var(--line);padding:8px 0 4px}.dk .dk-q:first-of-type{border-top:0}
.dk .dk-q .dk-ans{white-space:pre-wrap;margin:6px 0}.dk .dk-new{color:var(--gold);font-weight:700}
.dk [data-r=noisy],.dk [data-r=edge],.dk [data-r=vlost]{margin:2px 0 14px}
.dk .dk-strict{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--mute,inherit);margin:-4px 0 12px;cursor:pointer}.dk .dk-strict input{width:18px;height:18px;accent-color:var(--gold);margin:0}
.dk .dk-swtext{font-family:var(--he);direction:rtl;text-align:right;font-size:24px;line-height:1.55}.dk .dk-swtext p{margin:0 0 6px}
.dk .dk-swbar{position:sticky;bottom:0;background:var(--panel);padding:2px 0 8px;margin-top:4px}
.dk .dk-wl{border-top:1px solid var(--line);padding:10px 0 8px}.dk .dk-wl.wait .dk-ww{opacity:.5}.dk .dk-wl.by .dk-ww{opacity:.6}
.dk .dk-wh{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:center;font-size:13px;color:var(--mute)}.dk .dk-wh .dk-link{font-size:13px;text-decoration:none;padding:6px 0}
.dk .dk-ww{font-family:var(--he);direction:rtl;text-align:right;font-size:25px;line-height:1.7;margin:0}
.dk .dk-wd{font:inherit;color:inherit;background:none;border:0;border-radius:6px;padding:0 3px;margin:0;cursor:pointer}.dk .dk-wd:focus-visible{outline:2px solid var(--gold)}.dk .dk-wd.sel{box-shadow:0 0 0 2px var(--gold)}
.dk .dk-wd.off{color:var(--bad);text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:7px}.dk .dk-wd.not{opacity:.45}.dk .dk-wd.unsure{color:var(--mute);text-decoration:underline dotted;text-underline-offset:7px}
.dk .dk-wl .dk-wn{font-size:14px;margin:2px 0 0}.dk .dk-wl .dk-wn .dk-he{font-size:17px}.dk .dk-wn.bad{color:var(--bad)}.dk .dk-key{font-size:13px;color:var(--mute);margin:-4px 0 10px}
.dk .dk-after{display:flex;gap:8px;margin-top:14px}.dk .dk-after .dk-btn{flex:1;margin-top:0}
`;
const T = {   /* every piece of text, so a site can translate or reword (Dikduk.strings) */
 lede: 'Pick a line, hear the hazzan, sing it, and see word by word how it went.', ready: 'Ready', waking: 'Waking the server…', down: 'Server not reachable',
 downMsg: 'The server did not answer. It may be waking up — try again in a minute.', s1: 'What will you sing?', pz: 'A pizmon', th: 'Tehillim',
 pzPh: 'Pizmon number, e.g. 200', thPh: 'Perek number, e.g. 23', open: 'Open', pzHint: 'You can also type a few words of the pizmon.',
 thHint: 'Perakim with Rabbi Alouf’s recording to compare with: {list}. Other perakim are checked against the nikud only.', change: 'Change',
 s2: 'Pick a line', hearHint: '▶ plays the hazzan’s recording of that line.', comparedWith: 'Compared with', main: '(main)',
 noTh: 'Rabbi Alouf’s recording of this perek is not on the server, so there is no hazzan to hear; the words and vowels are checked against the nikud.',
 noRec: 'No synced recording of this pizmon: the words are checked on their own.', comparedOne: 'Compared with the recording {rec}.',
 s3: 'Sing it', hearLine: '▶ Hear the hazzan sing it', record: '● Record', stop: '■ Stop', recNote: 'Sing or read the line, then tap Stop.',
 wait: 'Wait…', opening: 'Opening the microphone…', recording: 'Sing now. Tap Stop when you are done.', noTime: 'There is no hazzan recording for this line, so the check looks at your words on their own.',
 noMic: 'Recording inside this page is not allowed here: record with Voice Memos, then upload the file.', micErr: 'The microphone could not be used: ',
 recorded: 'Recorded', loaded: 'Loaded', play: '▶ Play it back', again: 'Record again', check: 'Check my singing', upload: 'Upload a recording instead',
 yourRec: 'Your recording', sending: 'sending your recording', working: 'working', ahead: ' ahead of you', failed: 'The check did not go through: ',
 lost: 'the server lost the check (it may have restarted) — check again', tooLong: 'the server took more than 7 minutes',
 s4: 'How it went', tap: 'Tap a word to hear the hazzan sing it, then you.', throatH: 'Throat letters ע and ח', you: 'you', hazzan: 'the hazzan',
 singAgain: 'Sing it again', otherLine: 'Another line', noPz: 'No pizmon {id} here.', noPerek: 'No perek {n} here.', typeSth: 'Type a number, or a few Hebrew words.',
 notFound: 'No pizmon with those words.', notLoaded: 'The words have not loaded yet — wait a moment and tap Open again.', lyricsErr: 'Could not load the words from the server.',
 allOkRef: 'Every word came through as the hazzan sings it.', allOk: 'Every word came through.', noRef: 'No hazzan recording to compare with, so only your own consonants were checked.',
 someOff: '{n} of {N} words came through. Not heard: {off}', someGone: '{n} of {N} words came through. Missing: {off}', someCame: '{n} of {N} words came through', outOfOrder: '. Out of order: {sw}', dim: '. I couldn’t hear clearly: {uns}', dimOnly: '{n} of {N} words came through. I couldn’t hear {uns} clearly.',
 dimMany: '{n} of {N} words came through. I couldn’t hear {uns} clearly: try again with the phone closer to your mouth.', few: 'The words are there, with a few things to hear.', fewDim: ' I couldn’t hear {uns} clearly.',
 wOff: 'not heard where it belongs', wGone: 'missing: I heard the words around it, but not this one', notHeard: ' not heard', ayinAlef: 'the ע was said like alef', hetPlain: 'the ח was not from the throat',
 tavSamekh: 'the ת sounded like a samekh', vowHaz: 'you sang {you} where the hazzan sings {ref}', vowNik: 'you sang {you} where the nikud says {ref}',
 thThroat: 'from the throat ✓', thAlef: 'said like alef ✕', thPlain: 'not from the throat ✕', thUnsure: 'not sure', labelOk: '✓', labelDim: 'couldn’t hear', labelOff: 'not heard', labelGone: 'missing', labelSwapped: 'out of order',
 lineN: 'Line {k}', pizmonN: 'Pizmon {id}', tehillimN: 'Tehillim {n}', swapped: '{a} and {b} seem swapped',
 wrongLine: 'This does not sound like this line. Check that you picked the right line, then try again.',
 cantHear: 'I could not make out the words of this line in the recording. Check that it is the right line, then try again a little closer to the phone, without music in the background.',
 strictL: 'Strict check: only what is clearly right counts', labelUnclear: 'not clear', wUnclear: 'not clearly right',
 someOffStrict: '{n} of {N} words came through clearly. Not clearly right: {off}', ayinUnclear: 'the ע was not clearly from the throat', hetUnclear: 'the ח was not clearly from the throat', thUnclear: 'not clearly ✕',
 strictUnclear: 'This take is not clear enough for a strict check. Record again in a quiet room, phone close to your mouth — or turn the strict check off.',
 noisyVowels: 'There is background noise in this recording, so your vowels were not checked this time. Try a quieter spot, with the phone close to your mouth.',
 noisyWords: 'There is background noise in this recording. Try a quieter spot, with the phone close to your mouth.',
 unclearVowels: 'Your vowels were not checked this time: the recording was not clear enough for that. Try again with the phone close to your mouth.',
 partVowels: 'Your vowels were only partly checked this time: the recording was not clear enough for that. Try again with the phone close to your mouth.',
 noisyPart: 'There is background noise in this recording, so your vowels were only partly checked this time. Try a quieter spot, with the phone close to your mouth.',
 whole: 'Sing the whole pizmon', wholeNo: 'this server cannot follow a whole pizmon. Pick a line instead', swT: 'Sing it all the way through', swHint: 'Sing it from the beginning, or as much of it as you know (up to {m} minutes). I follow you line by line and check every word.', swRec: 'Sing now, from the words above. Tap Stop when you are done.',
 swNote: 'Phone close to your mouth, no music behind you.', swSend: 'sending your recording', swFound: 'I found {n} lines. Checking them one by one…', swDone: '{ok} of {N} words came through, in the {n} lines you sang.', swDone1: '{ok} of {N} words came through, in the line you sang.', swOff: 'Missing: {n}.', swDim: 'I couldn’t hear {n} clearly.',
 swNone: 'I could not follow any line of this pizmon in that recording. Check that it is the right pizmon, then try again, a little closer to the phone and without music.', swKey: 'Red: missing. Grey: I couldn’t hear it clearly. Tap a word to hear the hazzan sing it, then you.', swLost: 'I could not follow you here', swBegun: 'begun, then started again', swEnd: 'the end of it, once more', swPartEnd: 'I heard only the end of this line.', swPartStart: 'I heard only the beginning of this line.',
 swBad: 'I couldn’t make out the words of this line clearly.', swErr: 'This line could not be checked.', swMiss: 'Missing: {off}', swYou: '▶ you', swHim: '▶ the hazzan', swOne: 'Practice ›', swOneL: 'Practice line {k} by itself', swLede: 'Sing a pizmon from beginning to end, and see word by word how it went.', swAgain: 'Sing it again', swLines: 'One line at a time', swUnheard: 'Lines I did not find between the ones you sang: {list}. If you did sing them, I lost them.', swPart: 'Lines I can’t follow yet (their words are not here with vowels): {n}.',
 vhint: 'One vowel to listen for in {w}: the hazzan sings “{h}” there, and yours sounded more like “{y}”.', vhintPlay: 'Hear him, then you', vhintSoft: 'A hint, not a mark: listen and judge for yourself.',
 cutStart: 'The recording starts in the middle of your singing, so its beginning may be cut off. Tap Record, wait for “Sing now”, then sing.',
 cutEnd: 'The recording stops in the middle of your singing, so its end may be cut off. Finish the last word, then tap Stop.',
 cutBoth: 'The recording starts and stops in the middle of your singing, so its first and last words may be cut off. Wait for “Sing now” before you sing, and tap Stop only after the last word.',
 practice: 'practice {c} ›', shvaNa: 'say a short “e” after the {c} (shva na)', shvaNah: 'no vowel after the {c} — its shva is silent (shva nah)',
 shvaWhy: {start: 'a shva at the start of a word is said', second: 'the second of two shvas in a row is said', twin: 'a shva under the first of two identical letters is said',
  dagesh: 'a shva under a doubled letter (dagesh) is said', short: 'after a short vowel the shva closes the syllable', first: 'the first of two shvas in a row is silent',
  final: 'a shva at the end of a word is silent', hazzan: 'listen to the hazzan here'},
 notesL: 'Notes on:', notesLetters: 'letters ע ח ת', notesVowels: 'vowels & shva', histL: 'Your tries on this line: ', bothLine: '▶ The hazzan, then you', scoreLine: 'Score {s}/100 · how sure: {sure}%',
 dismiss: 'Not my mistake — hide this note', shareQ: 'Help fix the checker: send this recording, with the note you hid?', shareYes: 'Send it', shareNo: 'No thanks',
 shareDone: 'Sent — thank you. It goes into the next round of training.', shareFail: 'Could not send it: ',
 askBtn: 'Ask a hazzan to listen', askNote: 'What should he listen for? (optional)', askContact: 'Your name or email, so he can reach you (optional)', askSend: 'Send', askCancel: 'Cancel',
 askSent: 'Sent. His answer will show here, at the top of the checker.', askFail: 'Could not send it: ', askMine: 'Your questions to a hazzan', askWaiting: 'waiting for an answer',
 askAnswered: 'answered', askGone: 'no longer on the server', askPlay: '▶ your recording',
 vcLink: 'Tune the checker to your voice (1 minute)', vcOn: 'tuned to your voice ✓', vcForget: 'forget it', vcTitle: 'Tune to your voice',
 vcIntro: 'Read these two pesukim carefully, at your normal pace, then tap Stop. The checker learns which vowels it mishears in your voice and stops flagging those — never a real mistake, like “a” for a kamatz katan.',
 vcBusy: 'listening', vcDone: 'Tuned. For your voice the checker will no longer flag: {pairs}.', vcNothing: 'Done: the checker hears your vowels well — there was nothing to tune.',
 vcUnclear: 'Not clear enough to tune from. Try again a little closer to the phone, in a quiet room.', vcNoText: 'Tuning needs Tehillim 23 from the server.', vcClose: 'Close',
 vcPair: {'U>O': '“oo” heard as “oh”', 'O>U': '“oh” heard as “oo”', 'E>I': '“eh” heard as “ee”', 'I>E': '“ee” heard as “eh”'},
 noSpeech: 'I did not hear any singing in this recording. Check that the microphone picked you up (hold the phone closer), then record again.'};
const fmt = (s, o) => s.replace(/\{(\w+)\}/g, (m, k) => o[k] != null ? o[k] : m);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const he = w => `<span class="dk-he" lang="he">${esc(w)}</span>`;
const NIK = /[֑-ׇ]/g, FIN = {'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ'};
const heL = w => String(w || '').replace(NIK, '').replace(/[ךםןףץ]/g, c => FIN[c]).replace(/[^א-ת]/g, '');
const heWords = t => String(t || '').replace(/[־\-]/g, ' ').split(/[\s,.;:!?"'״׳()\[\]{}|/\\]+/).filter(w => heL(w));
const PHR = {"md cd08 15.mp3": [[0.35, 6.9, 0], [7.4, 14, 1], [20.75, 27.7, 2], [28.1, 34.35, 3], [41.4, 50.25, 4], [50.5, 55.25, 5], [55.7, 61.35, 6], [61.85, 66.5, 7]]};
const TH_AUDIO = [1, 23, 117, 121, 130, 133, 134, 150];
let cssDone = false;
function ensureCss() { if (cssDone) return; cssDone = true; const st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st); }

const HTML = `
<div class="dk-top"><p class="dk-lede"></p><span class="dk-pill wait" data-r="srv"></span></div>
<p class="dk-err" data-r="err"></p>
<div class="dk-qs" data-r="qs" hidden></div>
<section class="dk-step" data-r="s1">
 <div class="dk-sum" hidden><span class="dk-n">1</span><span class="dk-txt" data-r="s1sum"></span><button class="dk-link" type="button" data-change="s1"></button></div>
 <div class="dk-body">
  <h3><span class="dk-n">1</span><span data-t="s1"></span></h3>
  <div class="dk-seg" role="group"><button class="on" type="button" data-r="kindPz"></button><button type="button" data-r="kindTh"></button></div>
  <div class="dk-row"><input type="text" data-r="pid" style="flex:1" autocomplete="off"><button class="dk-btn gold" type="button" data-r="go"></button></div>
  <p class="dk-hint" data-r="pidHint"></p>
  <div class="dk-chips" data-r="hits"></div>
 </div>
</section>
<section class="dk-step" data-r="s2" hidden>
 <div class="dk-sum" hidden><span class="dk-n">2</span><span class="dk-txt" data-r="s2sum"></span><button class="dk-link" type="button" data-change="s2"></button></div>
 <div class="dk-body">
  <h3><span class="dk-n">2</span><span data-t="s2"></span></h3>
  <p class="dk-ptitle" data-r="ptitle"></p>
  <div class="dk-row" data-r="recs" style="margin-bottom:10px"></div>
  <button class="dk-btn wide" type="button" data-r="whole" style="margin:0 0 10px" hidden></button>
  <div class="dk-lines" data-r="lines"></div>
  <p class="dk-hint" data-t="hearHint"></p>
 </div>
</section>
<section class="dk-step" data-r="s3" hidden>
 <div class="dk-sum" hidden><span class="dk-n">3</span><span class="dk-txt" data-t="yourRec"></span><button class="dk-link" type="button" data-change="s3" data-t="again"></button></div>
 <div class="dk-body">
  <h3><span class="dk-n">3</span><span data-t="s3"></span></h3>
  <p class="dk-hero" data-r="lineWords"></p>
  <button class="dk-btn wide" type="button" data-r="hearLine"></button>
  <button class="dk-btn wide rec" type="button" data-r="recBtn"></button>
  <p class="dk-hint" data-r="recNote"></p>
  <div data-r="takeRow" hidden>
   <p class="dk-took" data-r="took"></p>
   <div class="dk-row"><button class="dk-btn" type="button" data-r="playTake"></button><button class="dk-btn" type="button" data-r="again"></button></div>
   <button class="dk-btn wide gold" type="button" data-r="check"></button>
   <p class="dk-busy" data-r="busy" hidden></p>
  </div>
  <p class="dk-hint"><label class="dk-link" data-r="fileLab"></label><input type="file" data-r="file" accept="audio/*,video/*" hidden></p>
  <p class="dk-hint" data-r="vcRow"><button class="dk-link" type="button" data-r="vcOpen"></button><span data-r="vcState"></span></p>
 </div>
</section>
<section class="dk-step" data-r="s4" hidden>
 <div class="dk-body">
  <h3><span class="dk-n">4</span><span data-t="s4"></span></h3>
  <p class="dk-say" data-r="say"></p>
  <p class="dk-hint" data-r="noisy" hidden></p>
  <p class="dk-hint" data-r="edge" hidden></p>
  <p class="dk-hint" data-r="vlost" hidden></p>
  <p class="dk-score" data-r="score" hidden></p>
  <label class="dk-strict"><input type="checkbox" data-r="strict"><span data-t="strictL"></span></label>
  <div class="dk-opts"><span data-t="notesL"></span><label class="dk-strict"><input type="checkbox" data-r="nLet"><span data-t="notesLetters"></span></label><label class="dk-strict"><input type="checkbox" data-r="nVow"><span data-t="notesVowels"></span></label></div>
  <div class="dk-words" data-r="res"></div>
  <p class="dk-hint" data-t="tap"></p>
  <button class="dk-btn" type="button" data-r="bothLine" hidden></button>
  <ul class="dk-notes" data-r="notes"></ul>
  <p class="dk-vhint" data-r="vhint" hidden></p>
  <div class="dk-share" data-r="share" hidden><p data-r="shareP"></p><div class="dk-row" data-r="shareRow"><button class="dk-btn gold" type="button" data-r="shareYes"></button><button class="dk-btn" type="button" data-r="shareNo"></button></div></div>
  <p class="dk-hint" data-r="hist"></p>
  <div class="dk-sub" data-r="thP" hidden><h4 style="margin-top:0" data-t="throatH"></h4><div data-r="th"></div></div>
  <div class="dk-ask"><button class="dk-btn wide" type="button" data-r="askBtn"></button>
   <div data-r="askForm" hidden><textarea data-r="askNote" rows="2"></textarea><input type="text" data-r="askContact" autocomplete="off"><div class="dk-row"><button class="dk-btn gold" type="button" data-r="askSend"></button><button class="dk-btn" type="button" data-r="askCancel"></button></div></div>
   <p class="dk-hint" data-r="askMsg"></p></div>
  <div class="dk-after"><button class="dk-btn gold" type="button" data-r="againLine"></button><button class="dk-btn" type="button" data-r="otherLine"></button></div>
 </div>
</section>
<section class="dk-step" data-r="sw" hidden>
 <div class="dk-body">
  <h3><span class="dk-n">3</span><span data-t="swT"></span></h3>
  <div data-r="swSing">
   <p class="dk-hint" data-r="swHint" style="margin:-4px 0 12px"></p>
   <div class="dk-swtext" data-r="swText" lang="he"></div>
   <div class="dk-swbar"><button class="dk-btn wide rec" type="button" data-r="swRec"></button><p class="dk-hint" data-r="swNote"></p></div>
   <p class="dk-hint"><label class="dk-link" data-r="swFileLab"></label><input type="file" data-r="swFile" accept="audio/*,video/*" hidden></p>
  </div>
  <p class="dk-say" data-r="swSay" hidden></p>
  <p class="dk-busy" data-r="swBusy" style="margin:0 0 12px" hidden></p>
  <p class="dk-key" data-r="swKey" data-t="swKey" hidden></p>
  <div data-r="swOut"></div>
  <div class="dk-after"><button class="dk-btn gold" type="button" data-r="swAgain" hidden></button><button class="dk-btn" type="button" data-r="swLines"></button></div>
 </div>
</section>
<section class="dk-step" data-r="vc" hidden>
 <div class="dk-body">
  <h3><span data-t="vcTitle"></span></h3>
  <p class="dk-hint" data-t="vcIntro"></p>
  <p class="dk-hero" data-r="vcText" lang="he"></p>
  <button class="dk-btn wide rec" type="button" data-r="vcRec"></button>
  <p class="dk-busy" data-r="vcBusy" hidden></p>
  <p class="dk-say" data-r="vcSay"></p>
  <button class="dk-btn" type="button" data-r="vcClose"></button>
 </div>
</section>`;

function mount(root, opts) {
 ensureCss(); opts = opts || {}; const S = Object.assign({}, T, window.Dikduk && window.Dikduk.strings || {}, opts.strings || {});
 const APIS = [].concat(opts.api || []).join(' ').split(/[\s,]+/).filter(Boolean).map(a => a.replace(/\/$/, '')); let API = APIS[0] || ''; const ARCHIVE = opts.archive || 'https://www.pizmonim.org/MP3/';
 root.classList.add('dk'); root.innerHTML = HTML;
 const $ = s => root.querySelector(`[data-r="${s}"]`); const url = p => API + p;
 const practice = (c, want) => { if (opts.letters === false || opts.letters === 'false') return ''; const base = (typeof opts.letters === 'string' && opts.letters) ? opts.letters : url('/letters'); const q = new URLSearchParams({c}); if (want) q.set('want', want); return ` <a class="dk-prac" href="${esc(base + (base.includes('?') ? '&' : '?') + q)}" target="_blank" rel="noopener">${esc(fmt(S.practice, {c}))}</a>`; };
 /* several servers: the first (the home Mac) when its /health says ok; another one only from 1.5 s after the start, or once the first
    has failed — so a quick Space never beats a working Mac; a dead tunnel fails fast, a sleeping Space answers late */
 function pickApi() { if (APIS.length <= 1) return fetch(url('/health'), {cache: 'no-store'}).then(r => r.json());
  return new Promise((res, rej) => { let left = APIS.length, done = false, wake; const t0 = Date.now(), firstOut = new Promise(s => { wake = s; });
   APIS.forEach(async (a, i) => { try { const r = await fetch(a + '/health', {cache: 'no-store'}); if (!r.ok) throw new Error(String(r.status)); const j = await r.json(); if (!j || !j.ok) throw new Error('not ok');
     if (i > 0) await Promise.race([firstOut, new Promise(s => setTimeout(s, t0 + 1500 - Date.now()))]); if (!done) { done = true; API = a; res(j); } }
   catch (e) { if (i === 0) wake(); if (--left === 0 && !done) rej(e); } }); }); }
 root.querySelectorAll('[data-t]').forEach(e => { e.textContent = S[e.dataset.t]; });
 root.querySelector('.dk-lede').textContent = /^(1|true|on|yes)$/i.test(String(opts.whole == null ? '' : opts.whole).trim()) ? S.swLede : S.lede; $('srv').textContent = S.waking;
 root.querySelectorAll('[data-change]').forEach(b => { if (!b.textContent) b.textContent = S.change; });
 $('kindPz').textContent = S.pz; $('kindTh').textContent = S.th; $('go').textContent = S.open; $('hearLine').textContent = S.hearLine; $('recBtn').textContent = S.record;
 $('whole').textContent = S.whole; $('swRec').textContent = S.record; $('swFileLab').textContent = S.upload; $('swAgain').textContent = S.swAgain; $('swLines').textContent = S.swLines;
 $('playTake').textContent = S.play; $('again').textContent = S.again; $('check').textContent = S.check; $('fileLab').textContent = S.upload;
 $('againLine').textContent = S.singAgain; $('otherLine').textContent = S.otherLine;
 $('bothLine').textContent = S.bothLine; $('shareYes').textContent = S.shareYes; $('shareNo').textContent = S.shareNo; $('askBtn').textContent = S.askBtn; $('askSend').textContent = S.askSend; $('askCancel').textContent = S.askCancel;
 $('askNote').placeholder = S.askNote; $('askContact').placeholder = S.askContact; $('vcOpen').textContent = S.vcLink; $('vcRec').textContent = S.record; $('vcClose').textContent = S.vcClose;
 const fid = 'dkf' + Math.random().toString(36).slice(2, 8); $('file').id = fid; $('fileLab').htmlFor = fid; $('swFile').id = fid + 'w'; $('swFileLab').htmlFor = fid + 'w';
 const err = t => { $('err').textContent = t || ''; };
 /* the person's own last choice (dk.strict '1'/'0') wins over the site's default (strict: 1/true/on/yes) */
 let STRICT = (() => { let st = null; try { st = localStorage.getItem('dk.strict'); } catch (e) {} if (st === '1' || st === '0') return st === '1';
  return opts.strict === true || /^(1|true|on|yes)$/i.test(String(opts.strict == null ? '' : opts.strict).trim()); })();
 let LINES = []; const WHOLE1 = opts.whole === true || /^(1|true|on|yes)$/i.test(String(opts.whole == null ? '' : opts.whole).trim()), canWhole = () => !!(SRV && Array.isArray(SRV.caps) && SRV.caps.includes('sing') && P && !isTh(P.id));   /* (v7.1) */
 let SRV = null, LY = null, P = null, REC = opts.rec || null, LINE = null, TAKE = null, RESULT = null, KIND = opts.th ? 'th' : 'pz', TAKE_URL = null;
 /* v5 — what to check (Tarteel's tashkeel switch): letter notes, vowel & shva notes; opts.notes = 'words' | 'letters' | 'all' */
 const ls = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { return null; } };
 const HINT_ON = !(opts.hint === false || /^(0|false|off|no)$/i.test(String(opts.hint == null ? '' : opts.hint).trim()));   /* (v6.9) data-hint="0": no vowel hint on sung lines */
 const NOTES = (() => { const o = String(opts.notes || '').toLowerCase(); if (o === 'words') return {l: false, v: false}; if (o === 'letters') return {l: true, v: false}; if (o === 'all') return {l: true, v: true};
  const st = ls('dk.notes'); return st ? {l: st.includes('l'), v: st.includes('v')} : {l: true, v: true}; })();
 /* v5 — the voice card (Kriah Listener): vowel confusions the ear makes on this voice, learned once from Tehillim 23:1-2 */
 let VC = (() => { try { return JSON.parse(ls('dk.vc') || 'null'); } catch (e) { return null; } })();
 /* v5 — notes the person hid (Tarteel: remove a wrong flag), and whether they already sent this take */
 let HIDDEN = new Set(), SHARED = false, LAST = {ok: 0, n: 0, marks: [], notes: []};
 /* ----- steps ----- */
 const STEPS = ['s1', 's2', 's3', 's4', 'sw'];
 const fold = (id, html) => { const s = $(id); s.querySelector('.dk-body').hidden = true; const sum = s.querySelector('.dk-sum'); if (sum) { sum.hidden = false; if (html != null) sum.querySelector('.dk-txt').innerHTML = html; } };
 const openStep = id => { const s = $(id); s.hidden = false; s.querySelector('.dk-body').hidden = false; const sum = s.querySelector('.dk-sum'); if (sum) sum.hidden = true; for (const k of STEPS.slice(STEPS.indexOf(id) + 1)) $(k).hidden = true; wholeLeave(); err(''); };
 const scrollTo = id => { try { $(id).scrollIntoView({behavior: 'smooth', block: 'start'}); } catch (e) {} };
 root.querySelectorAll('[data-change]').forEach(b => b.onclick = () => { const id = b.dataset.change; if (id === 's3') resetTake(); openStep(id); scrollTo(id); });
 /* ----- step 1 ----- */
 function kindHint() { const th = KIND === 'th'; $('pid').placeholder = th ? S.thPh : S.pzPh; const have = (SRV && SRV.ears && SRV.ears.tehillim_perakim) || TH_AUDIO; $('pidHint').textContent = th ? fmt(S.thHint, {list: have.join(', ')}) : S.pzHint; }
 $('kindPz').onclick = () => { KIND = 'pz'; $('kindPz').classList.add('on'); $('kindTh').classList.remove('on'); kindHint(); $('pid').focus(); };
 $('kindTh').onclick = () => { KIND = 'th'; $('kindTh').classList.add('on'); $('kindPz').classList.remove('on'); kindHint(); $('pid').focus(); };
 if (KIND === 'th') { $('kindTh').classList.add('on'); $('kindPz').classList.remove('on'); }
 async function health() { const el = $('srv'); el.className = 'dk-pill wait'; el.textContent = S.waking;
  try { SRV = await pickApi(); el.className = 'dk-pill ok'; el.textContent = S.ready; await loadLyrics(); kindHint(); fromOpts(); }
  catch (e) { el.className = 'dk-pill bad'; el.textContent = S.down; err(S.downMsg); } }
 async function loadLyrics() { if (LY) return; try { if (opts.lyrics && typeof opts.lyrics === 'object') LY = opts.lyrics; else LY = await (await fetch(typeof opts.lyrics === 'string' ? opts.lyrics : url('/lyrics'))).json(); } catch (e) { err(S.lyricsErr); } }
 function recLines(pid, f) { const s = LY.s[pid]; const ev = (s.t && s.t[f] || '').split(';').filter(Boolean).map(x => x.split(',').map(Number)); const out = s.l.map((t, k) => ({k, text: t, t0: null, t1: null}));
  if (PHR[f]) { for (const [a, b, k] of PHR[f]) if (out[k] && out[k].t0 == null) { out[k].t0 = a; out[k].t1 = b; } return out; }
  for (let i = 0; i < ev.length; i++) { const [t, k] = ev[i]; if (k < 0 || !out[k] || out[k].t0 != null) continue; out[k].t0 = t / 10; out[k].t1 = i + 1 < ev.length ? ev[i + 1][0] / 10 : t / 10 + 8; } return out; }
 const isTh = id => /^t\d+$/.test(String(id));
 const nice = f => String(f).replace(/\.mp3$/i, '').replace(/^tehillim-0*/, 'Rabbi Alouf, perek ').replace(/^extra-/, '');
 function openP(pid) { P = null; const s = LY && LY.s[String(pid)]; if (!s) { err(isTh(pid) ? fmt(S.noPerek, {n: String(pid).slice(1)}) : fmt(S.noPz, {id: pid})); return; } P = {id: String(pid), s};
  const recs = Object.keys(s.t || {}); if (!REC || !recs.includes(REC)) REC = recs.includes(s.b) ? s.b : recs[0] || null;
  const haveTh = SRV && SRV.ears && SRV.ears.tehillim_perakim;   // the server's own list of perakim whose audio it has
  const noAudio = isTh(P.id) && SRV && SRV.ears && (haveTh ? !haveTh.includes(+P.id.slice(1)) : !SRV.ears.tehillim_audio); if (noAudio) REC = null;
  const label = isTh(P.id) ? fmt(S.tehillimN, {n: P.id.slice(1)}) : fmt(S.pizmonN, {id: P.id});
  fold('s1', esc(label)); $('ptitle').innerHTML = esc(label) + ' · ' + he(s.l[0]);
  if (!REC) $('recs').innerHTML = '<span class="dk-hint" style="margin:0">' + esc(isTh(P.id) ? S.noTh : S.noRec) + '</span>';
  else if (recs.length === 1) $('recs').innerHTML = '<span class="dk-hint" style="margin:0">' + esc(fmt(S.comparedOne, {rec: nice(REC)})) + '</span>';
  else { $('recs').innerHTML = '<label class="dk-hint" style="margin:0;display:flex;align-items:center;gap:8px;flex:1">' + esc(S.comparedWith) + ' <select style="flex:1">' + recs.map(f => `<option value="${esc(f)}"${f === REC ? ' selected' : ''}>${esc(nice(f))}${f === s.b ? ' ' + esc(S.main) : ''}</option>`).join('') + '</select></label>';
   $('recs').querySelector('select').onchange = e => { REC = e.target.value; openP(pid); }; }
  const L = recLines(P.id, REC || recs[0] || null); if (noAudio) L.forEach(l => { l.t0 = null; l.t1 = null; });
  $('lines').innerHTML = L.map(l => `<div class="dk-lnrow"><button class="dk-hear" type="button" data-hear="${l.k}" ${l.t0 == null ? 'disabled' : ''}>▶</button><button class="dk-ln" type="button" data-k="${l.k}" lang="he">${esc(l.text)}</button></div>`).join('');
  LINES = L; $('whole').hidden = !canWhole();
  $('lines').querySelectorAll('.dk-ln').forEach(b => b.onclick = () => pickLine(L[+b.dataset.k]));
  $('lines').querySelectorAll('[data-hear]').forEach(b => b.onclick = () => { const l = L[+b.dataset.hear]; playHim(fromOf(l), tillOf(l)); });
  openStep('s2'); if (WHOLE1 && canWhole()) openWhole(); }
 $('go').onclick = async () => { await loadLyrics(); if (!LY) { err(S.notLoaded); return; } const v = $('pid').value.trim(); $('hits').innerHTML = ''; if (!v) return; REC = null;
  if (/^t\s*\d+$/i.test(v)) { openP('t' + v.replace(/\D/g, '')); scrollTo('s2'); return; }
  if (/^\d+$/.test(v)) { openP(KIND === 'th' ? 't' + v : v); scrollTo('s2'); return; }
  const Q = heWords(v).map(heL); if (!Q.length) { err(S.typeSth); return; }
  const hits = []; for (const id in LY.s) { if (isTh(id)) continue; const W = heWords(LY.s[id].l.join(' ')).map(heL); let h = 0; for (const w of Q) if (W.some(t => t === w || (w.length >= 3 && t.includes(w)))) h++; if (h === Q.length) hits.push(id); if (hits.length > 12) break; }
  $('hits').innerHTML = hits.map(id => `<button class="dk-btn" type="button" data-id="${id}">${id} · ${he(LY.s[id].l[0].split(' ').slice(0, 4).join(' '))}</button>`).join('') || '<span class="dk-hint" style="margin:0">' + esc(S.notFound) + '</span>';
  $('hits').querySelectorAll('button').forEach(b => b.onclick = () => { $('pid').value = b.dataset.id; openP(b.dataset.id); scrollTo('s2'); }); };
 $('pid').addEventListener('keydown', e => { if (e.key === 'Enter') $('go').click(); });
 function fromOpts() { const pz = opts.pz, th = opts.th; if (!pz && !th) return; const id = th ? 't' + String(th).replace(/\D/g, '') : String(pz); $('pid').value = th ? String(th).replace(/\D/g, '') : id; openP(id);
  const k = parseInt(opts.line || '', 10); if (k >= 1) { const b = $('lines').querySelector(`.dk-ln[data-k="${k - 1}"]`); if (b) b.click(); } }
 /* ----- step 2 → 3 ----- */
 const PREF = new Set();
 function prefetchRef(l) { if (!REC || l.t0 == null) return; const nk = P && P.s.ln && P.s.ln[l.k]; const k = REC + '|' + l.t0 + '|' + l.t1 + '|' + l.text + '|' + (nk || ''); if (PREF.has(k)) return; PREF.add(k); const q = new URLSearchParams({f: REC, words: l.text, t0: l.t0, t1: l.t1}); if (nk) q.set('nikud', nk); fetch(url('/ref?' + q), {cache: 'no-store'}).then(r => { if (!r.ok) { PREF.delete(k); return null; } return r.json().then(j => { if (typeof j.from === 'number' && j.from < l.t0) l.from = j.from; if (typeof j.till === 'number' && j.till < l.t1) l.till = j.till; }); }).catch(() => PREF.delete(k)); }   /* refused (busy): a later pick tries again. (v6.7) from, till: where he really begins and ends the line (the site's times are taps, and come after it) */
 const hiTh = (w, cls) => esc(w).replace(/[עח]/g, c => `<span class="dk-th${cls ? ' ' + cls(c) : ''}">${c}</span>`);
 /* the throat letters as above, and the letters a shva note is about (sv: their letter indices) underlined */
 const hiW = (w, cls, sv) => { if (!sv || !sv.size) return hiTh(w, cls); let k = -1; return [...String(w)].map(c => { if (/[א-ת]/.test(c)) k++; if (/[א-ת]/.test(c) && sv.has(k)) return `<span class="dk-sv">${esc(c)}</span>`; return /[עח]/.test(c) ? `<span class="dk-th${cls ? ' ' + cls(c) : ''}">${c}</span>` : esc(c); }).join(''); };
 function pickLine(l) { LINE = l; TAKE = null; RESULT = null; prefetchRef(l); askHim(l); $('lines').querySelectorAll('.dk-ln').forEach(b => b.classList.toggle('on', +b.dataset.k === l.k));
  fold('s2', esc(fmt(S.lineN, {k: l.k + 1})) + ' · ' + he(l.text)); $('lineWords').innerHTML = hiTh(l.text); $('hearLine').disabled = l.t0 == null; $('takeRow').hidden = true; if (canRec) $('recBtn').hidden = false;
  $('recNote').textContent = l.t0 == null ? S.noTime : S.recNote; openStep('s3'); scrollTo('s3'); }
 /* ----- the hazzan ----- */
 let HIM = null;
 const himSrc = f => /^(tehillim-|extra-)/.test(f) ? url('/tehillim/audio/' + encodeURIComponent(f)) : ARCHIVE + encodeURIComponent(f);
 function playHim(t0, t1) { if (!REC || t0 == null) return; const src = himSrc(REC); if (!HIM || HIM.dataset.src !== src) { HIM = new Audio(src); HIM.dataset.src = src; HIM.preload = 'auto'; }
  HIM.pause(); const stop = () => { if (HIM.currentTime >= t1 - .02) { HIM.pause(); HIM.removeEventListener('timeupdate', stop); } }; HIM.currentTime = Math.max(0, t0); HIM.addEventListener('timeupdate', stop); HIM.play().catch(() => {}); }
 function fromOf(l) { return l.from != null ? l.from : l.t0; } function tillOf(l) { return l.till != null ? l.till : l.t1; }   /* (v6.7) his line from where he begins it to where he ends it, once the server has listened (prefetchRef) */
 /* (v7.0) the line's words light up as he sings them. askHim gets their times when the line is picked, from the ear that found the line in his recording (server: /him, eartimes.py; an older server has none), and
    lightHim follows his recording while it plays; when he is done, or stopped, the line is as it was */
 let HTK = 0;
 function askHim(l) { if (!REC || l.t0 == null || l.him !== undefined || !(SRV && Array.isArray(SRV.caps) && SRV.caps.includes('him'))) return; l.him = null;
  fetch(url('/him?' + new URLSearchParams({f: REC, t0: l.t0, words: l.text}))).then(r => r.ok ? r.json() : null).then(j => { if (j && Array.isArray(j.him)) l.him = j.him; }).catch(() => { delete l.him; }); }
 function lightHim() { cancelAnimationFrame(HTK); const l = LINE, w = String(l.text).trim().split(/\s+/); let was = 0;
  const tick = () => { if (LINE !== l) return; if (!HIM || HIM.paused) { if (was) $('lineWords').innerHTML = hiTh(l.text); return; }
   if (l.him && l.him.length === w.length) { const t = HIM.currentTime - l.t0 + .05; let n = 0; l.him.forEach((s, i) => { if (s != null && s <= t) n = i + 1; }); if (n !== was) { was = n; $('lineWords').innerHTML = w.map((x, i) => `<span class="dk-fw${i < n ? ' on' : ''}">${hiTh(x)}</span>`).join(' '); } }
   HTK = requestAnimationFrame(tick); }; tick(); }
 $('hearLine').onclick = () => { if (!LINE) return; playHim(fromOf(LINE), tillOf(LINE)); lightHim(); };
 /* ----- the take ----- */
 /* RBUSY: from the tap until onstop, so a second tap while the mic opens cannot start a second recorder; each take has its own
    chunks (ch) and stream (st) — CH only points at the current take's chunks, for the follow-along */
 let MR = null, CH = [], T0 = 0, TK = null, RBUSY = false;
 const canRec = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
 if (!canRec) { $('recBtn').hidden = true; $('recNote').textContent = S.noMic; }
 /* (v6.7) a first word sung before the microphone was open, or a last one under the tap on Stop, is not in the recording: the page says when to sing
    (the recorder's own start event), and Stop keeps listening TAIL ms more */
 const TAIL = 350;
 $('recBtn').onclick = async () => { if (MR && MR.state === 'recording') { const m = MR; if (m.ending) return; m.ending = true; setTimeout(() => { if (m.state === 'recording') m.stop(); }, TAIL); return; } if (RBUSY) return; RBUSY = true; if (HIM) HIM.pause(); let st = null;   // (v7.0: his voice is not to be in the take)
  $('recBtn').textContent = S.wait; $('recNote').textContent = S.opening;
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(t => !t || MediaRecorder.isTypeSupported(t)), ch = []; const mr = new MediaRecorder(st, mt ? {mimeType: mt} : undefined); MR = mr; CH = ch; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { RBUSY = false; st.getTracks().forEach(t => t.stop()); clearInterval(TK); followStop(); $('recBtn').textContent = S.record; setTake(new Blob(ch, {type: mr.mimeType || 'audio/mp4'}), 'rec', (Date.now() - T0) / 1000); };
   let on = false; const go = () => { if (on || mr.state !== 'recording') return; on = true; T0 = Date.now(); $('recBtn').textContent = S.stop + ' · 0.0 s'; $('recNote').textContent = S.recording; followStart();
    TK = setInterval(() => { if (!mr.ending) $('recBtn').textContent = S.stop + ' · ' + ((Date.now() - T0) / 1000).toFixed(1) + ' s'; if (Date.now() - T0 > 45000 && mr.state === 'recording') mr.stop(); }, 200); };
   mr.onstart = () => setTimeout(go, 120); $('takeRow').hidden = true; T0 = Date.now(); mr.start(250); setTimeout(go, 600); }   /* (600 ms: a browser that sends no start event) */
  catch (e) { RBUSY = false; if (st) st.getTracks().forEach(t => t.stop()); $('recBtn').textContent = S.record; $('recNote').textContent = ''; err(S.micErr + e.message); } };
 $('file').onchange = e => { const f = e.target.files[0]; if (f) setTake(f, f.name, null); e.target.value = ''; };
 function resetTake() { TAKE = null; $('takeRow').hidden = true; $('recNote').textContent = ''; if (canRec) $('recBtn').hidden = false; }
 $('again').onclick = () => { resetTake(); if (canRec) $('recBtn').click(); };
 function setTake(blob, name, secs) { TAKE = {blob, name}; if (TAKE_URL) URL.revokeObjectURL(TAKE_URL); TAKE_URL = URL.createObjectURL(blob); $('takeRow').hidden = false; $('recBtn').hidden = true; err('');
  $('took').textContent = name === 'rec' ? S.recorded + ' · ' + secs.toFixed(1) + ' s' : S.loaded + ' ' + name; $('recNote').textContent = ''; }
 let YOU = null;
 function playYou(t0, t1) { if (!TAKE_URL) return; if (!YOU || YOU.dataset.src !== TAKE_URL) { YOU = new Audio(TAKE_URL); YOU.dataset.src = TAKE_URL; }
  YOU.pause(); const stop = () => { if (t1 != null && YOU.currentTime >= t1 - .02) { YOU.pause(); YOU.removeEventListener('timeupdate', stop); } }; YOU.currentTime = t0 || 0; if (t1 != null) YOU.addEventListener('timeupdate', stop); YOU.play().catch(() => {}); }
 $('playTake').onclick = () => playYou(0, null);
 /* ----- the check: queued on the server, polled ----- */
 const busyText = t => { $('busy').innerHTML = '<span class="dk-spin"></span><span>' + esc(t) + '…</span>'; };
 async function waitJob(id, say = busyText, part = null, most = 420000) { const t0 = Date.now(); let misses = 0;
  for (;;) { await new Promise(s => setTimeout(s, 1500)); let st;
   try { const r = await fetch(url('/job/' + id), {cache: 'no-store'}); st = await r.json(); if (r.status === 404) throw new Error(st.err || S.lost); } catch (e) { if (++misses > 8) throw e; continue; }
   misses = 0; if (part && st.part) part(st.part); say((st.stage || S.working) + ' · ' + Math.round((Date.now() - t0) / 1000) + ' s' + (st.queued ? ' · ' + st.queued + S.ahead : ''));
   if (st.state === 'done') return st.result; if (st.state === 'error') throw new Error(st.err || 'error'); if (Date.now() - t0 > most) throw new Error(S.tooLong); } }
 $('check').onclick = async () => { if (!TAKE || !LINE) return; busyText(S.sending); $('busy').hidden = false; $('check').disabled = true; err('');
  try { const q = new URLSearchParams({words: LINE.text, job: 1}); if (REC && LINE.t0 != null) { q.set('ref', REC); q.set('t0', LINE.t0); q.set('t1', LINE.t1); } if (P && P.s.ln && P.s.ln[LINE.k]) q.set('nikud', P.s.ln[LINE.k]); if (P && P.id) q.set('pid', P.id); if (HINT_ON && NOTES.v && q.has('ref') && q.has('pid') && !q.has('nikud')) q.set('hint', '1');   /* (v6.9) a sung line with a hazzan: ask for the one vowel hint (a server before v6.6 ignores it) */
   if (VC && VC.pairs && VC.pairs.length) q.set('vc', VC.pairs.join(','));
   const post = () => fetch(url('/check?' + q), {method: 'POST', body: TAKE.blob, headers: {'content-type': TAKE.blob.type || 'application/octet-stream'}});
   let r; try { r = await post(); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); r = await post(); }   // the chosen server went away: ask the others once
   let j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || ('server said ' + r.status));
   if (j.job) j = await waitJob(j.job); RESULT = j; HIDDEN = new Set(); SHARED = false; $('share').hidden = true; $('shareP').textContent = S.shareQ; $('shareRow').hidden = false; $('askMsg').textContent = ''; render(j); saveHist(); if (typeof opts.onResult === 'function') { try { opts.onResult(j, {pid: P.id, line: LINE.k, rec: REC, strict: STRICT}); } catch (e) {} } }
  catch (e) { err(S.failed + e.message); }
  $('busy').hidden = true; $('check').disabled = false; };
 /* ----- the verdicts (the same rule as the Space's page) ----- */
 let CLEAN = false;
 function markOf(y, f) { const n = y && y.n || 0, sk = y && y.skel != null ? y.skel : null, ft = f && f.fit != null ? f.fit : null; if (!n || sk == null) return '';
  const kp = y && y.kept != null ? y.kept : null, pw = y && y.pw != null ? y.pw : null, hs = y && y.hskel != null ? y.hskel : null;
  const sure = CLEAN && kp != null && kp >= .75 && hs != null && hs >= .6 && (pw == null || pw < .8);
  if (n >= 2) { if (sk < .2 && (ft == null || ft < .15)) { if (ft == null && CLEAN && !(kp != null && kp < .75)) return 'unsure'; if (!CLEAN && kp != null && kp >= .5) return 'unsure'; return 'off'; } if (CLEAN && pw != null && pw >= .95 && (ft == null || ft < .5)) return 'off'; if (sure) return 'ok'; if (sk < .4 || (ft != null && ft < .2) || (kp != null && kp < .5) || (pw != null && pw >= .8)) return 'unsure'; return 'ok'; } return sk < .2 && !sure ? 'unsure' : 'ok'; }
 /* whole-line evidence on a clean take (server: order.py); thresholds from exam_alouf.py — kept in step with index.html */
 const RULE = {drop: 20, margin: 4, swap: 8, rival: 0.3, altFit: 0.4, hear: 0.3, share: 0.35, half: 0.5, swap2: 12, vhead: 0.62, vgap: 0.17, noisy: 26, vp: 0.4, vpu: 0.6, said: 0.5, gone: 0.9};
 function headMedian(TW) { let hs = TW.filter(t => (t.n || 0) >= 2 && t.hskel != null).map(t => t.hskel).sort((a, b) => a - b); if (!hs.length) return null; if (hs.length >= 3) hs = hs.slice(1); return hs[Math.floor((hs.length - 1) / 2)]; }
 /* v5.7: the vowel notes also on a take the head hears fairly well (median >= .62) whose line the audio follows closely (gap <= .17) — the phone's takes — where the line has nikud (nik); the word marks keep .70. Server: rule.vclean_of */
 function vcleanOf(TW, gap, nik) { if (CLEAN) return true; if (!nik) return false; const m = headMedian(TW); return m != null && m >= RULE.vhead && gap != null && gap <= RULE.vgap; }
 /* v6.0: each vowel note of a line with nikud comes with its own trust (d.p, 0..1, from the server: how well the heads heard the note's word, how much of the slot the vowel holds, whether the phone ear — another network — wrote the same vowel there) and shows at RULE.vp or more (RULE.vpu, a higher bar, on a take under the gate) — so a word heard well is checked also in a take that is not clear overall. No d.p (a server before v6.0) or no nikud: the take's gate, as before. Server: rule.note_shown */
 function noteShown(d, vclean, nik) { return (d.p == null || !nik) ? !!vclean : d.p >= (vclean ? RULE.vp : RULE.vpu); }
 /* v6.1: a server that rates its words gives each one 'said' and 'gone' (0..1: how sure that the word was there, how sure that it was not; server: words.py). A tick at RULE.said, or where the rule of v6.0 (markOf and the drop test) ticks the word — a word that had its tick keeps it; "missing" only at RULE.gone (a hole in a line that is otherwise heard; what v6.0 alone calls not heard is no longer red); everything else 'unsure', shown grey as "couldn't hear": the checker's hearing, not a claim that the word was skipped. No 'said' (an older server): the rule of v6.0 alone — its yellow shown as the same grey tile, its red in its own old words, "not heard" (labelOff, wOff, someOff: the new "missing" is a claim only a rating server can make). Server: rule.rated_mark */
 function ratedMark(y, old) { const sd = y.said, gn = y.gone, n = y.n || 0; if (sd == null || !old) return old; if (sd >= RULE.said) return 'ok'; if (gn != null && gn >= RULE.gone && n >= 2) return 'off';   /* a word of one consonant is never called missing: there is too little of it to know */
  return old === 'ok' ? 'ok' : 'unsure'; }
 function marksOf(TW, F, gap, rival) { const marks = TW.map((t, i) => markOf(t, F && F[i])); const why = TW.map(() => null); let lineWrong = false, cantHear = false;
  const rated = TW.some(t => t.said != null);   /* v6.1: the server rated the words (ratedMark, after the drop test below) */
  /* ... and a swapped pair must not contradict the words' own numbers: not when the server is sure of both words in their places (both 'said' at the tick's bar), and on a take heard only half-well not with a word of one consonant (server: rule.marks_of) */
  const srvSure = t => (t.said || 0) >= RULE.said;
  const pairOk = (j, na, nb) => !rated || ((CLEAN || Math.min(na, nb) >= 2) && !(TW.some(t => t.lheard) ? srvSure(TW[j]) || srvSure(TW[j + 1]) : srvSure(TW[j]) && srvSure(TW[j + 1])));   // (v6.8) in a line the sung ear heard: not when the server is sure of one of them
  if (CLEAN) { const ds = TW.map(t => t.drop == null ? -1e9 : t.drop); const top = ds.indexOf(Math.max(...ds)); const second = Math.max(...ds.filter((d, i) => i !== top), -1e9);
   const dropped = top >= 0 && (TW[top].n || 0) >= 2 && ds[top] >= RULE.drop && ds[top] - second >= RULE.margin; const heard = dropped && (TW[top].skel || 0) >= .8 && (TW[top].kept || 0) >= .6;
   if (dropped && !heard) { marks[top] = 'off'; why[top] = 'dropped'; } else if (dropped && marks[top] === 'ok') marks[top] = 'unsure';
   if (rated) for (let i = 0; i < marks.length; i++) { marks[i] = ratedMark(TW[i], marks[i]); if (marks[i] !== 'off') why[i] = null; }   /* v6.1: the words' own numbers over the rule of v6.0 */
   const sw = TW.slice(0, -1).map(t => t.swap == null ? -1e9 : t.swap); if (sw.length) { const j = sw.indexOf(Math.max(...sw)), na = TW[j].n || 0, nb = TW[j + 1].n || 0; const pd = Math.max(ds[j], ds[j + 1]), same = pd >= RULE.drop && sw[j] < RULE.share * pd; if (sw[j] >= RULE.swap && Math.max(na, nb) >= 2 && Math.min(na, nb) >= 1 && !same && pairOk(j, na, nb)) { marks[j] = 'off'; marks[j + 1] = 'off'; why[j] = why[j + 1] = 'swapped'; } }
  } else if (TW.length) { if (rated) for (let i = 0; i < marks.length; i++) marks[i] = ratedMark(TW[i], marks[i]);   /* v6.1 */
  
   const m = headMedian(TW); const sw = TW.slice(0, -1).map(t => t.swap == null ? -1e9 : t.swap); if (m != null && m >= RULE.half && sw.length) { const j = sw.indexOf(Math.max(...sw)), na = TW[j].n || 0, nb = TW[j + 1].n || 0; const ds = TW.map(t => t.drop == null ? -1e9 : t.drop), pd = Math.max(ds[j], ds[j + 1]), same = pd >= RULE.drop && sw[j] < RULE.share * pd; if (sw[j] >= RULE.swap2 && Math.max(na, nb) >= 2 && Math.min(na, nb) >= 1 && !same && pairOk(j, na, nb)) { marks[j] = 'off'; marks[j + 1] = 'off'; why[j] = why[j + 1] = 'swapped'; } }
  }
  const rg = rival && rival.gain != null ? rival.gain : null, rh = rival && rival.head != null ? rival.head : null;
  if (TW.length && gap != null && rg != null && rg >= RULE.rival && (gap - rg) <= RULE.altFit && (rh == null || rh >= RULE.hear)) { lineWrong = true; for (let i = 0; i < marks.length; i++) if (marks[i] === 'ok') marks[i] = 'unsure'; }
  /* (v6.1) ... unless the server rated the words and half of them or more were heard all the same (ticked): then the words it could not hear are said one by one */
  if (TW.length && !CLEAN && !lineWrong) { const m = headMedian(TW), heardHalf = (rated && 2 * marks.filter(x => x === 'ok').length >= marks.filter(x => x).length) || TW.some(t => t.lheard); if (m != null && m < RULE.hear && !heardHalf) { cantHear = true; for (let i = 0; i < marks.length; i++) if (marks[i] === 'off') marks[i] = 'unsure'; } }
  return {marks, why, lineWrong, cantHear}; }
 /* strict: on a clean take every 'not sure' word counts as not clearly right. Alouf exam (Rabbi Alouf against his own recording): wrong words
    caught 76% -> 89%, good words ✕ 0 -> 0.4%. That 0.4% is not general: on clean takes by other voices the committed exam rows give about 20%
    of good words ✕ (archive, 17 of 86) and 9.3% (Israeli readers), and on every archive take, clear or not, 32% (167/528) — hence strict only
    on clear takes; on an unclear take nothing changes and the page asks for a clearer take. Server: rule.strict_of */
 function strictOf(marks, why, clean, cantHear) { if (!clean || cantHear) return {marks, why, on: false}; return {marks: marks.map(m => m === 'unsure' ? 'off' : m), why: why.map((w, i) => marks[i] === 'unsure' && w == null ? 'unclear' : w), on: true}; }
 /* the line's score out of 100 and how sure (v5.1): the server sends every part but the words (score_parts); the words part
    comes from the marks shown, so the strict switch moves it. Kept in step with rule.score_of (tools/t_score.py) */
 const SCORE_W = {throat: .30, vowels: .25, shva: .15, words: .20, clarity: .10};
 function scoreOf(parts, marks) { if (!parts || parts.skip) return null; const m = marks.filter(x => x), heard = m.filter(x => x !== 'unsure');   /* (v6.1) a word the checker could not hear is no fault of the singer: it is left out of the words part, and the score is that much less sure */
  const words = heard.length ? heard.filter(x => x === 'ok').length / heard.length : null;
  const p = Object.assign({}, parts.p, {words}); let num = 0, den = 0; for (const k of ['throat', 'vowels', 'shva', 'clarity', 'words']) { const v = p[k]; if (v == null) continue; num += SCORE_W[k] * v; den += SCORE_W[k]; }
  if (!den) return null; const sure = parts.sure * (m.length ? heard.length / m.length : 1);
  return {score: Math.round(100 * num / den), sure: Math.round(100 * sure)}; }
 const VCLS = {throat: 'good', plain: 'bad', unsure: 'warn'};
 const thLead = t => !t || !t.v ? '–' : t.v === 'throat' ? S.thThroat : t.v === 'plain' ? (t.c === 'ע' ? S.thAlef : S.thPlain) : S.thUnsure;
 function render(j) { const W = j.words, TW = j.take.words, RW = j.ref ? j.ref.words : null, F = (j.fit && j.fit.length) ? j.fit : null;
  const HM = headMedian(TW); CLEAN = HM != null && HM >= .7; const NIK = j.vowels_nikud != null, VCLEAN = vcleanOf(TW, j.take.gap, NIK);
  let {marks, why, lineWrong, cantHear} = marksOf(TW, F, j.take.gap, j.take.rival);
  const noSpeech = (j.take.phones || []).length < Math.max(3, 0.5 * (j.take.dur || 0)); if (noSpeech) { marks = marks.map(m => m ? 'unsure' : m); why = why.map(() => null); lineWrong = false; cantHear = false; }
  /* M0: the marks before strict — the notes, the throat colours and rows and the shva underline follow it, so a word strict newly
     flags keeps its evidence; the word's colour, label and the summary follow the strict marks */
  const M0 = marks.slice(); let SON = false; if (STRICT && !noSpeech) { const st = strictOf(marks, why, CLEAN, cantHear); marks = st.marks; why = st.why; SON = st.on; }
  const strictUnclear = STRICT && !CLEAN && !noSpeech && !cantHear && !lineWrong;
  /* (v6.5.2) strict counts a 'not sure' ע/ח as not from the throat (red, a note, ✕ in the rows) — but not where the hazzan's own verdict on
     that letter (same k) is not 'throat' either: whoever sounds as he does is not told to fix it, as with 'plain' (audit NL-6; no hazzan: as before) */
  const hzOf = (i, th) => RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k), thF = (th, r) => SON && th.v === 'unsure' && !(r && r.v && r.v !== 'throat');
  if (!CLEAN) TW.forEach(t => (t.throat || []).forEach(th => { if (th.v === 'plain') { th.raw = 'plain'; th.v = 'unsure'; } })); const RATED = TW.some(t => t.said != null);   /* (v6.1) "missing" is the word of a server that rates its words (a hole in a line that is otherwise heard); a server before v6.1 sends no numbers, and its red keeps the wording of its own evidence: "not heard" (labelOff, wOff, someOff — as they were) */
  const LABEL = {ok: S.labelOk, unsure: S.labelDim, off: RATED ? S.labelGone : S.labelOff, '': ''};
  const lab = i => why[i] === 'unclear' ? S.labelUnclear : why[i] === 'swapped' ? S.labelSwapped : LABEL[marks[i]];   /* (v6.1) two swapped words were said: not "missing" */
  $('res').innerHTML = W.map((w, i) => { const t = TW[i]; let n = 0; const ths = (t.throat || []); const cls = () => { const th = ths[n++]; if (!th || !NOTES.l || M0[i] === 'off' || cantHear || noSpeech) return ''; if (th.v === 'plain') { const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); if (r && r.v === 'plain') return ''; } if (thF(th, hzOf(i, th))) return 'bad'; return VCLS[th.v] || ''; };
   return `<button class="dk-w ${marks[i]}" type="button" data-i="${i}" lang="he"><b>${hiW(w, cls, new Set(((NOTES.v && CLEAN && M0[i] !== 'off' && !cantHear && !noSpeech) ? ((j.shva && j.shva[i]) || []) : []).map(d => d.k)))}</b><small>${lab(i)}</small></button>`; }).join('');
  $('res').querySelectorAll('.dk-w').forEach(b => b.onclick = () => { const i = +b.dataset.i; $('res').querySelectorAll('.dk-w').forEach(x => x.classList.toggle('sel', x === b)); const r = RW && RW[i], f = F && F[i], t = TW[i];
   const mine = f && f.t0 != null ? [f.t0, f.t1] : t && t.t0 != null ? [t.t0, t.t1] : null;
   if (r && LINE.t0 != null) { playHim(LINE.t0 + r.t0 - .1, LINE.t0 + r.t1 + .1); const wait = (r.t1 - r.t0 + .4) * 1000; setTimeout(() => { if (mine) playYou(Math.max(0, mine[0] - .15), mine[1] + .15); }, wait + 150); }
   else if (mine) playYou(Math.max(0, mine[0] - .15), mine[1] + .15); });
  const VN = j.vowel_names || {}; const vname = k => esc((VN[k] || k).split(' ')[0]); const lines = [], allNotes = [];
  W.forEach((w, i) => { const t = TW[i]; const parts = []; if (cantHear || noSpeech) return;
   if (why[i] === 'swapped') { if (i + 1 < W.length && why[i + 1] === 'swapped' && TW[i].swap != null && TW[i].swap >= RULE.swap) parts.push(fmt(S.swapped, {a: he(w), b: he(W[i + 1])})); }
   else if (why[i] === 'unclear') parts.push(S.wUnclear); else if (marks[i] === 'off') parts.push(RATED ? S.wGone : S.wOff);   /* (v6.1) a word the checker could not hear gets no line: its tile says so, and so does the summary */
   if (marks[i] === 'off' && t.miss && t.miss.length && t.miss.length < (t.n || 9)) parts.push(he(t.miss.join(' ')) + S.notHeard);
   if (NOTES.l && M0[i] !== 'off') (t.throat || []).forEach(th => { if (th.v !== 'plain') return; const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); if (r && r.v === 'plain') return; parts.push((th.c === 'ע' ? S.ayinAlef : S.hetPlain) + practice(th.c)); });
   if (NOTES.l && SON && M0[i] !== 'off') (t.throat || []).forEach(th => { if (thF(th, hzOf(i, th))) parts.push((th.c === 'ע' ? S.ayinUnclear : S.hetUnclear) + practice(th.c)); });
   if (NOTES.l) (t.notes || []).forEach(nn => { if (nn.say === 'sav') parts.push(S.tavSamekh + practice('ת')); });
   const vOK = NOTES.v && M0[i] !== 'off', sOK = NOTES.v && CLEAN && M0[i] !== 'off'; const vd = vOK ? ((j.vowels && j.vowels[i]) || []).filter(d => noteShown(d, VCLEAN, NIK)) : [], vn = vOK ? ((j.vowels_nikud && j.vowels_nikud[i]) || []).filter(d => noteShown(d, VCLEAN, NIK)) : [];
   vd.forEach(d => parts.push(fmt(S.vowHaz, {you: vname(d.you), ref: vname(d.ref)}))); vn.forEach(d => { if (!vd.some(x => x.k === d.k)) parts.push(fmt(S.vowNik, {you: vname(d.you), ref: vname(d.ref)})); });
   const sv = sOK ? ((j.shva && j.shva[i]) || []) : []; sv.forEach(d => { const SW = S.shvaWhy || {}, why = SW[d.rule] || SW.hazzan; parts.push(fmt(d.want === 'vowel' ? S.shvaNa : S.shvaNah, {c: he(d.c)}) + (why ? ' — ' + esc(why) : '')); });   /* v4.9 servers */
   if (!parts.length) return; const txt = (() => { const d = document.createElement('div'); d.innerHTML = parts.join('; '); return d.textContent; })(), key = i + '|' + txt;
   allNotes.push({i, w, text: txt}); if (HIDDEN.has(key)) return;
   lines.push(`<li data-key="${esc(key)}">${he(w)}: ${parts.join('; ')}.<button class="dk-x" type="button" title="${esc(S.dismiss)}" aria-label="${esc(S.dismiss)}">×</button></li>`); });
  /* (v6.7) the recording starts or stops in the middle of the singing (server: edges.take_edges, words.edge_guard): a word there that was not heard may simply
     not be in it. Said as the recording's trouble, with the remedy; the word itself is "couldn't hear", never "missing" */
  const cutAt = sd => !noSpeech && !cantHear && !lineWrong && TW.some((t, i) => t.cut === sd && M0[i] === 'unsure'), cutA = cutAt('start'), cutB = cutAt('end');
  $('edge').hidden = !(cutA || cutB); $('edge').textContent = cutA && cutB ? S.cutBoth : cutA ? S.cutStart : cutB ? S.cutEnd : '';
  const offW = W.filter((w, i) => marks[i] === 'off'), unsW = W.filter((w, i) => marks[i] === 'unsure'), say = $('say');
  if (noSpeech) { say.className = 'dk-say warn'; say.textContent = S.noSpeech; }
  else if (lineWrong) { say.className = 'dk-say bad'; say.textContent = S.wrongLine; }
  else if (cantHear) { say.className = 'dk-say warn'; say.textContent = S.cantHear; }
  else if (strictUnclear) { say.className = 'dk-say warn'; say.textContent = S.strictUnclear; }
  else if (!F && j.ref_err && !/Tehillim/.test(j.ref_err)) { say.className = 'dk-say warn'; say.textContent = S.noRef; }
  else if (!lines.length && !unsW.length) { say.className = 'dk-say ok'; say.textContent = F ? S.allOkRef : S.allOk; }
  else if (offW.length) { const missW = W.filter((w, i) => marks[i] === 'off' && why[i] !== 'swapped'), swW = W.filter((w, i) => why[i] === 'swapped'), nN = {n: W.length - offW.length, N: W.length}; say.className = 'dk-say bad';
   say.innerHTML = (SON ? fmt(S.someOffStrict, Object.assign({off: offW.map(he).join(', ')}, nN)) : (missW.length ? fmt(RATED ? S.someGone : S.someOff, Object.assign({off: missW.map(he).join(', ')}, nN)) : fmt(S.someCame, nN)) + (swW.length ? fmt(S.outOfOrder, {sw: swW.map(he).join(', ')}) : '')) + (unsW.length ? fmt(S.dim, {uns: unsW.map(he).join(', ')}) : '') + '.'; }
  else if (lines.length) { say.className = 'dk-say warn'; say.innerHTML = esc(S.few) + (unsW.length ? fmt(S.fewDim, {uns: unsW.map(he).join(', ')}) : ''); }
  else { say.className = 'dk-say dim'; say.innerHTML = fmt(2 * unsW.length > W.length && !cutA && !cutB ? S.dimMany : S.dimOnly, {n: W.length - unsW.length, N: W.length, uns: unsW.map(he).join(', ')}); }   /* (v6.1) nothing to fix that the checker knows of: the words it could not hear are its own trouble, said plainly and not as a fault */
  /* v5.7: background noise where the take lost its vowel check (or its words): say so, with the remedy (server: rule.summarize 'noisy') */
  const NOISY = !noSpeech && j.take.snr != null && j.take.snr < RULE.noisy && (!VCLEAN || cantHear); $('noisy').hidden = !NOISY;
  /* v6.0: a take under the gate on a line with nikud is partly checked — the notes that stand on their own show (noteShown; server: rule.summarize 'vpart') */
  const VPART = !VCLEAN && NIK && !!j.vowels_trust && !noSpeech && !cantHear && !lineWrong;
  if (NOISY) $('noisy').textContent = cantHear ? S.noisyWords : VPART ? S.noisyPart : S.noisyVowels;
  /* v6.0: the vowels were not checked, or only partly — the take was not clear enough for them — and nothing above says so: say it (server: rule.summarize 'vlost' / 'vpart'); not when the person turned the vowel notes off, nor under the strict line, which already asks for a clearer take */
  const VLOST = !VCLEAN && !VPART && !NOISY && !noSpeech && !cantHear && !lineWrong && (j.vowels != null || j.vowels_nikud != null);
  $('vlost').hidden = !((VLOST || (VPART && !NOISY)) && NOTES.v) || strictUnclear; $('vlost').textContent = VPART ? S.partVowels : S.unclearVowels;
  $('notes').innerHTML = lines.join('');
  /* (v6.9) the one vowel hint of a sung line (server: sunghint.py): something to listen for on a ticked word, never a mark and not in the score. The hazzan's
     vowel is named as the page has it; the singer's by its family (within a family a sung vowel is not told apart well enough) */
  { const VH = j.vowel_hint && j.vowel_hint.hint, el = $('vhint'), SND = {A: 'ah', E: 'eh', I: 'ee', O: 'oh', U: 'oo'}, FAM = {'ah': 'ah', 'eh-ee': 'eh / ee', 'oh-oo': 'oh / oo'};
   const show = !!VH && HINT_ON && NOTES.v && !cantHear && !noSpeech && !lineWrong && VH.i < W.length && M0[VH.i] === 'ok' && SND[VH.page] && VH.fam && FAM[VH.fam[1]]; el.hidden = !show; el.innerHTML = '';
   if (show) { $('vlost').hidden = true; if (NOISY) $('noisy').textContent = S.noisyWords;   /* (a vowel WAS checked) */
    el.innerHTML = fmt(esc(S.vhint), {w: he(W[VH.i]), h: SND[VH.page], y: FAM[VH.fam[1]]}) + ' <button type="button">' + esc(S.vhintPlay) + '</button><small>' + esc(S.vhintSoft) + '</small>';
    el.querySelector('button').onclick = () => { const b = $('res').querySelector('[data-i="' + VH.i + '"]'); if (b) b.click(); }; } }
  $('notes').querySelectorAll('.dk-x').forEach(b => b.onclick = () => { const li = b.closest('li'); HIDDEN.add(li.dataset.key); li.remove(); if (!SHARED && TAKE && keeps()) $('share').hidden = false; });
  $('askBtn').hidden = !keeps() || !$('askForm').hidden;   /* (v6.5.2) keeps(): a server before v5 has no /review or /feedback, the Space's disk is temporary */
  const SC = scoreOf(j.score_parts, marks); $('score').hidden = !SC; if (SC) $('score').textContent = fmt(S.scoreLine, {s: SC.score, sure: SC.sure});   /* none from a server before v5.1 */
  LAST = {ok: marks.filter(m => m === 'ok').length, n: W.length, marks: marks.slice(), notes: allNotes, score: SC ? SC.score : null};
  $('bothLine').hidden = !(REC && LINE && LINE.t0 != null && TAKE_URL); showHist();
  const rows = []; TW.forEach((t, i) => { if (M0[i] === 'off' || cantHear || noSpeech) return; (t.throat || []).forEach(th => { const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); rows.push({w: W[i], c: th.c, you: th, him: r}); }); });
  if (rows.length && NOTES.l) { $('th').innerHTML = rows.map(x => `<div class="dk-tr"><div><span class="dk-lt">${esc(x.c)}</span><span>${he(x.w)}</span></div><div><span class="dk-k">${esc(S.you)}</span><span class="${thF(x.you, x.him) ? 'bad' : VCLS[x.you.v] || ''}">${esc(thF(x.you, x.him) ? S.thUnclear : thLead(x.you))}</span></div><div><span class="dk-k">${esc(S.hazzan)}</span><span>${esc(thLead(x.him))}</span></div></div>`).join(''); $('thP').hidden = false; } else $('thP').hidden = true;
  fold('s3'); $('s4').hidden = false; $('s4').querySelector('.dk-body').hidden = false; scrollTo('s4'); }
 const sb = $('strict'); sb.checked = STRICT; sb.onchange = () => { STRICT = sb.checked; try { localStorage.setItem('dk.strict', STRICT ? '1' : '0'); } catch (e) {} if (RESULT) render(RESULT); };
 $('againLine').onclick = () => { resetTake(); openStep('s3'); scrollTo('s3'); };
 /* ----- v5: live follow-along (Tarteel): while recording, the words light up as they are sung — only on a fast server
    (the Mac's GPU: SRV.device mps/cuda), or when the page asks for it (follow: true); never on a slow one ----- */
 let FTK = null, FBUSY = false;
 const followOn = () => opts.follow === true || opts.follow === '1' || (opts.follow !== false && opts.follow !== '0' && SRV && SRV.follow && /mps|cuda/.test(String(SRV.device || '')));
 function followShow(done) { if (!LINE) return; $('lineWords').innerHTML = heWords(LINE.text).map((w, i) => `<span class="dk-fw${i < done ? ' on' : ''}">${hiTh(w)}</span>`).join(' '); }
 /* each call re-sends the whole take so far, so the wait grows with it: 1.5 s, then a quarter of the take's length (a 40 s take: ~12 calls, not 26) */
 function followStart() { if (!followOn() || !LINE) return; followShow(0);
  const tick = () => { FTK = setTimeout(() => { if (!MR || MR.state !== 'recording') return; tick(); if (FBUSY || !CH.length) return; FBUSY = true;
   fetch(url('/follow?' + new URLSearchParams({words: LINE.text})), {method: 'POST', body: new Blob(CH, {type: MR.mimeType || 'audio/mp4'})})
    .then(r => r.ok ? r.json() : null).then(j => { if (j && j.n && MR && MR.state === 'recording') followShow(j.done); }).catch(() => {}).finally(() => { FBUSY = false; }); }, Math.max(1500, .25 * (Date.now() - T0))); }; tick(); }
 function followStop() { clearTimeout(FTK); FTK = null; if (LINE) $('lineWords').innerHTML = hiTh(LINE.text); }
 /* ----- v5: what to check ----- */
 $('nLet').checked = NOTES.l; $('nVow').checked = NOTES.v;
 const saveNotes = () => ls('dk.notes', (NOTES.l ? 'l' : '') + (NOTES.v ? 'v' : '') || '-');
 $('nLet').onchange = () => { NOTES.l = $('nLet').checked; saveNotes(); if (RESULT) render(RESULT); };
 $('nVow').onchange = () => { NOTES.v = $('nVow').checked; saveNotes(); if (RESULT) render(RESULT); };
 /* ----- v5: the hazzan, then you (Fahm's side by side) ----- */
 $('bothLine').onclick = () => { if (!LINE || LINE.t0 == null) return; playHim(fromOf(LINE), tillOf(LINE)); setTimeout(() => playYou(0, null), (tillOf(LINE) - fromOf(LINE) + .5) * 1000); };
 /* ----- v5: your tries on this line (kept in this browser) ----- */
 const histKey = () => P && LINE ? 'dk.hist.' + P.id + '.' + LINE.k : null;
 function saveHist() { const k = histKey(); if (!k || !LAST.n) return; let H = []; try { H = JSON.parse(ls(k) || '[]'); } catch (e) {} H.push({t: Date.now(), ok: LAST.ok, n: LAST.n, s: LAST.score}); ls(k, JSON.stringify(H.slice(-20))); showHist(); }
 function showHist() { const k = histKey(); let H = []; try { H = JSON.parse(ls(k) || '[]'); } catch (e) {} $('hist').textContent = H.length > 1 ? S.histL + H.slice(-5).map(h => h.s != null ? h.s : h.ok + '/' + h.n).join(' · ') + (H[H.length - 1].ok === H[H.length - 1].n ? ' ✓' : '') : ''; }
 /* ----- v5: hide a wrong note, and with a yes send the take (Tarteel) ----- */
 const metaOf = extra => ({pid: P && P.id, line: LINE && LINE.k, words: LINE && LINE.text, nikud: P && P.s.ln && LINE ? P.s.ln[LINE.k] : null, ref: REC, t0: LINE && LINE.t0, t1: LINE && LINE.t1,
  marks: LAST.marks, notes: LAST.notes.map(x => x.w + ': ' + x.text).slice(0, 30), strict: STRICT, voice_card: VC && VC.pairs, server: RESULT && RESULT.server, device: String(navigator.userAgent || '').slice(0, 120), ...extra});
 /* the send-it prompt and "Ask a hazzan": a server before v5 has no /review or /feedback, and one whose own disk is temporary (the Space)
    loses them at its next restart — a GitHub mirror only pushes, so 'durable' is not enough: the takes must be 'persistent' */
 const keeps = () => !!(SRV && SRV.reviews && SRV.storage && SRV.storage.takes === 'persistent');
 /* a server that reads the meta (contact, question) from a header, so its access log never records it, says so in /health caps ('meta_header',
    v6.5.2); the live 6.4 Mac and 5.5 Space read it only from the query (a header alone gets a 422) — so never by version number */
 const postMeta = (path, meta) => { const m = encodeURIComponent(JSON.stringify(meta)), hd = !!(SRV && Array.isArray(SRV.caps) && SRV.caps.includes('meta_header'));
  return fetch(url(path + (hd ? '' : '?meta=' + m)), {method: 'POST', body: TAKE.blob, headers: Object.assign({'content-type': TAKE.blob.type || 'application/octet-stream'}, hd ? {'x-dk-meta': m} : {})}); };
 $('shareNo').onclick = () => { SHARED = true; $('share').hidden = true; };
 $('shareYes').onclick = async () => { if (!TAKE) return; $('shareYes').disabled = true;
  try { const dis = LAST.notes.filter(x => HIDDEN.has(x.i + '|' + x.text)).map(x => ({i: x.i, word: x.w, text: x.text})); const r = await postMeta('/feedback', metaOf({dismissed: dis})); const jj = await r.json(); if (!r.ok || jj.err) throw new Error(jj.err || r.status);
   SHARED = true; $('shareP').textContent = S.shareDone; $('shareRow').hidden = true; }
  catch (e) { $('shareP').textContent = S.shareFail + e.message; }
  $('shareYes').disabled = false; };
 /* ----- v5: ask a hazzan (Qara'a): the take and a question, answered on the server's /hazzan page ----- */
 const qsLoad = () => { try { return JSON.parse(ls('dk.reviews') || '[]'); } catch (e) { return []; } };
 $('askBtn').onclick = () => { $('askForm').hidden = false; $('askBtn').hidden = true; $('askMsg').textContent = ''; $('askNote').focus(); };
 $('askCancel').onclick = () => { $('askForm').hidden = true; $('askBtn').hidden = false; };
 $('askSend').onclick = async () => { if (!TAKE || !LINE || !RESULT) return; $('askSend').disabled = true;
  try { const r = await postMeta('/review', metaOf({note: $('askNote').value.slice(0, 1000), contact: $('askContact').value.slice(0, 200), say: $('say').textContent})); const jj = await r.json(); if (!r.ok || jj.err) throw new Error(jj.err || r.status);
   const Q = qsLoad(); Q.unshift({id: jj.id, token: jj.token, api: API, words: LINE.text, t: Date.now(), th: !!(SRV && Array.isArray(SRV.caps) && SRV.caps.includes('review_token_header'))}); ls('dk.reviews', JSON.stringify(Q.slice(0, 20)));
   $('askMsg').textContent = S.askSent; $('askForm').hidden = true; $('askBtn').hidden = false; $('askNote').value = ''; refreshQs(); }
  catch (e) { $('askMsg').textContent = S.askFail + e.message; }
  $('askSend').disabled = false; };
 async function refreshQs() { const Q = qsLoad(); if (!Q.length) { $('qs').hidden = true; return; }
  /* (v6.5.2) th: its server read the token from a header ('review_token_header' in caps), so the page's every load does not write it into
     the access log; older servers only from the query. The recording's link still carries it (a link cannot send a header) */
  const got = await Promise.all(Q.map(async q => { try { const r = await fetch(q.api + '/review/' + q.id + (q.th ? '' : '?t=' + encodeURIComponent(q.token)), {cache: 'no-store', headers: q.th ? {'x-dk-token': q.token} : {}}); if (r.status === 404) return {q, gone: true}; return {q, j: await r.json()}; } catch (e) { return {q}; } }));
  const ans = got.filter(g => g.j && g.j.state === 'answered').length;
  $('qs').innerHTML = `<h4>${esc(S.askMine)}${ans ? ` · <span class="dk-new">${ans} ${esc(S.askAnswered)}</span>` : ''}</h4>` + got.map(g => `<div class="dk-q"><div>${he(g.q.words)}</div>`
   + (g.gone ? `<small>${esc(S.askGone)}</small>` : g.j && g.j.state === 'answered' ? `<p class="dk-ans">${esc(g.j.reply.text)}</p><small>${esc(g.j.reply.by || '')}</small>` : `<small>${esc(S.askWaiting)}</small>`)
   + ` <a class="dk-prac" href="${esc(g.q.api + '/review/' + g.q.id + '/audio?t=' + encodeURIComponent(g.q.token))}" target="_blank" rel="noopener">${esc(S.askPlay)}</a></div>`).join('');
  $('qs').hidden = false; }
 refreshQs();
 /* ----- v5: the voice card ----- */
 function vcShow() { $('vcState').innerHTML = VC ? ' · ' + esc(S.vcOn) + ` <button class="dk-link" type="button" data-r="vcForget">${esc(S.vcForget)}</button>` : '';
  const f = $('vcForget'); if (f) f.onclick = () => { VC = null; ls('dk.vc', null); vcShow(); }; }
 vcShow(); let VCT = null, VMR = null, VT0 = 0, VTK = null, VBUSY = false;   // VBUSY: as RBUSY, for the voice card's recorder
 $('vcOpen').onclick = async () => { await loadLyrics(); const t = LY && LY.s && LY.s.t23; if (!t || !t.ln || t.ln.length < 2) { err(S.vcNoText); return; }
  VCT = {words: t.l[0] + ' ' + t.l[1], nikud: t.ln[0] + ' ' + t.ln[1]}; $('vcText').innerHTML = esc(t.ln[0]) + '<br>' + esc(t.ln[1]); $('vcSay').textContent = ''; $('vcSay').className = 'dk-say'; $('vc').hidden = false; scrollTo('vc'); };
 $('vcClose').onclick = () => { $('vc').hidden = true; };
 $('vcRec').onclick = async () => { if (VMR && VMR.state === 'recording') { VMR.stop(); return; } if (VBUSY) return; VBUSY = true; let st = null;
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(x => !x || MediaRecorder.isTypeSupported(x)), ch = []; const mr = new MediaRecorder(st, mt ? {mimeType: mt} : undefined); VMR = mr; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { VBUSY = false; st.getTracks().forEach(x => x.stop()); clearInterval(VTK); $('vcRec').textContent = S.record; vcCheck(new Blob(ch, {type: mr.mimeType || 'audio/mp4'})); };
   mr.start(250); VT0 = Date.now(); $('vcSay').textContent = ''; $('vcRec').textContent = S.stop + ' · 0.0 s';
   VTK = setInterval(() => { $('vcRec').textContent = S.stop + ' · ' + ((Date.now() - VT0) / 1000).toFixed(1) + ' s'; if (Date.now() - VT0 > 40000 && mr.state === 'recording') mr.stop(); }, 200); }
  catch (e) { VBUSY = false; if (st) st.getTracks().forEach(x => x.stop()); err(S.micErr + e.message); } };
 async function vcCheck(blob) { if (!VCT) return; const b = $('vcBusy'); b.hidden = false; b.innerHTML = '<span class="dk-spin"></span><span>' + esc(S.vcBusy) + '…</span>'; $('vcRec').disabled = true;
  try { const r = await fetch(url('/check?' + new URLSearchParams({words: VCT.words, nikud: VCT.nikud, job: 1})), {method: 'POST', body: blob, headers: {'content-type': blob.type || 'application/octet-stream'}});
   let j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || r.status);
   for (let i = 0; j.job && i < 300; i++) { await new Promise(z => setTimeout(z, 1500)); const st = await (await fetch(url('/job/' + j.job), {cache: 'no-store'})).json(); if (st.state === 'done') j = st.result; else if (st.state === 'error' || st.state === 'gone') throw new Error(st.err || 'error'); }
   const hm = headMedian(j.take.words); const say = $('vcSay');
   if (hm == null || hm < .7) { say.className = 'dk-say warn'; say.textContent = S.vcUnclear; }
   else { const ok = new Set(['U>O', 'O>U', 'E>I', 'I>E']), pairs = new Set(); Object.values(j.vowels_nikud || {}).forEach(ds => ds.forEach(d => { const p = d.ref + '>' + d.you; if (ok.has(p)) pairs.add(p); }));
    VC = {pairs: [...pairs], head: Math.round(hm * 100) / 100, t: Date.now()}; ls('dk.vc', JSON.stringify(VC)); vcShow();
    say.className = 'dk-say ok'; say.textContent = VC.pairs.length ? fmt(S.vcDone, {pairs: VC.pairs.map(p => (S.vcPair || {})[p] || p).join(', ')}) : S.vcNothing; } }
  catch (e) { $('vcSay').className = 'dk-say bad'; $('vcSay').textContent = S.failed + e.message; }
  b.hidden = true; $('vcRec').disabled = false; }
 $('otherLine').onclick = () => { openStep('s2'); scrollTo('s2'); };
 /* ----- v7.1: the whole pizmon in one recording (server: /sing, sing.py). The words to sing from and a recorder of its own; then what was sung, line by line, in the order in which it was sung. A line that was not found is
    not spoken of: the singer may have left it out, or the ear lost it; a stretch where something was sung and no line was found is said as "I could not follow you here" ----- */
 const WMAX = 480; let WR = null, WBUSY = false, WTK = null, WBLOB = null, WLOCK = null, WN = 0, WD = null; const WME = Math.random().toString(36).slice(2, 12);   /* WN: which asking is the last one; WD: how much of the answer the page shows */
 const mmss = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
 const swBusy = t => { $('swBusy').hidden = !t; if (t) $('swBusy').innerHTML = '<span class="dk-spin"></span><span>' + esc(t) + '…</span>'; };
 function openWhole() { LINE = null; RESULT = null; fold('s2', esc(S.whole)); $('s3').hidden = true; $('s4').hidden = true; wholeReset(); $('sw').hidden = false; scrollTo('sw'); }
 function wholeReset() { wholeLeave(); err(''); $('swSing').hidden = false; $('swText').innerHTML = LINES.map(l => `<p>${esc(l.text)}</p>`).join(''); $('swHint').textContent = fmt(S.swHint, {m: WMAX / 60}); $('swNote').textContent = canRec ? S.swNote : S.noMic; $('swRec').hidden = !canRec;
  $('swSay').hidden = true; $('swKey').hidden = true; $('swOut').innerHTML = ''; $('swAgain').hidden = true; swBusy(''); }
 /* another step was opened: a recording that is running is dropped, and an answer that is still on its way is not shown */
 function wholeLeave() { WN++; if (WR && WR.state === 'recording') { WR.drop = true; WR.stop(); } }
 $('whole').onclick = () => openWhole(); $('swLines').onclick = () => { openStep('s2'); scrollTo('s2'); }; $('swAgain').onclick = () => { wholeReset(); scrollTo('sw'); };
 $('swRec').onclick = async () => { if (WR && WR.state === 'recording') { const m = WR; if (m.ending) return; m.ending = true; setTimeout(() => { if (m.state === 'recording') m.stop(); }, TAIL); return; } if (WBUSY) return; WBUSY = true; const my = WN; if (HIM) HIM.pause(); if (YOU) YOU.pause(); let st = null, T = 0;
  $('swRec').textContent = S.wait; $('swNote').textContent = S.opening; err('');
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}}); if (my !== WN) { WBUSY = false; st.getTracks().forEach(t => t.stop()); $('swRec').textContent = S.record; return; }
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(t => !t || MediaRecorder.isTypeSupported(t)), ch = []; const mr = new MediaRecorder(st, Object.assign({audioBitsPerSecond: 64000}, mt ? {mimeType: mt} : {})); WR = mr; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { WBUSY = false; st.getTracks().forEach(t => t.stop()); clearInterval(WTK); if (WLOCK) { try { WLOCK.release(); } catch (e) {} WLOCK = null; } $('swRec').textContent = S.record; $('swNote').textContent = S.swNote; if (!mr.drop) wholeCheck(new Blob(ch, {type: mr.mimeType || 'audio/mp4'})); };
   try { if (navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { if (mr.state === 'recording') WLOCK = l; else l.release(); }).catch(() => {}); } catch (e) {}   /* the screen stays on while he sings from it */
   let on = false; const go = () => { if (on || mr.state !== 'recording') return; on = true; T = Date.now(); $('swRec').textContent = S.stop + ' · 0:00'; $('swNote').textContent = S.swRec;
    WTK = setInterval(() => { const s = (Date.now() - T) / 1000; if (!mr.ending) $('swRec').textContent = S.stop + ' · ' + mmss(s); if (s > WMAX - 1 && mr.state === 'recording') mr.stop(); }, 250); };
   mr.onstart = () => setTimeout(go, 120); mr.start(1000); setTimeout(go, 600); }
  catch (e) { WBUSY = false; if (st) st.getTracks().forEach(t => t.stop()); $('swRec').textContent = S.record; $('swNote').textContent = S.swNote; err(S.micErr + e.message); } };
 $('swFile').onchange = e => { const f = e.target.files[0]; if (f) wholeCheck(f); e.target.value = ''; };
 async function wholeCheck(blob) { const my = ++WN; WD = null; WBLOB = blob; TAKE = null; if (TAKE_URL) URL.revokeObjectURL(TAKE_URL); TAKE_URL = URL.createObjectURL(blob); err(''); swBusy(S.swSend); $('swRec').disabled = true; const pid = P.id;
  try { const q = new URLSearchParams({pid, me: WME}); if (REC) q.set('ref', REC); const post = () => fetch(url('/sing?' + q), {method: 'POST', body: blob, headers: {'content-type': blob.type || 'application/octet-stream'}});
   let r; try { r = await post(); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); if (!canWhole()) throw new Error(S.wholeNo); r = await post(); }
   const j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || ('server said ' + r.status)); if (my !== WN) return;
   const out = await waitJob(j.job, t => { if (my === WN) swBusy(t); }, p => { if (my === WN) wholeShow(p, false); }, 1200000); if (my !== WN) return;
   wholeShow(out, true); if (typeof opts.onWhole === 'function') { try { opts.onWhole(out, {pid, rec: REC}); } catch (e) {} } }
  catch (e) { if (my === WN) { err(S.failed + e.message); $('swAgain').hidden = $('swSing').hidden !== true; } }
  finally { $('swRec').disabled = false; if (my === WN) swBusy(''); } }
 function wholeShow(j, done) { if (!done && WD === j.done) return; WD = j.done; const c = j.count || {lines: 0, words: 0, ok: 0, unsure: 0, off: 0}, say = $('swSay'), rows = j.lines.map((l, n) => ({t: l.from, l, n})).concat((j.lost || []).map(x => ({t: x.from, x}))).sort((a, b) => a.t - b.t);
  if (!$('swSing').hidden) { $('swSing').hidden = true; scrollTo('sw'); } say.hidden = false; $('swKey').hidden = !j.lines.length; $('swAgain').hidden = !done;
  if (!j.lines.length) { say.className = 'dk-say warn'; say.textContent = S.swNone; }
  else if (!done) { say.className = 'dk-say'; say.textContent = fmt(S.swFound, {n: j.todo}); }
  else { say.className = 'dk-say' + (c.off || c.unsure || !c.words ? '' : ' ok'); say.innerHTML = esc(fmt(c.lines === 1 ? S.swDone1 : S.swDone, {ok: c.ok, N: c.words, n: c.lines})) + (c.off ? ` <span class="dk-wn bad">${esc(fmt(S.swOff, {n: c.off}))}</span>` : '') + (c.unsure ? ' ' + esc(fmt(S.swDim, {n: c.unsure})) : ''); }
  $('swOut').innerHTML = rows.map(({l, n, x}) => { if (x) return `<div class="dk-wl by"><div class="dk-wh"><span>${mmss(x.from)}</span><span>${esc(S.swLost)}</span><button class="dk-link" type="button" data-you="${x.from},${x.to}">${esc(S.swYou)}</button></div></div>`;
   const raw = l.words.every(w => w.m == null), wait = l.kind === 'line' && raw && !l.err && !done, him = l.words.map(w => w.him).filter(Boolean), nt = [], off = l.words.filter((w, i) => w.m === 'off' && !l.swapped.some(s => s === i || s + 1 === i));
   if (l.kind !== 'line') nt.push(['', esc(l.kind === 'begun' ? S.swBegun : S.swEnd)]); if (l.err) nt.push(['', esc(S.swErr)]); if (l.say) nt.push(['', esc(S.swBad)]); else if (l.part) nt.push(['', esc(l.part === 'end' ? S.swPartEnd : S.swPartStart)]); if (off.length) nt.push(['bad', fmt(esc(S.swMiss), {off: off.map(w => he(w.w)).join(', ')})]);
   l.swapped.forEach(s => nt.push(['bad', fmt(esc(S.swapped), {a: he(l.words[s].w), b: he(l.words[s + 1].w)})])); if (NOTES.l) l.words.forEach(w => (w.throat || []).forEach(ch => nt.push(['', he(w.w) + ': ' + esc(ch === 'ע' ? S.ayinAlef : S.hetPlain) + practice(ch)])));
   return `<div class="dk-wl${wait ? ' wait' : l.kind !== 'line' ? ' by' : ''}"><div class="dk-wh"><span>${esc(fmt(S.lineN, {k: l.k + 1}))} · ${mmss(l.from)}</span><button class="dk-link" type="button" data-you="${l.from},${l.to}">${esc(S.swYou)}</button>`
    + (him.length ? `<button class="dk-link" type="button" data-him="${him[0][0]},${him[him.length - 1][1]}">${esc(S.swHim)}</button>` : '') + (l.kind === 'line' ? `<button class="dk-link" type="button" data-one="${l.k}" aria-label="${esc(fmt(S.swOneL, {k: l.k + 1}))}">${esc(S.swOne)}</button>` : '') + '</div>'
    + `<p class="dk-ww" lang="he">${l.words.map((w, i) => `<button class="dk-wd ${w.m || (l.part && w.m == null ? 'not' : '')}" type="button" data-w="${n},${i}"${w.m === 'off' ? ` aria-label="${esc(w.w + ': ' + S.labelGone)}"` : w.m === 'unsure' ? ` aria-label="${esc(w.w + ': ' + S.labelDim)}"` : ''}>${esc(w.w)}</button>`).join(' ')}</p>`
    + nt.map(([k, h]) => `<p class="dk-wn ${k}">${h}</p>`).join('') + '</div>'; }).join('') + (done && (j.unheard || []).length ? `<p class="dk-hint">${esc(fmt(S.swUnheard, {list: j.unheard.map(k => k + 1).join(', ')}))}</p>` : '') + (done && j.of > j.followed ? `<p class="dk-hint">${esc(fmt(S.swPart, {n: j.of - j.followed}))}</p>` : '');
  const two = s => s.split(',').map(Number), one = b => $('swOut').querySelectorAll('.dk-wd').forEach(x => x.classList.toggle('sel', x === b)); let WT = 0;
  $('swOut').querySelectorAll('[data-you]').forEach(b => b.onclick = () => { const [a, z] = two(b.dataset.you); if (HIM) HIM.pause(); playYou(Math.max(0, a - .2), z + .3); });
  $('swOut').querySelectorAll('[data-him]').forEach(b => b.onclick = () => { const [a, z] = two(b.dataset.him); if (YOU) YOU.pause(); playHim(a - .15, z + .3); });
  $('swOut').querySelectorAll('[data-one]').forEach(b => b.onclick = () => pickLine(LINES[+b.dataset.one]));
  $('swOut').querySelectorAll('.dk-wd').forEach(b => b.onclick = () => { const [n, i] = two(b.dataset.w), w = j.lines[n].words[i], me = () => { if (w.you) playYou(Math.max(0, w.you[0] - .15), w.you[1] + .15); }; one(b); clearTimeout(WT); if (YOU) YOU.pause();
   if (w.him) { playHim(w.him[0] - .1, w.him[1] + .1); WT = setTimeout(me, (w.him[1] - w.him[0] + .55) * 1000); } else me(); }); }
 health();
 return {open: id => { LY ? openP(id) : null; }, get result() { return RESULT; }};
}
window.Dikduk = Object.assign(window.Dikduk || {}, {mount, strings: (window.Dikduk && window.Dikduk.strings) || {}, version: '7.1'});
function auto() { document.querySelectorAll('[data-dikduk]').forEach(el => { if (el.dataset.dkMounted) return; el.dataset.dkMounted = '1'; mount(el, {api: el.dataset.api, pz: el.dataset.pz, th: el.dataset.th, line: el.dataset.line, rec: el.dataset.rec, archive: el.dataset.archive, strict: el.dataset.strict, letters: el.dataset.letters, follow: el.dataset.follow, notes: el.dataset.notes, hint: el.dataset.hint, whole: el.dataset.whole}); }); }   // data-api may hold several servers, space-separated
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else auto();
})();
