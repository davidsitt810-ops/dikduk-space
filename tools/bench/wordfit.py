"""Was the word said? One number per word, from everything the ears give for it — fitted here.

David, Nov 26: "only tell me i didnt say a word if u know i didnt say it your wrong with that alot". Until v6.0 the
word marks came from a hand rule over absolute scores (rule.mark_of) and a small model fitted on Rabbi Alouf's clean
reading (app.word_pw): on a voice or a recording the heads hear less well, every score of a word that WAS said sinks,
and the word goes "not sure" (a hazzan's correct reading through a phone: a word not ticked on a third of the takes;
with noise: on five takes in six — bench/wordmarks.py).

What tells a skipped word from a poorly heard one is the CONTRAST inside the take: a hole in a line that is otherwise
heard. So each word is described by its own scores AND by the take's (the median of the other words), by the two
whole-line tests (is the line better without this word: on the letter head and on the phone ear), by how long it
lasts against the take's pace — and a logistic over these gives 'said' (0..1).

data: tables of words (word_rows): from the exams' kept answers (bench/replay.py's files; a skip exam marks the cut
word) and from the committed row files of Rabbi Alouf's and the archive's exams (tools/exam*_rows.json).
usage: wordfit.py table <out.json> <spec>...     spec = exam name (kept answers) | rows:<file in tools/>
       wordfit.py fit <table.json>... [OUT=w.json] [FEATS=a,b,..] [L2=1] [PRIOR=.02] [CV=1]
       wordfit.py eval <weights.json> <table.json>...
env:   DK_LAB_V = where the exams are"""
import sys, os, json, math, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
TOOLS = os.path.dirname(HERE); sys.path.insert(0, os.path.dirname(TOOLS))

import words as WD
take_facts, clip, nz, FEATS = WD.take_facts, WD.clip, WD.nz, WD.FEATS   # the facts of a word and the features over them: the server's own lines (words.py)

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
        if 'skip_t' in r and not (len(TW) == len(out['words'])): continue
        for i, (t, fc) in enumerate(zip(TW, take_facts(TW, F))):
            T.append({'src': spec, 'take': f"{r['per']}:{r['ps']}", 'i': i, 'w': t.get('w'), 'bad': int(i in P) if 'skip_t' in r or r.get('gone') is not None else 0,
                      'kind': 'skip' if 'skip_t' in r else ('gone' if r.get('gone') is not None else 'right'), 'mark': sm['marks'][i], 'why': sm['why'][i],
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

def said_of(x, W, names):
    z = sum(a * b for a, b in zip(W, vec(x, names))); return 1 / (1 + math.exp(-clip(z, -40, 40)))

def nofit(x):
    """the same word on a line with no hazzan: his fit is not among the facts"""
    return {**x, 'fit': None, 'm_fit': None, 'best': x['best3'], 'm_best': x['m_best3']}

def weights_for(T, names, l2, prior):
    """a logistic for 'said' (1) against 'not said' (0), the two classes weighed as if `prior` of all words were not said.
       NOFIT=1 (the default): every word that has a hazzan's fit is also learned without it, so that a line with no
       hazzan (a haftarah; a pizmon with no timed recording) is judged by the other facts, and not as a word whose
       hazzan sounds were not found"""
    if os.environ.get('NOFIT', '1') == '1': T = T + [nofit(x) for x in T if x['fit'] is not None]
    y = [1 - x['bad'] for x in T]; n1 = sum(y); n0 = len(y) - n1
    w8 = [((1 - prior) / n1) if v else (prior / n0) for v in y]; s = len(y) / sum(w8); w8 = [a * s for a in w8]
    return fit_logistic([vec(x, names) for x in T], y, w8, l2)

def curve(T, key='said'):
    """said words ticked at a few rates of not-said words ticked; not-said words called at a few rates of said words called"""
    S = sorted(x[key] for x in T if not x['bad']); B = sorted(x[key] for x in T if x['bad'])
    if not S or not B: return ''
    out = []
    for miss in (.02, .05, .10):   # the share of not-said words allowed a tick
        bar = B[min(len(B) - 1, int(math.ceil((1 - miss) * len(B))) - 1)] if miss > 0 else B[-1]
        bar = np.nextafter(bar, 1); out.append(f'{100 * miss:.0f}% of the gone ticked -> said ticked {100 * sum(v >= bar for v in S) / len(S):.1f}% (bar {bar:.3f})')
    for fa in (.0, .001, .003):    # the share of said words allowed a red
        k = int(math.floor(fa * len(S))); bar = S[k] if k < len(S) else S[-1]; bar = np.nextafter(bar, 0) if fa == 0 else bar
        out.append(f'{100 * fa:.1f}% of the said red -> gone red {100 * sum(v <= bar for v in B) / len(B):.1f}% (bar {bar:.3f})')
    return '; '.join(out)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'table':
        T = []
        for spec in sys.argv[3:]: R = word_rows(spec); T += R; print(f'{spec}: {len(R)} words, not said {sum(x["bad"] for x in R)}')
        json.dump(T, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
    elif cmd in ('fit', 'eval'):
        names = os.environ['FEATS'].split(',') if os.environ.get('FEATS') else list(FEATS); l2 = float(os.environ.get('L2', 1)); prior = float(os.environ.get('PRIOR', .02))
        if cmd == 'fit':
            T = [x for f in sys.argv[2:] for x in json.load(open(f, encoding='utf-8'))]; T = [x for x in T if x['n'] >= 1 and x['kind'] in ('right', 'skip', 'gone', 'intact')]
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
            M = json.load(open(sys.argv[2])); names, W = M['names'], M['w']
            for f in sys.argv[3:]:
                T = [x for x in json.load(open(f, encoding='utf-8')) if x['n'] >= 1]
                for x in T: x['said'] = said_of(x, W, names)
                for src in sorted({x['src'] for x in T}):
                    G = [x for x in T if x['src'] == src]; print(f'{src}: {len(G)} words, {sum(x["bad"] for x in G)} not said: {curve(G)}')
