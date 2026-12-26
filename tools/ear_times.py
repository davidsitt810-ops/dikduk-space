"""ear_times.json: where each line is sung in every recording the site has times for, as the sung ear finds it by itself (LAB_NOTES §68; eartimes.py gives it to the pages).

    python tools/ear_times.py <folder of the recordings> [--cache folder] [--out ear_times.json] [--site site_times.json] [--device mps] [--part 0/2] [--only 313,285]

The recordings: pizmonim.org's, by the names the site's lyrics.json has (one that is not there is passed over). --cache keeps what the ear wrote of each (a run that stops goes on where it was); --part: every second one, for two processes at
once (then once more without it, to write the file). The site's words and times: DK_LYRICS and DK_NIKUD, or the site's own.
--site: for the SITE, in the same pass, everything the ear found: {"v": 1, "s": {pid: {recording: {"m": the mark of the site's own string, "t": the site's format, every line each time it is sung (also in part), "w": for each of those lines
the beginning of each of its words, tenths of a second, null for a word that is not sung}}}}. Nothing reads it here; whether the site takes it is David's to say.

One place for each line he sings whole (linesync.places), where the ear is sure of it (BAR). A line that has a tap and no such place keeps its tap, unless the ear is sure that another line is sung there: then the line is left without a hazzan."""
import argparse, gzip, hashlib, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import numpy as np, linesync as LS, eartimes as ET, pznikud as PZ, sungear as SE
from nikud import parse_verse, clean_verse
def taps(t):
    """the site's string -> {line: (from, to)}, as its pages read it: a line's first event, to the next event"""
    e = [tuple(map(int, x.split(','))) for x in t.split(';') if x]; out = {}
    for i, (a, k) in enumerate(e):
        if k >= 0 and k not in out: out[k] = (a / 10, e[i + 1][0] / 10 if i + 1 < len(e) else a / 10 + 8)
    return out
BAR = 1.5   # nats a unit: over this the ear's place is not good enough to take a tap's (§68: in the recordings where only half of each line is sung, it stretches a line over three)
def join(R, dur, tap, L, W=None):
    """the ear's lines and the taps -> {line: (from, to)}, the lines that keep their taps, the lines that lose them, [[line, the tenths at which its words begin], ...] for the lines whose place is the ear's (W: the lines' words in their units). The ear's place, where it is sure; else the tap, unless the ear is sure of another line there; else none"""
    P = LS.places(R, dur, L, sure=BAR); out = {k: v[:2] for k, v in P.items()}; good = [(r['at'][0] * LS.SPF, (r['at'][1] + 1) * LS.SPF, L[r['k']]) for r in R if r['cost'] <= BAR]; kept = []; lost = []
    for k, (a, b) in tap.items():
        if k in out: continue
        if sum(max(0, min(b, y) - max(a, x)) for x, y, z in good if list(z) != list(L[k])) < .5 * (b - a): out[k] = (a, b); kept.append(k)   # (the line itself, sung there in part, is no other line)
        else: lost.append(k)
    return out, kept, lost, [[k, *(round(10 * w[0]) if w else None for w in LS.words(R[v[3]], W[k]))] for k, v in sorted(P.items())] if W else []
def string(out):
    """-> the site's format: a line's event, and -1 where it ends before the next begins. Two lines of the same words have one place: the second goes to the end of the string (the pages read an event and the one after it, in the string's own order)"""
    I = []; late = []; e = []
    for a, b, k in sorted((a, b, k) for k, (a, b) in out.items()): (late if I and a < I[-1][1] - .1 else I).append((a, b, k))
    for i, (a, b, k) in enumerate(I):
        e.append((round(10 * a), k))
        if i + 1 == len(I) or I[i + 1][0] - b > .15: e.append((round(10 * b), -1))
    for a, b, k in late: e += [(round(10 * a), k), (round(10 * b), -1)]
    return ';'.join(f'{t},{k}' for t, k in e)
if __name__ == '__main__':
    import autosync as AS
    A = argparse.ArgumentParser(); A.add_argument('folder'); A.add_argument('--cache'); A.add_argument('--out', default=os.path.join(os.path.dirname(HERE), 'ear_times.json')); A.add_argument('--device', default='cpu'); A.add_argument('--half', action='store_true'); A.add_argument('--part'); A.add_argument('--only'); A.add_argument('--site'); a = A.parse_args(); t0 = time.time()
    un = lambda b: json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b); S = un(AS.fetch(os.environ.get('DK_LYRICS') or AS.SITE + 'lyrics.json'))['s']; N = PZ.Lines(AS.fetch(os.environ.get('DK_NIKUD') or AS.SITE + 'nikud.json')); ear = None; O = {}; H = {}; import torch; s2i = {q: i for i, q in enumerate(torch.load(os.path.join(os.path.dirname(HERE), 'sung_ear.pt'), map_location='cpu', weights_only=False)['sym'])}; c = dict.fromkeys(('recordings', 'not here', 'lines tapped', 'lines now', 'new', 'keep their tap', 'left out'), 0)
    J = sorted((p, f) for p, s in S.items() if not p.startswith('t') and N.s.get(p) for f in (s.get('t') or {}) if not a.only or p in a.only.split(','))
    if a.part: i, n = map(int, a.part.split('/')); J = J[i::n]
    for n, (p, f) in enumerate(J, 1):
        q = os.path.join(a.cache, hashlib.sha1(f.encode()).hexdigest() + '.npz') if a.cache else None; w = os.path.join(a.folder, f)
        if q and os.path.exists(q): lp = np.load(q)['lp'].astype(np.float32)
        elif os.path.exists(w):
            if ear is None: ear = SE.Alone(device=a.device, half=a.half)
            lp = LS.hear(ear, AS.sound(w))
            if q: os.makedirs(a.cache, exist_ok=True); np.savez(q + '.part.npz', lp=lp.astype(np.float16)); os.replace(q + '.part.npz', q)
        else: c['not here'] += 1; continue
        L = [N.line(p, k) for k in range(len(N.s[p]))]; V = [SE.units_of(parse_verse(clean_verse(s)), s2i) if s else ([], []) for s in L]; U = [y for y, _ in V]; R = LS.track(lp, U, [w for _, w in V]); tap = taps(S[p]['t'][f]); out, kept, lost, him = join(R, len(lp) * LS.SPF, tap, U, [w for _, w in V])
        if a.site: q = AS.laid(R, V, len(lp) * LS.SPF); H.setdefault(p, {})[f] = {'m': ET.mark(S[p]['t'][f]), 't': q['t'], 'w': [[round(10 * z[0]) if z else None for z in l['words']] for l in q['lines'] if l['sure']]}
        O.setdefault(p, {})[f] = [ET.mark(S[p]['t'][f]), string(out), him]; c['recordings'] += 1; c['lines tapped'] += len(tap); c['lines now'] += len(out); c['new'] += len(out.keys() - tap.keys()); c['keep their tap'] += len(kept); c['left out'] += len(lost)
        if n % 50 == 0: print(f'  {n}/{len(J)} [{int(time.time() - t0)} s]', flush=True)
    if a.part: print('heard; now once without --part, to write the file', c)
    else: json.dump({'v': 1, 'made': 'tools/ear_times.py', 's': O}, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print(c, '->', a.out, os.path.getsize(a.out) // 1024, 'KB')
    if a.site and not a.part: json.dump({'v': 1, 'made': 'tools/ear_times.py --site', 's': H}, open(a.site, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print('for the site:', sum(len(z['w']) for R in H.values() for z in R.values()), 'lines ->', a.site, os.path.getsize(a.site) // 1024, 'KB')
