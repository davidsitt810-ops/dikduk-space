"""The ear's own line times (eartimes.py, linesync.places, tools/ear_times.py): the file that is shipped, and how it is put in place of the site's taps. No models.

    python -B tools/t_eartimes.py"""
import copy, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import eartimes as ET, linesync as LS, ear_times as T
bad = 0
def need(ok, *what):
    global bad
    print(('ok    ' if ok else 'WRONG ') + ' '.join(map(str, what))); bad += not ok
# 1. put(): only where the site's string is still the one the ear's was made beside
A, B = '10,0;50,1;90,-1', '20,0;60,1;90,-1'; D = {'v': 1, 's': {'7': {'l': ['א', 'ב'], 'b': 'a.mp3', 't': {'a.mp3': A, 'b.mp3': A}}, '8': {'l': ['ג'], 't': {'c.mp3': A}}, '9': {'l': ['ד']}, 't1': {'l': ['ה'], 't': {'t.mp3': A}}}}; keep = copy.deepcopy(D)
E = {('7', 'a.mp3'): (ET.mark(A), B, [[0, 21, 34], [1, 61, None, 75]]), ('7', 'b.mp3'): (ET.mark('something else'), B, [[0, 21]]), ('8', 'c.mp3'): (ET.mark(A), '', []), ('9', 'd.mp3'): (ET.mark(A), B, []), ('10', 'e.mp3'): (ET.mark(A), B, [])}; G, n = ET.put(D, E)
need(n == 1 and G['s']['7']['t'] == {'a.mp3': B, 'b.mp3': A}, 'the ear\'s times where the site\'s are still the ones they were held beside; the site\'s where somebody has mended them')
need(D == keep and G['s']['8'] is D['s']['8'] and G['s']['9'] is D['s']['9'] and G['s']['t1'] is D['s']['t1'] and G['v'] == 1, 'what came from the site is not touched; an empty string, a pizmon with no times, one the site no longer has: nothing')
need(ET.him(D, E) == {('a.mp3', 20): [21, 34], ('a.mp3', 60): [61, None, 75]} and ET.him({}, E) == {} and ET.him({'s': {'7': None}}, E) == {}, 'when his words begin: by the recording and the tenth his line begins at, only where the times are the ear\'s', ET.him(D, E))
need(ET.put({}, E)[1] == 0 and ET.put({'s': {'7': None, '8': {'t': 'x'}}}, E)[1] == 0, 'a file that is not what it should be: nothing, and no error')
# 2. places(): one place a line
R = lambda k, a, b, c: {'k': k, 'at': (int(a * 50), int(b * 50) - 1), 'cost': c}; L = [[1, 2, 3], [4, 5], [6, 7, 8], [4, 5], [9]]
P = LS.places([R(0, 1, 4, .9), R(1, 5, 7, .5), R(0, 8, 11, .8), R(1, 11.4, 13, .1), R(2, 20, 24, 3.5), R(0, 24.2, 27, .85)], 40.0, L); near = lambda x, y: abs(x - y) < .021
need(set(P) == {0, 1, 3}, 'a line the ear is not sure of has no place; one that is not sung has none; the same words written twice have one', sorted(P))
need(near(P[0][0], .85) and near(P[0][1], 4.85), 'the first of the places that are as good', P[0]); need(near(P[1][0], 11.25) and near(P[1][1], 15.5) and P[3] == P[1], 'the surest place; it ends 2.5 seconds after its last letter when nothing follows', P[1])
P = LS.places([R(0, .05, 4, 0), R(1, 4.02, 6, 0)], 6.1, L); need(P[0][0] == 0.0 and P[0][1] >= 4.1 - .021 and near(P[1][1], 6.1), 'never before the beginning, after the end, or shorter than its own letters', P)
long = {**R(0, 1, 14, .1), 'u': [(50, 60), (70, 80), (600, 699)]}; again = {**R(0, 20, 24, .9), 'u': [(1000, 1010), (1050, 1060), (1190, 1199)]}
need(near(LS.places([long, again], 40.0, L)[0][0], 19.85) and LS.places([long], 40.0, L) == {}, 'a line that he breaks off for ten seconds is not the one to hear, however sure the ear is')
# 3. what the taps are worth where the ear found no such line
O, kept, lost, _ = T.join([R(0, 1, 4, 0), R(2, 10, 14, 0)], 40.0, {0: (3.0, 5.0), 1: (5.0, 8.0), 4: (10.5, 14.0)}, L); need(kept == [1] and lost == [4] and O[1] == (5.0, 8.0) and near(O[0][0], .85), 'a tap in a place where the ear heard nothing it knows stays; one where he sings another line goes', O, kept, lost)
half = {'k': 1, 'at': (250, 340), 'cost': .4, 'whole': False}; O, kept, lost, _ = T.join([half], 40.0, {1: (5.0, 7.0), 2: (5.2, 6.8)}, L); need(kept == [1] and lost == [2], 'the ear hears only a part of the line at its tap: the tap stays; another line\'s tap there goes', kept, lost)
# 4. the string: what the pages read of it is what was meant
s = T.string({0: (1.0, 4.0), 1: (4.05, 7.0), 2: (9.0, 12.0), 3: (4.05, 7.0)}); need(s == '10,0;40,1;70,-1;90,2;120,-1;40,3;70,-1', 'the site\'s own format, and the second of two lines with one place at its end', s)
need(T.taps(s) == {0: (1.0, 4.0), 1: (4.0, 7.0), 2: (9.0, 12.0), 3: (4.0, 7.0)}, 'read back as the pages read it')
# 5. the file that is shipped
F = json.load(open(os.path.join(ROOT, 'ear_times.json'), encoding='utf-8')); E = ET.load(os.path.join(ROOT, 'ear_times.json')); n = len(E); w = wrong = 0; short = []
need(F.get('v') == 1 and n > 400, 'ear_times.json:', n, 'recordings')
hw = off = 0
for (p, r), (m, t, H) in E.items():
    ok = re.fullmatch('[0-9a-f]{8}', m) and re.fullmatch(r'(\d+,-?\d+)(;\d+,-?\d+)*', t) and t.endswith(',-1'); W = T.taps(t) if ok else {}; ev = [x.split(',')[1] for x in t.split(';')]; ok = ok and len(W) == sum(k != '-1' for k in ev) and all(b > a for a, b in W.values()); wrong += not ok; w += len(W); short += [(p, r, k) for k, (a, b) in W.items() if b - a < .6]
    for k, *q in H: q = [x for x in q if x is not None]; hw += len(q); off += not (k in W and q and q == sorted(q) and 10 * W[k][0] - 1 <= q[0] and q[-1] <= 10 * W[k][1] + 1)
need(not wrong, 'every string of it is the site\'s format, each line once, each with a beginning before its end:', w, 'lines'); need(len(short) <= .002 * w, 'hardly a line under .6 of a second:', len(short), short[:3])
need(hw > 30000 and off == 0, 'the words of a line begin one after another, inside the line:', hw, 'words;', off, 'lines where they do not')
print('ALL GOOD' if not bad else f'{bad} WRONG'); sys.exit(bool(bad))
