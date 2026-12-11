"""Says whether the server's Whisper ear is loaded. update.sh calls it after a restart; it can be run alone:

    ~/dikduk/venv/bin/python ~/dikduk/app/mac/ears.py [seconds to watch: 90] [the server: http://127.0.0.1:7860]
    python3 mac/ears.py --missing < health.json      (the watch's alert: one line per ear that should be there and is not)

Whisper is the ear for sung lines (wh.py). It loads beside the server's start, and its first load fetches the
model, 1 GB. On this Mac that fetch broke once at 84 MB (Dec 9) and nothing said so: v6.4 ran a day without it.
The server now tries again by itself (wh.load, v6.5.1); this watches /health for a while and says what it sees in
one line. It only reads; it changes nothing. Standard library only."""
import json, sys, time, urllib.request

AGAIN = 'run  bash ~/dikduk/app/mac/update.sh  again: it restarts the server, and the fetch goes on where it stopped'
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


WAIT_S = 45 * 60    # an ear is called missing when it is not loaded this long after the checker's start (Whisper
                    # loads beside the start, and its first load fetches 1 GB with as many tries as it needs)
NEED = (('letter_head', 'The letter head (the consonants)'), ('vowel_head', 'The vowel head (the vowel notes)'),
        ('classifier_v2', 'The throat-letter classifier (ע and ח)'), ('student', 'The students\' own ears'))

def missing(h):
    """a /health answer -> the ears that should be there and are not, one line each ([] when all is well, and for a
       checker that started less than WAIT_S ago or does not report its ears). The watch workflow's alert reads this."""
    e = (h or {}).get('ears'); up = float((h or {}).get('uptime_s') or 0)
    if not isinstance(e, dict) or up < WAIT_S: return []
    mins = int(up // 60); since = f'{mins // 60} h {mins % 60} min' if mins >= 120 else f'{mins} min'
    out = [f'{name} is not loaded, {since} after the checker started.' for key, name in NEED if e.get(key) is False]
    state, line = say(h)
    if state in ('failed', 'trying'):
        w = e.get('whisper') or {}; why = str(w.get('why') or 'loading')[:200]
        out.append(f'Whisper (the ear for sung lines) is not loaded, {since} after the checker started: {why}. Sung lines are being rated without it.')
    return out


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
    if len(argv) > 1 and argv[1] == '--missing':
        try: h = json.load(sys.stdin)
        except ValueError as e: print(f'not a /health answer: {e}', file=sys.stderr); return 3
        for line in missing(h): print(line)
        return 0
    seconds = float(argv[1]) if len(argv) > 1 else 90.0; url = argv[2] if len(argv) > 2 else 'http://127.0.0.1:7860'
    state, line = watch(url, seconds)
    print(line)
    if state == 'trying': print(f'  the first load fetches 1 GB and can take a while; the server keeps at it by itself. {LOOK}')
    elif state == 'failed': print(f'  {AGAIN}')
    elif state == 'down': print(f'  {LOOK}')
    return 0 if state in ('loaded', 'off') else 1


if __name__ == '__main__': sys.exit(main(sys.argv))
