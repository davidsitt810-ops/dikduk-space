"""Where each line of a pizmon is sung in the archive's recordings, as the sung ear found it by itself (v7.0; LAB_NOTES §68).

The site's line times are taps. The checker cuts the hazzan's line by them: what the student hears when he taps "hear the hazzan", and what he is held against. In one line of ten the line was not where its tap says, and
one line in ten that the hazzan sings had no tap. ear_times.json (made by tools/ear_times.py with linesync.py) holds, for each recording, one place for each line he sings, and beside it the mark of the site's own string.

put() gives them out in the site's own format, in place of the site's string, and only while that string is still the one they were held beside: times that somebody mends on the site are the site's. Nothing of the site is changed."""
import hashlib, json

def mark(t): return hashlib.sha1(t.encode('utf-8')).hexdigest()[:8]

def load(path):
    """{"v": 1, "s": {pid: {recording: [mark, "tenths of a second,line;..."]}}} -> {(pid, recording): (mark, string)}"""
    with open(path, encoding='utf-8') as f: E = json.load(f)
    return {(str(p), r): (v[0], v[1]) for p, R in E['s'].items() for r, v in R.items()}

def put(data, E):
    """data: the site's lyrics.json; E: load()'s -> (the same with the ear's times in it, how many recordings have them). What came from the site is not touched."""
    S = dict(data.get('s') or {}); n = 0
    for pid in {p for p, _ in E}:
        s = S.get(pid); t = s.get('t') if isinstance(s, dict) else None
        if not isinstance(t, dict): continue
        new = {r: E[(pid, r)][1] for r, old in t.items() if (pid, r) in E and isinstance(old, str) and E[(pid, r)][1] and mark(old) == E[(pid, r)][0]}
        if new: S[pid] = {**s, 't': {**t, **new}}; n += len(new)
    return {**data, 's': S}, n
