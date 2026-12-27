"""(v7.2) What the two pages say of a take that is more or less than its line: something before it, after it or inside it,
words said again, words left out, another word in a word's place, a stop before the end. besideText is cut out of
static/index.html and static/embed.js and run in node on answers made up here; both must say exactly the sentences
below. No server, no browser. Exit 1 on any difference."""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ST = os.path.join(HERE, '..', 'static')
page = open(os.path.join(ST, 'index.html'), encoding='utf-8').read(); emb = open(os.path.join(ST, 'embed.js'), encoding='utf-8').read()
def grab(src, start, end): i = src.index(start); return src[i:src.index(end, i)]
W = 'אשרי האיש אשר לא הלך בעצת רשעים ובדרך'.split()
at = lambda *a, **k: [{'at': i, 't0': 0, 't1': 1, **k} for i in a]; tw = lambda i, j: [{'at': i, 't0': 0, 't1': 1, 'twice': [i, j]}]
S = lambda *k: ' '.join(W[i] for i in k)
CASES = [   # what was heard beside the line, the runs left out, words with a twin, words not ticked -> what the page says
    ('as written', [], [], (), (), ''),
    ('something before', at(0), [], (), (), 'I heard something before this line, and checked only the line.'),
    ('ran on', at(8), [], (), (), f'I heard you go on after {W[7]}, and checked only this line.'),
    ('words put in', at(4), [], (), (), f'Between {W[3]} and {W[4]} I heard something more, and left it out.'),
    ('before and after', at(0, 8), [], (), (), f'I heard something before this line, and checked only the line. I heard you go on after {W[7]}, and checked only this line.'),
    ('the line twice', tw(0, 8), [], (), (), 'I heard this line more than once, and checked it once.'),
    ('started again', tw(0, 3), [], (), (), f'I heard {S(0, 1, 2)} more than once, and checked it once.'),
    ('six words again', tw(1, 7), [], (), (), f'I heard {W[1]} to {W[6]} more than once, and checked it once.'),
    ('again, but for one of them', tw(0, 3), [[1, 2]], (), (), f'I heard {S(0, 2)} more than once, and checked it once.'),
    ('one word skipped', [], [[3, 4]], (), (), ''), ('began late', [], [[0, 2]], (), (), ''),
    ('stopped', [], [[5, 8]], (), (), f'I heard you up to {W[4]}: sing the rest of the line too.'),
    ('stopped, the last word before it not heard well', [], [[5, 8]], (), (4,), f'I heard you up to {W[3]}: sing the rest of the line too.'),
    ('stopped, and nothing before it heard well', [], [[3, 8]], (), (0, 1, 2), ''),
    ('another word for one', at(3), [[3, 4]], (), (), f'In place of {W[3]} I heard something else.'),
    ('other words for two', at(4), [[3, 5]], (), (), f'In place of {S(3, 4)} I heard something else.'),
    ('another word for one, and it is known which', at(3), [[3, 4]], (3,), (), ''),
    ('another pasuk from there on', at(8), [[4, 8]], (), (), f'In place of {S(4, 5, 6, 7)} I heard something else.'),
    ('put in beside a word that was left out', at(6), [[2, 3]], (), (), f'Between {W[5]} and {W[6]} I heard something more, and left it out.'),
    ('before a line that began late', at(0), [[0, 2]], (), (), f'In place of {S(0, 1)} I heard something else.'),
    ('started again, and stopped', tw(0, 2), [[6, 8]], (), (), f'I heard {S(0, 1)} more than once, and checked it once. I heard you up to {W[5]}: sing the rest of the line too.'),
    # (words.edge_guard) the recording begins or stops in the middle of the singing: the line about that says it, and half a word at the edge is not "something else"
    ('cut: tapped Stop on a word', at(6), [[6, 8]], (), (), ''), ('cut: stopped in the singing', [], [[6, 8]], (), (), ''), ('cut: sang before the start', at(0), [[0, 2]], (), (), ''),
    ('cut: started again, and tapped Stop on a word', tw(0, 2) + at(6), [[6, 8]], (), (), f'I heard {S(0, 1)} more than once, and checked it once.')]
J = []
for name, more, left, twins, dim, want in CASES:
    gone = {i for a, b in left for i in range(a, b)}
    J.append({'j': {'words': W, 'take': {'more': more, 'left': left, 'words': [{**({'left': True, **({'cut': 'end'} if name.startswith('cut') else {})} if i in gone else {}), **({'twin': {'w': 'אחר', 'at': 't1:1', 'of': [i, i + 1]}} if i in twins else {})} for i in range(len(W))]}},
              'marks': ['unsure' if i in gone and name.startswith('cut') else 'off' if i in gone else 'unsure' if i in dim else 'ok' for i in range(len(W))]})
strip = lambda s: re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', '', s)).strip()
RUN = "\nconst J = JSON.parse(require('fs').readFileSync(0, 'utf8')); process.stdout.write(JSON.stringify(J.map(c => { const r = besideText(c.j, c.marks); return r.out == null ? r : r.out; })));"
SRC = {'index.html': "const he = w => `<b>${w}</b>`;\n" + grab(page, 'function besideText(', 'function render('),
       'embed.js': grab(emb, 'const T = {', 'const NIK = ') + '\nconst S = T;\n' + grab(emb, ' function besideText(', ' function render(')}
bad = 0
for name, src in SRC.items():
    p = subprocess.run(['node', '-e', src + RUN], input=json.dumps(J), capture_output=True, text=True)
    if p.returncode: bad += 1; print(name, 'does not run:', p.stderr.strip()[-600:]); continue
    for c, got in zip(CASES, json.loads(p.stdout)):
        if strip(got) != c[-1]: bad += 1; print(f'WRONG: {name}, {c[0]}:\n   says  {strip(got)!r}\n   not   {c[-1]!r}')
print(f'{len(CASES)} takes on two pages:', 'ok' if not bad else f'{bad} WRONG'); sys.exit(1 if bad else 0)
