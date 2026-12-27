"""The line score (v5.1) in two copies — the server (rule.score_of) and the embed (embed.js scoreOf) — on 20,000 random
lines (parts present or missing, marks of every kind, the skip flag) must agree exactly. Exit 1 on any difference."""
import json, os, sys, random, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
sys.path.insert(0, ROOT)
import rule
emb = open(os.path.join(ROOT, 'static', 'embed.js'), encoding='utf-8').read()
i = emb.index(' const SCORE_W'); j = emb.index(' const VCLS', i); JS = emb[i:j]
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 3); N = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
cases = []
for _ in range(N):
    p = {k: (None if random.random() < .3 else round(random.random(), random.choice([1, 2, 3, 6]))) for k in ('throat', 'vowels', 'shva', 'clarity')}
    parts = {'skip': random.random() < .05, 'p': p, 'sure': round(random.random(), 4)}
    marks = [random.choice(['ok', 'ok', 'ok', 'unsure', 'off', '']) for _ in range(random.randint(0, 14))]
    cases.append({'parts': parts, 'marks': marks})
py = [rule.score_of(c['parts'], c['marks']) for c in cases]
py = [None if r['score'] is None else r for r in py]
tmp = tempfile.mkdtemp(prefix='dk_score_')
json.dump(cases, open(os.path.join(tmp, 'cases.json'), 'w'))
open(os.path.join(tmp, 't.js'), 'w', encoding='utf-8').write(JS + """
const cases = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
process.stdout.write(JSON.stringify(cases.map(c => scoreOf(c.parts, c.marks))));""")
js = json.loads(subprocess.run(['node', os.path.join(tmp, 't.js'), os.path.join(tmp, 'cases.json')], capture_output=True, text=True, check=True).stdout)
bad = [(k, py[k], js[k], cases[k]) for k in range(N) if py[k] != js[k]]
print(f'{N} lines: {N - len(bad)} agree' + (f'; first differences: {bad[:3]}' if bad else ''))
# (v7.2) the letters' part of the server's score: a letter the ears are not sure of costs half, but not in a word they could not
# hear either (the page names neither); the same letter said plain there does cost, and one of a word marked missing never did
sm = lambda *t: {'no_speech': False, 'cant_hear': False, 'line_wrong': False, 'clean': True, 'vowels': [], 'shva': [], 'throat': [{'c': 'ע', 'v': 'throat', 'mark': 'ok'}] + [dict(zip(('c', 'v', 'mark'), t))]}
for t, w in ((('ח', 'unsure', 'unsure'), 1.0), (('ח', 'unsure', 'ok'), .75), (('ח', 'plain', 'unsure'), .5), (('ח', 'unsure', 'off'), 1.0)):
    g = rule.score_parts({'words': ['a', 'b'], 'take': {'words': [{'w': 'a'}, {'w': 'b'}]}}, sm(*t))['p']['throat']
    if g != w: bad.append(t); print(f'the letters\' part with {t}: {g}, not {w}')
# (v7.2) what is scored at all, and a word that another one was said for
sm0 = {'no_speech': False, 'cant_hear': False, 'line_wrong': False, 'throat': [], 'vowels': [], 'shva': [], 'clean': True, 'vclean': True}
def parts(n, left): return rule.score_parts({'words': ['מלה'] * n, 'take': {'left': left, 'words': [{'n': 3, 'hskel': .9, 'vow': []} for _ in range(n)]}}, sm0)['skip']
for n, left, want in ((8, None, False), (8, [[3, 4]], False), (8, [[7, 8]], False), (8, [[6, 8]], True), (8, [[4, 8]], True), (8, [[2, 4]], False), (6, [[2, 4]], True), (8, [[0, 2], [5, 6]], True), (8, [[0, 2]], False)):
    if parts(n, left) != want: bad.append((n, left)); print('WRONG: words left out', left, 'of', n, 'scored' if want else 'not scored')
full = {'skip': False, 'p': {'throat': None, 'vowels': 1.0, 'shva': None, 'clarity': 1.0}, 'sure': 1.0}
got = [rule.score_of(full, rule.score_marks([{}, {}, {}, {'twin': t}], ['ok', 'ok', 'ok', 'unsure']))['score'] for t in (None, {'w': 'מצור'})]
if got[0] != 100 or got[1] >= 95: bad.append(got); print('WRONG: a word not heard and a word said for another:', got)
if "scoreOf(SP, scM(marks))" not in emb or "m === 'unsure' && TW[i].twin ? 'off' : m" not in emb: bad.append('scM'); print("WRONG: embed.js does not count a word said for another as the server does")
sys.exit(1 if bad else 0)
