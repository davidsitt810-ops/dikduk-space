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
   strict check on — data-strict="1"; the person can switch it under the result, and their own last choice wins over this), hint (v6.9; false or data-hint="0": no vowel hint on sung lines; default: one, when there is one), whole (v7.1; 1/true or data-whole="1": a pizmon opens on "sing the whole pizmon", not on its lines; the button for it is there in any case, on a server that can follow one),
   onWhole(result, {pid, rec}) (what was sung of a whole pizmon: the server's /sing), letters (where the "practice ע ›" links
   go: a URL — default the server's /letters page — or false for no links; data-letters), onResult(result, {pid, line, rec, strict}).
   Styling: everything is under .dk; colours and fonts are CSS variables on the container (--dk-bg, --dk-panel, --dk-line,
   --dk-fg, --dk-mute, --dk-accent, --dk-good, --dk-warn, --dk-bad, --dk-ink, --dk-he, --dk-ui); the site's own fonts are
   inherited unless --dk-he / --dk-ui are set. Browser storage (this browser only): the strict and notes switches (dk.strict, dk.notes),
   the voice card (dk.vc), the tries per line (dk.hist.*) and the questions sent to a hazzan (dk.reviews: id + token).
   Until the tab is closed (sessionStorage): dk.me1, dk.me2 … (v7.2), a made-up name for each checker on the page, sent with a whole
   pizmon: a new recording takes the place of the one before, also after a reload.
   v5 also adds: hide a note and, with a yes, send the take (POST /feedback); "Ask a hazzan" (POST /review, answered on
   the server's /hazzan page; both offered only by a server that keeps its takes on its own disk: /health storage.takes 'persistent'); "The hazzan, then you"; the voice card (Tehillim 23:1-2 read once: /check with vc=…). The same checker as the Space's /try page. */
(function () {
'use strict';
const CSS = `
.dk{--bg:var(--dk-bg,#2A1317);--panel:var(--dk-panel,#3A1C22);--line:var(--dk-line,#5A3038);--fg:var(--dk-fg,#F3E6CF);--mute:var(--dk-mute,#C9AE96);--gold:var(--dk-accent,#D8B060);--good:var(--dk-good,#9BD3A0);--warn:var(--dk-warn,#F2C230);--bad:var(--dk-bad,#EF7B6E);--ink:var(--dk-ink,#2A1317);--he:var(--dk-he,inherit);--ui:var(--dk-ui,inherit);
 color:var(--fg);background:var(--bg);box-shadow:12px 0 0 var(--bg),-12px 0 0 var(--bg);padding-top:12px;padding-bottom:12px;font-family:var(--ui);font-size:16px;line-height:1.45;display:flex;flex-direction:column;gap:12px;max-width:560px;box-sizing:border-box}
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
.dk .dk-say,.dk .dk-hint,.dk .dk-key,.dk .dk-wn,.dk .dk-err{unicode-bidi:plaintext}
.dk .dk-link{font-family:var(--ui);font-weight:500;font-size:14px;line-height:normal;color:var(--gold);background:none;border:0;padding:4px 2px;cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.dk .dk-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.dk .dk-hint{font-size:13px;color:var(--mute);margin:8px 0 0}
.dk .dk-cred{font-size:12px;margin:26px 0 8px}
.dk .dk-cred a{color:inherit}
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
 downMsg: 'The server did not answer. It may be waking up: the checker keeps trying.', s1: 'What will you sing?', pz: 'A pizmon', th: 'Tehillim',
 pzPh: 'Pizmon number, e.g. 200', thPh: 'Perek number, e.g. 23', open: 'Open', pzHint: 'You can also type a few words of the pizmon.',
 thHint: 'Perakim with Rabbi Alouf’s recording to compare with: {list}. Other perakim are checked against the nikud only.', change: 'Change',
 s2: 'Pick a line', hearHint: '▶ plays the hazzan’s recording of that line.', comparedWith: 'Compared with', main: '(main)',
 noTh: 'Rabbi Alouf’s recording of this perek is not on the server, so there is no hazzan to hear; the words and vowels are checked against the nikud.',
 noRec: 'No synced recording of this pizmon: the words are checked on their own.', comparedOne: 'Compared with the recording {rec}.',
 s3: 'Sing it', hearLine: '▶ Hear the hazzan sing it', record: '● Record', stop: '■ Stop', recNote: 'Sing or read the line, then tap Stop.',
 wait: 'Wait…', opening: 'Opening the microphone…', recording: 'Sing now. Tap Stop when you are done.', noTime: 'There is no hazzan recording for this line, so the check looks at your words on their own.',
 doubt: 'I am not sure where the hazzan sings this line in this recording, so the check looks at your words on their own.', doubtElse: ' To hear it sung, tap Change next to the line above and choose “{rec}”.',
 notHere: 'This line is not marked in this recording, so the check looks at your words on their own.', noHim: 'The hazzan’s recording did not load. Check the connection, then tap again.',
 noMic: 'This browser cannot record. Open this page in Safari or Chrome, or record with Voice Memos and upload the file here.', micErr: 'The microphone could not be used: ', micNo: 'The microphone is blocked for this page. Allow it in the browser’s settings, or record with Voice Memos and upload the file here.',
 recorded: 'Recorded', broken: 'Recorded, but the recording was interrupted. Play it back before you check it.', longest: ' (stopped: 40 seconds is the longest)', only40: ' Only the first 40 seconds of this recording were checked.', loaded: 'Loaded', play: '▶ Play it back', again: 'Record again', check: 'Check my singing', upload: 'Upload a recording instead',
 yourRec: 'Your recording', sending: 'sending your recording', working: 'working', ahead: ' in the queue', failed: 'The check did not go through: ', badFile: 'that file could not be read as a recording. Choose another one, or record here.', tooShort: 'the recording is too short. Sing the whole line, then tap Stop.',
 badAnswer: 'the server did not answer properly. Your recording is still here: wait a minute, then tap Check again.', noNet: 'no connection to the server. Your recording is still here: tap Check again.', noAnswer: 'the server did not answer',
 lost: 'the server lost the check (it may have restarted) — check again', tooLong: 'the server took more than 7 minutes',
 s4: 'How it went', tap: 'Tap a word to hear the hazzan sing it, then you.', tapYou: 'Tap a word to hear yourself.', throatH: 'Throat letters ע and ח', you: 'you', hazzan: 'the hazzan',
 singAgain: 'Sing it again', otherLine: 'Another line', noPz: 'No pizmon {id} here.', noPerek: 'No perek {n} here.', typeSth: 'Type a number, or a few Hebrew words.', typeTh: 'Type a perek, e.g. 23, a pasuk, e.g. 23:4, or a few Hebrew words.', notFoundTh: 'No perek with those words.',
 notFound: 'No pizmon with those words.', notLoaded: 'The words have not loaded yet — wait a moment and tap Open again.', willOpen: 'The words have not loaded yet — the text opens by itself when they come.',
 allOkRef: 'Every word came through as the hazzan sings it.', allOk: 'Every word came through.', noRef: ' (The hazzan’s recording could not be used, so you were not compared with him.)', asideRef: ' (I could not hear this line in the hazzan’s recording, so you were not compared with him.)',
 someOff: '{n} of {N} words came through. Not heard: {off}', someGone: '{n} of {N} words came through. Missing: {off}', someCame: '{n} of {N} words came through', outOfOrder: '. Out of order: {sw}', dim: '. I couldn’t hear clearly: {uns}', dimOnly: '{n} of {N} words came through. I couldn’t hear {uns} clearly.',
 dimMany: '{n} of {N} words came through. I couldn’t hear {uns} clearly: try again with the phone closer to your mouth.', few: 'The words are there, with a few things to hear.', fewOf: '{n} of {N} words came through, with a few things to hear.', fewDim: ' I couldn’t hear {uns} clearly.', short: ' Too short for me to check: {sh}.', shortV: ' Too short for me to check, except the vowels: {sh}.',
 wOff: 'not heard where it belongs', wGone: 'missing: I heard the words around it, but not this one', notHeard: ' not heard', ayinAlef: 'the ע was said like alef', hetPlain: 'the ח was not from the throat',
 tavSamekh: 'the ת sounded like a samekh', vowHaz: 'you sang {you} where the hazzan sings {ref}', vowNik: 'you sang {you} where the nikud says {ref}',
 thThroat: 'from the throat ✓', thAlef: 'said like alef ✕', thPlain: 'not from the throat ✕', thUnsure: 'not sure', labelOk: '✓', labelDim: 'couldn’t hear', labelOff: 'not heard', labelGone: 'missing', labelSwapped: 'out of order', labelTwin: 'another word?', labelShort: 'too short to check', labelShortV: 'only its vowels checked',
 lineN: 'Line {k}', pizmonN: 'Pizmon {id}', tehillimN: 'Tehillim {n}', swapped: '{a} and {b} seem swapped',
 twin: '{w} sounds more like {x}, as in Tehillim {at}', twinOne: 'it sounds more like {x}, as in Tehillim {at}', twinSay: ' I may have heard another word for {w}.',
 twice: ' I heard {w} more than once, and checked it once.', twiceAll: ' I heard this line more than once, and checked it once.', wTo: '{a} to {b}', moreBefore: ' I heard something before this line, and checked only the line.', moreAfter: ' I heard you go on after {a}, and checked only this line.', moreIn: ' Between {a} and {b} I heard something more, and left it out.', instead: ' In place of {w} I heard something else.', upTo: ' I heard you up to {a}: sing the rest of the line too.',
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
 whole: 'Sing the whole pizmon', wholeNo: 'this server cannot follow a whole pizmon. Pick a line instead', swT: 'Sing it all the way through', swHint: 'Sing it from the beginning, or as much of it as you know (up to {m} minutes). I follow you line by line and check every word.', swRec: 'Sing now, from the words above. Tap Stop when you are done.',
 swSendAgain: 'Check again', swNote: 'Phone close to your mouth, no music behind you.', swSend: 'sending your recording', swFound: 'I found {n} lines. Checking them one by one…', swFound1: 'I found one line. Checking it…', swDone: '{ok} of {N} words came through, in the {n} lines you sang.', swDone1: '{ok} of {N} words came through, in the line you sang.', swOff: 'Missing: {n}.', swOrder: 'Out of order: {n}.', swNoCheck: 'I found the lines you sang, but could not check them this time.', swDim: 'I couldn’t hear {n} clearly.',
 swNone: 'I could not follow any line of this pizmon in that recording. Check that it is the right pizmon, then try again, a little closer to the phone and without music.', swKey: 'Red: missing or out of order. Grey: I couldn’t hear it clearly. Tap a word to hear the hazzan sing it, then you.', swPale: 'Pale: not checked yet.', swLost: 'I could not follow you here', swBegun: 'begun, then started again', swEnd: 'the end of it, once more', swPartEnd: 'I heard only the end of this line.', swPartStart: 'I heard only the beginning of this line.',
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
 askSent: 'Sent. His answer will show here, at the top of the checker.', askFail: 'Could not send it: ', askMine: 'Your questions to a hazzan', askWaiting: 'waiting for an answer', askAway: 'the server did not answer just now, so I cannot see if there is a reply',
 askAnswered: 'answered', askGone: 'no longer on the server', askPlay: '▶ your recording',
 vcLink: 'Tune the checker to your voice (1 minute)', vcOn: 'tuned to your voice ✓', vcForget: 'forget it', vcTitle: 'Tune to your voice',
 vcIntro: 'Read these two pesukim carefully, at your normal pace, then tap Stop. The checker learns which vowels it mishears in your voice and stops flagging those — never a real mistake, like “a” for a kamatz katan.',
 vcBusy: 'listening', vcDone: 'Tuned. For your voice the checker will no longer flag: {pairs}.', vcNothing: 'Done: the checker hears your vowels well — there was nothing to tune.',
 vcAway: 'The server did not answer, so nothing was learned. Tap Record and read the two pesukim again in a minute.',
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
let cssDone = false, VOICE = null;   /* VOICE: silences the checker that sounded last. One voice on the whole page: with two checkers on it, the hazzan of the one sang on into the recording of the other */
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
  <p class="dk-hint dk-up"><label class="dk-link" data-r="fileLab"></label><input type="file" class="dk-vh" data-r="file" accept="audio/*,video/*"></p>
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
  <p class="dk-hint" data-r="tap"></p>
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
  <div class="dk-after"><button class="dk-btn gold" type="button" data-r="swSend" hidden></button><button class="dk-btn gold" type="button" data-r="swAgain" hidden></button><button class="dk-btn" type="button" data-r="swLines"></button></div>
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
</section>
<p class="dk-hint dk-cred">Credits. The text of Tehillim: <a href="https://www.sefaria.org/Psalms?vhe=Miqra_according_to_the_Masorah" target="_blank" rel="noopener">Miqra according to the Masorah</a>, through Sefaria (CC BY-SA). The checker learned from the recordings of pizmonim.com, from <a href="https://archive.org/details/Tanakh_Cantillation_Beeri_14Psalms" target="_blank" rel="noopener">Rabbi Dan Be’eri’s Tehillim</a> (<a href="https://creativecommons.org/licenses/by-sa/3.0/" target="_blank" rel="noopener">CC BY-SA 3.0</a>) and from <a href="https://huggingface.co/datasets/google/fleurs" target="_blank" rel="noopener">FLEURS</a> (<a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>). It was tested with the recordings of <a href="https://www.learntefillah.com/" target="_blank" rel="noopener">LearnTefillah</a> and with <a href="https://archive.org/details/HebBible_AShmuelof" target="_blank" rel="noopener">Abraham Shmuelof’s Hebrew Bible</a> (<a href="https://creativecommons.org/licenses/by-nc-nd/4.0/" target="_blank" rel="noopener">CC BY-NC-ND 4.0</a>).</p>`;

/* a label that changes under a finger or a pointer: in place, because a browser sends no click when what was pressed is gone (Safari: the piece of text; with a mouse, Stop often did
   nothing). Chrome's page translation wraps the text in <font>: so into the innermost */
const relabel = (el, t) => { let n = el; while (n.childNodes.length === 1) n = n.firstChild; if (n.nodeType === 3) n.data = t; else el.textContent = t; };
function mount(root, opts) {
 ensureCss(); opts = opts || {}; const S = Object.assign({}, T, window.Dikduk && window.Dikduk.strings || {}, opts.strings || {});
 const APIS = [].concat(opts.api || []).join(' ').split(/[\s,]+/).filter(Boolean).map(a => a.replace(/\/$/, '')); let API = APIS[0] || ''; const ARCHIVE = opts.archive || 'https://www.pizmonim.org/MP3/';
 const MOUNT = root._dkN = (root._dkN || 0) + 1, gone = () => root._dkN !== MOUNT;   /* gone: mounted again on the same element since. What this one still waits for (the server, the words) is not for the new one: it opened its own text in there */
 if (root._dkStop) root._dkStop();   /* ... and the one before stops (its recorder, its sounds, the answer it waits for) */
 root.classList.add('dk'); root.innerHTML = HTML;
 /* each mount keeps its own parts: whatever a replaced one still does (an Open that waited for the words, a recorder that ends late) lands in its own old ones and never
    in the new checker, where another line was then judged than the one on the screen; and in an element that the site has emptied nothing fails (the timer that ends a
    recording did, and the microphone stayed open). Not qs: a question still being sent shows in the checker that stands there now */
 const EL = {}; root.querySelectorAll('[data-r]:not([data-r=qs])').forEach(e => { EL[e.dataset.r] = e; });
 const $ = s => EL[s] || root.querySelector(`[data-r="${s}"]`); const url = p => API + p;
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
 $('whole').textContent = S.whole; $('swRec').textContent = S.record; $('swFileLab').textContent = S.upload; $('swAgain').textContent = S.swAgain; $('swSend').textContent = S.swSendAgain; $('swLines').textContent = S.swLines;
 $('playTake').textContent = S.play; $('again').textContent = S.again; $('check').textContent = S.check; $('fileLab').textContent = S.upload;
 $('againLine').textContent = S.singAgain; $('otherLine').textContent = S.otherLine;
 $('bothLine').textContent = S.bothLine; $('shareYes').textContent = S.shareYes; $('shareNo').textContent = S.shareNo; $('askBtn').textContent = S.askBtn; $('askSend').textContent = S.askSend; $('askCancel').textContent = S.askCancel;
 $('askNote').placeholder = S.askNote; $('askContact').placeholder = S.askContact; $('vcOpen').textContent = S.vcLink; $('vcRec').textContent = S.record; $('vcClose').textContent = S.vcClose;
 const fid = 'dkf' + Math.random().toString(36).slice(2, 8); $('file').id = fid; $('fileLab').htmlFor = fid; $('swFile').id = fid + 'w'; $('swFileLab').htmlFor = fid + 'w';
 let USED = false; root.onpointerup = () => { USED = true; }; root.onkeydown = e => { USED = true; goesOn(e); };   /* a finger that only scrolls past ends in pointercancel. Not addEventListener: those of a checker mounted before on this element would stay */
 /* WANT.open: a link of the site asked for a text whose words are still missing (open(), at the end): whoever goes on with something here meanwhile is not taken away from it. Tab only brings him
    here, and Open says itself what it wants (with an empty box: nothing). It listens for clicks, and only while open() waits: a finger that stops the scrolling goes on with nothing; when the page
    moves between the finger and the click, Safari loses the click; and the element's own onclick is the site's (a panel that a tap inside must not close) */
 const goesOn = e => { if (WANT && WANT.open && !/^(Tab|Shift)$/.test(e.key) && e.target.closest('button:not([data-r=go]),input,textarea,select,a,label')) WANT = null; unsay(); if (!(WANT && WANT.open)) root.removeEventListener('click', goesOn); };
 let SAID = ''; const err = t => { $('err').textContent = SAID = t || ''; if (t && USED) $('err').scrollIntoView({behavior: 'smooth', block: 'center'}); };   /* the message stands at the top of the checker: bring it into view, but never move the site's page by itself at load. SAID: what it says, asked here and not on the page, where a translation puts other words */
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
 /* opening a step leaves the take behind: a running recording is stopped and thrown away (it went on with no Stop in sight, and was then judged
    as the next line), and an answer still on its way is dropped when it comes (it was shown, and saved, as the verdict of the next line) */
 const openStep = id => { stopRec(); TAKE = null; const s = $(id); s.hidden = false; s.querySelector('.dk-body').hidden = false; const sum = s.querySelector('.dk-sum'); if (sum) sum.hidden = true; for (const k of STEPS.slice(STEPS.indexOf(id) + 1)) $(k).hidden = true; wholeLeave(); err(''); };
 const scrollTo = id => { if (!USED) return; try { $(id).scrollIntoView({behavior: 'smooth', block: 'start'}); } catch (e) {} };   /* the site's page is moved only after the person has used the checker */
 root.querySelectorAll('[data-change]').forEach(b => b.onclick = () => { const id = b.dataset.change; if (id === 's3') resetTake(); openStep(id); scrollTo(id); });
 /* ----- step 1 ----- */
 function kindHint() { const th = KIND === 'th'; $('kindPz').setAttribute('aria-pressed', !th); $('kindTh').setAttribute('aria-pressed', th); $('pid').placeholder = th ? S.thPh : S.pzPh; const have = (SRV && SRV.ears && SRV.ears.tehillim_perakim) || TH_AUDIO; $('pidHint').textContent = th ? fmt(S.thHint, {list: have.join(', ')}) : S.pzHint; }
 $('kindPz').onclick = () => { KIND = 'pz'; $('kindPz').classList.add('on'); $('kindTh').classList.remove('on'); kindHint(); $('pid').focus(); };
 $('kindTh').onclick = () => { KIND = 'th'; $('kindTh').classList.add('on'); $('kindPz').classList.remove('on'); kindHint(); $('pid').focus(); };
 if (KIND === 'th') { $('kindTh').classList.add('on'); $('kindPz').classList.remove('on'); }
 /* the site's text opens by itself only while nobody has begun something else: the tab as it was, and the box empty or with that text's own number in it */
 const START = KIND, LINK = START + (opts.th ? String(opts.th).replace(/\D/g, '') : String(opts.pz || '').trim());
 const auto = f => { const u = USED; USED = false; f(); USED = u; };   /* what the checker does by itself never moves the site's page: it was pulled up every 30 s, away from what was being read */
 let AWAY = false; const again = (ms, ok) => setTimeout(() => { if (gone() || (ok && !ok())) return; if (root.isConnected) health(ms); else again(8000, ok); }, ms);   /* taken off the page for a while: asked again once it is back */
 async function health(ms) { const el = $('srv'); if (gone()) return; if (ms !== 30000) { el.className = 'dk-pill wait'; el.textContent = S.waking; }   /* the question every 30 s (below) goes unseen: the server is there, only not all of its words */
  try { SRV = await pickApi(); await loadLyrics(!!opts.th); if (gone()) return; if (!LY) throw new Error('no words yet'); el.className = 'dk-pill ok'; el.textContent = S.ready; if (SAID === S.downMsg) err(''); if (AWAY) { AWAY = false; refreshQs(); } kindHint(); if (!P && !WANT && [START, LINK].includes(KIND + $('pid').value.trim())) auto(fromOpts);
   if (!P && LY._fallback && opts.pz) { const was = $('pid').value; again(30000, () => !P && $('pid').value === was); } }   /* the site asks for a pizmon and the server has only its own Tehillim so far: it asks for the rest every 30 s, so ask it again then (not once the visitor types something else) */
  catch (e) { if (gone()) return; AWAY = true; el.className = 'dk-pill bad'; el.textContent = S.down; if (!P && SAID !== S.downMsg) auto(() => err(S.downMsg)); again(8000); } }   /* !P: with a text open the pill says it; the message came back at every step and pulled the page up, away from Stop */
 /* one download for all who wait for it: on a slow line every tap on Open began another one, and when the last of them ended the text was opened anew, over the
    recording that was running. Where nothing has come for 10 s (on: called with every piece), whoever asks again begins a second one beside it, after 20 s more of silence a third, then 40: they share the line, and
    on a weak one, or one that comes and goes, a new one every few seconds kept them all from ending. Another server is asked at once; whichever ends first counts, but not a server given up that fails */
 const once = get => { let p = null, done, t = 0, a, w; return () => { if (!p) { w = 5000; p = new Promise(r => { done = r; }); } const q = p; if (API !== a || Date.now() - t > w) { w = API !== a ? 10000 : 2 * w; const b = a = API; t = Date.now(); get(() => { if (p === q) t = Date.now(); }).then(() => true, () => false).then(ok => { if (p === q && (ok || b === a)) { p = null; t = 0; done(); } }); } return q; }; };
 const getWords = async (u, on) => { const r = await fetch(u), d = r.body && r.body.getReader ? r.body.getReader() : null, L = []; let j;
  if (d) { for (let x; on(), !(x = await d.read()).done;) L.push(x.value); j = await new Response(new Blob(L)).json(); } else j = await r.json();
  if (!r.ok || !j.s) throw new Error('no words'); return j; };
 const getLyrics = once(async on => { const j = await getWords(typeof opts.lyrics === 'string' ? opts.lyrics : url('/lyrics'), on); if (!LY || LY._fallback) LY = j; });
 const getPerakim = once(async on => { const th = {}; let j; try { j = await getWords(url('/lyrics'), on); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); j = await getWords(url('/lyrics'), on); }   /* as a line's check: the others are asked once */
  for (const id in j.s) if (isTh(id)) th[id] = j.s[id]; LY = Object.assign({}, LY, {s: Object.assign(th, LY.s), _asked: 1}); });
 const hasTh = () => !!LY && Object.keys(LY.s || {}).some(isTh);
 /* a site's own words (an object, or an address) are used as soon as they are there. They hold no Tehillim: those come from the server, and only when they are asked for (th) */
 async function loadLyrics(th) { if (opts.lyrics && typeof opts.lyrics === 'object') LY = LY || opts.lyrics; else if (!LY || LY._fallback) await getLyrics(); if (th && LY && !hasTh()) await getPerakim(); }   /* _fallback: the server has only its own Tehillim so far, so ask again */
 /* lines whose place in a recording is doubtful: the scan of every timed line (tools/sync_findings.json) hears another line there, or the piece is under 1.5 s.
    pizmon:line@start-end,… (lines from 0, times in tenths of a second). Such a line gets no ▶ and is checked on its words alone: the wrong piece was played as his
    singing of it, and the singer held against it. A time or a line number mended on the site no longer matches, so the line comes back by itself */
 const DOUBT = new Set('4:2@193-237 5:0@132-148,1@206-250 12:2@254-344 15:17@266-276,31@752-788,57@1625-1638 17:0@120-181,1@181-239,2@239-254,3@287-352,10@778-825,12@744-844,13@1487-1531 20:3@268-287 21:11@519-553 26:1@252-264,4@85-185,6@505-561,8@611-624,13@992-1006,19@1740-1757,20@1757-1770 29:2@241-302,8@599-622,12@627-664,12@684-722,18@919-980,18@964-1005,19@980-1023,20@693-843 31:9@1999-2149 33:3@226-243 34:1@214-256,1@220-267,2@204-229,3@229-265,4@265-281,8@497-647,11@721-765,16@1317-1414,17@1414-1438,18@1438-1479 36:0@185-197 37:10@1119-1227 38:1@171-183,2@202-223 44:1@207-285 45:1@193-238,2@238-284,22@415-462 49:1@182-216 52:17@565-680 54:4@1445-1501 57:2@244-263 60:0@89-105,3@174-205,4@205-231,5@231-251 61:1@332-371,11@467-491 62:2@158-177 65:1@136-166,2@166-199,3@199-271 67:0@27-37,14@911-1031,24@1094-1121 68:0@27-40,10@394-418,14@536-572,17@524-534,17@606-620,21@807-837 69:0@52-97,0@68-113,1@97-114,1@113-135,2@135-188,4@193-209,6@705-717,8@381-416,14@513-526,14@518-530,20@798-808,20@831-844 70:11@407-485 72:2@99-154,4@154-181,5@181-211,25@561-591,27@1283-1309 75:1@159-175,19@754-774,29@1174-1184,40@1635-1668 106:20@1069-1100,33@1788-1817,37@2000-2044,38@2044-2084,39@2084-2125 107:1@220-271,2@271-325,8@693-729,9@68-128,10@128-175 108:0@95-159,1@159-209,4@459-495,5@597-635,12@1066-1078,14@1202-1220,17@1457-1483,18@1625-1660,22@1912-1943 112:3@430-530 114:3@246-284 123:5@1080-1140 124:9@662-686 125:0@66-107,7@838-963 127:0@143-173,11@2924-3194 131:10@1677-1739 132:1@183-222 133:0@111-136,1@136-168,2@168-188,3@188-222,9@312-323,14@430-492,15@492-509,16@509-523,18@675-775,19@826-849,20@849-872,21@872-894 134:0@43-70,17@722-734,18@734-746 135:2@464-476,4@114-125 138:1@151-164,3@184-198,8@295-307,9@307-318,12@505-517,13@517-527 140:1@162-186,2@186-217,14@445-459 141:0@255-287,1@287-307,2@307-329,5@429-441 142:2@215-228,2@326-349,3@286-326,9@779-807,10@862-935,11@935-964 144:2@147-168,3@168-214,4@214-235 145:18@685-785 147:13@919-972,15@718-756,15@1101-1133 148:0@75-135,1@135-197,2@197-225 149:6@744-924 151:1@111-125,2@179-190,6@310-336 153:0@97-138,2@230-241,3@241-280 157:6@402-431,18@1154-1197,19@1197-1242,19@1224-1259,20@1259-1280 159:5@276-287 162:0@62-117,4@253-268,23@1827-1863,24@1863-1885 163:1@80-90,2@90-101,20@880-891,39@1527-1538,49@1893-1905,50@1905-1929,62@2369-2393,63@2393-2407,66@2474-2516 164:0@163-177,1@140-155,1@144-195,2@236-266,9@1080-1100,16@388-422 165:3@108-121,5@196-209 166:1@153-182 167:1@288-308 169:0@286-331,15@2804-2912 170:1@157-198 173:1@451-551 174:0@56-116,1@116-166,2@166-196 177:1@100-114 181:1@180-201,2@201-220,3@327-351,3@529-558,4@251-264,7@614-625,15@719-733 182:14@596-607,14@596-608 189:0@47-72,0@204-220,1@72-101,1@115-129,2@101-135 192:17@856-889 200:2@189-309 201:0@42-118,2@308-331,4@491-517,6@684-713,13@1031-1058,14@1058-1083,15@1083-1110 202:8@500-535,9@535-570,29@1539-1577 203:13@714-741 204:0@63-98,2@98-136,3@136-214 205:2@816-902,7@723-736,14@829-847,16@986-1000 207:0@85-104,0@125-143,1@219-237 212:3@217-232,4@232-244,5@244-266,7@232-285,9@218-232,13@434-448,14@448-462 213:8@407-421,9@421-431,10@431-531,11@728-779,16@922-935,22@1596-1630,34@2005-2037,40@2466-2501 217:4@696-741,7@1041-1064,8@998-1009,8@1064-1076 220:0@50-74,2@74-91,3@91-110,9@511-532,11@533-547,13@613-666 221:31@867-884,32@884-902 227:0@96-177 230:0@178-222 238:4@251-265,8@417-490 239:0@38-89,0@50-98,1@89-118,1@98-152,2@118-144,3@144-179,3@152-183,4@179-234,5@234-251,23@851-864,26@965-980 240:2@259-286,3@286-320,5@351-412,14@624-636 247:1@130-168,2@168-200,3@200-237,4@237-248 250:31@1956-2035,49@2976-3031 251:1@182-238 253:8@352-375 255:0@220-273,9@1031-1070 257:1@118-174,2@174-202,3@202-228,4@228-280,5@280-297,6@297-310,7@310-330 260:1@261-291,4@541-553,6@2142-2176 266:7@669-703 268:1@265-282,1@282-299,2@282-334,2@299-353,3@483-518 270:0@67-130,1@123-195,2@130-191,4@191-207,4@220-247,9@388-426 271:2@211-234,2@289-338,2@341-376,3@376-402,4@402-419,5@419-437,6@322-334,6@424-502,6@437-452,8@572-589,9@589-618,12@411-441,13@691-702,13@692-703,14@441-463,14@562-573,14@702-716,18@680-704,27@915-931,28@931-960,29@960-999,30@1277-1290 273:7@500-525 275:1@133-146 277:2@205-228,5@421-441,6@441-463,8@403-416,8@1020-1033,9@503-530 278:1@180-319,7@560-735 279:0@42-82,1@82-122,1@257-291,2@122-159,5@415-434,6@427-466,7@258-307,7@451-483,9@487-522 283:0@105-118,0@108-122,1@118-140,2@140-160 284:4@256-269,4@257-287,4@312-326,4@337-347,6@470-515,8@531-544 285:1@210-245,1@211-245,24@1309-1344,45@2278-2311,46@2311-2344 288:4@1376-1461 289:16@808-834 291:1@31-110 293:1@726-755,1@733-801,2@755-801,13@1619-1630 300:5@487-524,6@524-547,17@1103-1128,22@1754-1795,25@1809-1843,27@1921-1978,27@2005-2062 303:1@196-346,3@626-705 305:2@246-264 308:2@241-303,4@385-535 309:4@516-531 310:5@2005-2141,6@2670-2684,6@2711-2779 311:0@308-329 312:6@880-980 314:0@235-285,1@243-260,3@726-748 321:5@1905-1937,6@871-1029,15@3878-3895 325:4@702-736,5@736-781,23@2480-2518 326:1@420-452 331:3@159-173 336:0@25-47,0@66-130,0@119-182,1@47-82,1@130-207,1@182-214,7@458-498,9@480-500,18@949-1009,18@1013-1044,19@1044-1078,20@1107-1146,21@1490-1547,22@962-1013 339:0@164-194,1@194-237,2@237-271,16@1853-1945 340:0@0-19,1@19-69,1@41-54,2@69-104,3@104-144,13@492-519,14@519-537,20@679-695,21@695-719 341:0@247-281,1@127-179,2@179-237 342:5@522-594 343:6@1217-1286 344:1@183-243,2@243-254 345:0@68-116,1@116-183,2@183-239,3@285-315,16@889-927 346:0@240-255,0@284-314,1@314-341,2@447-514,3@514-546,11@2013-2056 350:1@218-242,2@200-213,3@265-277 356:1@26-101,1@93-133,2@133-167,3@167-230,4@296-306,5@230-255 358:5@238-251,6@251-262 360:1@7-127,2@298-346,3@346-386 361:3@429-485 368:4@0-100 378:6@461-488,7@488-516,9@620-647 386:4@559-596 387:0@39-74 389:0@396-439 392:4@571-630 395:0@85-126,1@126-193,2@199-210,3@210-258,4@258-280,18@3027-3127 397:0@50-96,0@193-212,1@96-123,1@263-328,2@123-179,3@179-235 398:1@151-165,4@294-317,22@1036-1074 399:1@124-170 408:0@308-346,1@321-387,1@346-526,5@1374-1387,7@1594-1694 413:0@113-168,9@1045-1195 415:0@163-179 416:0@200-210,1@32-52,4@297-309,19@1014-1084 419:3@972-1043,10@3390-3499 420:0@38-68,1@68-102,2@102-134,3@134-161,4@161-186,5@186-216,12@517-540,13@540-559,14@559-582,15@582-601 423:5@369-381,11@630-666,18@1036-1047,20@676-691 424:2@322-375 425:1@18-138,5@240-276,10@516-541,11@541-568,13@587-623,14@1274-1306,15@658-713,16@713-742,17@742-772,17@1445-1457,20@901-932,21@932-957,33@756-790,34@790-828,34@2467-2534,35@2534-2564,37@918-949 427:0@225-235 431:1@93-274 436:4@520-568 437:24@1155-1207,31@1953-1981 438:1@50-260 439:3@309-394,5@405-457,28@2148-2186 448:3@431-443 450:0@223-245 454:6@6900-6990 456:13@2372-2397 458:10@838-1018,11@2433-2673 464:0@49-77,1@77-109,2@109-138,3@138-169,4@169-198,5@198-232,6@232-261,7@261-309,8@309-328,11@423-458 466:1@152-169,2@226-267,13@766-792,14@792-821,16@854-932,17@932-960,18@960-990 467:6@638-660 468:0@45-68,0@56-78,1@68-102,1@78-110,2@110-134 471:0@49-93,0@57-115,1@93-145,2@145-212 472:1@115-129 473:0@868-916,1@72-94,1@162-175,2@94-145,2@450-474,3@145-161,3@474-492,6@731-761,8@227-241,9@241-277,9@908-935,13@1324-1342,14@1342-1377,15@1377-1395,36@2383-2396,40@2526-2546 479:6@737-808,9@1004-1075 483:2@189-202 484:1@176-254,12@766-886 485:0@298-308,1@308-329,2@329-340,3@340-368,4@368-391,5@391-411,5@645-673,8@680-702,11@751-773,12@1415-1444,13@958-979,13@1444-1466,14@979-999 490:2@193-207,3@220-250,6@442-481,10@621-663,11@465-501,21@726-736,26@1115-1128 492:4@508-554,4@886-925,8@878-930,15@2017-2119,16@1660-1702,19@2397-2545,20@2545-2699,21@2699-2730 493:3@155-168,3@176-199,4@199-226,4@3706-3731,5@226-248,6@151-251,7@277-303,10@409-472,16@703-723,17@723-742,22@1834-1954 495:0@31-56,2@85-115,7@425-443,28@1120-1158 496:2@98-126,3@118-132,10@268-281,16@532-567,17@502-514 498:2@224-287,7@812-877 501:0@102-140,1@140-182,19@1621-1648,26@728-762,27@762-796 503:5@418-447,34@619-658 505:0@153-196 507:22@990-1022 508:0@37-80,6@647-657,21@751-762 509:3@326-339,6@1013-1036 511:2@256-379,6@1056-1068,7@1068-1079 514:2@317-497 515:1@125-189 518:0@209-223,1@223-314,5@763-798 522:0@30-45,1@130-184,1@189-233,2@184-222,2@233-248,10@677-764,14@874-909,14@1036-1067,21@1448-1505,23@1933-1968 524:7@295-328 525:0@285-298,6@681-726,6@1517-1549,13@2173-2272 527:13@738-792 528:1@105-162,2@162-216,3@241-259 529:0@201-232,9@913-957,10@957-989 532:0@145-178,3@407-429,4@429-454,5@454-477 533:0@93-158,0@148-202,1@158-258,1@202-238 536:1@90-149,2@90-103,5@162-190,10@577-625,18@954-980,28@1516-1588 542:0@42-64,1@207-219,2@208-244,3@221-246,3@436-450,4@450-491,8@426-436,8@943-966,9@966-988,11@525-574 543:0@9-23,1@23-37,2@146-161,7@304-318,7@349-379,8@318-330 544:1@131-146,3@281-381,8@891-908 545:1@179-198,9@701-801 547:0@191-260 549:1@149-169 550:1@134-148 554:0@194-207,12@531-591,14@615-643,35@1989-2013 555:2@231-258 556:9@250-264,15@398-410,16@410-447,22@562-594,27@674-703 557:0@119-166,1@166-186,9@3069-3112 564:0@39-74,0@41-75,23@902-935,24@935-962 566:1@97-307 571:3@147-161 575:3@220-234,10@828-919 583:0@25-50,1@65-111,1@212-241,5@178-195,6@195-233,7@178-190,13@659-691,22@693-720 584:1@104-118 585:0@59-97,1@127-141,17@959-973 586:0@622-671,2@261-309,4@435-476,6@801-847,7@847-993,8@993-1031 593:1@52-322 594:0@31-81,0@57-91,2@278-322,8@964-988,19@788-808 602:8@1194-1274,10@1112-1232 603:3@310-343 626:10@653-694 627:11@1133-1207 391.01:7@1471-1484 552.1:2@1038-1063'.split(' ').flatMap(x => { const [p, l] = x.split(':'); return l.split(',').map(y => p + ':' + y); }));
 function recLines(pid, f) { const s = LY.s[pid]; const ev = (s.t && s.t[f] || '').split(';').filter(Boolean).map(x => x.split(',').map(Number)); const out = s.l.map((t, k) => ({k, text: t, t0: null, t1: null}));
  if (PHR[f]) { for (const [a, b, k] of PHR[f]) if (out[k] && out[k].t0 == null) { out[k].t0 = a; out[k].t1 = b; } return out; }
  for (let i = 0; i < ev.length; i++) { const [t, k] = ev[i]; if (k < 0 || !out[k] || out[k].t0 != null) continue; out[k].t0 = t / 10; out[k].t1 = i + 1 < ev.length ? ev[i + 1][0] / 10 : t / 10 + 8; }
  for (const l of out) if (l.t0 != null && DOUBT.has(pid + ':' + l.k + '@' + Math.round(l.t0 * 10) + '-' + Math.round(l.t1 * 10))) { l.t0 = l.t1 = null; l.doubt = true; } return out; }
 /* what a line without the hazzan says (its place in this recording is doubtful, or not marked), and where he can be heard: another recording in which the line has its place */
 const doubtSay = l => { const f = REC && Object.keys(P.s.t || {}).find(f => f !== REC && recLines(P.id, f)[l.k].t0 != null); return (l.doubt ? S.doubt : f ? S.notHere : S.noTime) + (f ? fmt(S.doubtElse, {rec: nice(f)}) : ''); };
 const isTh = id => /^t\d+$/.test(String(id));
 const nice = f => String(f).replace(/\.mp3$/i, '').replace(/^tehillim-0*/, 'Rabbi Alouf, perek ').replace(/^extra-/, '');
 let WANT = null;   /* the text last asked for, until something has opened: a late answer to an earlier tap on Open is dropped (it closed the line that was open by then, and the recording with it) */
 const unsay = () => { if (!(WANT && WANT.open) && SAID === S.willOpen) err(''); };   /* open() no longer waits: its message goes too */
 function openP(pid, stay) { WANT = null; P = null; const s = LY && LY.s[String(pid)]; if (!s) { err(!LY || (isTh(pid) ? !hasTh() : LY._fallback) ? S.notLoaded : isTh(pid) ? fmt(S.noPerek, {n: String(pid).slice(1)}) : fmt(S.noPz, {id: pid})); return; } P = {id: String(pid), s};
  const recs = Object.keys(s.t || {}); if (!REC || !recs.includes(REC)) REC = recs.includes(s.b) ? s.b : recs[0] || null;
  const haveTh = SRV && SRV.ears && SRV.ears.tehillim_perakim;   // the server's own list of perakim whose audio it has
  const noAudio = isTh(P.id) && SRV && SRV.ears && (haveTh ? !haveTh.includes(+P.id.slice(1)) : !SRV.ears.tehillim_audio); if (noAudio) REC = null;
  const label = isTh(P.id) ? fmt(S.tehillimN, {n: P.id.slice(1)}) : fmt(S.pizmonN, {id: P.id});
  fold('s1', esc(label)); $('ptitle').innerHTML = esc(label) + ' · ' + he(s.l[0]);
  if (!REC) $('recs').innerHTML = '<span class="dk-hint" style="margin:0">' + esc(isTh(P.id) ? S.noTh : S.noRec) + '</span>';
  else if (recs.length === 1) $('recs').innerHTML = '<span class="dk-hint" style="margin:0">' + esc(fmt(S.comparedOne, {rec: nice(REC)})) + '</span>';
  else { $('recs').innerHTML = '<label class="dk-hint" style="margin:0;display:flex;align-items:center;gap:8px;flex:1;min-width:0;overflow:hidden">' + esc(S.comparedWith) + ' <select style="flex:1;min-width:0;font-size:16px">' + recs.map(f => `<option value="${esc(f)}"${f === REC ? ' selected' : ''}>${esc(nice(f))}${f === s.b ? ' ' + esc(S.main) : ''}</option>`).join('') + '</select></label>';
   $('recs').querySelector('select').onchange = e => { REC = e.target.value; openP(pid, true); }; }
  const L = recLines(P.id, REC || recs[0] || null); if (noAudio) L.forEach(l => { l.t0 = null; l.t1 = null; });
  $('lines').innerHTML = L.map(l => `<div class="dk-lnrow"><button class="dk-hear" type="button" data-hear="${l.k}" ${l.t0 == null ? 'disabled' : ''} aria-label="▶ ${esc(fmt(S.lineN, {k: l.k + 1}))}">▶</button><button class="dk-ln" type="button" data-k="${l.k}" lang="he">${esc(l.text)}</button></div>`).join('');
  LINES = L; $('whole').hidden = !canWhole();
  $('lines').querySelectorAll('.dk-ln').forEach(b => b.onclick = () => pickLine(L[+b.dataset.k]));
  $('lines').querySelectorAll('[data-hear]').forEach(b => b.onclick = () => { const l = L[+b.dataset.hear]; playHim(fromOf(l), tillOf(l)); });
  openStep('s2'); if (WHOLE1 && canWhole() && !stay) openWhole(); }   /* stay: another hazzan was picked among the lines */
 $('go').onclick = async () => { const v = $('pid').value.trim(), kind = KIND; $('hits').innerHTML = ''; if (!v) return; err(''); REC = null; const w = WANT = kind + v;   /* what stood there at the tap: while the words loaded, the site's own text took its place in the box */
  const th = kind === 'th' || /^t/i.test(v); if (!LY || LY._fallback || (th && !hasTh())) $('hits').innerHTML = '<span class="dk-spin"></span>';   /* the words are still on their way (1.1 MB): Open looked dead */
  await loadLyrics(th); if (gone() || (WANT && WANT !== w)) return; $('hits').innerHTML = ''; if (WANT !== w) return; if (!LY) { WANT = null; err(S.notLoaded); return; }
  if (/^t\s*\d+$/i.test(v)) { openP('t' + v.replace(/\D/g, '')); scrollTo('s2'); return; }
  if (/^\d+$/.test(v) || (kind === 'pz' && /^\d+\.\d+$/.test(v))) { openP(kind === 'th' ? 't' + v : v); scrollTo('s2'); return; }   /* five pizmonim have a dot in their number (34.9) */
  const pas = kind === 'th' && /^(\d+)\s*[:.]\s*(\d+)$/.exec(v); if (pas) { openP('t' + pas[1]); const b = P && $('lines').querySelector(`.dk-ln[data-k="${pas[2] - 1}"]`); if (b) b.click(); else if (P) scrollTo('s2'); return; }
  if (kind === 'th' ? !hasTh() : LY._fallback) { WANT = null; err(S.notLoaded); return; }   /* only a part of the words so far */
  const Q = heWords(v.replace(/ה['’׳](?![א-ת])/g, 'יי')).map(w => heL(w).replace('יהוה', 'יי')); if (!Q.length) { err(kind === 'th' ? S.typeTh : S.typeSth); return; }   /* the Name as the list writes it */
  const hits = []; for (const id in LY.s) { if (isTh(id) !== (kind === 'th')) continue; const W = heWords(LY.s[id].l.join(' ')).map(heL); let h = 0; for (const w of Q) if (W.some(t => t === w || (w.length >= 3 && t.includes(w)))) h++; if (h === Q.length) hits.push(id); if (hits.length > 12) break; }
  $('hits').innerHTML = hits.map(id => `<button class="dk-btn" type="button" data-id="${id}">${isTh(id) ? esc(fmt(S.tehillimN, {n: id.slice(1)})) : id} · ${he(LY.s[id].l[0].split(' ').slice(0, 4).join(' '))}</button>`).join('') || '<span class="dk-hint" style="margin:0">' + esc(kind === 'th' ? S.notFoundTh : S.notFound) + '</span>';
  $('hits').querySelectorAll('button').forEach(b => b.onclick = () => { $('pid').value = b.dataset.id; openP(b.dataset.id); scrollTo('s2'); }); };
 $('pid').addEventListener('keydown', e => { if (e.key === 'Enter') $('go').click(); });
 function fromOpts() { const pz = opts.pz, th = opts.th; if (!pz && !th) return; const id = th ? 't' + String(th).replace(/\D/g, '') : String(pz); $('pid').value = th ? String(th).replace(/\D/g, '') : id; REC = opts.rec || null; openP(id);   /* REC again: a tap on Open that opened nothing had put it out */
  const k = parseInt(opts.line || '', 10); if (k >= 1) { const b = $('lines').querySelector(`.dk-ln[data-k="${k - 1}"]`); if (b) b.click(); } }
 /* ----- step 2 → 3 ----- */
 const PREF = new Set();
 function prefetchRef(l) { if (!REC || l.t0 == null) return; const nk = P && P.s.ln && P.s.ln[l.k]; const k = REC + '|' + l.t0 + '|' + l.t1 + '|' + l.text + '|' + (nk || ''); if (PREF.has(k)) return; PREF.add(k); const q = new URLSearchParams({f: REC, words: l.text, t0: l.t0, t1: l.t1}); if (nk) q.set('nikud', nk); fetch(url('/ref?' + q), {cache: 'no-store'}).then(r => { if (!r.ok) { PREF.delete(k); return null; } return r.json().then(j => { if (typeof j.from === 'number' && j.from < l.t0) l.from = j.from; if (typeof j.till === 'number' && j.till < l.t1) l.till = j.till; }); }).catch(() => PREF.delete(k)); }   /* refused (busy): a later pick tries again. (v6.7) from, till: where he really begins and ends the line (the site's times are taps, and come after it) */
 const hiTh = (w, cls) => esc(w).replace(/[עח]/g, c => `<span class="dk-th${cls ? ' ' + cls(c) : ''}">${c}</span>`);
 /* the throat letters as above, and the letters a shva note is about (sv: their letter indices) underlined */
 const hiW = (w, cls, sv) => { if (!sv || !sv.size) return hiTh(w, cls); let k = -1; return [...String(w)].map(c => { if (/[א-ת]/.test(c)) k++; if (/[א-ת]/.test(c) && sv.has(k)) return `<span class="dk-sv">${esc(c)}</span>`; return /[עח]/.test(c) ? `<span class="dk-th${cls ? ' ' + cls(c) : ''}">${c}</span>` : esc(c); }).join(''); };
 function pickLine(l) { LINE = l; TAKE = null; RESULT = null; $('askForm').hidden = true; $('askNote').value = ''; prefetchRef(l); askHim(l); $('lines').querySelectorAll('.dk-ln').forEach(b => b.classList.toggle('on', +b.dataset.k === l.k));
  fold('s2', esc(fmt(S.lineN, {k: l.k + 1})) + ' · ' + he(l.text)); $('lineWords').innerHTML = hiTh(l.text); $('hearLine').disabled = l.t0 == null; $('takeRow').hidden = true; if (canRec) $('recBtn').hidden = false;
  $('recNote').textContent = NOTE = !canRec ? S.noMic : l.t0 == null ? doubtSay(l) : S.recNote; openStep('s3'); scrollTo('s3'); }
 /* ----- the hazzan ----- */
 let HIM = null, YOU = null, PK = 0;
 const himSrc = f => /^(tehillim-|extra-)/.test(f) ? url('/tehillim/audio/' + encodeURIComponent(f)) : ARCHIVE + encodeURIComponent(f);
 /* one voice at a time: a new play, or Record, silences what is sounding and forgets its end and the "then you" waiting for it (PK: the play that
    counts). part() plays t0 to t1 (null: to the end) and runs `then` when the part is over, not by a clock (the archive may start late), or cannot be played */
 const quiet = () => { PK++; for (const a of [HIM, YOU]) if (a) a.pause(); }, hush = vc => { if (VBUSY && !vc) stopVc(); if (VOICE) VOICE(); VOICE = quiet; quiet(); };   /* vc: the voice card's own recorder. A sound, or Record in step 3, throws away what that card is recording: it heard the hazzan */
 function part(a, t0, t1, then) { const k = PK, end = () => { if (k !== PK) return; if (a === HIM && a.error) err(S.noHim); a.pause(); const n = ++PK; if (then) setTimeout(() => { if (n === PK) then(); }, 250); };
  let again = false; a.currentTime = t0;   /* again: Safari's engine now and then loses a place set before the file is known, and plays from 0:00: then it is set once more */
  a.ontimeupdate = () => { const x = a.currentTime; if (!again && x > .1 && x < t0 - .3) { again = true; a.currentTime = t0; } else if (t1 != null && x >= t1 - .02) end(); }; a.onended = a.onerror = end; a.play().catch(end); }
 function him() { const src = himSrc(REC); if (!HIM || HIM.error || HIM.dataset.src !== src) { if (HIM && HIM.error) err(''); HIM = new Audio(src); HIM.dataset.src = src; HIM.preload = 'auto'; } return HIM; }   /* .error: one that failed to load never plays again, so a new one */
 function playHim(t0, t1) { if (!REC || t0 == null) return; hush(); part(him(), Math.max(0, t0), t1); }
 function fromOf(l) { return l.from != null ? l.from : l.t0; } function tillOf(l) { return l.till != null ? l.till : l.t1; }   /* (v6.7) his line from where he begins it to where he ends it, once the server has listened (prefetchRef) */
 /* (v7.0) the line's words light up as he sings them. askHim gets their times when the line is picked, from the ear that found the line in his recording (server: /him, eartimes.py; an older server has none), and
    lightHim follows his recording while it plays; when he is done, or stopped, the line is as it was */
 let HTK = 0;
 function askHim(l) { if (!REC || l.t0 == null || l.him !== undefined || !(SRV && Array.isArray(SRV.caps) && SRV.caps.includes('him'))) return; l.him = null;
  fetch(url('/him?' + new URLSearchParams({f: REC, t0: l.t0, words: l.text}))).then(r => r.ok ? r.json() : null).then(j => { if (j && Array.isArray(j.him)) l.him = j.him; }).catch(() => { delete l.him; }); }
 function lightHim() { cancelAnimationFrame(HTK); const l = LINE, w = String(l.text).trim().split(/\s+/); let was = -1;
  const tick = () => { if (LINE !== l) return; if (!HIM || HIM.paused) { if (was) $('lineWords').innerHTML = hiTh(l.text); return; }
   if (l.him && l.him.length === w.length) { const t = HIM.currentTime - l.t0 + .05; let n = 0; l.him.forEach((s, i) => { if (s != null && s <= t) n = i + 1; }); if (n !== was) { was = n; $('lineWords').innerHTML = w.map((x, i) => `<span class="dk-fw${i < n ? ' on' : ''}">${hiTh(x)}</span>`).join(' '); } }
   HTK = requestAnimationFrame(tick); }; tick(); }
 $('hearLine').onclick = () => { if (!LINE) return; playHim(fromOf(LINE), tillOf(LINE)); lightHim(); };
 /* ----- the take ----- */
 /* RBUSY: from the tap until onstop, so a second tap while the mic opens cannot start a second recorder; each take has its own
    chunks (ch) and stream (st) — CH only points at the current take's chunks, for the follow-along */
 let MR = null, CH = [], T0 = 0, TK = null, RBUSY = false, RK = 0;
 function stopRec() { RK++; if (MR && MR.state === 'recording') MR.stop(); }   /* RK: the recording that counts; one stopped here (or still opening the mic) is thrown away */
 const canRec = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
 let NOTE = canRec ? '' : S.noMic;   /* what stands under Record for the line that is picked: it comes back with Record, after a take (why the hazzan's button is off was gone by then) */
 if (!canRec) { $('recBtn').hidden = true; $('recNote').textContent = S.noMic; }
 /* (v6.7) a first word sung before the microphone was open, or a last one under the tap on Stop, is not in the recording: the page says when to sing
    (the recorder's own start event), and Stop keeps listening TAIL ms more */
 const micOn = () => { if (SAID && (SAID === S.micNo || SAID.indexOf(S.micErr) === 0)) err(''); };   /* it records: "The microphone is blocked" is no longer true */
 const TAIL = 350, stopAfter = m => { if (m.ending || !m.on) return; m.ending = true; setTimeout(() => { if (m.state === 'recording') m.stop(); }, TAIL); };   /* on: "Sing now" is there, and Stop on the button; a second tap on Record, still "Wait…", ended the recording before it began */
 $('recBtn').onclick = async () => { if (MR && MR.state === 'recording') { stopAfter(MR); return; } if (RBUSY) return; RBUSY = true; hush(); const k = ++RK; let st = null;   /* hush: with no echo cancelling the open mic hears the hazzan, and his words count as the singer's */
  $('recBtn').textContent = S.wait; $('recNote').textContent = S.opening;
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
   if (k !== RK) { st.getTracks().forEach(t => t.stop()); RBUSY = false; $('recBtn').textContent = S.record; return; }
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(t => !t || MediaRecorder.isTypeSupported(t)), ch = []; const mr = new MediaRecorder(st, mt ? {mimeType: mt} : undefined); MR = mr; CH = ch; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { RBUSY = false; st.getTracks().forEach(t => t.stop()); clearInterval(TK); followStop(); $('recBtn').textContent = S.record; $('hearLine').disabled = !LINE || LINE.t0 == null; if (k === RK) setTake(new Blob(ch, {type: mr.mimeType || 'audio/mp4'}), 'rec', (Date.now() - s0) / 1000); };
   hush(); const s0 = T0 = Date.now(), go = () => { if (mr.on || mr.state !== 'recording') return; mr.on = true; T0 = Date.now(); $('recBtn').textContent = S.stop + ' · 0.0 s'; $('recNote').textContent = S.recording; followStart();
    TK = setInterval(() => { if (!mr.ending) relabel($('recBtn'), S.stop + ' · ' + ((Date.now() - T0) / 1000).toFixed(1) + ' s'); if (Date.now() - s0 > 39500 && mr.state === 'recording') mr.stop(); }, 200); };   /* s0: the length of the recording itself; the singer's seconds count from "Sing now" */
   mr.onstart = () => setTimeout(go, 120); $('hearLine').disabled = true; $('takeRow').hidden = true; micOn(); mr.start(250); setTimeout(go, 600); }   /* (600 ms: a browser that sends no start event) */
  catch (e) { RBUSY = false; if (st) st.getTracks().forEach(t => t.stop()); $('recBtn').textContent = S.record; if (!TAKE) $('recNote').textContent = NOTE; err(e.name === 'NotAllowedError' ? S.micNo : S.micErr + e.message); } };
 $('file').onchange = e => { const f = e.target.files[0]; if (f) { stopRec(); setTake(f, f.name, null); } e.target.value = ''; };
 function resetTake() { TAKE = null; $('takeRow').hidden = true; $('recNote').textContent = NOTE; if (canRec) $('recBtn').hidden = false; }
 $('again').onclick = () => { resetTake(); if (canRec) $('recBtn').click(); };
 /* secs: by the clock. It stops by itself at 39.5, so over 41 the page stood still meanwhile (the phone locked, a call), and nobody knows how much of it is in the take */
 function setTake(blob, name, secs) { TAKE = {blob, name}; if (TAKE_URL) URL.revokeObjectURL(TAKE_URL); TAKE_URL = URL.createObjectURL(blob); $('takeRow').hidden = false; $('recBtn').hidden = true; $('busy').hidden = true; $('check').disabled = false; err('');
  $('took').textContent = name === 'rec' ? secs > 41 ? S.broken : S.recorded + ' · ' + secs.toFixed(1) + ' s' + (secs > 39.5 ? S.longest : '') : S.loaded + ' ' + name; $('recNote').textContent = ''; }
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
  if (e && e.name === 'SyntaxError') return S.badAnswer; if (/abort|failed to fetch|load failed|networkerror|network connection|appears to be offline/i.test(m)) return S.noNet; return m; };
 /* the same for what is not a check, in a few words */
 const plainNet = e => e.name === 'SyntaxError' || /failed to fetch|load failed|networkerror|network connection|appears to be offline/i.test(e.message) ? S.noAnswer : e.message;
 async function waitJob(id, at, mine, el, part, most = 420000) { const t0 = Date.now(); let misses = 0;   /* at: the server that took the recording; the page may have gone over to the other one since, which knows nothing of it. part: is given what a long job has so far */
  for (;;) { await new Promise(s => setTimeout(s, 1500)); if (!mine()) return null; let st;
   const ab = new AbortController(), late = setTimeout(() => ab.abort(), 15000);   /* a question nobody answers is given up and asked again (one that hung held the check up); once the answer begins to come it may take its time */
   try { const r = await fetch(at + '/job/' + id, {cache: 'no-store', signal: ab.signal}); clearTimeout(late); st = await r.json(); if (r.status === 404) throw new Error(st.err || S.lost); } catch (e) { if (++misses > 8) throw e; continue; }
   if (!mine()) return null; misses = 0; if (part && st.part) part(st.part); busyText((st.stage || S.working) + ' · ' + Math.round((Date.now() - t0) / 1000) + ' s' + (st.state === 'queued' && st.queued ? ' · ' + st.queued + S.ahead : ''), el);
   if (st.state === 'done') return st.result; if (st.state === 'error') throw new Error(st.err || 'error'); if (Date.now() - t0 > most) throw new Error(S.tooLong); } }
 $('check').onclick = async () => { if (!TAKE || !LINE) return; const take = TAKE, mine = () => TAKE === take; busyText(S.sending); $('busy').hidden = false; $('check').disabled = true; err(''); $('live').textContent = S.sending;
  try { const q = new URLSearchParams({words: LINE.text, job: 1}); if (REC && LINE.t0 != null) { q.set('ref', REC); q.set('t0', LINE.t0); q.set('t1', LINE.t1); } if (P && P.s.ln && P.s.ln[LINE.k]) q.set('nikud', P.s.ln[LINE.k]); if (P && P.id) q.set('pid', P.id); if (HINT_ON && NOTES.v && q.has('ref') && q.has('pid') && !q.has('nikud')) q.set('hint', '1');   /* (v6.9) a sung line with a hazzan: ask for the one vowel hint (a server before v6.6 ignores it) */
   if (VC && VC.pairs && VC.pairs.length) q.set('vc', VC.pairs.join(','));
   let at; const post = () => fetch((at = API) + '/check?' + q, {method: 'POST', body: take.blob, headers: {'content-type': take.blob.type || 'application/octet-stream'}});
   let r; try { r = await post(); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); r = await post(); }   // the chosen server went away: ask the others once
   let j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || ('server said ' + r.status));
   if (j.job) j = await waitJob(j.job, at, mine); if (!mine()) return;   /* not this take any more (Change, another line or file, Record again, mounted again): its answer is not shown, saved or passed on */
   if (!j.take.words.some(t => t.n) && (j.take.dur || 0) * 50 <= j.words.join('').length) throw new Error('too short');   /* a slip of a recording, shorter than the line has letters (the server steps 20 ms at a time): no word was judged, and it was praised */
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
 /* v7.2: left = the whole line says that this word was left out; twin = the word of a pasuk that is nearly this one fits better in its place: no tick (server: rule.rated_mark) */
 function ratedMark(y, old) { const sd = y.said, gn = y.gone, n = y.n || 0; if (y.left) return y.cut ? 'unsure' : 'off'; if (sd == null || !old) return old; if (sd >= RULE.said && !y.twin) return 'ok'; if (gn != null && gn >= RULE.gone && n >= 2) return 'off';   /* a word of one consonant is never called missing: there is too little of it to know */
  return old === 'ok' && !y.twin ? 'ok' : 'unsure'; }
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
 /* v7.2: what the recording holds beside the line's own words (server: order.read_as): something before the line, after it or inside it, or some of it sung twice — not judged, and said here; and a line that stops early. Said, not blamed: a pasuk is doubled by custom */
 function besideText(j, marks) { const W = j.words, TW = j.take.words, N = W.length, L = j.take.left || [], name = X => X.length > 5 ? fmt(S.wTo, {a: he(X[0]), b: he(X[X.length - 1])}) : he(X.join(' ')); const cut = r => TW.slice(r[0], r[1]).some(t => t.cut); let end = L.length && !cut(L[L.length - 1]) ? L[L.length - 1] : null, out = '', odd = false;   /* cut: the recording begins or stops there in the middle of the singing, which has a line of its own (edge) */
  (j.take.more || []).forEach(m => { const t = m.twice, g = !t && L.find(r => m.at >= r[0] && m.at <= r[1]); let a = m.at - 1, b = m.at; while (a >= 0 && TW[a].left) a--; while (b < N && TW[b].left) b++;
   if (g && cut(g)) return;
   if (g) { odd = true; if (!TW.slice(g[0], g[1]).some(t => t.twin)) out += fmt(S.instead, {w: name(W.slice(g[0], g[1]))}); if (g === end) end = null; }   /* another word in its place (which one, is said with its twin), or another pasuk from there on */
   else if (t) { const X = W.slice(t[0], t[1]).filter((w, k) => !TW[t[0] + k].left); if (X.length) out += t[1] - t[0] >= N ? esc(S.twiceAll) : fmt(S.twice, {w: name(X)}); }
   else if (a < 0) out += esc(S.moreBefore); else if (b >= N) out += fmt(S.moreAfter, {a: he(W[a])}); else { odd = true; out += fmt(S.moreIn, {a: he(W[a]), b: he(W[b])}); } });   /* not "something that is not in this line": whoever skips a word and goes back for it says the line's own words there */
  let last = end && end[1] >= N ? end[0] - 1 : -1; while (last >= 0 && marks[last] !== 'ok') last--; if (last >= 0) out += fmt(S.upTo, {a: he(W[last])});
  return {out, odd}; }
 function render(j) { const W = j.words, TW = j.take.words, RW = j.ref ? j.ref.words : null, F = (j.fit && j.fit.length) ? j.fit : null;
  const HM = headMedian(TW); CLEAN = HM != null && HM >= .7; const NIK = j.vowels_nikud != null, VCLEAN = vcleanOf(TW, j.take.gap, NIK);
  let {marks, why, lineWrong, cantHear} = marksOf(TW, F, j.take.gap, j.take.rival);
  const noSpeech = (j.take.phones || []).length < Math.max(3, 0.5 * (j.take.dur || 0)); if (noSpeech) { marks = marks.map(m => m ? 'unsure' : m); why = why.map(() => null); lineWrong = false; cantHear = false; }
  /* M0: the marks before strict — the notes, the throat colours and rows and the shva underline follow it, so a word strict newly
     flags keeps its evidence; the word's colour, label and the summary follow the strict marks */
  const M0 = marks.slice(); let SON = false; if (STRICT && !noSpeech) { const st = strictOf(marks, why, CLEAN, cantHear); marks = st.marks; why = st.why; SON = st.on; }
  const mute = i => M0[i] === 'off' || !!TW[i].twin;   /* v7.2: no letters, vowels or shvas to speak of: the word was not there, or another one seems to have been said for it (rule.summarize) */
  const strictUnclear = STRICT && !CLEAN && !noSpeech && !cantHear && !lineWrong;
  /* (v6.5.2) strict counts a 'not sure' ע/ח as not from the throat (red, a note, ✕ in the rows) — but not where the hazzan's own verdict on
     that letter (same k) is not 'throat' either: whoever sounds as he does is not told to fix it, as with 'plain' (audit NL-6; no hazzan: as before) */
  const hzOf = (i, th) => RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k), thF = (th, r) => SON && th.v === 'unsure' && !(r && r.v && r.v !== 'throat');
  if (!CLEAN) TW.forEach(t => (t.throat || []).forEach(th => { if (th.v === 'plain') { th.raw = 'plain'; th.v = 'unsure'; } })); const RATED = TW.some(t => t.said != null);   /* (v6.1) "missing" is the word of a server that rates its words (a hole in a line that is otherwise heard); a server before v6.1 sends no numbers, and its red keeps the wording of its own evidence: "not heard" (labelOff, wOff, someOff — as they were) */
  const VOW = NOTES.v && NIK && (VCLEAN || !!j.vowels_trust) && !noSpeech && !cantHear && !lineWrong, vowOnly = i => VOW && !marks[i] && (TW[i].vow || []).length > 0;   /* the vowels of this take were checked, or some of them: also in הוא, which has no letter to hold on to. Not where no vowel was heard in it: that word may have been left out */
  const LABEL = {ok: S.labelOk, unsure: S.labelDim, off: RATED ? S.labelGone : S.labelOff, '': S.labelShort};
  const twin = i => marks[i] && marks[i] !== 'ok' && TW[i].twin || null, lab = i => vowOnly(i) ? S.labelShortV : why[i] === 'swapped' ? S.labelSwapped : twin(i) ? S.labelTwin : why[i] === 'unclear' ? S.labelUnclear : LABEL[marks[i]];   /* (v6.1) two swapped words were said: not "missing" */
  $('res').innerHTML = W.map((w, i) => { const t = TW[i]; let n = 0; const ths = (t.throat || []); const cls = () => { const th = ths[n++]; if (!th || !NOTES.l || mute(i) || cantHear || noSpeech || lineWrong) return ''; if (th.v === 'plain') { const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); if (r && r.v === 'plain') return ''; } if (thF(th, hzOf(i, th))) return 'bad'; return VCLS[th.v] || ''; };
   return `<button class="dk-w ${marks[i]}" type="button" data-i="${i}" lang="he"><b>${hiW(w, cls, new Set(((NOTES.v && CLEAN && !mute(i) && !cantHear && !noSpeech && !lineWrong) ? ((j.shva && j.shva[i]) || []) : []).map(d => d.k)))}</b><small>${lab(i)}</small></button>`; }).join('');
  $('tap').textContent = RW && LINE.t0 != null ? S.tap : S.tapYou;   /* as the tap below does */
  $('res').querySelectorAll('.dk-w').forEach(b => b.onclick = () => { const i = +b.dataset.i; $('res').querySelectorAll('.dk-w').forEach(x => x.classList.toggle('sel', x === b)); const r = RW && RW[i], f = F && F[i], t = TW[i];
   const mine = t && t.t0 != null ? [t.t0, t.t1] : f && f.t0 != null ? [f.t0, f.t1] : null;   /* the word's own place in the take, as for his half: the place fitted to his sounds (f) was often only a piece of the word */
   if (r && LINE.t0 != null) { if (mine) playBoth(LINE.t0 + r.t0 - .1, LINE.t0 + r.t1 + .1, Math.max(0, mine[0] - .15), mine[1] + .15); else playHim(LINE.t0 + r.t0 - .1, LINE.t0 + r.t1 + .1); }
   else if (mine) playYou(Math.max(0, mine[0] - .15), mine[1] + .15); });
  const VN = j.vowel_names || {}; const vname = k => esc((VN[k] || k).split(' ')[0]); const lines = [], allNotes = [], unsung = i => marks[i - 1] === 'off' || marks[i + 1] === 'off' || (j.take.left || []).some(r => i >= r[0] && i < r[1] && r[1] >= W.length);   /* v7.2: "I heard the words around it" is not so where the word beside it is missing too, or none follows: the summary names them once */
  W.forEach((w, i) => { const t = TW[i]; const parts = []; if (cantHear || noSpeech || lineWrong) return;
   if (why[i] === 'swapped') { if (i + 1 < W.length && why[i + 1] === 'swapped' && TW[i].swap != null && TW[i].swap >= RULE.swap) parts.push(fmt(S.swapped, {a: he(w), b: he(W[i + 1])})); }
   else if (twin(i)) { const x = twin(i), o = x.of || [i, i + 1]; if (o[0] === i || !twin(i - 1)) parts.push(fmt(o[1] - o[0] > 1 ? S.twin : S.twinOne, {w: he(W.slice(o[0], o[1]).join(' ')), x: he(x.w), at: esc(x.at.replace(/^t/, ''))})); }   /* v7.2: the word of a pasuk that is nearly this one */
   else if (why[i] === 'unclear') parts.push(S.wUnclear); else if (marks[i] === 'off' && !unsung(i)) parts.push(RATED ? S.wGone : S.wOff);   /* (v6.1) a word the checker could not hear gets no line: its tile says so, and so does the summary */
   if (marks[i] === 'off' && !twin(i) && t.miss && t.miss.length && t.miss.length < (t.n || 9)) parts.push(he(t.miss.join(' ')) + S.notHeard);
   const facts = parts.length;   /* up to here what the checker knows of the word; after it, what it heard inside the word */
   if (NOTES.l && !mute(i)) (t.throat || []).forEach(th => { if (th.v !== 'plain') return; const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); if (r && r.v === 'plain') return; parts.push((th.c === 'ע' ? S.ayinAlef : S.hetPlain) + practice(th.c)); });
   if (NOTES.l && SON && !mute(i)) (t.throat || []).forEach(th => { if (thF(th, hzOf(i, th))) parts.push((th.c === 'ע' ? S.ayinUnclear : S.hetUnclear) + practice(th.c)); });
   if (NOTES.l && !mute(i)) (t.notes || []).forEach(nn => { if (nn.say === 'sav') parts.push(S.tavSamekh + practice('ת')); });
   const vOK = NOTES.v && !mute(i), sOK = vOK && CLEAN; const vd = vOK ? ((j.vowels && j.vowels[i]) || []).filter(d => noteShown(d, VCLEAN, NIK)) : [], vn = vOK ? ((j.vowels_nikud && j.vowels_nikud[i]) || []).filter(d => noteShown(d, VCLEAN, NIK)) : [];
   vd.forEach(d => parts.push(fmt(S.vowHaz, {you: vname(d.you), ref: vname(d.ref)}))); vn.forEach(d => { if (!vd.some(x => x.k === d.k)) parts.push(fmt(S.vowNik, {you: vname(d.you), ref: vname(d.ref)})); });
   const sv = sOK ? ((j.shva && j.shva[i]) || []) : []; sv.forEach(d => { const SW = S.shvaWhy || {}, why = SW[d.rule] || SW.hazzan; parts.push(fmt(d.want === 'vowel' ? S.shvaNa : S.shvaNah, {c: he(d.c)}) + (why ? ' — ' + esc(why) : '')); });   /* v4.9 servers */
   if (!parts.length) return;
   /* a note about a letter or a vowel of a word marked "couldn't hear": it stays (1 in 15 of the vowel mistakes it tells stands on such a word) but says it is a guess (where another word was said there, it is always wrong) */
   if (M0[i] === 'unsure' && parts.length > facts) parts[facts] = S.maybe + parts[facts];   /* M0: a strict check does not make a guess a fact */
   const txt = (() => { const d = document.createElement('div'); d.innerHTML = parts.join('; '); return d.textContent; })(), key = i + '|' + txt;
   allNotes.push({i, w, text: txt}); if (HIDDEN.has(key)) return;
   lines.push(`<li data-key="${esc(key)}">${he(w)}: ${parts.join('; ')}.<button class="dk-x" type="button" title="${esc(S.dismiss)}" aria-label="${esc(S.dismiss)}">×</button></li>`); });
  /* (v6.7) the recording starts or stops in the middle of the singing (server: edges.take_edges, words.edge_guard): a word there that was not heard may simply
     not be in it. Said as the recording's trouble, with the remedy; the word itself is "couldn't hear", never "missing" */
  const cutAt = sd => !noSpeech && !cantHear && !lineWrong && TW.some((t, i) => t.cut === sd && M0[i] === 'unsure'), cutA = cutAt('start'), cutB = cutAt('end');
  $('edge').hidden = !(cutA || cutB); $('edge').textContent = cutA && cutB ? S.cutBoth : cutA ? S.cutStart : cutB ? S.cutEnd : '';
  const offW = W.filter((w, i) => marks[i] === 'off'), unsW = W.filter((w, i) => marks[i] === 'unsure' && !twin(i)), twW = W.filter((w, i) => twin(i) && why[i] !== 'swapped'), may = twW.length ? fmt(S.twinSay, {w: twW.map(he).join(', ')}) : '', say = $('say');
  /* "came through" counts the ticked words alone; a word with no consonant the ears can hold on to (הוא, יה) is neither ticked nor missed, and the page says so instead of passing it in silence */
  /* another line of the same text: it fits the sound better than this one and as well as any text could, and is itself heard. It names the line and changes no mark
     (on 776 right takes it never spoke; whoever sang the wrong line was told to come closer to the phone, and whoever sang a line's twin was praised) */
  const RV = j.take.rival, other = !noSpeech && RV && RV.line && j.take.gap != null && RV.gain >= .03 && j.take.gap - RV.gain <= .05 && RV.head >= .3 ? RV.line.split(' ').slice(0, 7).join(' ') + (RV.line.split(' ').length > 7 ? ' …' : '') : '';
  const nN = {n: marks.filter(m => m === 'ok').length, N: W.length}, tooSh = (f, t) => { const l = W.filter((w, i) => !marks[i] && f(i)); return l.length ? fmt(t, {sh: l.map(he).join(', ')}) : ''; }, short = tooSh(i => !vowOnly(i), S.short) + tooSh(vowOnly, S.shortV);
  /* a throat letter it is not sure of where the hazzan's is clearly from the throat: the rows below say so, so the headline does not say "as the hazzan sings it" */
  const thOpen = TW.some((t, i) => (t.throat || []).some(th => th.v === 'unsure' && (hzOf(i, th) || {}).v === 'throat'));
  const bt = !noSpeech && !cantHear && !lineWrong && !strictUnclear ? besideText(j, marks) : {out: '', odd: false};
  if (noSpeech) { say.className = 'dk-say warn'; say.textContent = S.noSpeech; }
  else if (lineWrong) { say.className = 'dk-say bad'; say.textContent = other ? S.wrongLineIs : S.wrongLine; }
  else if (cantHear) { say.className = 'dk-say warn'; say.textContent = other ? S.cantHearIs : S.cantHear; }
  else if (strictUnclear) { say.className = 'dk-say warn'; say.textContent = S.strictUnclear; }
  else if (!lines.length && !unsW.length && !offW.length && !may) { say.className = other ? 'dk-say warn' : nN.n ? 'dk-say ok' : 'dk-say dim'; say.innerHTML = esc(!nN.n ? '' : F && VCLEAN && !thOpen && !other && !bt.odd && !j.vowels_off && !HIDDEN.size && NOTES.l && NOTES.v ? S.allOkRef : S.allOk) + short; }   /* a note hidden, kinds of notes switched off, or his vowels compared only partly: the words came through, but nothing is said about the rest */
  else if (offW.length) { const missW = W.filter((w, i) => marks[i] === 'off' && why[i] !== 'swapped' && !twin(i)), swW = W.filter((w, i) => why[i] === 'swapped'); say.className = 'dk-say bad';
   say.innerHTML = (SON ? fmt(S.someOffStrict, Object.assign({off: offW.map(he).join(', ')}, nN)) : (missW.length ? fmt(RATED ? S.someGone : S.someOff, Object.assign({off: missW.map(he).join(', ')}, nN)) : fmt(S.someCame, nN)) + (swW.length ? fmt(S.outOfOrder, {sw: swW.map(he).join(', ')}) : '')) + (unsW.length ? fmt(S.dim, {uns: unsW.map(he).join(', ')}) : '') + '.' + (SON ? '' : may) + short; }
  else if (lines.length || may) { say.className = 'dk-say warn'; say.innerHTML = (unsW.length || may ? (lines.length ? fmt(S.fewOf, nN) : fmt(S.someCame, nN) + '.') + may + (unsW.length ? fmt(S.fewDim, {uns: unsW.map(he).join(', ')}) : '') : nN.n ? esc(S.few) : '') + short; }   /* "the words are there" only when no word is grey */
  else { say.className = 'dk-say dim'; say.innerHTML = fmt(2 * unsW.length > W.length && !cutA && !cutB ? S.dimMany : S.dimOnly, Object.assign({uns: unsW.map(he).join(', ')}, nN)) + short; }   /* (v6.1) nothing to fix that the checker knows of: the words it could not hear are its own trouble, said plainly and not as a fault */
  if (!F && j.ref_err && !/Tehillim/.test(j.ref_err) && !noSpeech && !cantHear && !lineWrong && !strictUnclear) say.append(S.noRef);
  if (j.ref_doubt && !noSpeech && !cantHear && !lineWrong && !strictUnclear) say.append(S.asideRef);   /* the server set his clip aside */
  if (other) say.insertAdjacentHTML('beforeend', fmt(S.other, {line: he(other)}));
  if (bt.out) say.insertAdjacentHTML('beforeend', bt.out); if (bt.odd && say.className === 'dk-say ok') say.className = 'dk-say warn';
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
  /* (v6.9) the one vowel hint of a sung line (server: sunghint.py): something to listen for on a ticked word, never a mark and not in the score. The hazzan's
     vowel is named as the page has it; the singer's by its family (within a family a sung vowel is not told apart well enough) */
  { const VH = j.vowel_hint && j.vowel_hint.hint, el = $('vhint'), SND = {A: 'ah', E: 'eh', I: 'ee', O: 'oh', U: 'oo'}, FAM = {'ah': 'ah', 'eh-ee': 'eh / ee', 'oh-oo': 'oh / oo'};
   const show = !!VH && HINT_ON && NOTES.v && !cantHear && !noSpeech && !lineWrong && VH.i < W.length && M0[VH.i] === 'ok' && SND[VH.page] && VH.fam && FAM[VH.fam[1]]; el.hidden = !show; el.innerHTML = '';
   if (show) { $('vlost').hidden = true; if (NOISY) $('noisy').textContent = S.noisyWords;   /* (a vowel WAS checked) */
    el.innerHTML = fmt(esc(S.vhint), {w: he(W[VH.i]), h: SND[VH.page], y: FAM[VH.fam[1]]}) + ' <button type="button">' + esc(S.vhintPlay) + '</button><small>' + esc(S.vhintSoft) + '</small>';
    el.querySelector('button').onclick = () => { const b = $('res').querySelector('[data-i="' + VH.i + '"]'); if (b) b.click(); }; } }
  /* drawn anew: the headline said "with a few things to hear" above an empty list. USED: the page stays where it is */
  $('notes').querySelectorAll('.dk-x').forEach(b => b.onclick = () => { const li = b.closest('li'); HIDDEN.add(li.dataset.key); const u = USED; USED = false; render(j); USED = u; if (!SHARED && TAKE && keeps()) $('share').hidden = false; });
  $('askBtn').hidden = !keeps() || !$('askForm').hidden;   /* (v6.5.2) keeps(): a server before v5 has no /review or /feedback, the Space's disk is temporary */
  const full = v => v == null ? null : 1;
  const SP = j.score_parts && j.score_parts.p ? Object.assign({}, j.score_parts, {p: Object.assign({}, j.score_parts.p, NOTES.l ? {} : {throat: full(j.score_parts.p.throat)}, NOTES.v ? {} : {vowels: full(j.score_parts.p.vowels), shva: full(j.score_parts.p.shva)})}) : j.score_parts;   /* a kind of note that is switched off costs no points (left out of the sum, it made the other mistakes weigh more) */
  const scM = ms => ms.map((m, i) => m === 'unsure' && TW[i].twin ? 'off' : m);   /* v7.2: a word that another one seems to have been said for is a word said wrong, not one that could not be heard (rule.score_marks) */
  const SC = scoreOf(SP, scM(marks)); if (SC && SON) SC.sure = scoreOf(SP, scM(M0)).sure;   /* strict turns grey words red, but it heard them no better */
  $('score').hidden = !SC; if (SC) $('score').textContent = fmt(S.scoreLine, {s: SC.score, sure: SC.sure});   /* none from a server before v5.1 */
  LAST = {ok: nN.n, n: marks.filter(m => m).length, marks: marks.slice(), notes: allNotes, score: SC ? SC.score : null};
  $('bothLine').hidden = !(REC && LINE && LINE.t0 != null && TAKE_URL); showHist();
  const rows = []; TW.forEach((t, i) => { if (mute(i) || cantHear || noSpeech || lineWrong) return; (t.throat || []).forEach(th => { const r = RW && RW[i] && (RW[i].throat || []).find(x => x.k === th.k); rows.push({w: W[i], c: th.c, you: th, him: r}); }); });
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
 $('bothLine').onclick = () => { if (!LINE || LINE.t0 == null) return; playBoth(fromOf(LINE), tillOf(LINE), 0, null); };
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
  catch (e) { $('shareP').textContent = S.shareFail + plainNet(e); }
  $('shareYes').disabled = false; };
 /* ----- v5: ask a hazzan (Qara'a): the take and a question, answered on the server's /hazzan page ----- */
 const qsLoad = () => { try { return JSON.parse(ls('dk.reviews') || '[]'); } catch (e) { return []; } };
 $('askBtn').onclick = () => { $('askForm').hidden = false; $('askBtn').hidden = true; $('askMsg').textContent = ''; $('askNote').focus(); };
 $('askCancel').onclick = () => { $('askForm').hidden = true; $('askBtn').hidden = false; };
 $('askSend').onclick = async () => { if (!TAKE || !LINE || !RESULT) return; const at = LINE, rec = TAKE.blob, same = () => !!TAKE && TAKE.blob === rec, asked = $('askNote').value, of = {api: API, words: LINE.text, th: !!(SRV && Array.isArray(SRV.caps) && SRV.caps.includes('review_token_header'))}; $('askSend').disabled = true;   /* of the line that was asked about: the singer may go on while it is sent. same: it is still this recording (stop() makes a new TAKE of it) */
  try { const r = await postMeta('/review', metaOf({note: asked.slice(0, 1000), contact: $('askContact').value.slice(0, 200), say: $('say').textContent})); const jj = await r.json(); if (!r.ok || jj.err) throw new Error(jj.err || r.status);
   const Q = qsLoad(); Q.unshift({id: jj.id, token: jj.token, t: Date.now(), ...of}); ls('dk.reviews', JSON.stringify(Q.slice(0, 20)));
   refreshQs(); if (gone()) return; const box = $('askNote'), v = box.value; if (same()) $('askMsg').textContent = S.askSent;
   if (LINE === at && v === asked && (asked || !TAKE || same())) { $('askForm').hidden = true; $('askBtn').hidden = false; box.value = ''; } else if (same() && asked && v.indexOf(asked) === 0) box.value = v.slice(asked.length).trim(); }   /* (what he wrote on meanwhile has not been sent) */
  catch (e) { const m = S.askFail + plainNet(e), tell = () => { if (gone()) return; if (RBUSY || WBUSY || VBUSY) setTimeout(tell, 300); else err(m + (asked ? ' · ' + asked : '')); };
   if (gone()) return; if (same()) $('askMsg').textContent = m; else tell(); }   /* he is at another line by now, or sings this one again: a new question is not touched, and what he wrote is not lost. Said when no recording runs: the message moves the page, and Stop with it */
  $('askSend').disabled = false; };
 async function refreshQs() { if (!$('qs')) return; const Q = qsLoad(); if (!Q.length) { $('qs').hidden = true; return; }
  /* (v6.5.2) th: its server read the token from a header ('review_token_header' in caps), so the page's every load does not write it into
     the access log; older servers only from the query. The recording's link still carries it (a link cannot send a header) */
  const got = await Promise.all(Q.map(async q => { try { const r = await fetch(q.api + '/review/' + q.id + (q.th ? '' : '?t=' + encodeURIComponent(q.token)), {cache: 'no-store', headers: q.th ? {'x-dk-token': q.token} : {}}); const j = await r.json(); if (r.status === 404 && j && j.err) return {q, gone: true}; if (!r.ok) throw new Error(String(r.status)); return {q, j}; } catch (e) { return {q, away: true}; } }));
  if (!$('qs')) return;   /* the site has emptied the element meanwhile */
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
 $('vcOpen').onclick = async () => { stopVc(); $('vcBusy').hidden = true; $('vcRec').disabled = false; const k = RK, w = WBUSY; if (!hasTh()) $('vcState').innerHTML = ' <span class="dk-spin"></span>';
  await loadLyrics(true); if (gone()) return; vcShow(); if (RBUSY && k !== RK || WBUSY && !w) return;   /* he went on and sings by now: the card pushed Stop off the screen */
  const t = LY && LY.s && LY.s.t23; if (!t || !t.ln || t.ln.length < 2) { err(S.vcNoText); return; }
  VCT = {words: t.l[0] + ' ' + t.l[1], nikud: t.ln[0] + ' ' + t.ln[1]}; $('vcText').innerHTML = esc(t.ln[0]) + '<br>' + esc(t.ln[1]); $('vcSay').textContent = ''; $('vcSay').className = 'dk-say'; $('vc').hidden = false; scrollTo('vc'); };
 $('vcClose').onclick = () => { stopVc(); $('vc').hidden = true; };   /* closed while recording: thrown away (it was recorded on, and sent); closed while the server listens: its answer is dropped */
 $('vcRec').onclick = async () => { if (VMR && VMR.state === 'recording') { VMR.stop(); return; } if (VBUSY) return; VBUSY = true; stopRec(); if (WBUSY) wholeReset(); if (!TAKE) resetTake(); hush(true); const k = ++VK; let st = null;
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
   if (k !== VK) { st.getTracks().forEach(x => x.stop()); VBUSY = false; return; }
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(x => !x || MediaRecorder.isTypeSupported(x)), ch = []; const mr = new MediaRecorder(st, mt ? {mimeType: mt} : undefined); VMR = mr; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { VBUSY = false; st.getTracks().forEach(x => x.stop()); clearInterval(VTK); $('vcRec').textContent = S.record; if (k === VK) vcCheck(new Blob(ch, {type: mr.mimeType || 'audio/mp4'})); };
   hush(true); micOn(); mr.start(250); VT0 = Date.now(); $('vcSay').textContent = ''; $('vcRec').textContent = S.stop + ' · 0.0 s';
   VTK = setInterval(() => { relabel($('vcRec'), S.stop + ' · ' + ((Date.now() - VT0) / 1000).toFixed(1) + ' s'); if (Date.now() - VT0 > 39500 && mr.state === 'recording') mr.stop(); }, 200); }
  catch (e) { VBUSY = false; if (st) st.getTracks().forEach(x => x.stop()); err(e.name === 'NotAllowedError' ? S.micNo : S.micErr + e.message); } };
 async function vcCheck(blob) { if (!VCT) return; const k = VK, mine = () => k === VK; $('vcBusy').hidden = false; busyText(S.vcBusy, 'vcBusy'); $('vcRec').disabled = true;
  try { let at; const post = () => fetch((at = API) + '/check?' + new URLSearchParams({words: VCT.words, nikud: VCT.nikud, job: 1}), {method: 'POST', body: blob, headers: {'content-type': blob.type || 'application/octet-stream'}});
   let r; try { r = await post(); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); r = await post(); }   /* as a line's check: the others are asked once */
   let j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || r.status);
   if (j.job) j = await waitJob(j.job, at, mine, 'vcBusy'); if (!mine()) return;   /* as a line's check: a lost poll or a few are borne */
   const hm = headMedian(j.take.words); const say = $('vcSay');
   if (hm == null || hm < .7) { say.className = 'dk-say warn'; say.textContent = S.vcUnclear; }
   else { const ok = new Set(['U>O', 'O>U', 'E>I', 'I>E']), pairs = new Set(); Object.keys(j.vowels_nikud || {}).forEach(i => (j.take.words[i] || {}).twin || j.vowels_nikud[i].forEach(d => { const p = d.ref + '>' + d.you; if (ok.has(p)) pairs.add(p); }));
    VC = {pairs: [...pairs], head: Math.round(hm * 100) / 100, t: Date.now()}; ls('dk.vc', JSON.stringify(VC)); vcShow();
    say.className = 'dk-say ok'; say.textContent = VC.pairs.length ? fmt(S.vcDone, {pairs: VC.pairs.map(p => (S.vcPair || {})[p] || p).join(', ')}) : S.vcNothing; } }
  catch (e) { if (!mine()) return; const m = plainErr(e); $('vcSay').className = 'dk-say bad'; $('vcSay').textContent = m === S.noNet || m === S.badAnswer ? S.vcAway : S.failed + m; }   /* this card keeps no recording */
  $('vcBusy').hidden = true; $('vcRec').disabled = false; }
 $('otherLine').onclick = () => { openStep('s2'); scrollTo('s2'); };
 /* ----- v7.1: the whole pizmon in one recording (server: /sing, sing.py). The words to sing from and a recorder of its own; then what was sung, line by line, in the order in which it was sung. A line that was not found is
    not spoken of: the singer may have left it out, or the ear lost it; a stretch where something was sung and no line was found is said as "I could not follow you here" ----- */
 const WMAX = 480; let WR = null, WBUSY = false, WTK = null, WBLOB = null, WLOCK = null, WN = 0, WD = null, WME = Math.random().toString(36).slice(2, 12);   /* WN: which asking is the last one; WD: how much of the answer the page shows; WME: its name for the server, kept over a reload: its new recording takes the place of the one before */
 const WK = 'dk.me' + (root._dkMe = root._dkMe || (window._dkMe = (window._dkMe || 0) + 1)); try { WME = sessionStorage.getItem(WK) || WME; sessionStorage.setItem(WK, WME); } catch (e) {}   /* one for each checker on the page, also when the site mounts it anew: with one name for two, each ended the other's check */
 const mmss = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
 const swBusy = t => { $('swBusy').hidden = !t; if (t) busyText(t, 'swBusy'); };
 function openWhole() { stopRec(); TAKE = null; LINE = null; RESULT = null; fold('s2', esc(S.whole)); $('s3').hidden = true; $('s4').hidden = true; wholeReset(); $('sw').hidden = false; scrollTo('sw'); }
 function wholeReset() { wholeLeave(); err(''); $('swSing').hidden = false; $('swText').innerHTML = LINES.map(l => `<p>${esc(l.text)}</p>`).join(''); $('swHint').textContent = fmt(S.swHint, {m: WMAX / 60}); $('swNote').textContent = canRec ? S.swNote : S.noMic; $('swRec').hidden = !canRec;
  $('swSay').hidden = true; $('swKey').hidden = true; $('swOut').innerHTML = ''; $('swAgain').hidden = $('swSend').hidden = true; $('swRec').disabled = false; $('swRec').textContent = WBUSY ? S.wait : S.record; swBusy(''); }
 /* another step was opened: a recording that is running is dropped, and an answer that is still on its way is not shown */
 function wholeLeave() { WN++; if (WR && WR.state === 'recording') { WR.drop = true; WR.stop(); } }
 $('whole').onclick = () => openWhole(); $('swLines').onclick = () => { openStep('s2'); scrollTo('s2'); }; $('swAgain').onclick = () => { wholeReset(); scrollTo('sw'); };
 $('swRec').onclick = async () => { if (WR && WR.state === 'recording') { stopAfter(WR); return; } if (WBUSY) return; WBUSY = true; const my = WN; hush(); let st = null, T = 0;
  $('swRec').textContent = S.wait; $('swNote').textContent = S.opening; err('');
  try { st = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}}); if (my !== WN) { WBUSY = false; st.getTracks().forEach(t => t.stop()); $('swRec').textContent = S.record; $('swNote').textContent = S.swNote; return; }
   const mt = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', ''].find(t => !t || MediaRecorder.isTypeSupported(t)), ch = []; const mr = new MediaRecorder(st, Object.assign({audioBitsPerSecond: 64000}, mt ? {mimeType: mt} : {})); WR = mr; $('swSend').hidden = true; mr.ondataavailable = e => { if (e.data.size) ch.push(e.data); };
   mr.onstop = () => { WBUSY = false; st.getTracks().forEach(t => t.stop()); clearInterval(WTK); if (WLOCK) { try { WLOCK.release(); } catch (e) {} WLOCK = null; } $('swRec').textContent = S.record; $('swNote').textContent = S.swNote; if (!mr.drop) wholeCheck(new Blob(ch, {type: mr.mimeType || 'audio/mp4'})); };
   try { if (navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { if (mr.state === 'recording') WLOCK = l; else l.release(); }).catch(() => {}); } catch (e) {}   /* the screen stays on while he sings from it */
   const go = () => { if (mr.on || mr.state !== 'recording') return; mr.on = true; T = Date.now(); $('swRec').textContent = S.stop + ' · 0:00'; $('swNote').textContent = S.swRec;
    WTK = setInterval(() => { const s = (Date.now() - T) / 1000; if (!mr.ending) relabel($('swRec'), S.stop + ' · ' + mmss(s)); if (s > WMAX - 1 && mr.state === 'recording') mr.stop(); }, 250); };
   hush(); mr.onstart = () => setTimeout(go, 120); mr.start(1000); setTimeout(go, 600); }
  catch (e) { WBUSY = false; if (st) st.getTracks().forEach(t => t.stop()); $('swRec').textContent = S.record; $('swNote').textContent = S.swNote; if (my === WN) err(e.name === 'NotAllowedError' ? S.micNo : S.micErr + e.message); } };
 $('swFile').onchange = e => { const f = e.target.files[0]; if (f) { wholeLeave(); wholeCheck(f); } e.target.value = ''; };
 $('swSend').onclick = () => { if (WBLOB) wholeCheck(WBLOB); };
 async function wholeCheck(blob) { const my = ++WN, mine = () => my === WN; WD = null; WBLOB = blob; $('swSend').hidden = $('swSay').hidden = true; TAKE = null; if (TAKE_URL) URL.revokeObjectURL(TAKE_URL); TAKE_URL = URL.createObjectURL(blob); err(''); swBusy(S.swSend); $('swRec').disabled = true; const pid = P.id;
  try { const q = new URLSearchParams({pid, me: WME}); if (REC) q.set('ref', REC); let at; const post = () => fetch((at = API) + '/sing?' + q, {method: 'POST', body: blob, headers: {'content-type': blob.type || 'application/octet-stream'}});
   let r; try { r = await post(); } catch (e) { if (APIS.length <= 1) throw e; SRV = await pickApi(); if (!canWhole()) throw new Error(S.wholeNo); r = await post(); }
   const j = await r.json(); if (!r.ok || j.err) throw new Error(j.err || ('server said ' + r.status)); if (!mine()) return;
   const out = await waitJob(j.job, at, mine, 'swBusy', p => wholeShow(p, false), 1200000); if (!mine()) return;
   wholeShow(out, true); if (typeof opts.onWhole === 'function') { try { opts.onWhole(out, {pid, rec: REC}); } catch (e) {} } }
  catch (e) { if (mine()) { const m = plainErr(e); err(S.failed + m); $('swSay').hidden = true; $('swAgain').hidden = $('swSing').hidden !== true; $('swSend').hidden = m === S.badFile || m === S.tooShort; } }   /* swSay: "Checking them one by one…" stood there for good. swSend: minutes of singing are not to be lost with a connection: they can be sent again */
  finally { if (mine()) { $('swRec').disabled = false; swBusy(''); } } }
 function wholeShow(j, done) { if (!done && WD === j.done) return; WD = j.done; const c = j.count || {lines: 0, words: 0, ok: 0, unsure: 0, off: 0}, say = $('swSay'), rows = j.lines.map((l, n) => ({t: l.from, l, n})).concat((j.lost || []).map(x => ({t: x.from, x}))).sort((a, b) => a.t - b.t);
  if (!$('swSing').hidden) { $('swSing').hidden = true; scrollTo('sw'); } say.hidden = false; $('swKey').hidden = !j.lines.length; $('swKey').textContent = S.swKey + (done ? '' : ' ' + S.swPale); $('swAgain').hidden = !done;
  if (!j.lines.length) { say.className = 'dk-say warn'; say.textContent = S.swNone; }
  else if (!done) { say.className = 'dk-say'; say.textContent = fmt(j.todo === 1 ? S.swFound1 : S.swFound, {n: j.todo}); }
  else if (!c.lines) { say.className = 'dk-say warn'; say.textContent = S.swNoCheck; $('swSend').hidden = false; }
  else { const sw = 2 * j.lines.reduce((a, l) => a + (l.kind === 'line' ? l.swapped.length : 0), 0), red = [[S.swOff, c.off - sw], [S.swOrder, sw]].filter(x => x[1] > 0).map(([t, n]) => fmt(t, {n})).join(' ');   /* two words that changed places were sung: not "missing" */
   say.className = 'dk-say' + (c.off || c.unsure || !c.words ? '' : ' ok'); say.innerHTML = esc(fmt(c.lines === 1 ? S.swDone1 : S.swDone, {ok: c.ok, N: c.words, n: c.lines})) + (red ? ` <span class="dk-wn bad">${esc(red)}</span>` : '') + (c.unsure ? ' ' + esc(fmt(S.swDim, {n: c.unsure})) : ''); }
  $('swOut').innerHTML = rows.map(({l, n, x}) => { if (x) return `<div class="dk-wl by"><div class="dk-wh"><span>${mmss(x.from)}</span><span>${esc(S.swLost)}</span><button class="dk-link" type="button" data-you="${x.from},${x.to}">${esc(S.swYou)}</button></div></div>`;
   const raw = l.words.every(w => w.m == null), wait = l.kind === 'line' && raw && !l.err && !done, him = l.words.map(w => w.him).filter(Boolean), nt = [], off = l.words.filter((w, i) => w.m === 'off' && !l.swapped.some(s => s === i || s + 1 === i));
   if (l.kind !== 'line') nt.push(['', esc(l.kind === 'begun' ? S.swBegun : S.swEnd)]); if (l.err) nt.push(['', esc(S.swErr)]); if (l.say) nt.push(['', esc(S.swBad)]); else if (l.part) nt.push(['', esc(l.part === 'end' ? S.swPartEnd : S.swPartStart)]); if (off.length) nt.push(['bad', fmt(esc(S.swMiss), {off: off.map(w => he(w.w)).join(', ')})]);
   l.swapped.forEach(s => nt.push(['bad', fmt(esc(S.swapped), {a: he(l.words[s].w), b: he(l.words[s + 1].w)})])); if (NOTES.l) l.words.forEach(w => (w.throat || []).forEach(ch => nt.push(['', he(w.w) + ': ' + esc(ch === 'ע' ? S.ayinAlef : S.hetPlain) + practice(ch)])));
   return `<div class="dk-wl${wait ? ' wait' : l.kind !== 'line' ? ' by' : ''}"><div class="dk-wh"><span>${esc(fmt(S.lineN, {k: l.k + 1}))} · ${mmss(l.from)}</span><button class="dk-link" type="button" data-you="${l.from},${l.to}">${esc(S.swYou)}</button>`
    + (him.length ? `<button class="dk-link" type="button" data-him="${him[0][0]},${him[him.length - 1][1]}">${esc(S.swHim)}</button>` : '') + (l.kind === 'line' ? `<button class="dk-link" type="button" data-one="${l.k}" aria-label="${esc(fmt(S.swOneL, {k: l.k + 1}))}">${esc(S.swOne)}</button>` : '') + '</div>'
    + `<p class="dk-ww" lang="he">${l.words.map((w, i) => `<button class="dk-wd ${w.m || (l.part && w.m == null ? 'not' : '')}" type="button" data-w="${n},${i}"${w.m === 'off' ? ` aria-label="${esc(w.w + ': ' + (l.swapped.some(s => s === i || s + 1 === i) ? S.labelSwapped : S.labelGone))}"` : w.m === 'unsure' ? ` aria-label="${esc(w.w + ': ' + S.labelDim)}"` : ''}>${esc(w.w)}</button>`).join(' ')}</p>`
    + nt.map(([k, h]) => `<p class="dk-wn ${k}">${h}</p>`).join('') + '</div>'; }).join('') + (done && (j.unheard || []).length ? `<p class="dk-hint">${esc(fmt(S.swUnheard, {list: j.unheard.map(k => k + 1).join(', ')}))}</p>` : '') + (done && j.of > j.followed ? `<p class="dk-hint">${esc(fmt(S.swPart, {n: j.of - j.followed}))}</p>` : '');
  const two = s => s.split(',').map(Number), one = b => $('swOut').querySelectorAll('.dk-wd').forEach(x => x.classList.toggle('sel', x === b));
  $('swOut').querySelectorAll('[data-you]').forEach(b => b.onclick = () => { const [a, z] = two(b.dataset.you); playYou(Math.max(0, a - .2), z + .3); });
  $('swOut').querySelectorAll('[data-him]').forEach(b => b.onclick = () => { const [a, z] = two(b.dataset.him); playHim(a - .15, z + .3); });
  $('swOut').querySelectorAll('[data-one]').forEach(b => b.onclick = () => pickLine(LINES[+b.dataset.one]));
  $('swOut').querySelectorAll('.dk-wd').forEach(b => b.onclick = () => { const [n, i] = two(b.dataset.w), w = j.lines[n].words[i], y = w.you ? [Math.max(0, w.you[0] - .15), w.you[1] + .15] : null, h = w.him ? [w.him[0] - .1, w.him[1] + .1] : null; one(b);
   if (h && y) playBoth(...h, ...y); else if (h) playHim(...h); else if (y) playYou(...y); }); }
 health();
 /* for a site that takes the checker off the page. If it is shown again nothing hangs: a finished take is still there and can be checked, and after a recording that was cut off Record is back.
    TAKE is a new object, so an answer on its way is no longer for it */
 const stop = root._dkStop = () => { quiet(); if (VOICE === quiet) VOICE = null; stopRec(); stopVc(); wholeLeave(); WANT = null; if (TAKE) TAKE = {...TAKE}; if (gone()) return; unsay(); if (!$('swBusy').hidden) { swBusy(''); $('swSay').hidden = true; $('swRec').disabled = $('swSend').hidden = false; $('swAgain').hidden = !$('swSing').hidden; } if (!TAKE) resetTake(); $('busy').hidden = true; $('check').disabled = false; $('vcBusy').hidden = true; $('vcRec').disabled = false; };
 /* open(id), for the site's own links: at once if its words are there. If not, it says so and opens the text by itself when they come: it looks every half second and asks every 4 s (every 30 s
    while the server has only its own Tehillim), for 5 minutes, or until the visitor goes on with something else (at USED, above). _asked: this server has no Tehillim, so it is not asked again */
 return {open: async id => { root.addEventListener('click', goesOn); const w = WANT = {open: id}, k = RK, th = isTh(id), nap = ms => new Promise(r => setTimeout(r, ms)), mine = () => !gone() && WANT === w, has = () => LY && (LY.s[id] || (th ? hasTh() || LY._asked : !LY._fallback)); $('hits').innerHTML = '';
   await Promise.race([loadLyrics(th), nap(4000)]); if (mine() && !has() && SAID !== S.downMsg) err(S.willOpen);
   for (let n = 1; n <= 600 && mine() && !has(); n++) { await nap(500); if (n % (LY && LY._fallback ? 60 : 8) === 0 && root.isConnected && mine()) loadLyrics(th); }   /* not awaited: a question lost on the way held the others up */
   if (!mine()) return; if (!has()) { WANT = null; if (SAID === S.willOpen) $('err').textContent = SAID = S.notLoaded; return; }   /* in vain. Not err(): the page must not move by itself */
   if (k !== RK && (RBUSY || TAKE)) { WANT = null; unsay(); return; }   /* he sings by now */
   const was = P; openP(id); P = P || was;   /* an id that is not there leaves the open text as it was */
  }, stop, get result() { return RESULT; }};
}
window.Dikduk = Object.assign(window.Dikduk || {}, {mount, strings: (window.Dikduk && window.Dikduk.strings) || {}, version: '7.2'});
function auto() { document.querySelectorAll('[data-dikduk]').forEach(el => { if (el.dataset.dkMounted) return; el.dataset.dkMounted = '1'; mount(el, {api: el.dataset.api, pz: el.dataset.pz, th: el.dataset.th, line: el.dataset.line, rec: el.dataset.rec, archive: el.dataset.archive, strict: el.dataset.strict, letters: el.dataset.letters, follow: el.dataset.follow, notes: el.dataset.notes, hint: el.dataset.hint, whole: el.dataset.whole}); }); }   // data-api may hold several servers, space-separated
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else auto();
})();
