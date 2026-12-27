"""Edge-case parity fuzz: the Python rule (rule.py, as t_parity.py uses it) against the page and embed JS
(cut out of index.html / embed.js, run in node). Compares marks, why, line_wrong, cant_hear, clean (with a random rival
line, so the wrong-line rule is fuzzed too), the strict switch (strict_of / strictOf), and the pages' own no-singing
statement (cut out of their render) against rule.summarize, on synthetic boundary inputs that recorded data never covers;
and (v5.7) whether the take gets its vowel notes (vclean_of / vcleanOf: the head median at .62 and the gap at .17, on
lines with nikud and without); and (v6.0) which vowel notes show (note_shown / noteShown: the note's own trust against
the bar, or the take's gate when it has none); and (v6.1) the word's own two numbers ('said' and 'gone': on every word
of a line, on some, on none — at the bars and around them), which decide the mark where they are there and switch the
old drop rule off for the line; and (v7.2) a word the server says was left out, and one with the word of a nearly
equal pasuk in its place."""
import json, os, sys, subprocess, random, itertools, re
HERE = os.path.dirname(os.path.abspath(__file__))
SPACE = os.path.join(HERE, '..', '..')
html = open(os.path.join(SPACE, 'static', 'index.html'), encoding='utf-8').read(); emb = open(os.path.join(SPACE, 'static', 'embed.js'), encoding='utf-8').read()
def grab(src, start, end): i = src.index(start); j = src.index(end, i); return src[i:j]
JS = {'page': grab(html, "let CLEAN=false;", "/* a throat letter's verdict"), 'embed': grab(emb, " let CLEAN = false;", " const VCLS")}
# the no-singing statement as each page's render() has it ("const noSpeech = ...; if (noSpeech) {...}"): exactly one each
NOSP = {}
for name, src in (('page', html), ('embed', emb)):
    M = re.findall(r'const noSpeech\s*=\s*[^;]+;\s*if\s*\(noSpeech\)\s*\{[^}]*\}', src)
    if len(M) != 1: print(f'{name}: the noSpeech statement is not where fuzz3 looks for it ({len(M)} found)'); sys.exit(1)
    NOSP[name] = M[0]
sys.path.insert(0, SPACE); import rule
ns = vars(rule)

random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 7)
N_LINES = int(sys.argv[2]) if len(sys.argv) > 2 else 60000
NV = [None, 0, 1, 2, 3, 5]
SK = [None, 0.0, 0.1, 0.19, 0.2, 0.39, 0.4, 0.9, 1.0]
KP = [None, 0.0, 0.49, 0.5, 0.74, 0.75, 1.0]
PW = [None, 0.0, 0.79, 0.8, 0.94, 0.95, 1.0]
HS = [None, 0.0, 0.29, 0.3, 0.49, 0.5, 0.59, 0.6, 0.61, 0.62, 0.63, 0.69, 0.7, 1.0]
DR = [None, None, -5.0, 0.0, 9.99, 10.0, 13.99, 14.0, 30.0, 30.0, 1e30]
SW = [None, None, 0.0, 7.99, 8.0, 11.99, 12.0, 20.0, 1e30]
FT = [None, 0.0, 0.14, 0.15, 0.19, 0.2, 0.49, 0.5, 1.0]
GP = [None, None, 0.0, 0.16, 0.17, 0.18, 0.59, 0.6, 0.7, 1.0]
RG = [None, 0.29, 0.3, 0.31, 1.0]; RH = [None, 0.29, 0.3, 0.31]   # the rival line: its gain over the written one, its head median

def word(i, nw, mode, rated=0.0):
    t = {}
    # sometimes leave keys out entirely (older server / missing field) rather than null
    def put(k, v):
        if v is None and random.random() < 0.3: return
        t[k] = v
    put('n', random.choice(NV)); put('skel', random.choice(SK)); put('kept', random.choice(KP)); put('pw', random.choice(PW)); put('hskel', random.choice(HS))
    put('drop', random.choice(DR))
    if mode == 'swap_on_last' or i < nw - 1: put('swap', random.choice(SW))
    else: put('swap', None)
    # (v6.1) the server's number for the word: around the two bars, the ends, anything; missing or null on some words
    if random.random() < rated:
        put('said', random.choice([None, 0, 0.0, 1, 1.0, random.random(), random.random()] + [round(ns['RULE']['said'] + e, 4) for e in (-0.0001, 0, 0.0001)]))
        put('gone', random.choice([None, 0, 0.0, 1, 1.0, random.random(), random.random()] + [round(ns['RULE']['gone'] + e, 4) for e in (-0.0001, 0, 0.0001)]))
        if random.random() < 0.12: t['left'] = True   # (v7.2) left out, by the whole line
        if random.random() < 0.12: t['cut'] = random.choice(['start', 'end'])   # (v6.7) the recording begins or ends in the middle of the singing
        if random.random() < 0.12: t['twin'] = {'w': 'מצור', 'at': 't108:11', 'gain': 16.1}   # (v7.2) a nearly equal pasuk's word fits better
    return t

lines = []
for L in range(N_LINES):
    nw = random.choice([0, 1, 1, 2, 2, 3, 3, 3, 4, 5, 6])
    mode = random.choice(['plain', 'plain', 'swap_on_last'])
    rated = random.choice([0.0, 0.0, 1.0, 1.0, 0.5])   # a server before v6.1, one that rates every word, a line rated in part
    TW = [word(i, nw, mode, rated) for i in range(nw)]
    if random.random() < .2:   # (v6.8) the sung ear heard the line: said on all of its words, or (never sent so) on some
        for t in TW:
            if random.random() < .9: t['lheard'] = random.choice([1, 1, 1, True, 0, None])
    r = random.random()
    if r < 0.35: F = None
    elif r < 0.40: F = []                       # fit_against returns [] when the hazzan words had no ids
    elif r < 0.45 and not os.environ.get('NO_SHORT_F'): F = [{'fit': random.choice(FT)} for _ in range(max(0, nw - 1))]   # shorter than TW
    elif r < 0.50: F = [{} if random.random() < .5 else {'fit': random.choice(FT)} for _ in range(nw)]  # entries without 'fit'
    else: F = [{'fit': random.choice(FT)} for _ in range(nw)]
    gap = random.choice(GP)
    phones = random.choice([None, [], ['a'], ['a'] * 3, ['a'] * 10]); dur = random.choice([None, 0, 2.0, 6.0, 7.0, 30.0])
    # (v6.0) vowel notes with their trust: none given (an older server: the key missing, or null), and values around the bar
    def note():
        d = {'you': random.choice('AEIOU'), 'ref': random.choice('AEIOU')}
        if random.random() < 0.85: d['p'] = random.choice([None, 0, 0.0, 0.01, 0.99, 1, 1.0, random.random()] + [round(ns['RULE'][b] + e, 4) for b in ('vp', 'vpu') for e in (-0.0001, 0, 0.0001)])
        return d
    # no rival (no free words), or one with gain / head given, null, or left out
    rival = None if random.random() < 0.25 else {k: v for k, v in (('gain', random.choice(RG)), ('head', random.choice(RH)), ('n', 5)) if v is not None or random.random() < 0.5}
    lines.append({'TW': TW, 'F': F, 'gap': gap, 'phones': phones, 'dur': dur, 'rival': rival, 'nik': random.random() < 0.75, 'notes': [note() for _ in range(random.choice([0, 1, 2, 4]))]})

# the server
py = []; py_err = []
for k, l in enumerate(lines):
    try:
        clean = ns['clean_of'](l['TW']); marks, why, lw, cant = ns['marks_of'](l['TW'], l['F'], l['gap'], clean, l['rival'])
        sm, sw, son = ns['strict_of'](marks, why, clean, cant)
        take = {'words': l['TW'], 'gap': l['gap'], 'rival': l['rival']}
        if l['phones'] is not None: take['phones'] = l['phones']
        if l['dur'] is not None: take['dur'] = l['dur']
        s = ns['summarize']({'words': ['w'] * len(l['TW']), 'take': take, 'fit': l['F']})   # what the server makes of the take, no-singing included
        vclean = ns['vclean_of'](l['TW'], l['gap'], clean, l['nik'])
        py.append({'marks': marks, 'why': why, 'lw': lw, 'cant': cant, 'clean': clean, 'strict': [sm, sw, son],
                   'final': [s['marks'], s['why'], s['line_wrong'], s['cant_hear']], 'nosp': s['no_speech'], 'vclean': vclean, 'notes': [ns['note_shown'](d, vclean, l['nik']) for d in l['notes']]})
    except Exception as e:
        py.append({'err': type(e).__name__ + ': ' + str(e)}); py_err.append((k, type(e).__name__, str(e)))
import tempfile; TMP = tempfile.mkdtemp(prefix='dk_fuzz_')
json.dump(lines, open(os.path.join(TMP, '_fz_lines.json'), 'w'))
print(len(lines), 'lines;', len(py_err), 'python exceptions')
ok=[p for p in py if 'err' not in p]
print('  coverage: cant_hear', sum(p['cant'] for p in ok), '| cant_hear with an off->unsure flip', sum(1 for p,l in zip(py,lines) if 'err' not in p and p['cant'] and any(ns['mark_of'](t, (l['F'][i] if l['F'] and i < len(l['F']) else None), p['clean'])=='off' for i,t in enumerate(l['TW']))),
      '| dropped', sum('dropped' in p['why'] for p in ok), '| swapped', sum('swapped' in p['why'] for p in ok), '| swapped&dropped', sum('swapped' in p['why'] and 'dropped' in p['why'] for p in ok),
      '| line_wrong', sum(p['lw'] for p in ok), '| line_wrong by a rival heard at the .3 bar', sum(p['lw'] for p,l in zip(py,lines) if 'err' not in p and (l['rival'] or {}).get('head') == 0.3),
      '| rival under the hear bar, not wrong', sum(1 for p,l in zip(py,lines) if 'err' not in p and not p['lw'] and (l['rival'] or {}).get('head') == 0.29 and (l['rival'] or {}).get('gain') == 1.0),
      '| clean', sum(p['clean'] for p in ok), '| strict on', sum(p['strict'][2] for p in ok), '| strict moved a word', sum(p['strict'][0] != p['marks'] for p in ok),
      '| vowels checked', sum(p['vclean'] for p in ok), '(not clean', sum(p['vclean'] and not p['clean'] for p in ok), end=') ')
print('| notes', sum(len(p['notes']) for p in ok), 'shown', sum(sum(p['notes']) for p in ok), '(on a take under the gate', sum(sum(p['notes']) for p in ok if not p['vclean']), '; hidden on one over it', sum(len(p['notes']) - sum(p['notes']) for p in ok if p['vclean']), end=') ')
print('| lines with rated words', sum(any(t.get('said') is not None for t in l['TW']) for l in lines), '| with a word left out', sum(any(t.get('left') for t in l['TW']) for l in lines), '| with a twin word', sum(any(t.get('twin') for t in l['TW']) for l in lines),
      '| ticks a twin word took away', sum(1 for p, l in zip(py, lines) if 'err' not in p and p['clean'] and not p['lw'] for m, t in zip(p['marks'], l['TW']) if m == 'unsure' and t.get('twin') and not t.get('left') and (t.get('said') or 0) >= ns['RULE']['said']), end=' ')
print('| nosp', sum(p['nosp'] for p in ok), '| 1-word', sum(len(l['TW'])==1 for l in lines), '| 0-word', sum(len(l['TW'])==0 for l in lines))
from collections import Counter
print('  python exception kinds:', Counter((e[1], e[2][:60]) for e in py_err).most_common(8))

failed = bool(py_err)
for name, js in JS.items():
    prog = js + """
function afterNoSpeech(j, marks, why, lineWrong, cantHear) { """ + NOSP[name] + """ return {marks, why, lineWrong, cantHear, noSpeech}; }   // the page's own statement
const lines = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8')); const out = [];
for (const l of lines) { try { const HM = headMedian(l.TW); CLEAN = HM != null && HM >= .7; const r = marksOf(l.TW, l.F, l.gap, l.rival);
  const st = strictOf(r.marks, r.why, CLEAN, r.cantHear);
  const take = {words: l.TW, gap: l.gap, rival: l.rival}; if (l.phones !== null) take.phones = l.phones; if (l.dur !== null) take.dur = l.dur;
  const a = afterNoSpeech({take}, r.marks.slice(), r.why.slice(), r.lineWrong, r.cantHear);
  const vclean = vcleanOf(l.TW, l.gap, l.nik);
  out.push({marks: r.marks.map(m => m || ''), why: r.why, lw: r.lineWrong, cant: r.cantHear, clean: CLEAN, strict: [st.marks.map(m => m || ''), st.why, st.on],
            final: [a.marks.map(m => m || ''), a.why, a.lineWrong, a.cantHear], nosp: a.noSpeech, vclean: vclean, notes: l.notes.map(d => noteShown(d, vclean, l.nik))}); }
  catch (e) { out.push({err: e.constructor.name + ': ' + e.message}); } }
process.stdout.write(JSON.stringify(out));"""
    fn = os.path.join(TMP, f'_fz_{name}.js'); open(fn, 'w').write(prog)
    res = json.loads(subprocess.run(['node', fn, os.path.join(TMP, '_fz_lines.json')], capture_output=True, text=True, check=True).stdout)
    js_err = [(i, r['err']) for i, r in enumerate(res) if 'err' in r]
    print(f'{name}: {len(js_err)} JS exceptions;', Counter(e[1][:70] for e in js_err).most_common(5))
    bad = []
    for i, (p, j) in enumerate(zip(py, res)):
        if 'err' in p or 'err' in j:
            if ('err' in p) != ('err' in j): bad.append((i, 'one side threw', p, j))
            continue
        for key in ('marks', 'why', 'lw', 'cant', 'clean', 'strict', 'final', 'nosp', 'vclean', 'notes'):
            if p[key] != j[key]: bad.append((i, key, p, j)); break
    print(f'{name}: {len(lines) - len(bad)}/{len(lines)} agree with the server;', Counter(b[1] for b in bad).most_common())
    failed = failed or bool(bad) or bool(js_err)
    shown = set()
    for i, key, p, j in bad:
        if key in shown: continue
        shown.add(key)
        print('   ---', key, 'line', i); print('   TW =', json.dumps(lines[i]['TW'], ensure_ascii=False)); print('   F =', lines[i]['F'], 'gap =', lines[i]['gap'], 'rival =', lines[i]['rival'], 'phones =', lines[i]['phones'], 'dur =', lines[i]['dur'])
        print('   server:', p); print('   ', name + ':', j)
sys.exit(1 if failed else 0)   # CI runs this: any disagreement or exception fails the push
