"""The recordings that nobody tapped (more_times.py), with no model: a made-up site, a made-up folder, and an ear that writes what the test tells it to.

    python -B tools/t_more_times.py"""
import contextlib, fcntl, hashlib, io, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import numpy as np, eartimes as ET, linesync as LS, more_times as M, pznikud as PZ, sungear as SE
from nikud import parse_verse, clean_verse
bad = 0
def need(ok, *what):
    global bad
    print(('ok    ' if ok else 'WRONG ') + ' '.join(map(str, what))[:400]); bad += not ok

# the labels
for label, file, k in (('G. Shrem', '110 Shrem.mp3', 'pizmon'), ('I CABASSO QEDUSHA', 'x.mp3', 'prayer'), ('Y Nahari- Qedusha', 'x.mp3', 'prayer'), ('Kedusha', 'x.mp3', 'prayer'), ('I. Cabasso- Qaddish', 'x.mp3', 'prayer'), ('Moshe Dwek - Rau Banim', 'x.mp3', 'prayer'),
                       ('Moshe Dwek - SA , BY , EH', 'x.mp3', 'prayer'), ("G. Shrem - Shav'at Aniyim", 'x.mp3', 'prayer'), ('Shabetai Laniado- HM', 'x.mp3', 'prayer'), ('I. Cabasso: Hashem Melekh', 'x.mp3', 'prayer'), ('Isaac J Cabasso', 'melekh ram.mp3', 'pizmon'), ('Beth Torah Baqashot', 'x.mp3', 'pizmon'),
                       ('Arabic: Howa Habibi', 'x.mp3', 'arabic'), ('Turkish', 'x.mp3', 'arabic'), ('Umm', 'https://archive.org/x.mp3', 'arabic'), ('Semah Sayegh', 'x.mp3', 'pizmon'), ('', 'x.mp3', 'pizmon')):
    need(M.kind(label, file) == k, 'the label', repr(label), 'says', M.kind(label, file))

# a made-up site: three pizmonim of real pointed lines (Tehillim's, which the repository has), one of a single line, and a chapter of Tehillim (which is not a pizmon)
T = json.load(open(os.path.join(os.path.dirname(HERE), 'lyrics_tehillim.json'), encoding='utf-8'))['s']; take = lambda n, a, b: (T[f't{n}']['l'][a:b], T[f't{n}']['ln'][a:b]); W = {'10': take(23, 0, 6), '9.5': take(13, 0, 5), '120': take(117, 0, 1), 't1': take(1, 0, 2)}
B = take(100, 0, 5); BARE = [l.replace('־', ' ').replace('יהוה', 'יי') for l in B[0]]   # and one whose words come without vowels (Tehillim 100)
sym = sorted({u.get('was', u['c']) for _, ln in [*W.values(), B] for l in ln for _, _, us in parse_verse(clean_verse(l)) for u in us} | {' '}); sym = ['_'] + sym + ['x', 'y']; s2i = {c: i for i, c in enumerate(sym)}; rng = np.random.default_rng(3)
def units(pid, L=None): L = L or W[pid][1]; N = PZ.Lines(json.dumps({'s': {pid: L}}).encode()); return [SE.units_of(parse_verse(clean_verse(N.line(pid, k))), s2i) for k in range(len(L))]
def writing(parts):
    """what the ear writes of a recording: each part a line's units, or a number: so many letters of nobody's"""
    F = [0] * 40
    for p in parts:
        for c in (rng.integers(1, len(sym), p) if isinstance(p, int) else p): F += [int(c)] * 2 + [0] * int(rng.integers(3, 7))
        F += [0] * 40
    lp = np.full((len(F), len(sym)), np.log(.1 / (len(sym) - 1)), np.float32); lp[np.arange(len(F)), F] = np.log(.9); return lp
U = {p: units(p) for p in W} | {'8': units('8', B[1])}; line = lambda p, k: U[p][k][0]
SOUND = {'ten all.mp3': [line('10', k) for k in range(6)], 'ten part.mp3': [line('10', 0), line('10', 1), line('10', 2), 150], 'ten qaddish.mp3': [line('9.5', k) for k in range(5)], 'nine.mp3': [line('9.5', k) for k in (0, 1, 2, 1, 2, 3, 4)], 'one line.mp3': [line('120', 0), line('120', 0)], 'one other.mp3': [150], 'quiet.mp3': [3], 'known.mp3': [line('10', k) for k in (0, 1, 2, 3)],
         'eight.mp3': [line('8', k) for k in (0, 1, 2, 1, 2, 3, 4)], 'eight other.mp3': [150]}
PAPER = {k: writing(v) for k, v in SOUND.items()}

n = M.judge(PAPER['ten all.mp3'], LS.track(PAPER['ten all.mp3'], [y for y, _ in U['10']], [w for _, w in U['10']]), U['10']); need(n[0] == 'taken' and n[1:4] == (6, 6, 6) and n[4] > .95, 'its own words, all of them', n)
e = {'t': '10,0;30,1;50,-1', 'w': [[10, None], [31]]}; V = [([], [(0, 1), (2, 3)]), ([], [(0, 1)])]; need(M.odd(e, V) is None, 'an entry as it should be')
for what, x in (('it ends inside a line', {'t': '10,0;30,1', 'w': e['w']}), ('it begins with none', {'t': '5,-1;10,0;30,1;50,-1', 'w': e['w']}), ('its times stand still', {'t': '10,0;10,1;50,-1', 'w': e['w']}), ('a line that is not there', {'t': '10,0;30,2;50,-1', 'w': e['w']}), ('a word too many', {'t': e['t'], 'w': [[10, None], [31, 33]]}),
                ('a word before its line', {'t': e['t'], 'w': [[9, None], [31]]}), ('a line with no word', {'t': e['t'], 'w': [[None, None], [31]]}), ('the words of one line only', {'t': e['t'], 'w': [[10, None]]}), ('nothing', {'t': '', 'w': []})): need(M.odd(x, V), 'an entry that', repr(what), '->', M.odd(x, V))
u5 = [[1, 2], [3, 4], [5, 6], [7, 8], [5, 6]]; r = lambda k, a, b, whole=False, cost=.5: {'k': k, 'at': (50 * a, 50 * b), 'whole': whole, 'cost': cost, 'u': [(50 * a, 50 * a), (50 * b, 50 * b)]}; left = lambda *R: [q['k'] for q in M.beside(R, [(y, [(0, 1), (1, 2)]) for y in u5])]   # (seconds; the third and the fifth line have the same words)
need(left(r(1, 10, 12)) == [] and left(r(1, 10, 12, True)) == [1], 'a piece of a line that stands alone is left out, a whole line is not')
need(left(r(0, 5, 9, True), r(1, 10, 12)) == [0, 1] and left(r(1, 10, 12), r(2, 13, 19, True)) == [1, 2] and left(r(1, 10, 14, True), r(1, 15, 17)) == [1, 1], 'a piece after the line before it, before the line after it, or after itself, is not alone')
need(left(r(0, 5, 9, True), r(1, 30, 32)) == [0] and left(r(3, 5, 9, True), r(1, 10, 12)) == [3] and left(r(0, 5, 9, True, 3.5), r(1, 10, 12)) == [], 'it is when that line is 21 s away, when it is another one, and when the ear is not sure of it')
need(left(r(4, 5, 9, True), r(3, 10, 12)) == [4, 3] and left(r(2, 5, 9, True), r(1, 10, 12)) == [2], 'the fifth line and then the fourth: its words are the third one\'s too, so the fourth comes after them')
need(left(r(1, 5, 9, True), r(0, 9.5, 11, True), r(2, 12, 14)) == [1, 0, 2] and left(r(1, 5, 9, True), r(0, 20, 22, True), r(2, 25, 27)) == [1, 0], 'with the refrain sung between them, the line before it still counts, and not when it is 16 s away')
need([q['k'] for q in M.beside([r(0, 5, 9, True), r(2, 10, 12)], [([1, 2], [(0, 1), (1, 2)]), ([], []), ([5, 6], [(0, 1), (1, 2)])])] == [0, 2], 'an empty line in the words is no line between two')
long = [([1, 2, 3, 4, 5, 6], [(j, j + 1) for j in range(6)])]; joined = lambda *gone, cost=2.0: [{'k': 0, 'at': (0, 500), 'whole': True, 'cost': cost, 'u': [None if j in gone else (90 * j, 90 * j) for j in range(6)]}]
need([len(M.beside(joined(*g), long)) for g in ((), (2, 3), (2, 3, 4))] == [1, 1, 0] and not M.beside(joined(1, 2, 3, 4, cost=1.0), long) and len(M.beside(joined(1, 2, 3, cost=1.0) + [{**joined()[0], 'at': (600, 1100)}], long)) == 2 and len(M.beside(joined(1, 2, 3) + [{**joined()[0], 'at': (600, 1100)}], long)) == 1, 'a line whose beginning and end were joined with three words missing is a piece: alone it is left out, and beside another one it has to be as sure as a piece')
need(M.copies([0, 1, 2, 3, 2], u5) == [0, 1, 2, 3, 4], 'the refrain that is written out again at the end lights there, and not at the top')
need(M.copies([0, 1, 2, 0, 1, 2, 3], u5) == [0, 1, 2, 0, 1, 2, 3] and M.copies([2, 3], u5) == [2, 3] and M.copies([], u5) == [], 'where he goes on from the first one, it is the first one')
need(M.copies([5, 6, 0], [[1], [2], [3], [4], [1], [5], [6], [7], [1]]) == [5, 6, 8], 'of two copies as far away, the one that comes')
need(M.copies([3, 0, 1], [[1], [2], [3], [4], [1]]) == [3, 0, 1], 'where two ways are as good (the refrain written out short after a stanza, and sung whole), the one that the walk took')
need(M.early({'t': '10,0;300,1;500,2;900,-1', 'w': [[10, 200, 210, 220], [300, 320, 330], [500, None, 640, 700, 760]]}) == [(0, 10, 200)] and M.early({'t': '', 'w': []}) == [], 'a first word 19 s before the second is one to listen to; one 14 s before it, where the words come every 6 s, is not')
need(M.again('10,0;30,1;50,-1', '12,0;34,1;60,-1') == (1, 2), 'one of two lines where it was'); need(sorted(['603', '34.9', 'x1', '110', '9'], key=M.number) == ['9', '34.9', '110', '603', 'x1'], 'the pizmonim in their order')

need(left(r(1, 10, 12, True, 2.5)) == [] and left(r(0, 5, 9, True), r(1, 10, 12, True, 2.5)) == [0, 1] and left(r(1, 10, 12, True, 2.0)) == [1], 'a line that is heard badly is left out where it stands alone')
need(M.clear(joined(2, 3, cost=1.5)[0], long) and not M.clear(joined(1, 2, 3, cost=1.5)[0], long), 'two joined pieces have to be as clear as a piece')
R6 = LS.track(PAPER['ten all.mp3'], [y for y, _ in U['10']], [w for _, w in U['10']]); hazy = lambda n: M.judge(PAPER['ten all.mp3'], [{**q, 'cost': .5 if i < n else 2.5} for i, q in enumerate(R6)], U['10'])
need([hazy(n)[0] for n in (6, 2, 1, 0)] == ['taken', 'taken', 'other words', 'other words'] and hazy(2)[1:4] == (6, 2, 6), 'six lines that explain everything: two of them have to be clear', hazy(1))
q = PAPER['ten part.mp3']; Rp = LS.track(q, [y for y, _ in U['10']], [w for _, w in U['10']]); need([M.judge(q, [{**x, 'cost': .5 if i < n else 2.5} for i, x in enumerate(Rp)], U['10'])[0] for n in (3, 2)] == ['in part', 'other words'], 'and three where they are only a part of it')

# a paragraph for a line: four of them, about 200 letters each; the third is sung
def paragraph(*K): y, W = [], []; [(W.extend((a + len(y), b + len(y)) for a, b in U[p][k][1]), y.extend([*U[p][k][0], s2i[' ']])) for p, k in K]; return y[:-1], W
V4 = [paragraph(*K) for K in ([('10', k) for k in range(4)], [('9.5', k) for k in range(5)], [('10', 4), ('10', 5), ('120', 0)], [('8', k) for k in range(5)])]; lp = writing([V4[2][0]]); one = lambda R: [(r['k'], r['whole']) for r in R]
need(one(M.follow(lp, V4)) == [(2, True)] and one(LS.track(lp, [y for y, _ in V4], [w for _, w in V4])) != [(2, True)], 'lines as long as a paragraph: the one that is sung is found, and not pieces of all of them', [len(y) for y, _ in V4], one(LS.track(lp, [y for y, _ in V4], [w for _, w in V4]))[:4])
# words without vowels: the strong letters
z = M.bare('אֲשֶׁר לך ייִ הוא'); let = lambda y: ''.join(' ' if c == 1 else M.STRONG[c - 2] for c in y); need(let(z[0]) == 'סר לכ דנ ' and z[1] == [(0, 2), (3, 5), (6, 8), (9, 9)], 'the strong letters of a line: a shin as samekh, a final kaf as kaf, the Name as it is read, and none in the last word', let(z[0]), z[1])
need(M.bare('יה רם') == ([], []) and M.bare('סוכה') == ([], []) and M.bare('יה רמה לי')[0], 'a line with two of them is not looked for, one with three is')
q = np.exp(M.thin(np.log(np.array([[.5, .2, .1, .1, .1], [.1, .1, .6, .1, .1]])), ['_', 'א', 'ש', ' ', 'ס'])); need(q.shape[1] == 2 + len(M.STRONG) and abs(q[0, 0] - .7) < 1e-5 and abs(q[1, 2 + M.STRONG.index('ס')] - .7) < 1e-5 and abs(q[0, 1] - .1) < 1e-5, 'the ear\'s writing for them: an alef is as good as nothing, shin and samekh are one')
need([M.named(w) for w in ('יי', 'ליי', 'ומיי', 'יהוה', 'חיי', 'עניי')] == ['אדני', 'לאדני', 'ומאדני', 'אדני', 'חיי', 'עניי'], 'the Name as it is said, with a letter before it too, and no other word that ends so')
# the sounds that are no strong letters: which word are they?
def show(t, W, gap=None, lo=0, hi=10000): n = t.split(); return [x and ' '.join(n[x[0] // 10 - 1:x[1] // 10]) for x in M.spell([(10 * i, 10 * i + 2, ' ' if c == '_' else c) for i, c in enumerate(n, 1)], W, gap, lo, hi)]
for what, t, W_, gap, y in (('two such words, the he of the second one not heard', '_ ו A י E ה I _ U', ['', 'ויהי', 'הוא', ''], None, [None, 'ו A י E ה I', 'U', None]), ('the vav before the space is the word before', 'ו A _ A י A', ['וה', 'וי'], None, ['ו', 'י']),
                            ('of two he the one after the space begins the next word', 'ה A _ ה A', ['', 'יה', 'ה'], None, [None, 'ה', 'ה']), ('a vav that is said as a vowel', 'E _ U', ['', 'ו'], None, [None, 'U']), ('of two vowels the one after the space is the alef', '_ A E', ['', 'א'], None, [None, 'A']), ('a hum after the last word is not its alef', 'ה U _ A A', ['', 'הוא', ''], 2, [None, 'ה U', None]), ('nothing is written', '', ['', 'הוא', ''], None, [None] * 3)):
    need(show(t, W_, gap) == y, what, show(t, W_, gap))
need(show('A', ['', 'א'], 1, 0, 1000) == [None, None] and show('A', ['', 'א'], 1, 0, 100) == [None, 'A'] and show('A', ['א', ''], 1, -200, 1000) == [None, None], 'a hum 20 s before a line is not its first alef, one 2 s before it may be')
FULL = ['_', ' '] + list('אבגדהוזחטיכלמנסעפצקרשתAEIOU')
def wrote(*parts):
    """a writing from signs ('_' a space), eight frames each, and numbers: so many frames with nothing -> (log-probs, the frame at which each part begins)"""
    F = []; at = []
    for p in parts: at.append(len(F)); F += [0] * p if isinstance(p, int) else [i for c in p for i in (FULL.index(' ' if c == '_' else c), *[0] * 7)]
    lp = np.full((len(F), len(FULL)), np.log(.1 / (len(FULL) - 1)), np.float32); lp[np.arange(len(F)), F] = np.log(.9); return lp, at
lp, at = wrote(20, 'כOל_הAנAשAמA_תAהAלEל', 'יAה_הAלAלU_נA_לIשמO', 100, 'כI_מEלEכ_גAדOל', '_הU', 60, 'A', 900, 'הU_חAסדO_לAעOלAמ', 60, 'שIרU_לO_שIר_חAדAש', 100)
L5 = ['כל הנשמה תהלל', 'יה הללו נא לשמו', 'כי מלך גדול הוא', 'הוא חסדו לעולם', 'שירו לו שיר חדש']; t, R, V, T_ = M.loose(lp, FULL, L5); e = M.entry(R, V, len(lp) * LS.SPF, T_); on = lambda f: round(10 * (f * LS.SPF - .1))
need(M.judge(t, R, V)[:4] == ('taken', 5, 5, 5) and M.odd(e, V) is None and all(None not in w for w in e['w']), 'five lines without vowels, four words of them without a strong letter: every word has its place', e['w'])
c = [tuple(map(int, x.split(','))) for x in e['t'].split(';')]; need([x for x, k in c if k >= 0] == [on(at[i]) for i in (1, 2, 4, 9, 11)], 'a line that begins with such a word begins at its own first sound: right after the line before it with no space between, and after an interlude with a hum in it', c, [on(f) for f in at])
need((round(10 * ((at[5] + 16 + 1) * LS.SPF + .5)), -1) in c and e['w'][2][-1] == round(10 * (at[5] + 8) * LS.SPF), 'a line that ends with one stays until it has been sung, and not until the hum', c, e['w'][2])
lp, _ = wrote(20, 'כOל_הAנAשAמA_תAהAלEל', 60, 'כI_מEלEכ_לAנU', 60, 'שIרU_לO_שIר_חAדAש', 60, 'שIרU_לO_שIר', 200); L6 = [L5[0], 'כי מלך הוא לנו', 'שירו לו שיר הוא חדש']; t, R, V, T_ = M.loose(lp, FULL, L6); e = M.entry(R, V, len(lp) * LS.SPF, T_); w = e['w']
need(len(w) == 4 and w[1][1] < w[1][2] < w[1][3] and w[2][2] < w[2][3] < w[2][4] and w[3][3:] == [None, None], 'where the ear wrote nothing for such a word, it stands between the two that it was sung with; after the last word of a piece it was not sung', w)
need(M.begins(lp, FULL, [], V, T_) == [] and M.loose(lp[:3], FULL, L5)[1] == [], 'nothing found')

with tempfile.TemporaryDirectory() as d:
    os.makedirs(d + '/tools'); os.makedirs(d + '/rec'); open(d + '/sung_ear.pt', 'wb').write(b'an ear'); M.HERE = d + '/tools'
    ent = lambda p, f: M.entry(LS.track(PAPER[f], [y for y, _ in U[p]], [w for _, w in U[p]]), U[p], len(PAPER[f]) * LS.SPF); tap = '20,0;60,1;100,2;150,3;200,-1'
    S = {'10': {'l': W['10'][0], 't': {'known.mp3': tap}}, '9.5': {'l': W['9.5'][0]}, '120': {'l': W['120'][0]}, 't1': {'l': W['t1'][0]}, '7': {'l': ['בלי ניקוד']}}
    D = {'p': [{'i': '10', 'r': [[1, 'Reader', 'known.mp3'], [2, 'Reader', 'ten all.mp3'], [3, 'Reader - Qaddish', 'ten qaddish.mp3'], [3, 'Another - Qaddish', 'ten qaddish.mp3'], [4, 'Reader - Nishmat', 'ten part.mp3'], [5, 'Arabic', 'ten song.mp3'], [6, 'Reader', 'broken.mp3'], [7, 'Reader', 'hidden.mp3'], [8, 'Reader', 'not here.mp3']]},
                {'i': 9.5, 'r': [[9, 'Reader', 'nine.mp3'], [10, None, 'quiet.mp3']]}, {'i': '120', 'r': [[11, 'Reader', 'one line.mp3'], [12, 'Reader', 'one other.mp3']]}, {'i': 't1', 'r': [[13, 'Reader', 'ten all.mp3']]}, {'i': '7', 'r': [[14, 'Reader', 'nine.mp3']]}, {'i': '8', 'r': [[16, 'Reader', 'eight.mp3'], [17, 'Reader', 'eight other.mp3']]}], 'hid': [['10', 7, 'Reader', 'hidden.mp3', 'damaged']]}
    def site(N=None):
        for name, x in (('lyrics', {'s': S}), ('nikud', {'s': N or {p: W[p][1] for p in W}}), ('data', D)):
            with open(f'{d}/{name}.json', 'w', encoding='utf-8') as f: json.dump(x, f, ensure_ascii=False)
            os.environ['DK_' + {'lyrics': 'LYRICS', 'nikud': 'NIKUD', 'data': 'DATA'}[name]] = f'{d}/{name}.json'
    def known(t):
        with open(d + '/tools/site_times.json', 'w', encoding='utf-8') as f: json.dump({'v': 1, 's': {'10': {'known.mp3': {**t, 'm': ET.mark(tap)}}}}, f)
    site(); known(ent('10', 'known.mp3')); asked = []; mended = False; broken = set(); AWAKE = {}
    for f in [*SOUND, 'broken.mp3', 'hidden.mp3', 'ten song.mp3']: open(f'{d}/rec/{f}' + ('.opus' if f in ('nine.mp3', 'known.mp3') else ''), 'w').close()
    def hear(path, lp=None):
        f = os.path.basename(path).replace('.opus', ''); asked.append(f if lp is None else 'again ' + f)
        if lp is not None:
            if isinstance(AWAKE.get(f), Exception): raise AWAKE[f]
            return AWAKE.get(f, lp)
        if f == 'broken.mp3' and not mended or f in broken: raise SystemExit(f'ffmpeg cannot read it: Error opening input file {path}.')   # (as autosync.sound says it)
        return PAPER[f]
    def run(*more):
        asked.clear(); say = io.StringIO(); out = None
        with contextlib.redirect_stdout(say):
            try: out = M.main([d + '/rec', '--out', d + '/more.json', *more], sym=sym, hear=hear)
            except SystemExit as x: print('STOPPED', x)
        return out, say.getvalue()
    os.makedirs(d + '/mac'); open(d + '/mac/Boee Berinah.mp3.opus', 'w').close(); open(d + '/mac/pe\u0301.mp3', 'w').close(); isfile = os.path.isfile; os.path.isfile = lambda q: os.path.basename(q).lower() in {f.lower() for f in os.listdir(os.path.dirname(q))}; where = M.places(d + '/mac')
    need(where('Boee Berinah.mp3') == d + '/mac/Boee Berinah.mp3.opus' and where('boee berinah.mp3') is None and where('p\u00e9.mp3') and where('x.mp3') is None, 'on a disk that does not tell capitals from small letters, a recording is still its own name and no other', where('boee berinah.mp3')); os.path.isfile = isfile
    J = M.work(S, PZ.Lines(json.dumps({'s': {p: W[p][1] for p in W}}).encode()), D); need([j[:2] for j in J] == [('9.5', 'nine.mp3'), ('9.5', 'quiet.mp3'), ('10', 'broken.mp3'), ('10', 'not here.mp3'), ('10', 'ten all.mp3'), ('120', 'one line.mp3'), ('120', 'one other.mp3'), ('10', 'ten part.mp3'), ('10', 'ten qaddish.mp3'), ('10', 'ten song.mp3')], 'the work: the pizmonim, then the prayers, then the rest; none that has times, is hidden, or has no pointed words', J)
    O, say = run(); O2 = json.load(open(d + '/more.json', encoding='utf-8')); of = {(p, r): v for p, R in O2['of'].items() for r, v in R.items()}; what = {k: v[0].split(':')[0] for k, v in of.items()}
    need('1 recordings that have times already, heard again: 1 taken, 4 of 4 lines where they were; with the words of another pizmon 0 taken' in say, 'first a recording that is known', say.split('\n')[1])
    need(what == {('10', 'ten all.mp3'): 'taken', ('10', 'ten part.mp3'): 'in part', ('10', 'ten qaddish.mp3'): 'other words', ('10', 'broken.mp3'): 'not read', ('9.5', 'nine.mp3'): 'taken', ('9.5', 'quiet.mp3'): 'nothing heard', ('120', 'one line.mp3'): 'taken', ('120', 'one other.mp3'): 'other words'}, 'what is made of each', what)
    need(O2['of']['10']['broken.mp3'][0] == 'not read: ffmpeg cannot read it: Error opening input file broken.mp3.' and d not in open(d + '/more.json', encoding='utf-8').read() + open(d + '/more.tsv', encoding='utf-8').read(), 'the files are shown to others: no folder of this computer is named in them', O2['of']['10']['broken.mp3'])
    need(sorted((p, r) for p, R in O2['s'].items() for r in R) == [('10', 'ten all.mp3'), ('10', 'ten part.mp3'), ('120', 'one line.mp3'), ('9.5', 'nine.mp3')], 'only those that sing the words have times')
    need(all(M.odd(e, U[p]) is None and e['m'] is None for p, R in O2['s'].items() for e in R.values()) and [int(x.split(',')[1]) for x in O2['s']['9.5']['nine.mp3']['t'].split(';') if not x.endswith('-1')] == [0, 1, 2, 1, 2, 3, 4], 'in the format of the sites, a stanza sung again too', O2['s']['9.5']['nine.mp3']['t'])
    last = O2['s']['10']['ten part.mp3']['t'].split(';'); need(len(O2['s']['10']['ten part.mp3']['w']) == 3 and int(last[-1].split(',')[0]) < 6 * len(PAPER['ten part.mp3']) / 50, 'where he goes on with other words no line is lit', last)
    t = open(d + '/more.tsv', encoding='utf-8').read().split('\n'); need(len(t) == 1 + 8 + 1 and all(x.count('\t') == t[0].count('\t') for x in t[:-1]) and t[1].startswith('9.5\t'), 'the list for people', t[1]); O2['s']['9.5']['nine.mp3']['w'][0] = [7, 700, 710, 720]; M.write(d + '/look.json', O2); need('line 1: 0:00.7 or 1:10.0' in open(d + '/look.tsv', encoding='utf-8').read(), 'and what to listen to'); O2 = json.load(open(d + '/more.json', encoding='utf-8'))
    _, say = run('--again', '0'); need(asked == ['broken.mp3'] and json.load(open(d + '/more.json', encoding='utf-8')) == O2 and '7 of them were heard before; 1 to go' in say, 'a second run hears nothing again but what could not be read', asked)
    with open(d + '/more.json.lock', 'w') as f: fcntl.flock(f, fcntl.LOCK_EX); _, say = run(); need(not asked and 'STOPPED it is running already' in say, 'while one is running a second one does not begin', say.split('\n')[-2])
    PAPER['broken.mp3'] = PAPER['ten all.mp3']; mended = True; O6, _ = run('--again', '0'); need(O6['of']['10']['broken.mp3'][0] == 'taken' and O6['s']['10']['broken.mp3']['t'] == O2['s']['10']['ten all.mp3']['t'], 'and when it is whole at last, it is heard'); mended = False
    site({**{p: W[p][1] for p in W}, '120': [W['10'][1][0]]}); O3, _ = run('--again', '0'); need(sorted(asked) == ['one line.mp3', 'one other.mp3'] and '120' not in O3['s'], 'the words of a pizmon were changed: its recordings are heard again', asked); site()
    open(d + '/sung_ear.pt', 'wb').write(b'another'); run('--again', '0'); need(len(asked) == 8, 'another ear: all of them', len(asked))
    gone = D['p'][1]['r'].pop(0); site(); O7, _ = run('--again', '0'); need('nine.mp3' not in O7['s'].get('9.5', {}) and 'nine.mp3' not in O7['of']['9.5'] and 'ten all.mp3' in O7['s']['10'], 'a recording that the site no longer has under its pizmon is taken out'); D['p'][1]['r'].insert(0, gone); site()
    _, say = run('--out', d + '/no such folder/x.json'); need(not asked and 'STOPPED no such folder' in say, 'a place to write to that is not there: it says so at once', say.strip())
    O4, _ = run('--again', '0', '--only', '9.5', '--out', d + '/only.json'); need(set(O4['of']) == {'9.5'}, '--only'); O5, _ = run('--again', '0', '--arabic', '--out', d + '/song.json'); need('ten song.mp3' in O5['of']['10'], '--arabic')
    O8, say = run('--again', '0', '--only', '10, 120 ,77', '--out', d + '/two.json'); need(set(O8['of']) == {'10', '120'} and '--only: 77 has no words here' in say, '--only with blanks after the commas, and one that is not there', set(O8['of']))
    open(d + '/cut.json', 'w').write('{"made": "tools/mo'); open(d + '/list.json', 'w').write('[]'); need(all('STOPPED' in run('--out', d + f)[1] and not asked for f in ('/cut.json', '/list.json', '/tools', '/x.tsv')) and open(d + '/cut.json').read() == '{"made": "tools/mo', 'an --out that is damaged, no such file, a folder, or the list\'s own name: it says so before it hears anything', run('--out', d + '/cut.json')[1].strip().split('\n')[-1])
    # --words: the same work for a pizmon whose words have no vowels
    json.dump({'pizmonim': [{'number': '8', 'title': 'x', 'page': 1, 'lines': BARE}, {'number': '10', 'lines': ['לא אלה']}]}, open(d + '/bare.json', 'w', encoding='utf-8')); bare = lambda *more: run('--words', d + '/bare.json', '--out', d + '/bare_out.json', *more); O9, say = bare(); V8 = [M.bare(l) for l in BARE]
    need('8' not in O2['of'] and {r: v[0] for r, v in O9['of']['8'].items()} == {'eight.mp3': 'taken', 'eight other.mp3': 'other words'} and O9['of']['10'] == O2['of']['10'] and O9['s']['10'] == O2['s']['10'], 'they are heard too, and those that have vowels as before', O9['of'].get('8'))
    need('heard again for their strong letters alone: 1 taken, 4 of 4 lines where they were; with the words of another pizmon 0 taken' in say and 'and 1 more have words without vowels' in say, 'and the known ones are tried in the same way first', [x for x in say.split('\n') if 'strong letters' in x])
    e8 = O9['s']['8']['eight.mp3']; full = M.entry(LS.track(PAPER['eight.mp3'], [y for y, _ in U['8']], [w for _, w in U['8']]), U['8'], len(PAPER['eight.mp3']) * LS.SPF); need(M.odd(e8, V8) is None and [x.split(',')[1] for x in e8['t'].split(';')] == [x.split(',')[1] for x in full['t'].split(';')] and M.again(full['t'], e8['t']) == (7, 7), 'every line where it is with its vowels', e8['t'], '|', full['t'])
    need([len(w) for w in e8['w']] == [len(w) for w in full['w']] and all(x is not None and abs(x - y) <= 4 for a, b in zip(e8['w'], full['w']) for x, y in zip(a, b)), 'and every word, those without a strong letter too', e8['w'][2], full['w'][2])
    need(O9['lines']['8'] == [5, hashlib.sha1('\n'.join(BARE).encode()).hexdigest()[:8]], 'with the mark of the words that they were heard by')
    was_begins, M.begins = M.begins, lambda *x: [{**q, 'w': [w and (w[0] + 60, w[1] + 60) for w in q['w']]} for q in was_begins(*x)]; os.remove(d + '/bare_out.json'); O9, say = bare(); need('8' not in O9['of'] and '1 taken, 0 of 4 lines where they were' in say, 'when their words would be written 1.2 s too late, the same: what is tried is what is written', [x for x in say.split('\n') if 'strong letters' in x]); M.begins = was_begins
    was_thin, M.thin = M.thin, lambda lp, sym: was_thin(lp[::-1], sym); os.remove(d + '/bare_out.json'); O9, say = bare(); need('8' not in O9['of'] and O9['s'] == O2['s'] and 'whose words have no vowels are left out' in say, 'when the known ones are not found that way, only these are left out', [x for x in say.split('\n') if 'left out' in x]); _, say = bare('--only', '8'); need('STOPPED' in say, 'and with nothing else to do it stops', say.strip().split('\n')[-1]); M.thin = was_thin
    known({'t': '900,0;940,1;980,2;990,3;999,-1', 'w': []}); was = open(d + '/more.json').read(); _, say = run('--out', d + '/none.json'); need('STOPPED' in say and not os.path.exists(d + '/none.json') and asked == ['known.mp3'], 'the known one is not found again: it stops, and writes nothing', say.split('\n')[-2])
    known(ent('10', 'known.mp3')); was_kind, M.judge = M.judge, lambda *x: ('taken', 6, 6, 6, 1.0); S['9.5']['t'] = {'known two.mp3': tap}; D['p'][1]['r'].append([15, 'Reader', 'known two.mp3']); PAPER['known two.mp3'] = PAPER['nine.mp3']; open(d + '/rec/known two.mp3', 'w').close(); site()
    json.dump({'v': 1, 's': {'10': {'known.mp3': {**ent('10', 'known.mp3'), 'm': ET.mark(tap)}}, '9.5': {'known two.mp3': {**ent('9.5', 'known two.mp3'), 'm': ET.mark(tap)}}}}, open(d + '/tools/site_times.json', 'w', encoding='utf-8')); _, say = run('--out', d + '/none.json')
    need('with the words of another pizmon 2 taken' in say and 'STOPPED it takes too many' in say and not os.path.exists(d + '/none.json'), 'a judge that takes everything: it stops, and writes nothing', say.split('\n')[-2]); M.judge = was_kind
    broken = {'known.mp3'}; O10, say = run('--out', d + '/half.json'); need(O10 and '10 known.mp3 has times already, and cannot be read now: ffmpeg cannot read it' in say and '1 recordings that have times already, heard again: 1 taken' in say, 'one of the known ones is damaged: it is named, and the others decide', say.split('\n')[1]); broken = {'known.mp3', 'known two.mp3'}; _, say = run('--out', d + '/none.json'); need('STOPPED 2 of 2 recordings that have times already cannot be read' in say and not os.path.exists(d + '/none.json'), 'all of them are damaged: it stops', say.strip().split('\n')[-1]); broken = set()
    S['9.5'].pop('t'); D['p'][1]['r'].pop(); known(ent('10', 'known.mp3')); site(); json.dump({'made': 'by hand'}, open(d + '/other.json', 'w')); _, say = run('--out', d + '/other.json'); need('STOPPED' in say and json.load(open(d + '/other.json')) == {'made': 'by hand'}, "another program's file is left alone")
    # the ear is not awake yet when a recording begins
    late = PAPER['ten all.mp3'].copy(); first = LS.track(late, [y for y, _ in U['10']], [w for _, w in U['10']])[0]; cut = first['u'][U['10'][first['k']][1][2][0]][0] - 1; late[:cut] = np.log(.1 / (late.shape[1] - 1)); late[:cut, 0] = np.log(.9); whole_ = PAPER['ten all.mp3']; e_late = M.entry(M.follow(late, U['10']), U['10'], len(late) * LS.SPF)
    need(M.head(e_late) == (0, 2) and M.head(ent('10', 'ten all.mp3')) == (0, 0) and M.head({'t': '5,3;9,-1', 'w': [[None, 6]]}) == (3, 1), 'what stands at the head of an entry', M.head(e_late)); E_ = lambda t, *w: {'t': t, 'w': list(w)}; need([M.sooner(E_('20,0;90,-1', [20, 30]), o) for o in (E_('30,0;90,-1', [None, 30]), E_('30,1;90,-1', [30, 40]), E_('20,1;90,-1', [20, 40]), E_('15,1;90,-1', [15, 30]), E_('30,0;90,-1', [30, 40]))] == [True, True, False, False, False], 'a better beginning: nearer to the first word, and earlier')
    F = lambda e, o: M.front({**e, 'm': None}, {**o, 'm': 'taps'}); o1 = E_('30,0;60,-1;90,1;120,2;150,-1', [None, 32], [91, 95], [121, 125]); need(F(E_('20,0;55,-1;91,1;119,2;149,-1', [20, 31], [92, 96], [120, 124]), o1) == {'m': 'taps', **E_('20,0;55,-1;90,1;120,2;150,-1', [20, 31], [91, 95], [121, 125])}, 'nothing but the first line is new, all the rest is what it was')
    need(F(E_('20,0;61,1;90,2;119,-1', [20, 30], [62, 64], [90, 92]), E_('60,1;90,2;120,-1', [61, 63], [91, 93])) == {'m': 'taps', **E_('20,0;60,1;90,2;120,-1', [20, 30], [61, 63], [91, 93])}, 'a line before the first one')
    need(F(E_('50,1;90,2;119,-1', [50, 60], [90, 92]), E_('60,4;90,2;120,-1', [61, 63], [91, 93])) == {'m': 'taps', **E_('50,1;90,2;120,-1', [50, 60], [91, 93])} and F(E_('20,0;59,-1', [20, 31]), E_('30,0;60,-1', [None, 32])) == {'m': 'taps', **E_('20,0;59,-1', [20, 31])}, 'another line in place of the first one; the only line there is')
    need(F(E_('5,0;28,1;90,2;119,-1', [5, 20], [28, 32], [90, 92]), E_('30,1;90,2;120,-1', [None, 32], [91, 93])) == {'m': 'taps', **E_('5,0;28,1;90,2;120,-1', [5, 20], [28, 32], [91, 93])}, 'a line before the first one, and the first one lacked a word')
    need(F(E_('20,0;55,-1;99,1;119,2;149,-1', [20, 31], [99, 100], [120, 124]), o1) is None and F(E_('31,0;90,1;120,2;150,-1', [31, 33], [91, 95], [121, 125]), o1) is None and F(E_('60,1;90,2;119,-1', [60, 64], [90, 92]), E_('60,1;90,2;120,-1', [61, 63], [91, 93])) is None, 'nothing when the next line stands somewhere else, or nothing is won')
    o2 = E_('24,1;40,-1;60,2;90,3;120,-1', [24, 30], [61, 63], [91, 93]); keep = E_('5,0;15,-1;24,1;40,-1;60,2;90,3;120,-1', [5, 9], [24, 30], [61, 63], [91, 93]); need(F(E_('5,0;15,-1;60,2;90,3;119,-1', [5, 9], [60, 62], [90, 92]), o2) == {'m': 'taps', **keep} and F(E_('5,0;24,-1;60,2;90,3;119,-1', [5, 9], [60, 62], [90, 92]), o2) == {'m': 'taps', **keep, 't': keep['t'].replace('15,-1;', '')}, 'the first line is good, and not found again, and nobody sings there: it is not lost')
    need(F(E_('5,0;15,-1;60,2;90,3;119,-1', [5, 9], [60, 62], [90, 92]), {**o2, 'w': [[None, 30], *o2['w'][1:]]}) == {'m': 'taps', **keep, 'w': [[5, 9], [None, 30], *keep['w'][2:]]} and F(E_('5,0;20,-1', [5, 9]), E_('60,1;90,-1', [61, 63])) == {'m': 'taps', **E_('5,0;20,-1;60,1;90,-1', [5, 9], [61, 63])}, 'nor when it lacks a word, nor when it is the only one')
    need(F(E_('5,0;27,-1;60,2;90,3;119,-1', [5, 21], [60, 62], [90, 92]), o2) == {'m': 'taps', **keep, 't': keep['t'].replace('15,-1;', ''), 'w': [[5, 21], *keep['w'][1:]]} and F(E_('5,0;60,2;90,3;119,-1', [5, 21], [60, 62], [90, 92]), o2) == {'m': 'taps', **keep, 't': keep['t'].replace('15,-1;', ''), 'w': [[5, 21], *keep['w'][1:]]}, 'also when the pause is set only after its beginning, or there is none')
    need(F(E_('5,0;19,1;40,-1;60,2;90,3;119,-1', [5, 9], [19], [60, 62], [90, 92]), {**o2, 'w': [[24], *o2['w'][1:]]}) == {'m': 'taps', **E_('5,0;19,1;40,-1;60,2;90,3;120,-1', [5, 9], [19], [61, 63], [91, 93])} and F(E_('12,1;40,-1;60,2;90,3;119,-1', [12, 22], [60, 62], [90, 92]), {**o2, 'w': [[None, 24], *o2['w'][1:]]}) == {'m': 'taps', **E_('12,1;40,-1;60,2;90,3;120,-1', [12, 22], [61, 63], [91, 93])}, 'and the same line, found a little earlier or whole, does not stand there twice')
    PAPER['ten all.mp3'] = late; go = lambda f, *more: (os.path.exists(d + f) and os.remove(d + f), run('--again', '0', '--only', '10', '--out', d + f, *more))[1]; O11, _ = go('/late.json'); need(M.head(O11['s']['10']['ten all.mp3']) == (0, 2) and 'again ten all.mp3' in asked, 'the first two words of a recording are not written: its beginning is heard once more; when that finds no more, it stays', asked)
    worse = late.copy(); worse[:LS.track(late, [y for y, _ in U['10']], [w for _, w in U['10']])[1]['at'][0]] = late[0]; AWAKE['ten all.mp3'] = worse; O11, _ = go('/late.json'); need(M.head(O11['s']['10']['ten all.mp3']) == (0, 2), 'nor does one that finds less count', M.head(O11['s']['10']['ten all.mp3']))
    was = O11['s']['10']['ten all.mp3']; seat = [r['at'] for r in M.follow(whole_, U['10'])]
    for i, text in ((1, 'a second hearing without the second line: the first one stays'), (2, 'without the third: nothing but the beginning is taken from it')):
        less = whole_.copy(); less[seat[i][0] - 2:seat[i][1] + 3] = late[0]; AWAKE['ten all.mp3'] = less; O11, _ = go('/late.json'); need(O11['s']['10']['ten all.mp3'] == (was if i == 1 else O2['s']['10']['ten all.mp3']), text, O11['s']['10']['ten all.mp3']['t'])
    AWAKE['ten all.mp3'] = RuntimeError('out of memory'); O11, _ = go('/late.json'); need(O11['s']['10']['ten all.mp3'] == was and O11['of']['10']['ten all.mp3'][0] == 'taken', 'a second hearing that breaks off takes nothing away', O11['of']['10']['ten all.mp3'])
    AWAKE['ten all.mp3'] = whole_; O11, _ = go('/late.json'); need(O11['s']['10']['ten all.mp3'] == O2['s']['10']['ten all.mp3'] and O11['of']['10']['ten all.mp3'] == O2['of']['10']['ten all.mp3'] and O11['s']['10']['ten part.mp3'] == O2['s']['10']['ten part.mp3'], 'and when it finds them, they have their times', O11['s']['10']['ten all.mp3']['w'][0]); PAPER['ten all.mp3'] = whole_
    k0 = ent('10', 'known.mp3'); cues = k0['t'].split(';'); known({'t': ';'.join(cues[1:] if cues[1][-2:] != '-1' else cues[2:]), 'w': k0['w'][1:]}); O12, say = go('/k.json'); need({**O12['s']['10']['known.mp3'], 'm': None} == k0 and O12['s']['10']['known.mp3']['m'] == ET.mark(tap) and '1 recordings that have times already do not begin with the first word' in say and asked[0] == 'known.mp3' and 'have times, and began too late: 1 taken' in say, 'one that has times without its first line: it comes first, and gets it, with the mark of its taps', say)
    O12, say = run('--again', '0', '--only', '10', '--out', d + '/k.json'); need(asked == ['broken.mp3'], 'and is not heard a third time', asked)
    known({**k0, 't': ';'.join(f'{int(x.split(",")[0]) + (40 if i > 1 else 0 if i else 10)},{x.split(",")[1]}' for i, x in enumerate(cues)), 'w': [[None, *k0['w'][0][1:]], *k0['w'][1:]]}); O12, say = go('/k.json'); need('known.mp3' not in O12['s'].get('10', {}) and O12['of']['10']['known.mp3'][0] == 'as before' and 'began too late: 1 as before' in say, 'when its other lines are somewhere else now, it stays as it was', say); known(k0); go('/k.json'); need('known.mp3' not in asked, 'and one that begins as it should is not touched', asked)
    fr = lambda m: max(0, (m - 400) // 320 + 1); fake = lambda c: np.stack([c[:fr(len(c)) * 320:320]] * 2, 1); x = np.arange(16000 * 50, dtype=np.float32); lp = LS.hear(fake, x); given = []; got = M.woken(lambda c: given.append(c) or fake(c), x, lp + .5)
    need(len(got) == len(lp) and np.array_equal(got[:900], lp[:900]) and np.array_equal(got[900:], lp[900:] + .5) and list(given[0][:2]) == [64000, 64001] and not given[0][32000:36800].any() and given[0][36801] == 1, 'heard again: two seconds of its own sound, a pause, then the recording; only its first window is new', len(got), given[0][:3])
    x = x[:16000 * 5]; lp = LS.hear(fake, x); need(np.array_equal(M.woken(fake, x, lp + .5), lp), 'a recording of five seconds'); x = x[:16000 * 3]; lp = LS.hear(fake, x); need(np.array_equal(M.woken(fake, x, lp + .5), lp), 'and one of three')
    os.makedirs(d + '/empty'); say = io.StringIO()
    try:
        with contextlib.redirect_stdout(say): M.main([d + '/empty', '--out', d + '/e.json'], sym=sym, hear=hear); need(False, 'an empty folder')
    except SystemExit as x: need('none of them is in this folder' in str(x), 'an empty folder:', x)
print('ALL GOOD' if not bad else f'{bad} WRONG'); sys.exit(bool(bad))
