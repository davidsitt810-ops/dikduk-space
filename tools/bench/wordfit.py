"""Was the word said? Two numbers per word, from everything the ears give for it (words.py) — fitted here.

David, Nov 26: "only tell me i didnt say a word if u know i didnt say it your wrong with that alot". Until v6.0 the
word marks came from a hand rule over absolute scores (rule.mark_of) and a small model fitted on Rabbi Alouf's clean
reading (app.word_pw): on a voice or a recording the heads hear less well, every score of a word that WAS said sinks,
and the word goes "not sure" (a hazzan's correct reading through a phone: a word not ticked on a third of the takes;
with noise: on five takes in six — bench/wordmarks.py).

What tells a skipped word from a poorly heard one is the CONTRAST inside the take: a hole in a line that is otherwise
heard. So each word is described by its own scores AND by the take's (the median of the other words), by the two
whole-line tests (is the line better without this word: on the letter head and on the phone ear), by how long it
lasts against the take's pace, by what else was heard in its place, by its vowels — and two logistics over these
give 'said' (for the tick; PRIOR=.5) and 'gone' (for "missing"; PRIOR=.02), each 0..1 (LAB_NOTES §44).

data: tables of words (word_rows): from the exams' kept answers (bench/replay.py's files; a planted exam marks the
word that was cut out, replaced, written in — or, in a take of another line, every word) and from the committed row
files of Rabbi Alouf's and the archive's exams (tools/exam*_rows.json).
The weights of v6.1: FEATS for the tick = bias,best,m_best,skel,hskel,vskel,kept,m_skel,m_hskel,m_vskel,fit,nofit,
m_fit,drop,m_drop,drop_ph,m_drop_ph,n,pace,xtra,xn,ph,hd,vk,vok,vnone,vunk (PRIOR=.5); for "missing" the same without
vk,vok (PRIOR=.02); L2=1; tables: Faraj 1-55 right / skip / replx, each as recorded, on a phone, with noise, and
rows:exam_rows.json rows:exam2_rows.json; model ... hear=.4 line=.6.
usage: wordfit.py table <out.json> <spec>...     spec = exam name (kept answers) | rows:<file in tools/>
       wordfit.py fit <table.json>... [OUT=w.json] [FEATS=a,b,..] [L2=1] [PRIOR=.02] [CV=1]
           one logistic for "was it said"; PRIOR = the share of words taken as not said (small: the said words weigh
           most — the fit for calling a word missing; large: the others weigh most — the fit for the tick)
       wordfit.py model <the tick's fit.json> <the missing fit.json> <out model.json> [hear=.5] [line=.6] [rival=-.05 floor=.4]
           the two fits and the two guards together, as words.MODEL holds them
       wordfit.py eval <model.json> <table.json>...      SAID=<bar> GONE=<bar> (default: rule.RULE's)
       wordfit.py ship <model.json>                      the model written into words.py (MODEL)
env:   DK_LAB_V = where the exams are"""
import sys, os, json, math, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
TOOLS = os.path.dirname(HERE); sys.path.insert(0, os.path.dirname(TOOLS))

import words as WD
take_facts, clip, nz, FEATS = WD.take_facts, WD.clip, WD.nz, WD.FEATS   # the facts of a word and the features over them: the server's own lines (words.py)

def he_read_w(t):
    """the word as it is read (the Name is written יי / יהוה and read אדני)"""
    w = t.get('w') or ''
    return w.replace('יהוה', 'אדני').replace('יי', 'אדני') if ('יהוה' in w or w.endswith('יי') or w == 'יי') else w
SKEL = lambda w: ''.join(c for c in (w or '').translate(str.maketrans('ךםןףץ', 'כמנפצ')) if c not in 'אעהוי')
def near(a, b):
    """two words whose consonants are nearly the same (one's are the other's with a letter more or less, or one letter
       apart) — a replacement the ears cannot be asked to tell from the word: לנו for לו, לאדני for אדני"""
    a, b = SKEL(a), SKEL(b)
    def sub(x, y):
        it = iter(y); return all(c in it for c in x)
    if sub(a, b) or sub(b, a): return True
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1 and len(a) >= 3

def word_rows(spec):
    """-> [{'src', 'take', 'i', 'w', 'bad' (0 said, 1 not), 'kind', 'mark' (today's), 'clean', 'head', **facts}]"""
    T = []
    if spec.startswith('rows:'):
        import rule
        R = json.load(open(os.path.join(TOOLS, spec[5:]), encoding='utf-8')); L = collections.defaultdict(dict)
        for r in R: L[(r['case'], r.get('per', r.get('pid', r.get('f'))), r.get('ps', r.get('line', 0)), r.get('rec', ''))][r['k']] = r
        for key, v in L.items():
            TW = [v[i] for i in sorted(v)]
            if key[0] in ('wrongline',): continue
            F = [{'fit': t.get('fit')} for t in TW] if any(t.get('fit') is not None for t in TW) else None
            clean = rule.clean_of(TW); rival = {'gain': TW[0]['rival'], 'head': TW[0].get('rival_head')} if TW[0].get('rival') is not None else None
            marks, why, lw, cant = rule.marks_of(TW, F, TW[0].get('gap'), clean, rival)
            for i, (t, fc) in enumerate(zip(TW, take_facts(TW, F))):
                T.append({'src': spec[5:], 'take': '|'.join(map(str, key)), 'i': i, 'w': t.get('w'), 'bad': int(bool(t.get('bad'))), 'kind': key[0], 'mark': marks[i], 'why': why[i],
                          'clean': clean, 'cant': cant, 'wrong': lw, 'head': rule.head_median(TW), 'gap': TW[0].get('gap'), 'pw': t.get('pw'), 'swap': t.get('swap'), **fc})
        return T
    import replay as RP
    rule = RP.rule
    for r in RP.load(spec):
        out = r['out']; sm = rule.summarize(out); TW = out['take']['words']; F = out.get('fit') or None; P = set(r.get('planted') or [])
        # a planted word that was not said: cut out of the audio (skip), written into the text (gone), another word
        # spliced in its place (replace), or the page's word rewritten as another (other)
        kind = 'skip' if 'skip_t' in r else 'replace' if 'repl' in r else 'wrongline' if 'wline' in r else 'gone' if r.get('gone') else 'other' if r.get('other') else 'right'
        if kind == 'wrongline': P = set(range(len(TW)))   # another line was read: none of the page's words was said
        rw = (r.get('repl') or {}).get('w')   # the word said instead (a replaced word): its consonants against the page's word's
        for i, (t, fc) in enumerate(zip(TW, take_facts(TW, F, out.get('vowels_nikud')))):
            T.append({'src': spec, 'take': f"{r['per']}:{r['ps']}", 'i': i, 'w': t.get('w'), **({'repl_w': rw, 'near': near(he_read_w(t), rw)} if (rw and i in P) else {}), 'bad': int(i in P) if kind != 'right' else 0,
                      'kind': kind, 'mark': sm['marks'][i], 'why': sm['why'][i],
                      'clean': sm['clean'], 'cant': sm['cant_hear'], 'wrong': sm['line_wrong'], 'nosp': sm['no_speech'], 'head': sm['head'], 'gap': sm['gap'], 'snr': sm['snr'],
                      'pw': t.get('pw'), 'swap': t.get('swap'), **fc})
    return T

# ---------------------------------------------------------------- the features and the fit
def vec(x, names): return [FEATS[k](x) for k in names]

def fit_logistic(X, y, w8, l2=1.0, iters=400):
    """weighted logistic regression by Newton steps (the bias is not penalised) -> weights"""
    X = np.asarray(X, float); y = np.asarray(y, float); w8 = np.asarray(w8, float); w = np.zeros(X.shape[1]); R = np.eye(X.shape[1]) * l2; R[0, 0] = 0
    for _ in range(iters):
        z = X @ w; p = 1 / (1 + np.exp(-z)); g = X.T @ (w8 * (p - y)) + R @ w; H = (X * (w8 * p * (1 - p))[:, None]).T @ X + R + 1e-9 * np.eye(len(w))
        d = np.linalg.solve(H, g); w -= d
        if np.abs(d).max() < 1e-7: break
    return w

def said_of(x, W, names): return WD.logit(x, {'w': W, 'names': names})

def nofit(x):
    """the same word on a line with no hazzan: his fit is not among the facts"""
    return {**x, 'fit': None, 'm_fit': None, 'best': x['best3'], 'm_best': x['m_best3']}

def novow(x):
    """the same word on a line with no nikud: its vowels are not among the facts"""
    return {**x, 'vslots': None, 'vmis': None}

def weights_for(T, names, l2, prior):
    """a logistic for 'said' (1) against 'not said' (0), the two classes weighed as if `prior` of all words were not said.
       NOFIT=1 (the default): every word that has a hazzan's fit is also learned without it, so that a line with no
       hazzan (a haftarah; a pizmon with no timed recording) is judged by the other facts, and not as a word whose
       hazzan sounds were not found. NOVOW=1 (the default): the same for the vowels — every word whose vowels were
       compared with the nikud is also learned without that, so that a line with no nikud (a pizmon) is judged as
       "vowels not known" and not as "vowels right" (words.take_facts)"""
    T = [x for x in T if x['n'] >= 2]   # learned on words of two consonants or more: a shorter one is judged by the same facts (and never called missing)
    if os.environ.get('NOFIT', '1') == '1': T = T + [nofit(x) for x in T if x['fit'] is not None]
    if os.environ.get('NOVOW', '1') == '1': T = T + [novow(x) for x in T if x.get('vslots') is not None]
    y = [1 - x['bad'] for x in T]; n1 = sum(y); n0 = len(y) - n1
    w8 = [((1 - prior) / n1) if v else (prior / n0) for v in y]; s = len(y) / sum(w8); w8 = [a * s for a in w8]
    return fit_logistic([vec(x, names) for x in T], y, w8, l2)

KINDS = tuple(os.environ.get('KINDS', 'right,intact,skip,gone,replace,other,wrongword').split(','))   # what a fit learns from (a swapped pair has its own test: rule.marks_of)

def usable(T):
    """the rows a fit or a count may stand on. Left out: a planted word of one consonant (the cut of so short a word
       often misses it — 9 of the 14 cut words the ears heard best on Faraj's clean takes were כי, לא, לי… — and such
       a word is never called missing anyway: rule.mark_of), and in a take with a word CUT OUT of the audio the two
       words next to the cut (said, but clipped by a cut that is a little off: not what a skipped word's neighbours
       are like)"""
    cut = {(x['src'], x['take']): x['i'] for x in T if x['bad'] and x['kind'] in ('skip', 'replace', 'wrongword')}   # (the audio was cut or spliced there)
    T = [x for x in T if not (x['bad'] and x.get('near'))]   # (a word replaced by one that sounds nearly the same: neither said nor not)
    return [x for x in T if x['n'] >= 1 and not (x['bad'] and x['n'] < 2) and not (not x['bad'] and x['kind'] in ('skip', 'replace', 'wrongword') and abs(x['i'] - cut.get((x['src'], x['take']), -9)) == 1)]

def curve(T, key='said'):
    """said words ticked at a few rates of not-said words ticked; not-said words called at a few rates of said words called"""
    S = sorted(x[key] for x in T if not x['bad']); B = sorted(x[key] for x in T if x['bad']); S2 = sorted(x[key] for x in T if not x['bad'] and x['n'] >= 2)
    if not S or not B: return ''
    out = []
    for miss in (.02, .05, .10):   # the share of not-said words allowed a tick
        bar = B[min(len(B) - 1, int(math.ceil((1 - miss) * len(B))) - 1)] if miss > 0 else B[-1]
        bar = np.nextafter(bar, 1); S1 = [x[key] for x in T if not x['bad'] and x['n'] == 1]
        out.append(f'{100 * miss:.0f}% of the gone ticked -> said ticked {100 * sum(v >= bar for v in S) / len(S):.1f}% (one-consonant words {100 * sum(v >= bar for v in S1) / max(1, len(S1)):.1f}%; bar {bar:.3f})')
    for fa in (.0, .0005, .001, .002):    # the share of said words (two consonants or more: a shorter word is never red) allowed a red
        k = int(math.floor(fa * len(S2))); bar = S2[k] if k < len(S2) else S2[-1]; bar = np.nextafter(bar, 0) if fa == 0 else bar
        out.append(f'{100 * fa:.2f}% of the said red -> gone red {100 * sum(v <= bar for v in B) / len(B):.1f}% (bar {bar:.3f})')
    return '; '.join(out)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'table':
        T = []
        for spec in sys.argv[3:]: R = word_rows(spec); T += R; print(f'{spec}: {len(R)} words, not said {sum(x["bad"] for x in R)}')
        json.dump(T, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
    elif cmd == 'model':
        kv = dict(a.split('=') for a in sys.argv[5:]); sd, gn = json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))
        M = {'said': {'names': sd['names'], 'w': sd['w']}, 'gone': {'names': gn['names'], 'w': gn['w']}, 'hear': float(kv.get('hear', .5)), 'line': float(kv.get('line', .6)),
             'fit': {'said': {k: sd.get(k) for k in ('prior', 'l2', 'n')}, 'gone': {k: gn.get(k) for k in ('prior', 'l2', 'n')}}}
        for k in ('rival', 'floor'):   # (v6.2) the tick's second guard: the rival-line margin and the level floor under it (words.line_fits)
            if k in kv: M[k] = float(kv[k])
        json.dump(M, open(sys.argv[4], 'w')); print(json.dumps(M))
    elif cmd == 'ship':
        # the model written into words.py, between its two marker lines
        M = json.load(open(sys.argv[2])); P = os.path.join(os.path.dirname(TOOLS), 'words.py'); src = open(P, encoding='utf-8').read()
        i0 = src.index('# >>> MODEL'); i0 = src.index('\n', i0) + 1; i1 = src.index('# <<< MODEL')
        def lit(m): return "{'names': " + repr(m['names']) + ",\n              'w': " + repr([round(float(v), 4) for v in m['w']]) + '}'
        more = ''.join(f", '{k}': {M[k]}" for k in ('rival', 'floor') if M and M.get(k) is not None)
        block = ("MODEL = {'said': " + lit(M['said']) + ",\n         'gone': " + lit(M['gone']) + f",\n         'hear': {M['hear']}, 'line': {M['line']}{more}}}\n") if M else 'MODEL = None\n'
        open(P, 'w', encoding='utf-8').write(src[:i0] + block + src[i1:]); print('words.py: MODEL written')
    elif cmd in ('fit', 'eval'):
        names = os.environ['FEATS'].split(',') if os.environ.get('FEATS') else list(FEATS); l2 = float(os.environ.get('L2', 1)); prior = float(os.environ.get('PRIOR', .02))
        if cmd == 'fit':
            T = [x for f in sys.argv[2:] for x in json.load(open(f, encoding='utf-8'))]; T = usable([x for x in T if x['kind'] in KINDS])
            W = weights_for(T, names, l2, prior)
            print(f'{len(T)} words ({sum(x["bad"] for x in T)} not said), prior {prior}, L2 {l2}'); print('   ' + '  '.join(f'{k} {w:+.2f}' for k, w in zip(names, W)))
            if os.environ.get('CV'):
                takes = sorted({x['take'] for x in T}); fold = {t: i % 5 for i, t in enumerate(takes)}   # by pasuk: the same pasuk as recorded, on the phone, with noise, whole or cut, stays in one fold
                for x in T: x['said'] = None
                for k in range(5):
                    Wk = weights_for([x for x in T if fold[x['take']] != k], names, l2, prior)
                    for x in T:
                        if fold[x['take']] == k: x['said'] = said_of(x, Wk, names)
                print('   out of fold: ' + curve(T))
            if os.environ.get('OUT'): json.dump({'names': names, 'w': [round(float(v), 4) for v in W], 'prior': prior, 'l2': l2, 'n': len(T)}, open(os.environ['OUT'], 'w'))
        else:
            M = json.load(open(sys.argv[2]))
            if 'said' not in M: M = {'said': M, 'gone': M, 'hear': 0.0, 'line': 0.0}   # one fit alone, no guards
            for f in sys.argv[3:]:
                T = usable(json.load(open(f, encoding='utf-8')))
                for x in T: x['said'], x['gone'] = WD.rate(x, M)
                import rule
                hi, lo = float(os.environ.get('SAID', rule.RULE['said'])), float(os.environ.get('GONE', rule.RULE['gone']))
                for src in sorted({x['src'] for x in T}):
                    G = [x for x in T if x['src'] == src]; S_ = [x for x in G if not x['bad']]; S2 = [x for x in S_ if x['n'] >= 2]
                    line = f'{src:22s} said {len(S_):5d}: ticked {100 * sum(x["said"] >= hi for x in S_) / max(1, len(S_)):5.1f}%, red {sum(x["said"] < hi and x["gone"] >= lo for x in S2):3d} = {100 * sum(x["said"] < hi and x["gone"] >= lo for x in S2) / max(1, len(S2)):.2f}%'
                    for kind in sorted({x['kind'] for x in G if x['bad']}):
                        B = [x for x in G if x['bad'] and x['kind'] == kind and x['n'] >= 2]
                        line += f' | {kind} {len(B)}: red {100 * sum(x["said"] < hi and x["gone"] >= lo for x in B) / max(1, len(B)):.1f}%, ticked {100 * sum(x["said"] >= hi for x in B) / max(1, len(B)):.1f}%'
                    print(line)
                    if os.environ.get('CURVE'): print('      ' + curve([x for x in G if x['kind'] in KINDS]))
