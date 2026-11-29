"""The word marks on an exam's kept answers (bench/replay.py's files): every word of a correct reading that the page
does not tick is a wrong call — the reader said it. David, Nov 26: "only tell me i didnt say a word if u know i didnt
say it your wrong with that alot". This counts how often, on which takes, and by which line of the rule.

usage: wordmarks.py <exam name> [...]        TABLE=1: also write table_words_<exam>.json (one row per word, its facts)
env:   DK_LAB_V = where the exams are"""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as RP
rule = RP.rule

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
        out = r['out']; sm = rule.summarize(out); TW = out['take']['words']; F = out.get('fit') or None
        for i, t in enumerate(TW):
            f = F[i] if F and i < len(F) else None
            T.append({'per': r['per'], 'ps': r['ps'], 'i': i, 'w': t.get('w'), 'nw': len(TW), 'mark': sm['marks'][i], 'why': sm['why'][i], 'clean': sm['clean'], 'cant': sm['cant_hear'],
                      'wrong': sm['line_wrong'], 'nosp': sm['no_speech'], 'head': sm['head'], 'gap': sm['gap'], 'snr': sm['snr'], 'line': why_unsure(t, f, sm['clean']),
                      'n': t.get('n'), 'skel': t.get('skel'), 'hskel': t.get('hskel'), 'vskel': t.get('vskel'), 'kept': t.get('kept'), 'pw': t.get('pw'), 'drop': t.get('drop'), 'swap': t.get('swap'),
                      'drop_ph': t.get('drop_ph'), 'swap_ph': t.get('swap_ph'), 'fit': f.get('fit') if f else None, 't0': t.get('t0'), 't1': t.get('t1'),
                      'nph': len(t.get('phones') or []), 'ncons': sum(1 for c in (t.get('cons') or []) if (c.get('p') or 0) >= .3), 'nvow': len(t.get('vow') or []),
                      'vp': [round(s.get('p') or 0, 3) for s in (t.get('vow') or [])]})
    return T

if __name__ == '__main__':
    for exam in sys.argv[1:]:
        rows = RP.load(exam); T = word_rows(rows); pct = RP.pct
        takes = collections.defaultdict(list)
        for x in T: takes[(x['per'], x['ps'])].append(x)
        W = [x for x in T if x['mark']]; n = len(W)
        print(f'== {exam}: {len(takes)} takes, {n} words with a mark (every one was said)')
        print(f'   not ticked: yellow "not sure" {pct(sum(x["mark"] == "unsure" for x in W), n)}, red {pct(sum(x["mark"] == "off" for x in W), n)}')
        tk = list(takes.values())
        print(f'   takes with a word not ticked: {pct(sum(any(x["mark"] in ("unsure", "off") for x in t) for t in tk), len(tk))}; with a red word: {pct(sum(any(x["mark"] == "off" for x in t) for t in tk), len(tk))}')
        for lab, sel in (('clean takes', lambda t: t[0]['clean']), ('not clean', lambda t: not t[0]['clean'] and not t[0]['cant'] and not t[0]['wrong'] and not t[0]['nosp']),
                         ('"could not make out the words"', lambda t: t[0]['cant']), ('"not this line"', lambda t: t[0]['wrong']), ('no singing heard', lambda t: t[0]['nosp'])):
            g = [t for t in tk if sel(t)]; ws = [x for t in g for x in t if x['mark']]
            if not g: continue
            print(f'     {lab:32s} {len(g):4d} takes: yellow {pct(sum(x["mark"] == "unsure" for x in ws), len(ws))}, red {pct(sum(x["mark"] == "off" for x in ws), len(ws))}; takes with one: {pct(sum(any(x["mark"] in ("unsure", "off") for x in t) for t in g), len(g))}')
        c = collections.Counter((x['mark'], x['why'] or x['line']) for x in W if x['mark'] != 'ok' and not (x['cant'] or x['wrong'] or x['nosp']))
        print('   by the line of the rule (takes with no whole-take headline): ' + '; '.join(f'{m} [{w}] {k}' for (m, w), k in c.most_common(12)))
        if os.environ.get('TABLE'):
            json.dump(T, open(os.path.join(RP.V, f'table_words_{exam}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
