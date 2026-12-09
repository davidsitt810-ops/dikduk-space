"""How well does each ear hear a kind of take? From an exam's kept answers (exam_<name>.full.jsonl):

  earlook.py <right exam> <wrong-line exam>
      word by word, what each ear gives a word that was said (the right line) and a word of a line that was not
      (PLANT=LINE / WLINE=1 / exam_pizmon.py wline): the median, the share at .6 or more, and how well that one
      number alone tells the two apart (AUC). Words of two consonants or more; planted words left out.
  earlook.py <right exam>
      the take's words against the HAZZAN's own words (out.ref.words: his line as the same ears heard it) — is it the
      reader / the recording that is poorly heard, or the kind of sound (sung against read)?

LAB_NOTES §45: on read Tehillim one ear tells a said word at AUC .93–.95, on sung pizmonim at .77–.79; the archive's
main recording singing its own line is heard at a median of .64–.66, Rabbi Alouf reading his pasuk at .91–.97.
env: DK_LAB_V = where the exams are; BAD='pid:line,...' takes to leave out (default: the five sung takes whose
archive line is another line — §45)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as RP
import words as WD
V = os.environ.get('DK_LAB_V', '.')
BAD = {tuple(x.split(':')) for x in os.environ.get('BAD', '148:1,34:18,438:1,69:0,220:12').split(',') if x}
EARS = ('skel', 'hskel', 'vskel')

def takes(name):
    for l in open(os.path.join(V, f'exam_{name}.full.jsonl'), encoding='utf-8'):
        try: r = json.loads(l)
        except ValueError: continue
        if name.startswith('pz') and (str(r.get('per')), str(r.get('ps'))) in BAD: continue
        yield r

def facts(name, every_word=False):
    rows = []
    for r in takes(name):
        out = r['out']; TW = out['take']['words']
        X = WD.take_facts(TW, out.get('fit') or None, out.get('vowels_nikud'))
        P = set() if every_word else set(r.get('planted') or [])
        rows += [x for i, x in enumerate(X) if x['n'] >= 2 and i not in P]
    return rows

def auc(a, b):
    """the chance that a value of a is above a value of b (ties count half)"""
    a = [x for x in a if x is not None]; b = [x for x in b if x is not None]
    if not a or not b: return None
    allv = sorted([(v, 1) for v in a] + [(v, 0) for v in b]); rk = 0.0; i = 0; n = len(allv)
    while i < n:
        j = i
        while j < n and allv[j][0] == allv[i][0]: j += 1
        rk += (i + j + 1) / 2 * sum(1 for k in range(i, j) if allv[k][1]); i = j
    return (rk - len(a) * (len(a) + 1) / 2) / (len(a) * len(b))

def med(v):
    v = sorted(x for x in v if x is not None); return v[len(v) // 2] if v else None

def share(v, bar=.6):
    v = [x for x in v if x is not None]; return 100 * sum(1 for z in v if z >= bar) / len(v) if v else 0.0

def against_wrong_line(rn, wn):
    G = facts(rn); B = facts(wn, True)
    print(f'{rn} ({len(G)} said words of 2+ consonants) against {wn} ({len(B)} words of a line that was not said)')
    print(f'  {"":8} {"said: median":>13} {">= .6":>7} {"other line: median":>19} {">= .6":>7} {"AUC":>6}')
    for e in EARS + ('fit', 'best', 'kept', 'drop', 'drop_ph', 'xtra'):
        ga = [x.get(e) for x in G if x.get(e) is not None]; gb = [x.get(e) for x in B if x.get(e) is not None]
        if not ga or not gb: print(f'  {e:8} (not given)'); continue
        print(f'  {e:8} {med(ga):13.2f} {share(ga):6.0f}% {med(gb):19.2f} {share(gb):6.0f}% {auc(ga, gb):6.3f}')

def against_hazzan(rn):
    T = {e: [] for e in EARS}; H = {e: [] for e in EARS}; n = 0
    for r in takes(rn):
        out = r['out']; n += 1; P = set(r.get('planted') or [])
        for i, t in enumerate(out['take']['words']):
            if (t.get('n') or 0) >= 2 and i not in P:
                for e in EARS: T[e].append(t.get(e))
        for t in (out.get('ref') or {}).get('words', []):
            if (t.get('n') or 0) >= 2:
                for e in EARS: H[e].append(t.get(e))
    print(f'{rn}: {n} takes; a word of 2+ consonants as each ear hears it — median (share at .6 or more)')
    for e in EARS:
        h = f'{med(H[e]):.2f} ({share(H[e]):.0f}%)' if med(H[e]) is not None else 'no hazzan in the answers'
        print(f'  {e:6} the take {med(T[e]):.2f} ({share(T[e]):.0f}%)   the hazzan\'s own line {h}')

if __name__ == '__main__':
    if len(sys.argv) == 3: against_wrong_line(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 2: against_hazzan(sys.argv[1])
    else: print(__doc__)
