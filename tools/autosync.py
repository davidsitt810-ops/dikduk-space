"""The lines of a whole recording, and every word in them, timed with nobody tapping (linesync.py, by the sung ear alone).

    python tools/autosync.py <recording> --pid 285                 a pizmon of the site: its words from the site's lyrics.json and nikud.json (DK_LYRICS, DK_NIKUD: other copies, a URL or a file)
    python tools/autosync.py <recording> --text lines.txt          any other song: a text file, one POINTED line a row (an empty row: a line that is not sung)
      --out times.json     where to (default: beside the recording, <recording>.times.json)        --device mps | cuda | cpu        --lead 0.1     how long before its first sound a line lights up

The recording: any sound file ffmpeg reads. The answer:
  {"t": "38,0;141,1;...": the site's own format — tenths of a second, line; -1: nobody sings a line,
   "lines": [{"k": line, "from": seconds, "to": seconds, "cost": nats a unit over the ear's own writing, "sure": true | false, "whole": true | false, "words": [[from, to] or null, ...]}, ...],
   "left": [lines of the words that were not found]}
("whole": false: only a part of the line is sung there, its beginning or its end — half a line sung again, a refrain left out; the words that are not sung have null.)
A line that the ear is not sure of (linesync.sure) is in "lines" with "sure": false and not in "t". About a sixth to a third of the recording's length on one processor core, and 1.6 GB of memory (--half: 1.25, the same answers).

Measured (LAB_NOTES §66) on 99 whole recordings the ear had never heard, with Whisper as the judge: 96 in 100 of the lines it stands behind are where it says (the site's own taps: 89), and it leaves out 4 in 100 of the lines that are sung."""
import argparse, json, os, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np, linesync as LS, sungear as SE, pznikud as PZ
from nikud import parse_verse, clean_verse
SITE = 'https://thepizmonim.com/app/'   # (v7.2) the live site, as app.py; the preview had fallen behind

def sound(path, sr=16000):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(sr), '-f', 's16le', 'pipe:1'], capture_output=True)
    if r.returncode or not r.stdout: raise SystemExit('ffmpeg cannot read it: ' + r.stderr.decode('utf-8', 'replace')[:200])
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768
def fetch(where):
    if os.path.exists(where): return open(where, 'rb').read()
    return urllib.request.urlopen(urllib.request.Request(where, headers={'User-Agent': 'dikduk autosync'}), timeout=60).read()
def site_lines(pid, raw=False):
    """a pizmon's lines as the ear is asked for them: the site's pointed copy, mended (pznikud.py); raw: as the site writes them"""
    P = PZ.Lines(fetch(os.environ.get('DK_NIKUD') or SITE + 'nikud.json')); n = len(P.s.get(str(pid)) or [])
    if not n: raise SystemExit(f'no pizmon {pid} in nikud.json')
    return [(P.s[str(pid)][k] or '') if raw else P.line(pid, k) for k in range(n)]
def times(ear, x, lines, lead=.1):
    """x: the recording; lines: pointed lines ('' or None: none) -> the answer above"""
    pv = [parse_verse(clean_verse(s)) if s else [] for s in lines]; U = [ear.units(p) if p else ([], []) for p in pv]; lp = LS.hear(ear, x)
    return laid(LS.track(lp, [y for y, _ in U], [w for _, w in U]), U, len(x) / 16000, lead)
def laid(R, U, dur, lead=.1):
    """linesync.track's lines, the lines' (units, words), the recording's length -> the answer above"""
    L = []; ev = []
    for r in R:
        w = LS.words(r, U[r['k']][1]); have = [q for q in w if q]
        if have: L.append({'k': r['k'], 'from': have[0][0], 'to': have[-1][1], 'cost': r['cost'], 'sure': LS.sure(r), 'whole': r['whole'], 'words': w})
    good = [q for q in L if q['sure']]
    for i, q in enumerate(good):
        ev.append((max(0, round(10 * (q['from'] - lead))), q['k'])); nx = good[i + 1]['from'] if i + 1 < len(good) else dur
        if nx - q['to'] > 2.5 or i + 1 == len(good): ev.append((round(10 * (q['to'] + .5)), -1))   # nobody sings a line now
    return {'t': ';'.join(f'{t},{k}' for t, k in ev), 'lines': L, 'left': [k for k, (y, _) in enumerate(U) if y and k not in {q['k'] for q in good}]}
if __name__ == '__main__':
    A = argparse.ArgumentParser(); A.add_argument('recording'); A.add_argument('--pid'); A.add_argument('--text'); A.add_argument('--out'); A.add_argument('--device', default='cpu'); A.add_argument('--half', action='store_true'); A.add_argument('--lead', type=float, default=.1); a = A.parse_args()
    if bool(a.pid) == bool(a.text): raise SystemExit('one of --pid and --text')
    lines = site_lines(a.pid) if a.pid else [PZ.mend(s.strip()) for s in open(a.text, encoding='utf-8').read().splitlines()]; x = sound(a.recording); ear = SE.Alone(device=a.device, half=a.half); t0 = time.time(); o = times(ear, x, lines, a.lead)
    p = a.out or a.recording + '.times.json'; json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); g = [q for q in o['lines'] if q['sure']]
    print(f"{len(x) / 16000:.0f} s of sound in {time.time() - t0:.0f} s: {len(g)} lines found ({len(o['lines']) - len(g)} more not sure), {len(o['left'])} of the {sum(bool(s) for s in lines)} lines of the words never sung, or not found: {o['left'][:12]}\n{o['t'][:200]}\n-> {p}")
