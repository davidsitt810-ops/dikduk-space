/* Dikduk checker — drop-in for a site page.
   <div id="dikduk"></div>
   <script src="embed.js"></script>
   <script>Dikduk.mount(document.getElementById('dikduk'), {api:'https://davidsitt-pizmonim-dikduk.hf.space', pz:'200', line:3});</script>
   or simply <div data-dikduk data-api="https://…hf.space" data-pz="200" data-line="3"></div> and the script mounts it.
   Options: api (the checker server — or several, an array or a space-separated string: the first one is used when its
   /health answers within 1.5 s (another one only after that, or once the first has failed), so a fast home server can come first and the Space second as the fallback; if a check cannot reach
   the chosen one, the others are asked once more), pz | th (pizmon id | Tehillim perek), line (1-based), rec (hazzan recording file),
   lyrics (the site's lyrics object or a URL — saves a fetch), archive (base URL of the archive mp3s), follow (true: words light up while recording, on any line and even on a slow server; false: never; default: on a fast server, on Tehillim),
   notes ('words' | 'letters' | 'all': which notes show at first), strict (1/true/on/yes: start with the
   strict check on — data-strict="1"; the person can switch it under the result, and their own last choice wins over this), letters (where the "practice ע ›" links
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
 color:var(--fg);background:var(--bg);box-shadow:0 0 0 12px var(--bg);font-family:var(--ui);font-size:16px;line-height:1.45;display:flex;flex-direction:column;gap:12px;max-width:560px;box-sizing:border-box}
.dk *{box-sizing:border-box}
.dk .dk-top{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.dk .dk-lede{margin:0;color:var(--mute);font-size:14px;max-width:34ch}
.dk .dk-pill{flex:none;font-size:12px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);color:var(--mute);white-space:nowrap}
.dk .dk-pill.ok{border-color:var(--good);color:var(--good)}.dk .dk-pill.bad{border-color:var(--bad);color:var(--bad)}.dk .dk-pill.wait{border-color:var(--warn);color:var(--warn)}
.dk .dk-err{color:var(--bad);font-size:14px;margin:0;padding:10px 12px;border:1px solid var(--bad);border-radius:10px}.dk .dk-err:empty{display:none}
.dk .dk-vh{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden;margin:0;padding:0}.dk .dk-up{position:relative}.dk .dk-up:focus-within .dk-link{outline:2px solid var(--gold);outline-offset:2px}
.dk .dk-step{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px}
.dk [hidden]{display:none!important}
.dk h3{font-family:var(--ui);font-weight:600;font-size:19px;line-height:1.25;margin:0 0 12px;display:flex;align-items:center;gap:10px;color:var(--fg)}
.dk h4{font-family:var(--ui);font-weight:500;font-size:14px;line-height:1.3;color:var(--mute);margin:14px 0 6px}
.dk .dk-n{flex:none;width:26px;height:26px;border-radius:50%;background:var(--gold);color:var(--ink);font-family:var(--ui);font-weight:700;font-size:14px;line-height:26px;text-align:center}
.dk .dk-sum{display:flex;align-items:center;gap:10px;font-size:15px;color:var(--mute)}
.dk .dk-sum .dk-n{background:transparent;color:var(--gold);border:1px solid var(--gold);line-height:24px}
.dk .dk-sum .dk-txt{flex:1;min-width:0;display:flex;gap:.3em;overflow:hidden;white-space:nowrap;color:var(--fg)}.dk .dk-sum .dk-txt .dk-he{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}
.dk .dk-he{font-family:var(--he);direction:rtl;unicode-bidi:isolate}
.dk .dk-link{font-family:var(--ui);font-weight:500;font-size:14px;line-height:normal;color:var(--gold);background:none;border:0;padding:4px 2px;cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.dk .dk-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.dk .dk-hint{font-size:13px;color:var(--mute);margin:8px 0 0}
.dk input[type=text],.dk select{font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:11px 12px;min-width:0;min-height:46px}
.dk .dk-seg{display:flex;border:1px solid var(--line);border-radius:999px;padding:3px;margin-bottom:10px}
.dk .dk-seg button{flex:1;font-family:var(--ui);font-weight:500;font-size:15px;line-height:normal;color:var(--mute);background:transparent;border:0;border-radius:999px;padding:9px 10px;cursor:pointer}
.dk .dk-seg button.on{background:var(--gold);color:var(--ink);font-weight:700}
.dk .dk-btn{font-family:var(--ui);font-weight:500;font-size:15px;line-height:normal;color:var(--fg);background:transparent;border:1px solid var(--line);border-radius:999px;padding:10px 16px;min-height:44px;cursor:pointer}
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
.dk [data-r=noisy],.dk [data-r=vlost]{margin:2px 0 14px}
.dk .dk-strict{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--mute,inherit);margin:-4px 0 12px;cursor:pointer}.dk .dk-strict input{width:18px;height:18px;accent-color:var(--gold);margin:0}
.dk .dk-after{display:flex;gap:8px;margin-top:14px}.dk .dk-after .dk-btn{flex:1;margin-top:0}
`;
const T = {   /* every piece of text, so a site can translate or reword (Dikduk.strings) */
 lede: 'Pick a line, hear the hazzan, sing it, and see word by word how it went.', ready: 'Ready', waking: 'Waking the server…', down: 'Server not reachable',
 downMsg: 'The server did not answer. It may be waking up: the checker keeps trying.', s1: 'What will you sing?', pz: 'A pizmon', th: 'Tehillim',
 pzPh: 'Pizmon number, e.g. 200', thPh: 'Perek number, e.g. 23', open: 'Open', pzHint: 'You can also type a few words of the pizmon.',
 thHint: 'Perakim with Rabbi Alouf’s recording to compare with: {list}. Other perakim are checked against the nikud only.', change: 'Change',
 s2: 'Pick a line', hearHint: '▶ plays the hazzan’s recording of that line.', comparedWith: 'Compared with', main: '(main)',
 noTh: 'Rabbi Alouf’s recording of this perek is not on the server, so there is no hazzan to hear; the words and vowels are checked against the nikud.',
 noRec: 'No synced recording of this pizmon: the words are checked on their own.', comparedOne: 'Compared with the recording {rec}.',
 s3: 'Sing it', hearLine: '▶ Hear the hazzan sing it', record: '● Record', stop: '■ Stop', recNote: 'Sing or read the line, then tap Stop.',
 recording: 'Recording… tap Stop when you are done.', noTime: 'There is no hazzan recording for this line, so the check looks at your words on their own.',
 doubt: 'I am not sure where the hazzan sings this line in this recording, so the check looks at your words on their own.', doubtElse: ' To hear it sung, tap Change above and choose “{rec}”.',
 noMic: 'This browser cannot record. Open this page in Safari or Chrome, or record with Voice Memos and upload the file here.', micErr: 'The microphone could not be used: ', micNo: 'The microphone is blocked for this page. Allow it in the browser’s settings, or record with Voice Memos and upload the file here.',
 recorded: 'Recorded', longest: ' (stopped: 40 seconds is the longest)', only40: ' Only the first 40 seconds of this recording were checked.', loaded: 'Loaded', play: '▶ Play it back', again: 'Record again', check: 'Check my singing', upload: 'Upload a recording instead',
 yourRec: 'Your recording', sending: 'sending your recording', working: 'working', ahead: ' ahead of you', failed: 'The check did not go through: ', badFile: 'that file could not be read as a recording. Choose another one, or record here.', tooShort: 'the recording is too short. Sing the whole line, then tap Stop.',
 badAnswer: 'the server did not answer properly. Your recording is still here: wait a minute, then tap Check again.', noNet: 'no connection to the server. Your recording is still here: tap Check again.',
 lost: 'the server lost the check (it may have restarted) — check again', tooLong: 'the server took more than 7 minutes',
 s4: 'How it went', tap: 'Tap a word to hear the hazzan sing it, then you.', tapYou: 'Tap a word to hear yourself.', throatH: 'Throat letters ע and ח', you: 'you', hazzan: 'the hazzan',
 singAgain: 'Sing it again', otherLine: 'Another line', noPz: 'No pizmon {id} here.', noPerek: 'No perek {n} here.', typeSth: 'Type a number, or a few Hebrew words.', typeTh: 'Type a perek, e.g. 23, a pasuk, e.g. 23:4, or a few Hebrew words.', notFoundTh: 'No perek with those words.',
 notFound: 'No pizmon with those words.', notLoaded: 'The words have not loaded yet — wait a moment and tap Open again.',
 allOkRef: 'Every word came through as the hazzan sings it.', allOk: 'Every word came through.', noRef: ' (The hazzan’s recording could not be used, so you were not compared with him.)',
 someOff: '{n} of {N} words came through. Not heard: {off}', someGone: '{n} of {N} words came through. Missing: {off}', someCame: '{n} of {N} words came through', outOfOrder: '. Out of order: {sw}', dim: '. I couldn’t hear clearly: {uns}', dimOnly: '{n} of {N} words came through. I couldn’t hear {uns} clearly.',
 dimMany: '{n} of {N} words came through. I couldn’t hear {uns} clearly: try again with the phone closer to your mouth.', few: 'The words are there, with a few things to hear.', fewOf: '{n} of {N} words came through, with a few things to hear.', fewDim: ' I couldn’t hear {uns} clearly.', short: ' Too short for me to check: {sh}.',
 wOff: 'not heard where it belongs', wGone: 'missing: I heard the words around it, but not this one', notHeard: ' not heard', ayinAlef: 'the ע was said like alef', hetPlain: 'the ח was not from the throat',
 tavSamekh: 'the ת sounded like a samekh', vowHaz: 'you sang {you} where the hazzan sings {ref}', vowNik: 'you sang {you} where the nikud says {ref}',
 thThroat: 'from the throat ✓', thAlef: 'said like alef ✕', thPlain: 'not from the throat ✕', thUnsure: 'not sure', labelOk: '✓', labelDim: 'couldn’t hear', labelOff: 'not heard', labelGone: 'missing', labelSwapped: 'out of order', labelShort: 'too short to check',
 lineN: 'Line {k}', pizmonN: 'Pizmon {id}', tehillimN: 'Tehillim {n}', swapped: '{a} and {b} seem swapped',
 wrongLine: 'This does not sound like this line. Check that you picked the right line, then try again.',
 cantHear: 'I could not make out the words of this line in the recording. Check that it is the right line, then try again a little closer to the phone, without music in the background.',
 wrongLineIs: 'This does not sound like this line.', cantHearIs: 'I could not make out the words of this line in the recording.', other: ' It sounds like another line of this text: {line}. Check that you picked the right line, then try again.',
 strictL: 'Strict check: only what is clearly right counts', labelUnclear: 'not clear', wUnclear: 'not clearly right', maybe: 'I could not hear this word well, so I may be wrong: ',
 someOffStrict: '{n} of {N} words came through clearly. Not clearly right: {off}', ayinUnclear: 'the ע was not clearly from the throat', hetUnclear: 'the ח was not clearly from the throat', thUnclear: 'not clearly ✕',
 strictUnclear: 'This take is not clear enough for a strict check. Record again in a quiet room, phone close to your mouth — or turn the strict check off.',
 noisyVowels: 'There is background noise in this recording, so your vowels were not checked this time. Try a quieter spot, with the phone close to your mouth.',
 noisyWords: 'There is background noise in this recording. Try a quieter spot, with the phone close to your mouth.',
 unclearVowels: 'Your vowels were not checked this time: the recording was not clear enough for that. Try again with the phone close to your mouth.',
 partVowels: 'Your vowels were only partly checked this time: the recording was not clear enough for that. Try again with the phone close to your mouth.',
 noisyPart: 'There is background noise in this recording, so your vowels were only partly checked this time. Try a quieter spot, with the phone close to your mouth.',
 practice: 'practice {c} ›', shvaNa: 'say a short “e” after the {c} (shva na)', shvaNah: 'no vowel after the {c} — its shva is silent (shva nah)',
 shvaWhy: {start: 'a shva at the start of a word is said', second: 'the second of two shvas in a row is said', twin: 'a shva under the first of two identical letters is said',
  dagesh: 'a shva under a doubled letter (dagesh) is said', short: 'after a short vowel the shva closes the syllable', first: 'the first of two shvas in a row is silent',
  final: 'a shva at the end of a word is silent', hazzan: 'listen to the hazzan here'},
 notesL: 'Notes on:', notesLetters: 'letters ע ח ת', notesVowels: 'vowels & shva', histL: 'Your tries on this line: ', bothLine: '▶ The hazzan, then you', scoreLine: 'Score {s}/100 · how sure: {sure}%',
 dismiss: 'Not my mistake — hide this note', shareQ: 'Help fix the checker: send this recording, with the note you hid?', shareYes: 'Send it', shareNo: 'No thanks',
 shareDone: 'Sent — thank you. It goes into the next round of training.', shareFail: 'Could not send it: ',
 askBtn: 'Ask a hazzan to listen', askNote: 'What should he listen for? (optional)', askContact: 'Your name or email, so he can reach you (optional)', askSend: 'Send', askCancel: 'Cancel',
 askSent: 'Sent. His answer will show here, at the top of the checker.', askFail: 'Could not send it: ', askMine: 'Your questions to a hazzan', askWaiting: 'waiting for an answer', askAway: 'the server did not answer just now, so I cannot see if there is a reply',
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
<p class="dk-err" data-r="err" role="alert"></p><p class="dk-vh" data-r="live" role="status"></p>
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
  <p class="dk-hint dk-up"><label class="dk-link" data-r="fileLab"></label><input type="file" class="dk-vh" data-r="file" accept="audio/*,video/*"></p>
  <p class="dk-hint" data-r="vcRow"><button class="dk-link" type="button" data-r="vcOpen"></button><span data-r="vcState"></span></p>
 </div>
</section>
<section class="dk-step" data-r="s4" hidden>
 <div class="dk-body">
  <h3><span class="dk-n">4</span><span data-t="s4"></span></h3>
  <p class="dk-say" data-r="say"></p>
  <p class="dk-hint" data-r="noisy" hidden></p>
  <p class="dk-hint" data-r="vlost" hidden></p>
  <p class="dk-score" data-r="score" hidden></p>
  <label class="dk-strict"><input type="checkbox" data-r="strict"><span data-t="strictL"></span></label>
  <div class="dk-opts"><span data-t="notesL"></span><label class="dk-strict"><input type="checkbox" data-r="nLet"><span data-t="notesLetters"></span></label><label class="dk-strict"><input type="checkbox" data-r="nVow"><span data-t="notesVowels"></span></label></div>
  <div class="dk-words" data-r="res"></div>
  <p class="dk-hint" data-r="tap"></p>
  <button class="dk-btn" type="button" data-r="bothLine" hidden></button>
  <ul class="dk-notes" data-r="notes"></ul>
  <div class="dk-share" data-r="share" hidden><p data-r="shareP"></p><div class="dk-row" data-r="shareRow"><button class="dk-btn gold" type="button" data-r="shareYes"></button><button class="dk-btn" type="button" data-r="shareNo"></button></div></div>
  <p class="dk-hint" data-r="hist"></p>
  <div class="dk-sub" data-r="thP" hidden><h4 style="margin-top:0" data-t="throatH"></h4><div data-r="th"></div></div>
  <div class="dk-ask"><button class="dk-btn wide" type="button" data-r="askBtn"></button>
   <div data-r="askForm" hidden><textarea data-r="askNote" rows="2"></textarea><input type="text" data-r="askContact" autocomplete="off"><div class="dk-row"><button class="dk-btn gold" type="button" data-r="askSend"></button><button class="dk-btn" type="button" data-r="askCancel"></button></div></div>
   <p class="dk-hint" data-r="askMsg"></p></div>
  <div class="dk-after"><button class="dk-btn gold" type="button" data-r="againLine"></button><button class="dk-btn" type="button" data-r="otherLine"></button></div>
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
 if (root._dkStop) root._dkStop();   /* mounted again on the same element: the one before stops (its recorder, its sounds, the answer it waits for) */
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
 root.querySelector('.dk-lede').textContent = S.lede; $('srv').textContent = S.waking;
 root.querySelectorAll('[data-change]').forEach(b => { if (!b.textContent) b.textContent = S.change; });
 $('kindPz').textContent = S.pz; $('kindTh').textContent = S.th; $('go').textContent = S.open; $('hearLine').textContent = S.hearLine; $('recBtn').textContent = S.record;
 $('playTake').textContent = S.play; $('again').textContent = S.again; $('check').textContent = S.check; $('fileLab').textContent = S.upload;
 $('againLine').textContent = S.singAgain; $('otherLine').textContent = S.otherLine;
 $('bothLine').textContent = S.bothLine; $('shareYes').textContent = S.shareYes; $('shareNo').textContent = S.shareNo; $('askBtn').textContent = S.askBtn; $('askSend').textContent = S.askSend; $('askCancel').textContent = S.askCancel;
 $('askNote').placeholder = S.askNote; $('askContact').placeholder = S.askContact; $('vcOpen').textContent = S.vcLink; $('vcRec').textContent = S.record; $('vcClose').textContent = S.vcClose;
 const fid = 'dkf' + Math.random().toString(36).slice(2, 8); $('file').id = fid; $('fileLab').htmlFor = fid;
 let USED = false; for (const n of ['pointerdown', 'keydown']) root.addEventListener(n, () => { USED = true; }, true);
 const err = t => { $('err').textContent = t || ''; if (t && USED) $('err').scrollIntoView({behavior: 'smooth', block: 'center'}); };   /* the message stands at the top of the checker: bring it into view, but never move the site's page by itself at load */
 /* the person's own last choice (dk.strict '1'/'0') wins over the site's default (strict: 1/true/on/yes) */
 let STRICT = (() => { let st = null; try { st = localStorage.getItem('dk.strict'); } catch (e) {} if (st === '1' || st === '0') return st === '1';
  return opts.strict === true || /^(1|true|on|yes)$/i.test(String(opts.strict == null ? '' : opts.strict).trim()); })();
 let SRV = null, LY = null, P = null, REC = opts.rec || null, LINE = null, TAKE = null, RESULT = null, KIND = opts.th ? 'th' : 'pz', TAKE_URL = null;
 /* v5 — what to check (Tarteel's tashkeel switch): letter notes, vowel & shva notes; opts.notes = 'words' | 'letters' | 'all' */
 const ls = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { return null; } };
 const NOTES = (() => { const o = String(opts.notes || '').toLowerCase(); if (o === 'words') return {l: false, v: false}; if (o === 'letters') return {l: true, v: false}; if (o === 'all') return {l: true, v: true};
  const st = ls('dk.notes'); return st ? {l: st.includes('l'), v: st.includes('v')} : {l: true, v: true}; })();
 /* v5 — the voice card (Kriah Listener): vowel confusions the ear makes on this voice, learned once from Tehillim 23:1-2 */
 let VC = (() => { try { return JSON.parse(ls('dk.vc') || 'null'); } catch (e) { return null; } })();
 /* v5 — notes the person hid (Tarteel: remove a wrong flag), and whether they already sent this take */
 let HIDDEN = new Set(), SHARED = false, LAST = {ok: 0, n: 0, marks: [], notes: []};
 /* ----- steps ----- */
 const STEPS = ['s1', 's2', 's3', 's4'];
 const fold = (id, html) => { const s = $(id); s.querySelector('.dk-body').hidden = true; const sum = s.querySelector('.dk-sum'); if (sum) { sum.hidden = false; if (html != null) sum.querySelector('.dk-txt').innerHTML = html; } };
 /* opening a step leaves the take behind: a running recording is stopped and thrown away (it went on with no Stop in sight, and was then judged
    as the next line), and an answer still on its way is dropped when it comes (it was shown, and saved, as the verdict of the next line) */
 const openStep = id => { stopRec(); TAKE = null; const s = $(id); s.hidden = false; s.querySelector('.dk-body').hidden = false; const sum = s.querySelector('.dk-sum'); if (sum) sum.hidden = true; for (const k of STEPS.slice(STEPS.indexOf(id) + 1)) $(k).hidden = true; err(''); };
 const scrollTo = id => { if (!USED) return; try { $(id).scrollIntoView({behavior: 'smooth', block: 'start'}); } catch (e) {} };   /* the site's page is moved only after the person has used the checker */
 root.querySelectorAll('[data-change]').forEach(b => b.onclick = () => { const id = b.dataset.change; if (id === 's3') resetTake(); openStep(id); scrollTo(id); });
 /* ----- step 1 ----- */
 function kindHint() { const th = KIND === 'th'; $('kindPz').setAttribute('aria-pressed', !th); $('kindTh').setAttribute('aria-pressed', th); $('pid').placeholder = th ? S.thPh : S.pzPh; const have = (SRV && SRV.ears && SRV.ears.tehillim_perakim) || TH_AUDIO; $('pidHint').textContent = th ? fmt(S.thHint, {list: have.join(', ')}) : S.pzHint; }
 $('kindPz').onclick = () => { KIND = 'pz'; $('kindPz').classList.add('on'); $('kindTh').classList.remove('on'); kindHint(); $('pid').focus(); };
 $('kindTh').onclick = () => { KIND = 'th'; $('kindTh').classList.add('on'); $('kindPz').classList.remove('on'); kindHint(); $('pid').focus(); };
 if (KIND === 'th') { $('kindTh').classList.add('on'); $('kindPz').classList.remove('on'); }
 async function health() { const el = $('srv'); el.className = 'dk-pill wait'; el.textContent = S.waking;
  try { SRV = await pickApi(); await loadLyrics(); if (!LY) throw new Error('no words yet'); el.className = 'dk-pill ok'; el.textContent = S.ready; if ($('err').textContent === S.downMsg) { err(''); refreshQs(); } kindHint(); if (!P) fromOpts(); }
  catch (e) { el.className = 'dk-pill bad'; el.textContent = S.down; if ($('err').textContent !== S.downMsg) err(S.downMsg); if (root.isConnected) setTimeout(health, 8000); } }
 async function loadLyrics() { if (LY && !LY._fallback) return; try { if (opts.lyrics && typeof opts.lyrics === 'object') { const own = opts.lyrics; LY = Object.keys(own.s || {}).some(id => /^t\d+$/.test(id)) ? own : await fetch(url('/lyrics')).then(r => r.json()).then(j => { const th = {}; for (const id in j.s) if (/^t\d+$/.test(id)) th[id] = j.s[id]; return Object.assign({}, own, {s: Object.assign(th, own.s)}); }).catch(() => own); }   /* the site's own words have no Tehillim: those come from the server */
  else { const r = await fetch(typeof opts.lyrics === 'string' ? opts.lyrics : url('/lyrics')), j = await r.json(); if (!r.ok || !j.s) throw new Error('no words'); LY = j; } } catch (e) {} }   /* _fallback: the server has only its own Tehillim so far, so ask again */
 /* lines whose place in a recording is doubtful: the scan of every timed line (tools/sync_findings.json) hears another line there, or the piece is under 1.5 s.
    pizmon:line@start,… (lines from 0, starts in tenths of a second). Such a line gets no ▶ and is checked on its words alone: the wrong piece was played as his
    singing of it, and the singer held against it. A start or a line number mended on the site no longer matches, so the line comes back by itself */
 const DOUBT = new Set('4:2@193 5:0@132,1@206 12:2@254 15:17@266,31@752,57@1625 17:0@120,1@181,2@239,3@287,10@778,12@744,13@1487 20:3@268 21:11@519 26:1@252,4@85,6@505,8@611,13@992,19@1740,20@1757 29:2@241,8@599,12@627,12@684,18@919,18@964,19@980,20@693 31:9@1999 33:3@226 34:1@214,1@220,2@204,3@229,4@265,8@497,11@721,16@1317,17@1414,18@1438 36:0@185 37:10@1119 38:1@171,2@202 44:1@207 45:1@193,2@238,22@415 49:1@182 52:17@565 54:4@1445 57:2@244 60:0@89,3@174,4@205,5@231 61:1@332,11@467 62:2@158 65:1@136,2@166,3@199 67:0@27,14@911,24@1094 68:0@27,10@394,14@536,17@524,17@606,21@807 69:0@52,0@68,1@97,1@113,2@135,4@193,6@705,8@381,14@513,14@518,20@798,20@831 70:11@407 72:2@99,4@154,5@181,25@561,27@1283 75:1@159,19@754,29@1174,40@1635 106:20@1069,33@1788,37@2000,38@2044,39@2084 107:1@220,2@271,8@693,9@68,10@128 108:0@95,1@159,4@459,5@597,12@1066,14@1202,17@1457,18@1625,22@1912 112:3@430 114:3@246 123:5@1080 124:9@662 125:0@66,7@838 127:0@143,11@2924 131:10@1677 132:1@183 133:0@111,1@136,2@168,3@188,9@312,14@430,15@492,16@509,18@675,19@826,20@849,21@872 134:0@43,17@722,18@734 135:2@464,4@114 138:1@151,3@184,8@295,9@307,12@505,13@517 140:1@162,2@186,14@445 141:0@255,1@287,2@307,5@429 142:2@215,2@326,3@286,9@779,10@862,11@935 144:2@147,3@168,4@214 145:18@685 147:13@919,15@718,15@1101 148:0@75,1@135,2@197 149:6@744 151:1@111,2@179,6@310 153:0@97,2@230,3@241 157:6@402,18@1154,19@1197,19@1224,20@1259 159:5@276 162:0@62,4@253,23@1827,24@1863 163:1@80,2@90,20@880,39@1527,49@1893,50@1905,62@2369,63@2393,66@2474 164:0@163,1@140,1@144,2@236,9@1080,16@388 165:3@108,5@196 166:1@153 167:1@288 169:0@286,15@2804 170:1@157 173:1@451 174:0@56,1@116,2@166 177:1@100 181:1@180,2@201,3@327,3@529,4@251,7@614,15@719 182:14@596 189:0@47,0@204,1@72,1@115,2@101 192:17@856 200:2@189 201:0@42,2@308,4@491,6@684,13@1031,14@1058,15@1083 202:8@500,9@535,29@1539 203:13@714 204:0@63,2@98,3@136 205:2@816,7@723,14@829,16@986 207:0@85,0@125,1@219 212:3@217,4@232,5@244,7@232,9@218,13@434,14@448 213:8@407,9@421,10@431,11@728,16@922,22@1596,34@2005,40@2466 217:4@696,7@1041,8@998,8@1064 220:0@50,2@74,3@91,9@511,11@533,13@613 221:31@867,32@884 227:0@96 230:0@178 238:4@251,8@417 239:0@38,0@50,1@89,1@98,2@118,3@144,3@152,4@179,5@234,23@851,26@965 240:2@259,3@286,5@351,14@624 247:1@130,2@168,3@200,4@237 250:31@1956,49@2976 251:1@182 253:8@352 255:0@220,9@1031 257:1@118,2@174,3@202,4@228,5@280,6@297,7@310 260:1@261,4@541,6@2142 266:7@669 268:1@265,1@282,2@282,2@299,3@483 270:0@67,1@123,2@130,4@191,4@220,9@388 271:2@211,2@289,2@341,3@376,4@402,5@419,6@322,6@424,6@437,8@572,9@589,12@411,13@691,13@692,14@441,14@562,14@702,18@680,27@915,28@931,29@960,30@1277 273:7@500 275:1@133 277:2@205,5@421,6@441,8@403,8@1020,9@503 278:1@180,7@560 279:0@42,1@82,1@257,2@122,5@415,6@427,7@258,7@451,9@487 283:0@105,0@108,1@118,2@140 284:4@256,4@257,4@312,4@337,6@470,8@531 285:1@210,1@211,24@1309,45@2278,46@2311 288:4@1376 289:16@808 291:1@31 293:1@726,1@733,2@755,13@1619 300:5@487,6@524,17@1103,22@1754,25@1809,27@1921,27@2005 303:1@196,3@626 305:2@246 308:2@241,4@385 309:4@516 310:5@2005,6@2670,6@2711 311:0@308 312:6@880 314:0@235,1@243,3@726 321:5@1905,6@871,15@3878 325:4@702,5@736,23@2480 326:1@420 331:3@159 336:0@25,0@66,0@119,1@47,1@130,1@182,7@458,9@480,18@949,18@1013,19@1044,20@1107,21@1490,22@962 339:0@164,1@194,2@237,16@1853 340:0@0,1@19,1@41,2@69,3@104,13@492,14@519,20@679,21@695 341:0@247,1@127,2@179 342:5@522 343:6@1217 344:1@183,2@243 345:0@68,1@116,2@183,3@285,16@889 346:0@240,0@284,1@314,2@447,3@514,11@2013 350:1@218,2@200,3@265 356:1@26,1@93,2@133,3@167,4@296,5@230 358:5@238,6@251 360:1@7,2@298,3@346 361:3@429 368:4@0 378:6@461,7@488,9@620 386:4@559 387:0@39 389:0@396 392:4@571 395:0@85,1@126,2@199,3@210,4@258,18@3027 397:0@50,0@193,1@96,1@263,2@123,3@179 398:1@151,4@294,22@1036 399:1@124 408:0@308,1@321,1@346,5@1374,7@1594 413:0@113,9@1045 415:0@163 416:0@200,1@32,4@297,19@1014 419:3@972,10@3390 420:0@38,1@68,2@102,3@134,4@161,5@186,12@517,13@540,14@559,15@582 423:5@369,11@630,18@1036,20@676 424:2@322 425:1@18,5@240,10@516,11@541,13@587,14@1274,15@658,16@713,17@742,17@1445,20@901,21@932,33@756,34@790,34@2467,35@2534,37@918 427:0@225 431:1@93 436:4@520 437:24@1155,31@1953 438:1@50 439:3@309,5@405,28@2148 448:3@431 450:0@223 454:6@6900 456:13@2372 458:10@838,11@2433 464:0@49,1@77,2@109,3@138,4@169,5@198,6@232,7@261,8@309,11@423 466:1@152,2@226,13@766,14@792,16@854,17@932,18@960 467:6@638 468:0@45,0@56,1@68,1@78,2@110 471:0@49,0@57,1@93,2@145 472:1@115 473:0@868,1@72,1@162,2@94,2@450,3@145,3@474,6@731,8@227,9@241,9@908,13@1324,14@1342,15@1377,36@2383,40@2526 479:6@737,9@1004 483:2@189 484:1@176,12@766 485:0@298,1@308,2@329,3@340,4@368,5@391,5@645,8@680,11@751,12@1415,13@958,13@1444,14@979 490:2@193,3@220,6@442,10@621,11@465,21@726,26@1115 492:4@508,4@886,8@878,15@2017,16@1660,19@2397,20@2545,21@2699 493:3@155,3@176,4@199,4@3706,5@226,6@151,7@277,10@409,16@703,17@723,22@1834 495:0@31,2@85,7@425,28@1120 496:2@98,3@118,10@268,16@532,17@502 498:2@224,7@812 501:0@102,1@140,19@1621,26@728,27@762 503:5@418,34@619 505:0@153 507:22@990 508:0@37,6@647,21@751 509:3@326,6@1013 511:2@256,6@1056,7@1068 514:2@317 515:1@125 518:0@209,1@223,5@763 522:0@30,1@130,1@189,2@184,2@233,10@677,14@874,14@1036,21@1448,23@1933 524:7@295 525:0@285,6@681,6@1517,13@2173 527:13@738 528:1@105,2@162,3@241 529:0@201,9@913,10@957 532:0@145,3@407,4@429,5@454 533:0@93,0@148,1@158,1@202 536:1@90,2@90,5@162,10@577,18@954,28@1516 542:0@42,1@207,2@208,3@221,3@436,4@450,8@426,8@943,9@966,11@525 543:0@9,1@23,2@146,7@304,7@349,8@318 544:1@131,3@281,8@891 545:1@179,9@701 547:0@191 549:1@149 550:1@134 554:0@194,12@531,14@615,35@1989 555:2@231 556:9@250,15@398,16@410,22@562,27@674 557:0@119,1@166,9@3069 564:0@39,0@41,23@902,24@935 566:1@97 571:3@147 575:3@220,10@828 583:0@25,1@65,1@212,5@178,6@195,7@178,13@659,22@693 584:1@104 585:0@59,1@127,17@959 586:0@622,2@261,4@435,6@801,7@847,8@993 593:1@52 594:0@31,0@57,2@278,8@964,19@788 602:8@1194,10@1112 603:3@310 626:10@653 627:11@1133 391.01:7@1471 552.1:2@1038'.split(' ').flatMap(x => { const [p, l] = x.split(':'); return l.split(',').map(y => p + ':' + y); }));
 function recLines(pid, f) { const s = LY.s[pid]; const ev = (s.t && s.t[f] || '').split(';').filter(Boolean).map(x => x.split(',').map(Number)); const out = s.l.map((t, k) => ({k, text: t, t0: null, t1: null}));
  if (PHR[f]) { for (const [a, b, k] of PHR[f]) if (out[k] && out[k].t0 == null) { out[k].t0 = a; out[k].t1 = b; } return out; }
  for (let i = 0; i < ev.length; i++) { const [t, k] = ev[i]; if (k < 0 || !out[k] || out[k].t0 != null) continue; out[k].t0 = t / 10; out[k].t1 = i + 1 < ev.length ? ev[i + 1][0] / 10 : t / 10 + 8; }
  for (const l of out) if (l.t0 != null && DOUBT.has(pid + ':' + l.k + '@' + Math.round(l.t0 * 10))) { l.t0 = l.t1 = null; l.doubt = true; } return out; }
 /* what a doubtful line says, and where its hazzan can be heard: another recording in which the line has its place */
 const doubtSay = l => { const f = Object.keys(P.s.t || {}).find(f => f !== REC && recLines(P.id, f)[l.k].t0 != null); return S.doubt + (f ? fmt(S.doubtElse, {rec: nice(f)}) : ''); };
 const isTh = id => /^t\d+$/.test(String(id));
 const nice = f => String(f).replace(/\.mp3$/i, '').replace(/^tehillim-0*/, 'Rabbi Alouf, perek ').replace(/^extra-/, '');
 function openP(pid) { P = null; const s = LY && LY.s[String(pid)]; if (!s) { err(!LY || (LY._fallback && !isTh(pid)) ? S.notLoaded : isTh(pid) ? fmt(S.noPerek, {n: String(pid).slice(1)}) : fmt(S.noPz, {id: pid})); return; } P = {id: String(pid), s};
  const recs = Object.keys(s.t || {}); if (!REC || !recs.includes(REC)) REC = recs.includes(s.b) ? s.b : recs[0] || null;
  const haveTh = SRV && SRV.ears && SRV.ears.tehillim_perakim;   // the server's own list of perakim whose audio it has
  const noAudio = isTh(P.id) && SRV && SRV.ears && (haveTh ? !haveTh.includes(+P.id.slice(1)) : !SRV.ears.tehillim_audio); if (noAudio) REC = null;
  const label = isTh(P.id) ? fmt(S.tehillimN, {n: P.id.slice(1)}) : fmt(S.pizmonN, {id: P.id});
  fold('s1', esc(label)); $('ptitle').innerHTML = esc(label) + ' · ' + he(s.l[0]);
  if (!REC) $('recs').innerHTML = '<span class="dk-hint" style="margin:0">' + esc(isTh(P.id) ? S.noTh : S.noRec) + '</span>';
  else if (recs.length === 1) $('recs').innerHTML = '<span class="dk-hint" style="margin:0">' + esc(fmt(S.comparedOne, {rec: nice(REC)})) + '</span>';
  else { $('recs').innerHTML = '<label class="dk-hint" style="margin:0;display:flex;align-items:center;gap:8px;flex:1">' + esc(S.comparedWith) + ' <select style="flex:1;min-width:0;font-size:16px">' + recs.map(f => `<option value="${esc(f)}"${f === REC ? ' selected' : ''}>${esc(nice(f))}${f === s.b ? ' ' + esc(S.main) : ''}</option>`).join('') + '</select></label>';
   $('recs').querySelector('select').onchange = e => { REC = e.target.value; openP(pid); }; }
  const L = recLines(P.id, REC || recs[0] || null); if (noAudio) L.forEach(l => { l.t0 = null; l.t1 = null; });
  $('lines').innerHTML = L.map(l => `<div class="dk-lnrow"><button class="dk-hear" type="button" data-hear="${l.k}" ${l.t0 == null ? 'disabled' : ''} aria-label="▶ ${esc(fmt(S.lineN, {k: l.k + 1}))}">▶</button><button class="dk-ln" type="button" data-k="${l.k}" lang="he">${esc(l.text)}</button></div>`).join('');
  $('lines').querySelectorAll('.dk-ln').forEach(b => b.onclick = () => pickLine(L[+b.dataset.k]));
  $('lines').querySelectorAll('[data-hear]').forEach(b => b.onclick = () => { const l = L[+b.dataset.hear]; playHim(l.t0, l.t1); });
  openStep('s2'); }
 $('go').onclick = async () => { await loadLyrics(); if (!LY) { err(S.notLoaded); return; } const v = $('pid').value.trim(); $('hits').innerHTML = ''; if (!v) return; REC = null;
  if (/^t\s*\d+$/i.test(v)) { openP('t' + v.replace(/\D/g, '')); scrollTo('s2'); return; }
  if (/^\d+$/.test(v) || (KIND === 'pz' && /^\d+\.\d+$/.test(v))) { openP(KIND === 'th' ? 't' + v : v); scrollTo('s2'); return; }   /* five pizmonim have a dot in their number (34.9) */
  const pas = KIND === 'th' && /^(\d+)\s*[:.]\s*(\d+)$/.exec(v); if (pas) { openP('t' + pas[1]); const b = P && $('lines').querySelector(`.dk-ln[data-k="${pas[2] - 1}"]`); if (b) b.click(); else if (P) scrollTo('s2'); return; }
  const Q = heWords(v).map(heL); if (!Q.length) { err(KIND === 'th' ? S.typeTh : S.typeSth); return; }
  const hits = []; for (const id in LY.s) { if (isTh(id) !== (KIND === 'th')) continue; const W = heWords(LY.s[id].l.join(' ')).map(heL); let h = 0; for (const w of Q) if (W.some(t => t === w || (w.length >= 3 && t.includes(w)))) h++; if (h === Q.length) hits.push(id); if (hits.length > 12) break; }
  $('hits').innerHTML = hits.map(id => `<button class="dk-btn" type="button" data-id="${id}">${isTh(id) ? esc(fmt(S.tehillimN, {n: id.slice(1)})) : id} · ${he(LY.s[id].l[0].split(' ').slice(0, 4).join(' '))}</button>`).join('') || '<span class="dk-hint" style="margin:0">' + esc(KIND === 'th' ? S.notFoundTh : S.notFound) + '</span>';
  $('hits').querySelectorAll('button').forEach(b => b.onclick = () => { $('pid').value = b.dataset.id; openP(b.dataset.id); scrollTo('s2'); }); };
 $('pid').addEventListener('keydown', e => { if (e.key === 'Enter') $('go').click(); });
 function fromOpts() { const pz = opts.pz, th = opts.th; if (!pz && !th) return; const id = th ? 't' + String(th).replace(/\D/g, '') : String(pz); $('pid').value = th ? String(th).replace(/\D/g, '') : id; openP(id);
  const k = parseInt(opts.line || '', 10); if (k >= 1) { const b = $('lines').querySelector(`.dk-ln[data-k="${k - 1}"]`); if (b) b.click(); } }
 /* ----- step 2 → 3 ----- */
 const PREF = new Set();
 function prefetchRef(l) { if (!REC || l.t0 == null) return; const nk = P && P.s.ln && P.s.ln[l.k]; const k = REC + '|' + l.t0 + '|' + l.t1 + '|' + l.text + '|' + (nk || ''); if (PREF.has(k)) return; PREF.add(k); const q = new URLSearchParams({f: REC, words: l.text, t0: l.t0, t1: l.t1}); if (nk) q.set('nikud', nk); fetch(url('/ref?' + q), {cache: 'no-store'}).then(r => { if (!r.ok) PREF.delete(k); }).catch(() => PREF.delete(k)); }   /* refused (busy): a later pick tries again */
 const hiTh = (w, cls) => esc(w).replace(/[עח]/g, c => `<span class="dk-th${cls ? ' ' + cls(c) : ''}">${c}</span>`);
 /* the throat letters as above, and the letters a shva note is about (sv: their letter indices) underlined */
 const hiW = (w, cls, sv) => { if (!sv || !sv.size) return hiTh(w, cls); let k = -1; return [...String(w)].map(c => { if (/[א-ת]/.test(c)) k++; if (/[א-ת]/.test(c) && sv.has(k)) return `<span class="dk-sv">${esc(c)}</span>`; return /[עח]/.test(c) ? `<span class="dk-th${cls ? ' ' + cls(c) : ''}">${c}</span>` : esc(c); }).join(''); };
 function pickLine(l) { LINE = l; TAKE = null; RESULT = null; prefetchRef(l); $('lines').querySelectorAll('.dk-ln').forEach(b => b.classList.toggle('on', +b.dataset.k === l.k));
  fold('s2', esc(fmt(S.lineN, {k: l.k + 1})) + ' · ' + he(l.text)); $('lineWords').innerHTML = hiTh(l.text); $('hearLine').disabled = l.t0 == null; $('takeRow').hidden = true; if (canRec) $('recBtn').hidden = false;
  $('recNote').textContent = !canRec ? S.noMic : l.doubt ? doubtSay(l) : l.t0 == null ? S.noTime : S.recNote; openStep('s3'); scrollTo('s3'); }
 /* ----- the hazzan ----- */
 let HIM = null, YOU = null, PK = 0;
 const himSrc = f => /^(tehillim-|extra-)/.test(f) ? url('/tehillim/audio/' + encodeURIComponent(f)) : ARCHIVE + encodeURIComponent(f);
 /* one voice at a time: a new play, or Record, silences what is sounding and forgets its end and the "then you" waiting for it (PK: the play that
    counts). part() plays t0 to t1 (null: to the end) and runs `then` when the part is over, not by a clock (the archive may start late), or cannot be played */
 function hush() { PK++; for (const a of [HIM, YOU]) if (a) a.pause(); }
 function part(a, t0, t1, then) { const k = PK, end = () => { if (k !== PK) return; a.pause(); const n = ++PK; if (then) setTimeout(() => { if (n === PK) then(); }, 250); };
  let again = false; a.currentTime = t0;   /* again: Safari's engine now and then loses a place set before the file is known, and plays from 0:00: then it is set once more */
  a.ontimeupdate = () => { const x = a.currentTime; if (!again && x > .1 && x < t0 - .3) { again = true; a.currentTime = t0; } else if (t1 != null && x >= t1 - .02) end(); }; a.onended = a.onerror = end; a.play().catch(end); }
 function him() { const src = himSrc(REC); if (!HIM || HIM.error || HIM.dataset.src !== src) { HIM = new Audio(src); HIM.dataset.src = src; HIM.preload = 'auto'; } return HIM; }   /* .error: one that failed to load never plays again, so a new one */
 function playHim(t0, t1) { if (!REC || t0 == null) return; hush(); part(him(), Math.max(0, t0), t1); }
 $('hearLine').onclick = () => LINE && playHim(LINE.t0, LINE.t1);
 /* ----- the take ----- */
 /* RBUSY: from the tap until onstop, so a second tap while the mic opens cannot start a second recorder; each take has its own
    chunks (ch) and stream (st) — CH only points at the current take's chunks, for the follow-along */
 let MR = null, CH = [], T0 = 0, TK = null, RBUSY = false, RK = 0;
 function stopRec() { RK++; if (MR && MR.state === 'recording') MR.stop(); }   /* RK: the recording that counts; one stopped here (or still opening the mic) is thrown away */
 const canRec = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
 if (!canRec) { $('recBtn').hidden = true; $('recNote').textContent = S.noMic; }
 $('recBtn').onclick = async () => { if (MR && MR.state === 'recording') { MR.stop(); return; } if (RBUSY) return; RBUSY = true; hush(); const k = ++RK; let st = null;   /* hush: with no echo cancelling the open mic hears the hazzan, and his words count as the singer's */
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
   if (k !== RK) { st.getTracks().forEach(t => t.stop()); RBUSY = false; return; }
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(t => !t || MediaRecorder.isTypeSupported(t)), ch = []; const mr = new MediaRecorder(st, mt ? {mimeType: mt} : undefined); MR = mr; CH = ch; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { RBUSY = false; st.getTracks().forEach(t => t.stop()); clearInterval(TK); followStop(); $('recBtn').textContent = S.record; $('hearLine').disabled = !LINE || LINE.t0 == null; if (k === RK) setTake(new Blob(ch, {type: mr.mimeType || 'audio/mp4'}), 'rec', (Date.now() - T0) / 1000); };
   hush(); mr.start(250); T0 = Date.now(); $('hearLine').disabled = true; $('takeRow').hidden = true; $('recBtn').textContent = S.stop + ' · 0.0 s'; $('recNote').textContent = S.recording; followStart();
   TK = setInterval(() => { $('recBtn').textContent = S.stop + ' · ' + ((Date.now() - T0) / 1000).toFixed(1) + ' s'; if (Date.now() - T0 > 39500 && mr.state === 'recording') mr.stop(); }, 200); }
  catch (e) { RBUSY = false; if (st) st.getTracks().forEach(t => t.stop()); err(e.name === 'NotAllowedError' ? S.micNo : S.micErr + e.message); } };
 $('file').onchange = e => { const f = e.target.files[0]; if (f) { stopRec(); setTake(f, f.name, null); } e.target.value = ''; };
 function resetTake() { TAKE = null; $('takeRow').hidden = true; $('recNote').textContent = canRec ? '' : S.noMic; if (canRec) $('recBtn').hidden = false; }
 $('again').onclick = () => { resetTake(); if (canRec) $('recBtn').click(); };
 function setTake(blob, name, secs) { TAKE = {blob, name}; if (TAKE_URL) URL.revokeObjectURL(TAKE_URL); TAKE_URL = URL.createObjectURL(blob); $('takeRow').hidden = false; $('recBtn').hidden = true; $('busy').hidden = true; $('check').disabled = false; err('');
  $('took').textContent = name === 'rec' ? S.recorded + ' · ' + secs.toFixed(1) + ' s' + (secs > 39.5 ? S.longest : '') : S.loaded + ' ' + name; $('recNote').textContent = ''; }
 function you() { if (!YOU || YOU.dataset.src !== TAKE_URL) { YOU = new Audio(TAKE_URL); YOU.dataset.src = TAKE_URL; } return YOU; }
 function playYou(t0, t1) { if (!TAKE_URL) return; hush(); part(you(), t0 || 0, t1); }
 /* the hazzan's part, then the take's. Safari starts a sound more than 5 s after the tap (before iOS 17: 1 s) only on a player that a tap has started: so yours is started and stopped here, in the tap */
 function playBoth(t0, t1, y0, y1) { if (!TAKE_URL) { playHim(t0, t1); return; } hush(); const y = you(); y.play().catch(() => {}); y.pause(); part(him(), Math.max(0, t0), t1, () => part(y, y0, y1)); }
 $('playTake').onclick = () => playYou(0, null);
 /* ----- the check: queued on the server, polled ----- */
 const busyText = (t, el) => { $(el || 'busy').innerHTML = '<span class="dk-spin"></span><span>' + esc(t) + '…</span>'; };
 /* what went wrong, in the singer's words; the raw text goes to the console */
 const plainErr = e => { const m = String(e && e.message || e); console.warn('check:', m);
  if (/^decode:/.test(m)) return S.badFile; if (m === 'too short' || m === 'no audio') return S.tooShort;
  if (e && e.name === 'SyntaxError') return S.badAnswer; if (/failed to fetch|load failed|networkerror|network connection|appears to be offline/i.test(m)) return S.noNet; return m; };
 async function waitJob(id, mine, el) { const t0 = Date.now(); let misses = 0;
  for (;;) { await new Promise(s => setTimeout(s, 1500)); if (!mine()) return null; let st;
   try { const r = await fetch(url('/job/' + id), {cache: 'no-store'}); st = await r.json(); if (r.status === 404) throw new Error(st.err || S.lost); } catch (e) { if (++misses > 8) throw e; continue; }
   if (!mine()) return null; misses = 0; busyText((st.stage || S.working) + ' · ' + Math.round((Date.now() - t0) / 1000) + ' s' + (st.state === 'queued' && st.queued ? ' · ' + st.queued + S.ahead : ''), el);
   if (st.state === 'done') return st.result; if (st.state === 'error') throw new Error(st.err || 'error'); if (Date.now() - t0 > 420000) throw new Error(S.tooLong); } }
 $('check').onclick = async () => { if (!TAKE || !LINE) return; const take = TAKE, mine = () => TAKE === take; busyText(S.sending); $('busy').hidden = false; $('check').disabled = true; err(''); $('live').textContent = S.sending;
  try { const q = new URLSearchParams({words: LINE.text, job: 1}); if (REC && LINE.t0 != null) { q.set('ref', REC); q.set('t0', LINE.t0); q.set('t1', LINE.t1); } if (P && P.s.ln && P.s.ln[LINE.k]) q.set('nikud', P.s.ln[LINE.k]); if (P && P.id) q.set('pid', P.id); if (VC && VC.pairs && VC.pairs.length) q.set('vc', VC.pairs.join(','));
   const post = () => fetch(url('/check?' + q), {method: 'POST', body: take.blob, headers: {'content-type': take.blob.type || 'application/octet-stream'}});
   let r; try { r = await post(); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); r = await post(); }   // the chosen server went away: ask the others once
   let j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || ('server said ' + r.status));
   if (j.job) j = await waitJob(j.job, mine); if (!mine()) return;   /* not this take any more (Change, another line or file, Record again, mounted again): its answer is not shown, saved or passed on */
   RESULT = j; HIDDEN = new Set(); SHARED = false; $('share').hidden = true; $('shareP').textContent = S.shareQ; $('shareRow').hidden = false; $('askMsg').textContent = ''; render(j); saveHist(); if (typeof opts.onResult === 'function') { try { opts.onResult(j, {pid: P.id, line: LINE.k, rec: REC, strict: STRICT}); } catch (e) {} } }
  catch (e) { if (!mine()) return; err(S.failed + plainErr(e)); }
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
  const pairOk = (j, na, nb) => !rated || ((CLEAN || Math.min(na, nb) >= 2) && !(srvSure(TW[j]) && srvSure(TW[j + 1])));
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
  if (TW.length && !CLEAN && !lineWrong) { const m = headMedian(TW), heardHalf = rated && 2 * marks.filter(x => x === 'ok').length >= marks.filter(x => x).length; if (m != null && m < RULE.hear && !heardHalf) { cantHear = true; for (let i = 0; i < marks.length; i++) if (marks[i] === 'off') marks[i] = 'unsure'; } }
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
  const LABEL = {ok: S.labelOk, unsure: S.labelDim, off: RATED ? S.labelGone : S.labelOff, '': S.labelShort};
  const lab = i => why[i] === 'unclear' ? S.labelUnclear : why[i] === 'swapped' ? S.labelSwapped : LABEL[marks[i]];   /* (v6.1) two swapped words were said: not "missing" */
  $('res').innerHTML = W.map((w, i) => { const t = TW[i]; let n = 0; const ths = (t.throat || []); const cls = () => { const th = ths[n++]; if (!th || !NOTES.l || M0[i] === 'off' || cantHear || noSpeech || lineWrong) return ''; if (th.v === 'plain') { const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); if (r && r.v === 'plain') return ''; } if (thF(th, hzOf(i, th))) return 'bad'; return VCLS[th.v] || ''; };
   return `<button class="dk-w ${marks[i]}" type="button" data-i="${i}" lang="he"><b>${hiW(w, cls, new Set(((NOTES.v && CLEAN && M0[i] !== 'off' && !cantHear && !noSpeech && !lineWrong) ? ((j.shva && j.shva[i]) || []) : []).map(d => d.k)))}</b><small>${lab(i)}</small></button>`; }).join('');
  $('tap').textContent = RW && LINE.t0 != null ? S.tap : S.tapYou;   /* as the tap below does */
  $('res').querySelectorAll('.dk-w').forEach(b => b.onclick = () => { const i = +b.dataset.i; $('res').querySelectorAll('.dk-w').forEach(x => x.classList.toggle('sel', x === b)); const r = RW && RW[i], f = F && F[i], t = TW[i];
   const mine = t && t.t0 != null ? [t.t0, t.t1] : f && f.t0 != null ? [f.t0, f.t1] : null;   /* the word's own place in the take, as for his half: the place fitted to his sounds (f) was often only a piece of the word */
   if (r && LINE.t0 != null) { if (mine) playBoth(LINE.t0 + r.t0 - .1, LINE.t0 + r.t1 + .1, Math.max(0, mine[0] - .15), mine[1] + .15); else playHim(LINE.t0 + r.t0 - .1, LINE.t0 + r.t1 + .1); }
   else if (mine) playYou(Math.max(0, mine[0] - .15), mine[1] + .15); });
  const VN = j.vowel_names || {}; const vname = k => esc((VN[k] || k).split(' ')[0]); const lines = [], allNotes = [];
  W.forEach((w, i) => { const t = TW[i]; const parts = []; if (cantHear || noSpeech || lineWrong) return;
   if (why[i] === 'swapped') { if (i + 1 < W.length && why[i + 1] === 'swapped' && TW[i].swap != null && TW[i].swap >= RULE.swap) parts.push(fmt(S.swapped, {a: he(w), b: he(W[i + 1])})); }
   else if (why[i] === 'unclear') parts.push(S.wUnclear); else if (marks[i] === 'off') parts.push(RATED ? S.wGone : S.wOff);   /* (v6.1) a word the checker could not hear gets no line: its tile says so, and so does the summary */
   if (marks[i] === 'off' && t.miss && t.miss.length && t.miss.length < (t.n || 9)) parts.push(he(t.miss.join(' ')) + S.notHeard);
   if (NOTES.l && M0[i] !== 'off') (t.throat || []).forEach(th => { if (th.v !== 'plain') return; const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); if (r && r.v === 'plain') return; parts.push((th.c === 'ע' ? S.ayinAlef : S.hetPlain) + practice(th.c)); });
   if (NOTES.l && SON && M0[i] !== 'off') (t.throat || []).forEach(th => { if (thF(th, hzOf(i, th))) parts.push((th.c === 'ע' ? S.ayinUnclear : S.hetUnclear) + practice(th.c)); });
   if (NOTES.l) (t.notes || []).forEach(nn => { if (nn.say === 'sav') parts.push(S.tavSamekh + practice('ת')); });
   const vOK = NOTES.v && M0[i] !== 'off', sOK = NOTES.v && CLEAN && M0[i] !== 'off'; const vd = vOK ? ((j.vowels && j.vowels[i]) || []).filter(d => noteShown(d, VCLEAN, NIK)) : [], vn = vOK ? ((j.vowels_nikud && j.vowels_nikud[i]) || []).filter(d => noteShown(d, VCLEAN, NIK)) : [];
   vd.forEach(d => parts.push(fmt(S.vowHaz, {you: vname(d.you), ref: vname(d.ref)}))); vn.forEach(d => { if (!vd.some(x => x.k === d.k)) parts.push(fmt(S.vowNik, {you: vname(d.you), ref: vname(d.ref)})); });
   const sv = sOK ? ((j.shva && j.shva[i]) || []) : []; sv.forEach(d => { const SW = S.shvaWhy || {}, why = SW[d.rule] || SW.hazzan; parts.push(fmt(d.want === 'vowel' ? S.shvaNa : S.shvaNah, {c: he(d.c)}) + (why ? ' — ' + esc(why) : '')); });   /* v4.9 servers */
   if (!parts.length) return;
   /* a note about a letter or a vowel of a word marked "couldn't hear": it stays (1 in 15 of the vowel mistakes it tells stands on such a word) but says it is a guess (where another word was said there, it is always wrong) */
   if (marks[i] === 'unsure') parts[0] = S.maybe + parts[0];
   const txt = (() => { const d = document.createElement('div'); d.innerHTML = parts.join('; '); return d.textContent; })(), key = i + '|' + txt;
   allNotes.push({i, w, text: txt}); if (HIDDEN.has(key)) return;
   lines.push(`<li data-key="${esc(key)}">${he(w)}: ${parts.join('; ')}.<button class="dk-x" type="button" title="${esc(S.dismiss)}" aria-label="${esc(S.dismiss)}">×</button></li>`); });
  const offW = W.filter((w, i) => marks[i] === 'off'), unsW = W.filter((w, i) => marks[i] === 'unsure'), say = $('say');
  /* "came through" counts the ticked words alone; a word with no consonant the ears can hold on to (הוא, יה) is neither ticked nor missed, and the page says so instead of passing it in silence */
  /* another line of the same text: it fits the sound better than this one and as well as any text could, and is itself heard. It names the line and changes no mark
     (on 776 right takes it never spoke; whoever sang the wrong line was told to come closer to the phone) */
  const RV = j.take.rival, other = !noSpeech && RV && RV.line && j.take.gap != null && RV.gain >= .03 && j.take.gap - RV.gain <= .05 && RV.head >= .3 ? RV.line.split(' ').slice(0, 7).join(' ') + (RV.line.split(' ').length > 7 ? ' …' : '') : '';
  const nN = {n: marks.filter(m => m === 'ok').length, N: W.length}, shW = W.filter((w, i) => !marks[i]), short = shW.length ? fmt(S.short, {sh: shW.map(he).join(', ')}) : '';
  if (noSpeech) { say.className = 'dk-say warn'; say.textContent = S.noSpeech; }
  else if (lineWrong) { say.className = 'dk-say bad'; say.textContent = other ? S.wrongLineIs : S.wrongLine; }
  else if (cantHear) { say.className = 'dk-say warn'; say.textContent = other ? S.cantHearIs : S.cantHear; }
  else if (strictUnclear) { say.className = 'dk-say warn'; say.textContent = S.strictUnclear; }
  else if (!lines.length && !unsW.length && !offW.length) { say.className = 'dk-say ok'; say.innerHTML = esc(F && !j.vowels_off && !HIDDEN.size && NOTES.l && NOTES.v ? S.allOkRef : S.allOk) + short; }   /* a note hidden, or kinds of notes switched off: the words came through, but nothing is said about the rest */
  else if (offW.length) { const missW = W.filter((w, i) => marks[i] === 'off' && why[i] !== 'swapped'), swW = W.filter((w, i) => why[i] === 'swapped'); say.className = 'dk-say bad';
   say.innerHTML = (SON ? fmt(S.someOffStrict, Object.assign({off: offW.map(he).join(', ')}, nN)) : (missW.length ? fmt(RATED ? S.someGone : S.someOff, Object.assign({off: missW.map(he).join(', ')}, nN)) : fmt(S.someCame, nN)) + (swW.length ? fmt(S.outOfOrder, {sw: swW.map(he).join(', ')}) : '')) + (unsW.length ? fmt(S.dim, {uns: unsW.map(he).join(', ')}) : '') + '.' + short; }
  else if (lines.length) { say.className = 'dk-say warn'; say.innerHTML = (unsW.length ? fmt(S.fewOf, nN) + fmt(S.fewDim, {uns: unsW.map(he).join(', ')}) : esc(S.few)) + short; }   /* "the words are there" only when no word is grey */
  else { say.className = 'dk-say dim'; say.innerHTML = fmt(2 * unsW.length > W.length ? S.dimMany : S.dimOnly, Object.assign({uns: unsW.map(he).join(', ')}, nN)) + short; }   /* (v6.1) nothing to fix that the checker knows of: the words it could not hear are its own trouble, said plainly and not as a fault */
  if (!F && j.ref_err && !/Tehillim/.test(j.ref_err) && !noSpeech && !cantHear && !lineWrong && !strictUnclear) say.append(S.noRef);
  if (other && say.className !== 'dk-say ok') say.insertAdjacentHTML('beforeend', fmt(S.other, {line: he(other)}));
  if ((j.take.dur || 0) >= 40) say.append(S.only40);   /* the server keeps 40 s of an upload */
  /* v5.7: background noise where the take lost its vowel check (or its words): say so, with the remedy (server: rule.summarize 'noisy') */
  const NOISY = !noSpeech && j.take.snr != null && j.take.snr < RULE.noisy && (cantHear || (!VCLEAN && (j.vowels != null || j.vowels_nikud != null))); $('noisy').hidden = !NOISY || !(cantHear || NOTES.v);   /* on a sung line, or with the vowel notes switched off, no vowels were to be checked: noise lost him nothing */
  /* v6.0: a take under the gate on a line with nikud is partly checked — the notes that stand on their own show (noteShown; server: rule.summarize 'vpart') */
  const VPART = !VCLEAN && NIK && !!j.vowels_trust && !noSpeech && !cantHear && !lineWrong;
  if (NOISY) $('noisy').textContent = cantHear ? S.noisyWords : VPART ? S.noisyPart : S.noisyVowels;
  /* v6.0: the vowels were not checked, or only partly — the take was not clear enough for them — and nothing above says so: say it (server: rule.summarize 'vlost' / 'vpart'); not when the person turned the vowel notes off, nor under the strict line, which already asks for a clearer take */
  const VLOST = !VCLEAN && !VPART && !NOISY && !noSpeech && !cantHear && !lineWrong && (j.vowels != null || j.vowels_nikud != null);
  $('vlost').hidden = !((VLOST || (VPART && !NOISY)) && NOTES.v) || strictUnclear; $('vlost').textContent = VPART ? S.partVowels : S.unclearVowels;
  $('notes').innerHTML = lines.join('');
  $('notes').querySelectorAll('.dk-x').forEach(b => b.onclick = () => { const li = b.closest('li'); HIDDEN.add(li.dataset.key); li.remove(); if (!SHARED && TAKE && keeps()) $('share').hidden = false; });
  $('askBtn').hidden = !keeps() || !$('askForm').hidden;   /* (v6.5.2) keeps(): a server before v5 has no /review or /feedback, the Space's disk is temporary */
  const SP = j.score_parts && j.score_parts.p ? Object.assign({}, j.score_parts, {p: Object.assign({}, j.score_parts.p, NOTES.l ? {} : {throat: null}, NOTES.v ? {} : {vowels: null, shva: null})}) : j.score_parts;   /* a kind of note that is switched off costs no points either */
  const SC = scoreOf(SP, marks); $('score').hidden = !SC; if (SC) $('score').textContent = fmt(S.scoreLine, {s: SC.score, sure: SC.sure});   /* none from a server before v5.1 */
  LAST = {ok: nN.n, n: marks.filter(m => m).length, marks: marks.slice(), notes: allNotes, score: SC ? SC.score : null};
  $('bothLine').hidden = !(REC && LINE && LINE.t0 != null && TAKE_URL); showHist();
  const rows = []; TW.forEach((t, i) => { if (M0[i] === 'off' || cantHear || noSpeech || lineWrong) return; (t.throat || []).forEach(th => { const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); rows.push({w: W[i], c: th.c, you: th, him: r}); }); });
  if (rows.length && NOTES.l) { $('th').innerHTML = rows.map(x => `<div class="dk-tr"><div><span class="dk-lt">${esc(x.c)}</span><span>${he(x.w)}</span></div><div><span class="dk-k">${esc(S.you)}</span><span class="${thF(x.you, x.him) ? 'bad' : VCLS[x.you.v] || ''}">${esc(thF(x.you, x.him) ? S.thUnclear : thLead(x.you))}</span></div><div><span class="dk-k">${esc(S.hazzan)}</span><span>${esc(thLead(x.him))}</span></div></div>`).join(''); $('thP').hidden = false; } else $('thP').hidden = true;
  fold('s3'); $('live').textContent = $('say').textContent; $('s4').hidden = false; $('s4').querySelector('.dk-body').hidden = false; scrollTo('s4'); }
 const sb = $('strict'); sb.checked = STRICT; sb.onchange = () => { STRICT = sb.checked; try { localStorage.setItem('dk.strict', STRICT ? '1' : '0'); } catch (e) {} if (RESULT) render(RESULT); };
 $('againLine').onclick = () => { resetTake(); openStep('s3'); scrollTo('s3'); };
 /* ----- v5: live follow-along (Tarteel): while recording, the words light up as they are said — on a line of Tehillim, on a fast server
    (the Mac's GPU: SRV.device mps/cuda), or wherever the page asks for it (follow: true); never on a slow one. Not by itself on a pizmon: on most
    sung lines the light stops after a word or two while the singer goes on ----- */
 let FTK = null, FBUSY = false, FAB = null;   /* FAB: the question on its way; each recording's own, so a late answer lights nothing in the next one */
 const FOL = String(opts.follow == null ? '' : opts.follow).trim().toLowerCase();   /* data-follow is always text: true/1/on/yes, false/0/off/no */
 const followOn = () => /^(1|true|on|yes)$/.test(FOL) || (!/^(0|false|off|no)$/.test(FOL) && P && isTh(P.id) && SRV && SRV.follow && /mps|cuda/.test(String(SRV.device || '')));
 function followShow(done) { if (!LINE) return; $('lineWords').innerHTML = heWords(LINE.text).map((w, i) => `<span class="dk-fw${i < done ? ' on' : ''}">${hiTh(w)}</span>`).join(' '); }
 /* each call re-sends the whole take so far, so the wait grows with it: 1.5 s, then a quarter of the take's length (a 40 s take: ~12 calls, not 26) */
 function followStart() { if (!followOn() || !LINE) return; followShow(0); const mr = MR;
  const tick = () => { FTK = setTimeout(() => { if (MR !== mr || mr.state !== 'recording') return; tick(); if (FBUSY || !CH.length) return; FBUSY = true; const ab = FAB = new AbortController(), late = setTimeout(() => ab.abort(), 15000);   /* one that hangs is given up: it switched the light off for the rest of the visit */
   fetch(url('/follow?' + new URLSearchParams({words: LINE.text})), {method: 'POST', body: new Blob(CH, {type: mr.mimeType || 'audio/mp4'}), signal: ab.signal})
    .then(r => r.ok ? r.json() : null).then(j => { if (j && j.n && FAB === ab && mr.state === 'recording') followShow(j.done); }).catch(() => {}).finally(() => { clearTimeout(late); if (FAB === ab) FBUSY = false; }); }, Math.max(1500, .25 * (Date.now() - T0))); }; tick(); }
 function followStop() { clearTimeout(FTK); FTK = null; if (FAB) FAB.abort(); FAB = null; FBUSY = false; if (LINE) $('lineWords').innerHTML = hiTh(LINE.text); }
 /* ----- v5: what to check ----- */
 $('nLet').checked = NOTES.l; $('nVow').checked = NOTES.v;
 const saveNotes = () => ls('dk.notes', (NOTES.l ? 'l' : '') + (NOTES.v ? 'v' : '') || '-');
 $('nLet').onchange = () => { NOTES.l = $('nLet').checked; saveNotes(); if (RESULT) render(RESULT); };
 $('nVow').onchange = () => { NOTES.v = $('nVow').checked; saveNotes(); if (RESULT) render(RESULT); };
 /* ----- v5: the hazzan, then you (Fahm's side by side) ----- */
 $('bothLine').onclick = () => { if (!LINE || LINE.t0 == null) return; playBoth(LINE.t0, LINE.t1, 0, null); };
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
  const got = await Promise.all(Q.map(async q => { try { const r = await fetch(q.api + '/review/' + q.id + (q.th ? '' : '?t=' + encodeURIComponent(q.token)), {cache: 'no-store', headers: q.th ? {'x-dk-token': q.token} : {}}); const j = await r.json(); if (r.status === 404 && j && j.err) return {q, gone: true}; if (!r.ok) throw new Error(String(r.status)); return {q, j}; } catch (e) { return {q, away: true}; } }));
  if (got.some(g => g.gone)) ls('dk.reviews', JSON.stringify(qsLoad().filter(q => !got.some(g => g.gone && g.q.id === q.id))));   /* said once, then off the list (only when the server itself says so: its 404 is JSON, a tunnel's is not) */
  const ans = got.filter(g => g.j && g.j.state === 'answered').length;
  $('qs').innerHTML = `<h4>${esc(S.askMine)}${ans ? ` · <span class="dk-new">${ans} ${esc(S.askAnswered)}</span>` : ''}</h4>` + got.map(g => `<div class="dk-q"><div>${he(g.q.words)}</div>`
   + (g.gone ? `<small>${esc(S.askGone)}</small>` : g.j && g.j.state === 'answered' ? `<p class="dk-ans">${esc(g.j.reply.text)}</p><small>${esc(g.j.reply.by || '')}</small>` : `<small>${esc(g.away ? S.askAway : S.askWaiting)}</small>`)
   + (g.gone || g.away ? '' : ` <a class="dk-prac" href="${esc(g.q.api + '/review/' + g.q.id + '/audio?t=' + encodeURIComponent(g.q.token))}" target="_blank" rel="noopener">${esc(S.askPlay)}</a>`) + '</div>').join('');
  $('qs').hidden = false; }
 refreshQs();
 /* ----- v5: the voice card ----- */
 function vcShow() { $('vcState').innerHTML = VC ? ' · ' + esc(S.vcOn) + ` <button class="dk-link" type="button" data-r="vcForget">${esc(S.vcForget)}</button>` : '';
  const f = $('vcForget'); if (f) f.onclick = () => { VC = null; ls('dk.vc', null); vcShow(); }; }
 vcShow(); let VCT = null, VMR = null, VT0 = 0, VTK = null, VBUSY = false, VK = 0;   // VBUSY, VK: as RBUSY, RK, for the voice card's recorder
 function stopVc() { VK++; if (VMR && VMR.state === 'recording') VMR.stop(); }
 $('vcOpen').onclick = async () => { stopVc(); $('vcBusy').hidden = true; $('vcRec').disabled = false; await loadLyrics(); const t = LY && LY.s && LY.s.t23; if (!t || !t.ln || t.ln.length < 2) { err(S.vcNoText); return; }
  VCT = {words: t.l[0] + ' ' + t.l[1], nikud: t.ln[0] + ' ' + t.ln[1]}; $('vcText').innerHTML = esc(t.ln[0]) + '<br>' + esc(t.ln[1]); $('vcSay').textContent = ''; $('vcSay').className = 'dk-say'; $('vc').hidden = false; scrollTo('vc'); };
 $('vcClose').onclick = () => { stopVc(); $('vc').hidden = true; };   /* closed while recording: thrown away (it was recorded on, and sent); closed while the server listens: its answer is dropped */
 $('vcRec').onclick = async () => { if (VMR && VMR.state === 'recording') { VMR.stop(); return; } if (VBUSY) return; VBUSY = true; hush(); const k = ++VK; let st = null;
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
   if (k !== VK) { st.getTracks().forEach(x => x.stop()); VBUSY = false; return; }
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(x => !x || MediaRecorder.isTypeSupported(x)), ch = []; const mr = new MediaRecorder(st, mt ? {mimeType: mt} : undefined); VMR = mr; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { VBUSY = false; st.getTracks().forEach(x => x.stop()); clearInterval(VTK); $('vcRec').textContent = S.record; if (k === VK) vcCheck(new Blob(ch, {type: mr.mimeType || 'audio/mp4'})); };
   hush(); mr.start(250); VT0 = Date.now(); $('vcSay').textContent = ''; $('vcRec').textContent = S.stop + ' · 0.0 s';
   VTK = setInterval(() => { $('vcRec').textContent = S.stop + ' · ' + ((Date.now() - VT0) / 1000).toFixed(1) + ' s'; if (Date.now() - VT0 > 39500 && mr.state === 'recording') mr.stop(); }, 200); }
  catch (e) { VBUSY = false; if (st) st.getTracks().forEach(x => x.stop()); err(e.name === 'NotAllowedError' ? S.micNo : S.micErr + e.message); } };
 async function vcCheck(blob) { if (!VCT) return; const k = VK, mine = () => k === VK; $('vcBusy').hidden = false; busyText(S.vcBusy, 'vcBusy'); $('vcRec').disabled = true;
  try { const r = await fetch(url('/check?' + new URLSearchParams({words: VCT.words, nikud: VCT.nikud, job: 1})), {method: 'POST', body: blob, headers: {'content-type': blob.type || 'application/octet-stream'}});
   let j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || r.status);
   if (j.job) j = await waitJob(j.job, mine, 'vcBusy'); if (!mine()) return;   /* as a line's check: a lost poll or a few are borne */
   const hm = headMedian(j.take.words); const say = $('vcSay');
   if (hm == null || hm < .7) { say.className = 'dk-say warn'; say.textContent = S.vcUnclear; }
   else { const ok = new Set(['U>O', 'O>U', 'E>I', 'I>E']), pairs = new Set(); Object.values(j.vowels_nikud || {}).forEach(ds => ds.forEach(d => { const p = d.ref + '>' + d.you; if (ok.has(p)) pairs.add(p); }));
    VC = {pairs: [...pairs], head: Math.round(hm * 100) / 100, t: Date.now()}; ls('dk.vc', JSON.stringify(VC)); vcShow();
    say.className = 'dk-say ok'; say.textContent = VC.pairs.length ? fmt(S.vcDone, {pairs: VC.pairs.map(p => (S.vcPair || {})[p] || p).join(', ')}) : S.vcNothing; } }
  catch (e) { if (!mine()) return; $('vcSay').className = 'dk-say bad'; $('vcSay').textContent = S.failed + plainErr(e); }
  $('vcBusy').hidden = true; $('vcRec').disabled = false; }
 $('otherLine').onclick = () => { openStep('s2'); scrollTo('s2'); };
 health();
 const stop = root._dkStop = () => { hush(); stopRec(); stopVc(); TAKE = null; };   /* for a site that takes the checker off the page */
 return {open: id => { LY ? openP(id) : null; }, stop, get result() { return RESULT; }};
}
window.Dikduk = Object.assign(window.Dikduk || {}, {mount, strings: (window.Dikduk && window.Dikduk.strings) || {}, version: '6.52'});
function auto() { document.querySelectorAll('[data-dikduk]').forEach(el => { if (el.dataset.dkMounted) return; el.dataset.dkMounted = '1'; mount(el, {api: el.dataset.api, pz: el.dataset.pz, th: el.dataset.th, line: el.dataset.line, rec: el.dataset.rec, archive: el.dataset.archive, strict: el.dataset.strict, letters: el.dataset.letters, follow: el.dataset.follow, notes: el.dataset.notes}); }); }   // data-api may hold several servers, space-separated
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else auto();
})();
