"""The accuracy alarm: every committed exam row through today's rules (rule.py for the words, letters.py for the letter
checker), tallied, and compared with tools/rule_baseline.json. The word rows are tallied twice (v6.1): as a server
before v6.1 sends them (the rule of v6.0 — these numbers must never move again), and with each word rated by words.py
as a v6.1 server rates it ('<file> rated': the weights and the two bars) — and, a file with Whisper's facts, as a server
with no hazzan rates the same takes ('<file> rated, no hazzan': v6.5); each tally counts the strict switch's marks too
(rule.strict_of: 'strict_on', 'strict_right', 'strict_wrong'; v6.5.2). Any change in a tally fails, and the changed numbers
are printed, so a change to a rule cannot move the measured numbers without someone deciding it should (then run
with --update and commit the new baseline with the change). No models: numpy only, seconds.
It catches changes to the RULES only. A new head or model changes the rows themselves: that needs the audio exams.
usage: rule_baseline.py [--update]"""
import sys, os, json, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
sys.path.insert(0, ROOT)
import rule, words as WD
import letters as LT
BASE = os.path.join(HERE, 'rule_baseline.json')

def lines_of(R):
    """rows (one per word) -> lines, keyed as tools/exam_report.py keys them"""
    L = collections.defaultdict(dict)
    for r in R: L[(r['case'], r.get('per', r.get('pid', r.get('f'))), r.get('ps', r.get('line', 0)), r.get('rec', ''))][r['k']] = r
    return [[v[i] for i in sorted(v)] for v in L.values()]

def words_suite(R, rated=False, nohaz=False):
    """per case: takes, clean / wrong line / cannot hear, and the right and the changed words by mark — lenient, and
       strict (rule.strict_of, the page's switch: strict_on takes, strict_right / strict_wrong by mark; v6.5.2).
       nohaz (v6.5): the same takes as a server with NO hazzan would have answered them — nothing of his fit, of the
       likeness to his sound or of Whisper's frames against him; Whisper's opinion of the take's own words stays"""
    out = {}
    for TW in lines_of(R):
        F = [{'fit': t.get('fit')} for t in TW] if (any(t.get('fit') is not None for t in TW) and not nohaz) else None
        rival = {'gain': TW[0]['rival'], 'head': TW[0].get('rival_head')} if TW and TW[0].get('rival') is not None else None
        if rated:
            # (copies: the rows stay as they are; v6.2: the rival-line evidence opens the tick's second guard; v6.3: a row file of a
            #  server that sends the likeness to the hazzan — 'lk', 'lkc', 'lkst' — and the phone ear's writing, as the answer had them)
            W2 = [dict(t) for t in TW]
            for t in W2:
                if isinstance(t.get('cons'), str): t['cons'] = [{'c': c} for c in t['cons']]
                if isinstance(t.get('phones'), str): t['phones'] = t['phones'].split(' ') if t['phones'] else []
            like = [{'like': t.get('lk'), 'c': t.get('lkc'), 'st': t.get('lkst')} for t in TW] if any(t.get('lk') is not None for t in TW) else None
            # (v6.4: ... and Whisper's facts — 'wg', 'wgh', 'wlp', 'wl', 'wlc', 'wlst' — where the answer had them)
            wh = {'g': [t.get('wg') for t in TW], 'gh': [t.get('wgh') for t in TW], 'lp': [t.get('wlp') for t in TW],
                  'like': [{'like': t.get('wl'), 'c': t.get('wlc'), 'st': t.get('wlst')} for t in TW]} if any(t.get('wg') is not None for t in TW) else None
            if nohaz: like = None; wh = {'g': wh['g'], 'lp': wh['lp']} if wh else None
            ans = {'take': {'words': W2, 'rival': rival}, 'fit': F, 'like': like, 'wh': wh}
            # (v6.5) ... and the guard: a hazzan clip in which Whisper finds none of the page's words is set aside, as the server does
            d = WD.hazzan_doubt(ans)
            if d: WD.no_hazzan(ans, d); F = None
            TW = WD.rate_words(ans)['take']['words']
        clean = rule.clean_of(TW); marks, why, lw, cant = rule.marks_of(TW, F, TW[0].get('gap'), clean, rival)
        sm, _, son = rule.strict_of(marks, why, clean, cant)
        c = out.setdefault(TW[0]['case'], {'takes': 0, 'clean': 0, 'vclean': 0, 'line_wrong': 0, 'cant_hear': 0, 'strict_on': 0, **{k: collections.Counter() for k in ('right', 'wrong', 'strict_right', 'strict_wrong')}})
        c['takes'] += 1; c['clean'] += clean; c['vclean'] += rule.vclean_of(TW, TW[0].get('gap'), clean, True) and not cant; c['line_wrong'] += lw; c['cant_hear'] += cant; c['strict_on'] += son   # vclean: as if the line had nikud (the lower bar's reach)
        for t, m, s in zip(TW, marks, sm):
            if (t.get('n') or 0) < 1: continue
            c['wrong' if t.get('bad') else 'right'][m or 'ok'] += 1; c['strict_wrong' if t.get('bad') else 'strict_right'][s or 'ok'] += 1
    return {k: {**v, **{x: dict(sorted(v[x].items())) for x in ('right', 'wrong', 'strict_right', 'strict_wrong')}} for k, v in sorted(out.items())}

def letters_suite(R):
    """per letter, variant and source (al = Rabbi Alouf, il = Israelis): the verdicts letters.verdict gives"""
    out = collections.defaultdict(collections.Counter)
    for r in R:
        L = LT.BY_C.get(r['c'])
        if not L: continue
        want = r.get('var') if L.get('want') else None
        out[f"{r['src']} {r['c']} {want or ''}".strip()][LT.verdict(r['c'], want, r)['v']] += 1
    return {k: dict(sorted(v.items())) for k, v in sorted(out.items())}

def tally():
    T = {}
    for f in sorted(glob.glob(os.path.join(HERE, '*_rows.json'))):
        name = os.path.basename(f)
        if name.startswith('letters_rows'):
            if name == 'letters_rows.json': T[name] = letters_suite(json.load(open(f, encoding='utf-8')))   # v0/v1/vav are older studies
            continue
        R = json.load(open(f, encoding='utf-8')); T[name] = words_suite(R)
        if WD.MODEL is not None: T[name + ' rated'] = words_suite(R, True)
        # (v6.5) a row file with Whisper's facts: the same takes with no hazzan (words.MODEL['sungn'])
        if WD.MODEL is not None and WD.MODEL.get('sungn') and any(r.get('wg') is not None for r in R): T[name + ' rated, no hazzan'] = words_suite(R, True, True)
    return json.loads(json.dumps(T))   # Counters -> plain dicts, keys as strings

def diff(a, b, path=''):
    """the leaves that differ between two nested dicts, as 'path: old -> new'"""
    out = []
    for k in sorted(set(a) | set(b), key=str):
        p = f'{path}/{k}' if path else str(k)
        x, y = a.get(k), b.get(k)
        if isinstance(x, dict) and isinstance(y, dict): out += diff(x, y, p)
        elif x != y: out.append(f'{p}: {x} -> {y}')
    return out

if __name__ == '__main__':
    now = tally()
    if '--update' in sys.argv:
        json.dump(now, open(BASE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True); open(BASE, 'a').write('\n')
        print('baseline written:', ', '.join(now)); sys.exit(0)
    if not os.path.exists(BASE): print('no baseline yet: run with --update'); sys.exit(1)
    D = diff(json.load(open(BASE, encoding='utf-8')), now)
    if D:
        print(f'{len(D)} numbers changed against tools/rule_baseline.json:'); print('\n'.join('  ' + d for d in D))
        print('If the change is meant, run tools/rule_baseline.py --update and commit the new baseline with it.'); sys.exit(1)
    print('rule baseline: no change (' + ', '.join(f'{k}: {sum(c["takes"] for c in v.values()) if "takes" in next(iter(v.values()), {}) else sum(sum(c.values()) for c in v.values())}' for k, v in now.items()) + ')')
