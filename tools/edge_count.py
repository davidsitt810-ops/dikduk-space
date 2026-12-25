"""How many of the recordings this server has kept begin or end in the middle of the singing? (v6.7) Only counts are printed:
no names, no words, no sound leaves the computer. Reads the takes, the notes sent with a yes and the questions to a hazzan.

    ~/dikduk/venv/bin/python ~/dikduk/app/tools/edge_count.py [the server's data folder: ~/dikduk/cache]"""
import os, sys, subprocess, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import edges as ED
D = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else '~/dikduk/cache'); EXT = ('.wav', '.m4a', '.mp4', '.webm', '.ogg', '.flac', '.mp3', '.aac', '.caf')
os.environ['PATH'] = '/opt/homebrew/bin:/usr/local/bin:' + os.environ.get('PATH', '')
def sound(p):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-t', '60', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, timeout=120)
    return np.frombuffer(r.stdout, dtype=np.float32)
for kind in ('takes', 'feedback', 'reviews'):
    F = [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(D, kind)) for f in fs if f.lower().endswith(EXT)]; C = collections.Counter(); L, T = [], []
    for p in F:
        try: e = ED.take_edges(sound(p), 16000)
        except Exception: C['not readable'] += 1; continue
        if e is None: C['too short or silent'] += 1; continue
        C[{'start': 'cut at the start', 'end': 'cut at the end', 'both': 'cut at both ends', None: 'whole'}[e['hot']]] += 1; L.append(e['lead']); T.append(e['tail'])
    q = lambda v: ' '.join(f'{x:.2f}' for x in np.percentile(v, [10, 25, 50, 75, 90])) if v else '-'
    print(f'{kind}: {len(F)} recordings {dict(C)} | seconds of quiet before the singing, percentiles 10 25 50 75 90: {q(L)} | after it: {q(T)}')
