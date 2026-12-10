"""build.py <findings.json (sync_scan.py report)> <lyrics.json> <template.html> <out.html> <when>: the page of the scan's findings for David's ear —
   "another line" and "too short" (the line not heard by one ear alone is left out: weak). The data goes in as JSON; every < is written \\u003c."""
import sys, json, hashlib
J = json.load(open(sys.argv[1], encoding='utf-8')); LY = json.load(open(sys.argv[2], encoding='utf-8'))['s']; F = []
for x in J['findings']:
    if x['kind'] not in ('other', 'short'): continue
    L = LY[x['pid']]['l']
    F.append({'i': hashlib.sha1(f"{x['pid']}|{x['f']}|{x['e']}".encode()).hexdigest()[:12], 'p': x['pid'], 't': (L[0] if L else '').strip(), 'f': x['f'], 'm': int(bool(x['main'])), 'c': int(bool(x['main'] and x['first'])),
              'k': x['k'], 'a': x['t0'], 'b': x['t1'], 'kind': 'o' if x['kind'] == 'other' else 's', 'sure': int(bool(x['sure'])), 'like': x.get('like'), 'line': (x.get('line') or '').strip(), 'll': (x.get('like_line') or '').strip()})
# "Start here": ten of the sure findings among the checker's clips, one a recording, drawn at random (a fixed seed) — a sample that grades
# the scan's "sure", for a reader who does not know where to begin
import random
pool = [x for x in F if x['kind'] == 'o' and x['sure'] and x['c']]; random.Random(20261209).shuffle(pool); seen = set(); n = 0
for x in pool:
    if (x['p'], x['f']) in seen or n >= 10: continue
    seen.add((x['p'], x['f'])); x['s'] = 1; n += 1
F.sort(key=lambda x: 0 if x.get('s') else 1)   # (stable: the ten first, the rest in the report's order)
D = {'when': sys.argv[5], 'n': {'rec': J['recordings'], 'heard': J['heard'], 'other': sum(x['kind'] == 'o' for x in F), 'sure': sum(x['kind'] == 'o' and x['sure'] for x in F), 'short': sum(x['kind'] == 's' for x in F), 'key': J['checker_lines'], 'key_bad': J['checker_bad']}, 'f': F}
html = open(sys.argv[3], encoding='utf-8').read().replace('/*DATA*/', json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))
open(sys.argv[4], 'w', encoding='utf-8').write(html); print(f"{len(F)} findings on the page ({D['n']['other']} another line, {D['n']['short']} too short), {len(html) // 1024} KB")
