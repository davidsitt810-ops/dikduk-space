"""Says which ears the server runs without and whether Whisper is loaded. update.sh calls it at its end; it can be run alone:

    ~/dikduk/venv/bin/python ~/dikduk/app/mac/ears.py [seconds to watch: 90] [the server: http://127.0.0.1:7860]

Whisper is the ear for sung lines (wh.py). It loads beside the server's start, and its first load fetches the
model, 1 GB. On this Mac that fetch broke once at 84 MB (Dec 9) and nothing said so: v6.4 ran a day without it.
The server now tries again by itself (wh.load, v6.5.1); this watches /health for a while and says what it sees in
one line. (v7.2) Before that it says whether the other ears and the graphics chip are there: the server starts and
answers without any of them, and only its log said so. It only reads; it changes nothing.
Standard library only."""
import json, sys, time, urllib.request

AGAIN = 'to restart the server (the fetch goes on where it stopped):  git -C ~/dikduk/app pull --ff-only; bash ~/dikduk/app/mac/update.sh'
LOOK = 'look again with:  ~/dikduk/venv/bin/python ~/dikduk/app/mac/ears.py'


def read(url, timeout=5):
    with urllib.request.urlopen(url.rstrip('/') + '/health', timeout=timeout) as r: return json.load(r)


def say(h):
    """a /health answer -> (state, line); state: 'loaded' | 'off' | 'trying' | 'failed' | 'none' (a server before v6.4)"""
    w = ((h or {}).get('ears') or {}).get('whisper')
    if not isinstance(w, dict): return 'none', 'Whisper: this server has no Whisper ear (a version before 6.4)'
    if w.get('size'): return 'loaded', f"Whisper: loaded ({w['size']})"
    why = str(w.get('why') or 'loading')
    if why == 'off': return 'off', 'Whisper: switched off (DK_WHISPER=off)'
    if why == 'loading': return 'trying', 'Whisper: loading'
    if w.get('again'): return 'trying', f"Whisper: try {w.get('tries')} failed ({why[:120]}); the server is trying again by itself"
    if 'tries' in w: return 'failed', f"Whisper: NOT loaded after {w.get('tries')} tries ({why[:160]})"
    return 'failed', f'Whisper: NOT loaded ({why[:160]})'      # 6.4 and 6.5: one try, then nothing


def whole(h):
    """(v7.2) a /health answer -> a line: every ear is there and on the graphics chip, or what the server runs without; None
       when it does not say (a field that a server does not have is not a fault)"""
    e = (h or {}).get('ears') or {}; out = [t for k, t in (
        ('letter_head', 'the letter ear (letter_head.pt): words and letters are judged with one ear less'),
        ('vowel_head', 'the vowel ear (full_head.pt): no vowel is checked'),
        ('classifier_v2', 'the second throat ear (throat_models_v2.json): one ear less for the throat letters'),
        ('student', "the ear for the students' own voices (student.py): each is heard as everybody is")) if e.get(k) is False]
    dev = (h or {}).get('device')
    if dev not in (None, 'mps'): out.append(f'the graphics chip (it is on the {dev}): a check takes 8-14 s, not half a second')
    if out: return 'It runs WITHOUT ' + '; WITHOUT '.join(out) + "\n  why:  grep -nE 'no letter head|no vowel head|no v2 classifiers|no student ears|GPU refused|^device' ~/dikduk/logs/server.log | tail -5"
    return 'Ears: the letter, vowel and throat ears are there, on the graphics chip' if 'letter_head' in e and dev else None


def hint(h):
    """(v6.6) a /health answer -> a line about the one vowel hint of sung lines (sunghint.py), or None for a server before v6.6"""
    s = (h or {}).get('sung_hint')
    if not isinstance(s, dict): return None
    if s.get('on'): return f"Vowel hint (sung lines): ready, for {'every sung check' if s.get('for') == 'all' else 'the checks that ask for it'} (ears {s.get('ears')})"
    return f"Vowel hint (sung lines): not loaded ({str(s.get('why') or 'no reason given')[:160]})"


def singing(h):
    """(v6.8, v7.0) a /health answer -> a line about the ear that was taught on singing (sungear.py) and the hazzan's line times it made (ear_times.json), or None for a server before v6.8"""
    e = (h or {}).get('ears') or {}
    if 'sung_ear' not in e: return None
    t = (h.get('ear_times') or {}).get('recordings'); times = '' if t is None else f"; the hazzan's line times: {t} recordings" if t else "; the hazzan's line times: the site's own (ear_times.json was not read)"
    if isinstance(e['sung_ear'], str): return 'Ear for singing: ready' + times
    why = (e['sung_ear'] or {}).get('why'); return ('Ear for singing: switched off (DK_SUNG_EAR=off)' if why == 'off' else f"Ear for singing: NOT loaded ({str(why or 'no reason given')[:160]})") + times


def watch(url, seconds=90.0, every=5.0, read=read, sleep=time.sleep, clock=time.monotonic, out=print):
    """look until the ear is loaded, off or failed, or `seconds` have passed; the last (state, line)"""
    t0 = clock(); state, line, last = 'down', 'Whisper: the server does not answer', None
    while True:
        try: state, line = say(read(url))
        except Exception as e: state, line = 'down', f'Whisper: the server does not answer ({type(e).__name__})'
        if state in ('loaded', 'off', 'failed', 'none'): break
        if line != last: out(line + ' ...', flush=True); last = line
        if clock() - t0 >= seconds: break
        sleep(every)
    return state, line


def main(argv):
    seconds = float(argv[1]) if len(argv) > 1 else 90.0; url = argv[2] if len(argv) > 2 else 'http://127.0.0.1:7860'; w = None
    try:
        w = whole(read(url))
        if w: print(w, flush=True)
    except Exception: pass
    state, line = watch(url, seconds)
    print(line)
    try:
        h = read(url)
        for x in (singing(h), hint(h)):
            if x: print(x)
    except Exception: pass
    if state == 'trying': print(f'  the first load fetches 1 GB and can take a while; the server keeps at it by itself. {LOOK}')
    elif state == 'failed': print(f'  {AGAIN}')
    elif state == 'down': print(f'  {LOOK}')
    return 0 if state in ('loaded', 'off') and not (w or '').startswith('It runs WITHOUT') else 1


if __name__ == '__main__': sys.exit(main(sys.argv))
