"""The word marks on an exam's kept answers (bench/replay.py's files): every word of a correct reading that the page
does not tick is a wrong call — the reader said it. David, Nov 26: "only tell me i didnt say a word if u know i didnt
say it your wrong with that alot". This counts how often, on which takes, and by which line of the rule.

An exam with a planted skipped word (exam_voice.py PLANT=SKIP: cut out of the audio; exam_items.py GONE=1: written
into the text) also says what became of that word: "missing" (told), "couldn't hear", or ticked (missed). An exam of
takes of ANOTHER line (PLANT=LINE, WLINE=1) says what the page tells of each take and how many of the page's words —
none of them said — it ticks.

usage: wordmarks.py <exam name> [...]        TABLE=1: also write table_words_<exam>.json (one row per word, its facts)
env:   DK_LAB_V = where the exams are
       RATE=off: the marks of v6.0 (no 'said' on the words); RATE=<model json from wordfit.py>: a model being tried
       RULESETS='said=.8,gone=.9;said=.9,gone=.95': the same exams under other bars, one report each
       BRIEF=1: one line per exam
       RATE_FOLDS=<folds.json>: each sung take rated by the sung logistic fitted without its pizmon (wordfit.py sung FOLDS=)
       NO_RIVAL=1: the kept answers replayed without the rival-line evidence — a take of another line as a text with
       no other line to tell it by would get it (a line of free words; a pizmon whose other lines were not sent)"""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as RP
import words as WD
rule = RP.rule
RATE = os.environ.get('RATE')
if RATE and RATE != 'off': WD.MODEL = json.load(open(RATE))
# RATE_FOLDS=<folds.json from `wordfit.py sung ... FOLDS=`>: a sung take is rated by the sung logistic that was fitted
# WITHOUT its pizmon (and with the bar set on the others) — the honest count of a model on the takes it was fitted on
FOLDS = json.load(open(os.environ['RATE_FOLDS'])) if os.environ.get('RATE_FOLDS') else None
if os.environ.get('LKHOLE') and WD.MODEL: WD.MODEL = {**WD.MODEL, 'lkhole': [float(v) for v in os.environ['LKHOLE'].split(',')] if os.environ['LKHOLE'] != 'off' else None}   # (a trial of the hole rule's two numbers; off: without the rule)
def model_for(per):
    if not FOLDS or WD.MODEL is None: return None
    k = FOLDS['fold'].get(str(per))
    return {**WD.MODEL, FOLDS.get('key', 'sung'): FOLDS['models'][k]} if k is not None else None
def rated(out, per=None):
    """the answer with every word's 'said' as this checkout gives it (kept answers were made before the server did)"""
    for t in out['take']['words']: t.pop('said', None); t.pop('gone', None)
    out.pop('words_said', None)
    if os.environ.get('NO_RIVAL'): out['take'].pop('rival', None)   # as if the text had no other line to tell a wrong line by
    return out if RATE == 'off' else WD.rate_words(out, model_for(per))

def why_unsure(y, f, clean):
    """which line of rule.mark_of gave this word its mark (for the count; the mark itself comes from rule.marks_of)"""
    n = y.get('n') or 0; sk = y.get('skel'); ft = f.get('fit') if f else None
    if not n or sk is None: return 'no letters'
    kp = y.get('kept'); pw = y.get('pw'); hs = y.get('hskel')
    sure = clean and kp is not None and kp >= .75 and hs is not None and hs >= .6 and (pw is None or pw < .8)
    if n >= 2:
        if sk < .2 and (ft is None or ft < .15): return 'phone ear found nothing (skel<.2, no fit)'
        if clean and pw is not None and pw >= .95 and (ft is None or ft < .5): return 'pw>=.95'
        if sure: return 'sure'
        r = []
        if sk < .4: r.append('skel<.4')
        if ft is not None and ft < .2: r.append('fit<.2')
        if kp is not None and kp < .5: r.append('kept<.5')
        if pw is not None and pw >= .8: r.append('pw>=.8')
        return '+'.join(r) or 'ok'
    return 'short word, skel<.2' if sk < .2 and not sure else 'ok'

def word_rows(rows):
    """one row per word of the exam's takes: the page's mark and the facts a rule could read"""
    T = []
    for r in rows:
        out = rated(r['out'], r.get('per')); sm = rule.summarize(out); TW = out['take']['words']; F = out.get('fit') or None; P = set(r.get('planted') or []) if ('skip_t' in r or 'repl' in r or r.get('gone') or r.get('other')) else set()
        if 'wline' in r: P = set(range(len(TW)))   # the take of another line: none of the page's words was said
        for i, t in enumerate(TW):
            f = F[i] if F and i < len(F) else None
            T.append({'per': r['per'], 'ps': r['ps'], 'i': i, 'w': t.get('w'), 'nw': len(TW), 'bad': int(i in P), 'agree': r.get('agree') if i in P else None, 'said': t.get('said'), 'gone': t.get('gone'), 'mark': sm['marks'][i], 'why': sm['why'][i], 'clean': sm['clean'], 'cant': sm['cant_hear'],
                      'wrong': sm['line_wrong'], 'nosp': sm['no_speech'], 'head': sm['head'], 'gap': sm['gap'], 'snr': sm['snr'], 'line': why_unsure(t, f, sm['clean']),
                      'n': t.get('n'), 'skel': t.get('skel'), 'hskel': t.get('hskel'), 'vskel': t.get('vskel'), 'kept': t.get('kept'), 'pw': t.get('pw'), 'drop': t.get('drop'), 'swap': t.get('swap'),
                      'drop_ph': t.get('drop_ph'), 'swap_ph': t.get('swap_ph'), 'fit': f.get('fit') if f else None, 't0': t.get('t0'), 't1': t.get('t1'),
                      'nph': len(t.get('phones') or []), 'ncons': sum(1 for c in (t.get('cons') or []) if (c.get('p') or 0) >= .3), 'nvow': len(t.get('vow') or []),
                      'vp': [round(s.get('p') or 0, 3) for s in (t.get('vow') or [])]})
    return T

def report_wline(exam, T):
    """takes of ANOTHER line (exam_voice.py PLANT=LINE, exam_items.py WLINE=1): what the page says of each take, and how
       many of the page's words — none of which was said — it ticks"""
    takes = collections.defaultdict(list)
    for x in T: takes[(x['per'], x['ps'])].append(x)
    c = collections.Counter(); wt = wn = 0
    for t in takes.values():
        m = [x['mark'] for x in t if x['mark']]; sh = sum(v == 'ok' for v in m) / max(1, len(m))
        c['"not this line"' if t[0]['wrong'] else 'no singing heard' if t[0]['nosp'] else '"could not make out the words"' if t[0]['cant'] else 'most words ticked' if sh >= .8 else 'half ticked' if sh >= .5 else 'some ticked' if sh > 0 else 'no word ticked'] += 1
        if not (t[0]['wrong'] or t[0]['nosp']): wt += sum(v == 'ok' for v in m); wn += len(m)
    print(f'{exam:18s} {len(takes):4d} takes of another line | ' + ', '.join(f'{k} {c[k]}' for k in ('"not this line"', 'no singing heard', '"could not make out the words"', 'no word ticked', 'some ticked', 'half ticked', 'most words ticked') if c[k])
          + f' | where the line is not told: its words ticked {100 * wt / max(1, wn):.1f}% of {wn}, red {sum(x["mark"] == "off" for t in takes.values() if not (t[0]["wrong"] or t[0]["nosp"]) for x in t)}')
    return T

def report(exam, rows, brief=False):
    T = word_rows(rows); pct = RP.pct; cutx = any('skip_t' in r or 'repl' in r for r in rows)
    if any('wline' in r for r in rows): return report_wline(exam, T)
    takes = collections.defaultdict(list)
    for x in T: takes[(x['per'], x['ps'])].append(x)
    # as wordfit.usable: a planted word of one consonant is not counted (its cut often misses it, and so short a word is
    # never called missing), nor the two words next to a cut in the audio (said, but clipped by a cut a little off)
    for t in takes.values():
        cut = next((x['i'] for x in t if x['bad']), None)
        for x in t:
            if (x['bad'] and (x['n'] or 0) < 2) or (cutx and not x['bad'] and cut is not None and abs(x['i'] - cut) == 1): x['mark'] = ''
    W = [x for x in T if x['mark'] and not x['bad']]; n = len(W); B = [x for x in T if x['bad'] and x['mark']]; tk = list(takes.values())
    grey = sum(x['mark'] == 'unsure' for x in W); red = sum(x['mark'] == 'off' for x in W); said = lambda t: [x for x in t if not x['bad']]
    tg = sum(any(x['mark'] in ('unsure', 'off') for x in said(t)) for t in tk); tr = sum(any(x['mark'] == 'off' for x in said(t)) for t in tk)
    gone = (f' | the planted word: missing {pct(sum(x["mark"] == "off" for x in B), len(B))}, could not hear {100 * sum(x["mark"] == "unsure" for x in B) / max(1, len(B)):.1f}%, ticked {100 * sum(x["mark"] == "ok" for x in B) / max(1, len(B)):.1f}%') if B else ''
    # a sung plant (exam_pizmon.py): where the server's span of the word and the path's agree, the plant surely hit the word
    A = [x for x in B if x.get('agree') is not None and x['agree'] >= float(os.environ.get('AGREE', .6))]
    if A: gone += f' — of the {len(A)} whose two placements agree: missing {sum(x["mark"] == "off" for x in A)}, ticked {sum(x["mark"] == "ok" for x in A)}'
    if brief:
        print(f'{exam:18s} {len(tk):4d} takes | said words: not ticked {100 * (grey + red) / max(1, n):5.1f}% (red {red:3d} = {100 * red / max(1, n):.2f}%) | takes with one not ticked {100 * tg / len(tk):5.1f}%, with a red {100 * tr / len(tk):4.1f}%{gone}'); return T
    print(f'== {exam}: {len(takes)} takes, {n} words that were said' + (f', {len(B)} skipped' if B else ''))
    print(f'   said words not ticked: "could not hear" {pct(grey, n)}, red {pct(red, n)}')
    print(f'   takes with a said word not ticked: {pct(tg, len(tk))}; with a said word red: {pct(tr, len(tk))}')
    if B: print('  ' + gone)
    for lab, sel in (('clean takes', lambda t: t[0]['clean']), ('not clean', lambda t: not t[0]['clean'] and not t[0]['cant'] and not t[0]['wrong'] and not t[0]['nosp']),
                     ('"could not make out the words"', lambda t: t[0]['cant']), ('"not this line"', lambda t: t[0]['wrong']), ('no singing heard', lambda t: t[0]['nosp'])):
        g = [t for t in tk if sel(t)]; ws = [x for t in g for x in said(t) if x['mark']]; bs = [x for t in g for x in t if x['bad'] and x['mark']]
        if not g: continue
        print(f'     {lab:32s} {len(g):4d} takes: said words grey {pct(sum(x["mark"] == "unsure" for x in ws), len(ws))}, red {pct(sum(x["mark"] == "off" for x in ws), len(ws))}; takes with one: {pct(sum(any(x["mark"] in ("unsure", "off") for x in said(t)) for t in g), len(g))}'
              + (f'; skipped: missing {sum(x["mark"] == "off" for x in bs)}, could not hear {sum(x["mark"] == "unsure" for x in bs)}, ticked {sum(x["mark"] == "ok" for x in bs)} of {len(bs)}' if bs else ''))
    c = collections.Counter((x['mark'], x['why'] or x['line']) for x in W if x['mark'] != 'ok' and not (x['cant'] or x['wrong'] or x['nosp']))
    if RATE == 'off': print('   by the line of the rule (takes with no whole-take headline): ' + '; '.join(f'{m} [{w}] {k}' for (m, w), k in c.most_common(12)))
    return T

if __name__ == '__main__':
    sets = [dict((k, float(v)) for k, v in (kv.split('=') for kv in rs.split(','))) for rs in os.environ['RULESETS'].split(';')] if os.environ.get('RULESETS') else [None]
    for rs in sets:
        if rs: rule.RULE.update(rs); print(f'---- {rs}')
        for exam in sys.argv[1:]:
            T = report(exam, RP.load(exam), bool(os.environ.get('BRIEF')))
            if os.environ.get('TABLE'): json.dump(T, open(os.path.join(RP.V, f'table_words_{exam}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
