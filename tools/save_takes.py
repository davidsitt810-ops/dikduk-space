"""Saves what the booth recorded on a server before that server is emptied (v7.2): every take with its label, its marks and its sound,
and what was measured of the throat drill (no address gives the drill's sound). A Space without storage loses them at each
restart, rebuild or changed setting, and /drill/export, which the guide named, is only the drill.
    python tools/save_takes.py <address> <the server's DK_KEY, or - : it asks for it> [folder: takes_<today>]
    e.g. python tools/save_takes.py https://davidsitt-pizmonim-dikduk.hf.space -
Only reads from the server; standard library only. It says how many it saved, and ends with an error (exit 1) when a take
could not be saved whole, when the key was refused or when the server did not answer: then do NOT restart it yet."""
import getpass, json, os, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request

# behind the Mac's content filter, which signs every secure connection anew, python trusts none of them without the list that
# mac/install.sh wrote down: the server is told of it in ~/dikduk/env, a tool started by hand is not
TRUST = ssl.create_default_context()
try: TRUST.load_verify_locations(os.path.expanduser('~/dikduk/ca.pem'))
except OSError: pass   # (no such Mac, or nothing in it)


def get(base, path, key):
    with urllib.request.urlopen(f'{base}{urllib.parse.quote(path)}?key={urllib.parse.quote(key)}', timeout=120, context=TRUST) as r: return r.read(), r.headers


def why(e): return f'{e.code} {e.read()[:200].decode("utf-8", "replace")}' if isinstance(e, urllib.error.HTTPError) else f'{type(e).__name__}: {e}'


def save(out, tid, name, data):
    """into the folder, whatever the take's id says"""
    p = os.path.join(out, *[re.sub(r'^\.+|[\\:*?"<>|\0]', '_', s) or '_' for s in tid.split('/')]) + name; os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f: f.write(data)


def main(argv):
    if len(argv) < 3: print(__doc__); return 2
    base, key = argv[1].rstrip('/'), argv[2]; out = argv[3] if len(argv) > 3 else time.strftime('takes_%Y%m%d'); lost = []
    if key == '-':   # (typed in the command it stays in the Terminal's history)
        try: key = getpass.getpass("The server's DK_KEY (nothing shows while you type): ").strip()
        except (EOFError, KeyboardInterrupt): key = ''
        if not key: print('\nNOTHING saved: no key was typed (this has to run in a Terminal window, where one can be)'); return 1
    try: L = json.loads(get(base, '/takes', key)[0])
    except Exception as e: print(f'NOTHING saved. The list of takes could not be had: {why(e)}'); return 1
    for t in L['items']:
        tid = str(t.get('id'))
        try:
            save(out, tid, '.json', get(base, '/takes/full/' + tid, key)[0])
            a, h = get(base, '/takes/audio/' + tid, key)
            if not a: raise ValueError('its sound is empty')
            save(out, tid, os.path.splitext(h.get_filename() or '')[1] or '.audio', a)
        except Exception as e: lost.append(tid); print('NOT saved:', tid, '-', why(e))
    try:   # (under a name of its own: saved again after a rebuild, an empty list took the place of the only copy)
        D = get(base, '/drill/export', key)[0]; n = len(json.loads(D))
        if n: save(out, time.strftime('drill_%Y%m%d_%H%M%S'), '.json', D)
    except Exception as e: lost.append('the drill'); n = 0; print('NOT saved: the drill -', why(e))
    print(f"{len(L['items']) - len([x for x in lost if x != 'the drill'])} of {len(L['items'])} takes with their sound, {n} drill recordings{' without theirs (it has no address)' if n else ''} -> {os.path.abspath(out)}")
    if lost: print('Do not restart the server yet: what is named above is only there.')
    return 1 if lost else 0


if __name__ == '__main__': sys.exit(main(sys.argv))
