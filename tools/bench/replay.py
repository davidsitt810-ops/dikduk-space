"""The page's verdicts replayed offline from an exam's kept answers (tools/exam_voice.py with FULLOUT=1: the server's
whole answer for every take), with this checkout's own code — rule.summarize, vowels.vowel_notes — no server, seconds
instead of hours.

Why one run serves many exams: the take's vowel slots come from the audio and the line's letters alone (app.analyse);
the nikud only says which vowel each slot should be. So ONE run of the server per kind of recording (as recorded, on
a phone, with noise), with the hazzan, holds everything for
  - the reader's correct reading: every note is false (kind "right": the answer as it is, hazzan and all)
  - each planted mistake (tools/plant.py: EI EA IE OU UO, one planted word per pasuk, no hazzan — he says the vowel
    right, as the reader does, and the cross-check would hide the planted word): the answer rewritten as `exam_voice.py
    PLANT=<kind> PLANT_ONE=1 NO_REF=1` gets it from the server (--check compares the two, take for take)
  - any rule on top: pass another summarize() to tally(), or change rule.py and run this again

usage: replay.py <exam name> [...]                 the correct reading and the five planted kinds under rule.summarize
       replay.py --check <exam name> <planted exam name> <kind>     the replay against a planted run of the server
       replay.py --live <exam name> [...]      an exam from a server that rates its notes: the same trust here?
env:   DK_LAB_V = the folder with exam_<name>.full.jsonl[.gz] (default: tools/)
       RULESETS = 'vp=.4;vp=.5'   the same exams under other values of rule.RULE, one report each
       TRUST = <json of weights from bench/trust.py> to try them, or 'off' for the take's gate alone (v5.9)
       PHNOTES = off: without the phone ear's own notes (v6.5: vowels.phone_notes), as a server before v6.5"""
import sys, os, json, gzip, math, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.dirname(HERE))
import rule, vowels as VW, nikud as NK, words as WD
from plant import planter, KINDS
V = os.environ.get('DK_LAB_V') or os.path.dirname(HERE)
PLANT = {k: planter(k) for k in KINDS}
ORDER = ('EI', 'EA', 'IE', 'OU', 'UO')

def wilson(k, n, z=1.96):
    if not n: return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (100 * max(0, c - h), 100 * min(1, c + h))
def pct(k, n):
    lo, hi = wilson(k, n); return f'{k}/{n} = {100 * k / max(1, n):.1f}% ({lo:.1f}–{hi:.1f})'

# Sung takes (exam_pizmon.py) that are not the line they are filed as: the archive's line times are off for that second
# recording — the bench checked its own labels (exam_pizmon.py rivalpage; LAB_NOTES §45): four are another line of the
# pizmon, one holds two lines. And three more found by SOUND (§46: every take that is unlike the hazzan's line as
# filed was laid against every line of his recording, and the one it was like was then checked as the page): pizmon
# 153 lines 3 and 4 are its lines 4 and 5, pizmon 389 line 0 is its line 1. Left out of every count and every fit
# (PZ_ALL=1: kept).
PZ_BAD = {(148, 1), (34, 18), (438, 1), (69, 0), (220, 12), (153, 3), (153, 4), (389, 0)}

def no_hazzan(out):
    """a kept answer as the server would have given it for the same take with NO hazzan (no ref sent): nothing of his
       line, his phones or his sound in it, and of Whisper's facts only what it made of the take (v6.5:
       words.no_hazzan, which the server itself uses on a doubted clip). The take's own analysis is the same with a
       hazzan or without. (A copy: the kept answer stays as it is)"""
    return WD.no_hazzan(dict(out))

def guarded(out, model=None):
    """a kept answer of a server before v6.5 as a v6.5 server gives it: a hazzan clip that Whisper does not find the
       page's words in is set aside (words.hazzan_doubt), and the take is then a line with no hazzan"""
    d = WD.hazzan_doubt(out, model)
    return WD.no_hazzan(dict(out), d) if d else out

def load(name):
    """an exam's takes with the server's whole answer: [{'per', 'ps', 'nikud', 'out', ...}] (a run still going: what it has).
       NOHAZ=1: every answer as it would be with no hazzan (no_hazzan). GUARD=off: without v6.5's guard against a
       hazzan clip that is not its line (as a server before v6.5 answered; otherwise the guard is applied here too).
       SUNGV=on: a sung line's vowel notes against the hazzan kept (they are off since v6.5: app.SUNG_VOWELS)"""
    p = os.path.join(V, f'exam_{name}.full.jsonl'); op = open
    if not os.path.exists(p): p += '.gz'; op = gzip.open
    rows, seen = [], set(); sung = name.startswith('pz') and not os.environ.get('PZ_ALL')
    for l in op(p, 'rt', encoding='utf-8'):
        if not l.strip(): continue
        try: r = json.loads(l)
        except ValueError: continue   # the line being written
        if sung and (r['per'], r['ps']) in PZ_BAD: continue
        if (r['per'], r['ps']) not in seen: seen.add((r['per'], r['ps'])); rows.append(r)
    if os.environ.get('NOHAZ') == '1':
        for r in rows: r['out'] = no_hazzan(r['out'])
    elif os.environ.get('GUARD') != 'off':
        for r in rows: r['out'] = guarded(r['out'])
    if os.environ.get('SUNGV') != 'on':   # (v6.5) a sung line's vowel notes against the hazzan are off (app.SUNG_VOWELS): a kept answer that has them is read without them
        for r in rows:
            if not r.get('nikud') and r['out'].get('vowels') is not None and r['out'].get('vowels_nikud') is None:
                r['out'] = {k: v for k, v in r['out'].items() if k != 'vowels'}; r['out']['vowels_off'] = 'sung'
    return rows

def planted(row, kind):
    """the server's answer as it would be for the line with one word rewritten and no hazzan -> (answer, [planted word])"""
    assert 'planted' not in row, 'replay a planted kind from a run of the correct reading'
    out = dict(row['out']); nik, idx, _ = PLANT[kind](row['nikud'], random.Random(row['per'] * 1000 + row['ps']))
    for k in ('ref', 'fit', 'ref_err', 'vowels', 'vowels_nikud'): out.pop(k, None)
    pv = NK.parse_verse(nik)
    if len(pv) == len(out['words']):   # as app.run_check
        ctx = VW.vowel_context(pv); exp = {i: VW.expected_vowels(us, ctx['stress'][i]) for i, (_, _, us) in enumerate(pv)}
        _, vn = VW.vowel_notes({i: w.get('vow', []) for i, w in enumerate(out['take']['words'])}, None, exp, {i: l for i, (_, l, _) in enumerate(pv)}, ctx)
        if PHNOTES: vn = VW.phone_notes(vn, out['take']['words'], out['take'].get('phones'), exp, {i: l for i, (_, l, _) in enumerate(pv)}, None, ctx)   # (v6.5) as app.run_check
        out['vowels_nikud'] = {str(i): v for i, v in vn.items()}
    return opinion(out), idx, nik

PHNOTES = os.environ.get('PHNOTES') != 'off'   # PHNOTES=off: without the phone ear's own notes (a server before v6.5)
def with_phone_notes(out, nikud):
    """a kept answer of a server before v6.5 with the phone ear's own notes added (vowels.phone_notes), as a v6.5
       server gives them: the nikud's notes it has, and the hazzan's slots for the cross-check. A copy"""
    if not PHNOTES or not nikud or out.get('vowels_nikud') is None: return out
    pv = NK.parse_verse(nikud)
    if len(pv) != len(out['words']): return out
    ctx = VW.vowel_context(pv); exp = {i: VW.expected_vowels(us, ctx['stress'][i]) for i, (_, _, us) in enumerate(pv)}
    RW = (out.get('ref') or {}).get('words') or []; haz = {i: w.get('vow', []) for i, w in enumerate(RW)} if RW else None
    vn = {int(k): [d for d in ds if d.get('src') != 'ph'] for k, ds in out['vowels_nikud'].items()}; vn = {k: ds for k, ds in vn.items() if ds}
    vn = VW.phone_notes(vn, out['take']['words'], out['take'].get('phones'), exp, {i: l for i, (_, l, _) in enumerate(pv)}, haz, ctx)
    out = dict(out); out['vowels_nikud'] = {str(k): v for k, v in vn.items()}
    return out

def opinion(out):
    """the server's last step on the vowel notes, done here: on an answer kept before the server did it, or rewritten for
       a planted line, or rated by the server with other weights than this checkout's (TRUST=off, a json to try) — the
       notes are stripped of what a server gave them and rated again (rule.rate_notes, the lines app.run_check runs).
       --live checks that a rating server and these lines give the same numbers (the notes' trust; v6.1: each word's
       'said' and 'gone')"""
    for k in ('vowels', 'vowels_nikud'):
        for ds in (out.get(k) or {}).values():
            for d in ds:
                for f in (('p',) if d.get('src') == 'ph' else ('ph', 'phc', 'phd', 'p')): d.pop(f, None)   # (v6.5: a note the phone ear made itself keeps what it heard)
    out.pop('vowels_trust', None); out.pop('vowels_2nd', None)
    # (v6.1) and each word's 'said' (words.rate_words): the marks, and with them the notes a red word loses, are this checkout's
    for t in out['take']['words']: t.pop('said', None); t.pop('gone', None)
    out.pop('words_said', None); WD.rate_words(out)
    return rule.rate_notes(out)

def answer(row, kind=None):
    """-> (the server's answer for this kind, the planted words)"""
    if kind is None: return opinion(with_phone_notes(row['out'], row.get('nikud'))), []
    out, idx, _ = planted(row, kind); return out, idx

def tally(rows, kind, summarize=rule.summarize):
    """-> Counter: takes n, those with the vowels checked; the planted words P and those told (a vowel note on the
       word, or the word red); the other words W and those with a vowel note (all false; for the correct reading
       every word is "other")"""
    c = collections.Counter()
    for r in rows:
        out, P = answer(r, kind); P = set(P); sm = summarize(out); S = {v['i'] for v in sm['vowels']}; m = sm['marks']
        c['n'] += 1; c['vclean'] += bool(sm['vclean']); c['vlost'] += bool(sm.get('vlost')); c['noisy'] += bool(sm.get('noisy'))
        if kind and not P: c['no_plant'] += 1; continue
        c['P'] += len(P); c['told'] += sum(1 for i in P if i in S or m[i] == 'off'); c['noted_p'] += len(P & S)
        c['W'] += sum(1 for i, x in enumerate(m) if x and i not in P); c['noted'] += len(S - P)
        c['red'] += sum(1 for i, x in enumerate(m) if x == 'off' and i not in P); c['unsure'] += sum(1 for i, x in enumerate(m) if x == 'unsure' and i not in P)
        if not sm['vclean']:   # the takes under the gate, where v5.9 showed no vowel note at all (can't-hear and no-speech takes among them)
            c['P_u'] += len(P); c['told_u'] += sum(1 for i in P if i in S or m[i] == 'off'); c['W_u'] += sum(1 for i, x in enumerate(m) if x and i not in P); c['noted_u'] += len(S - P)
    return c

def report(name, summarize=rule.summarize, label=''):
    rows = load(name); c = tally(rows, None, summarize)
    print(f'== {name}{label}: {c["n"]} takes; vowels checked on {pct(c["vclean"], c["n"])}; the noise line {c["noisy"]}, the not-checked line {c["vlost"]}')
    print(f'   correct reading: words with a vowel note (all false) {pct(c["noted"], c["W"])}; red {c["red"]}, not sure {pct(c["unsure"], c["W"])}')
    under = f'   on the takes under the gate ({c["n"] - c["vclean"]}): false notes {pct(c["noted_u"], c["W_u"])}'
    tot = collections.Counter()
    for k in ORDER:
        c = tally(rows, k, summarize); tot.update({x: c[x] for x in ('P', 'told', 'noted_p', 'P_u', 'told_u')})
        if not os.environ.get('BRIEF'): print(f'   planted {k}: told {pct(c["told"], c["P"])} (by a note {c["noted_p"]}); other words noted {pct(c["noted"], c["W"])}')
    print(f'   all five kinds: told {pct(tot["told"], tot["P"])} (by a note {tot["noted_p"]})')
    print(under + f'; planted told {pct(tot["told_u"], tot["P_u"])}')

def check(name, planted_name, kind):
    """the replay of a planted kind against the server's own run of it (exam_voice.py PLANT=<kind> PLANT_ONE=1 NO_REF=1)"""
    A = {(r['per'], r['ps']): r for r in load(name)}; n = bad = 0
    key = lambda sm: (sm['marks'], sm['why'], sm['clean'], sm['vclean'], sm['noisy'], sm.get('vlost'), sorted((v['i'], v['k'], v['you'], v['ref'], v['against']) for v in sm['vowels']))
    for q in load(planted_name):
        r = A.get((q['per'], q['ps']))
        if r is None: continue
        out, idx, nik = planted(r, kind); n += 1; opinion(q['out'])   # (an answer from before v6.0 gets the opinions the same way)
        same = nik == q['nikud'] and idx == q['planted'] and key(rule.summarize(out)) == key(rule.summarize(q['out'])) and out.get('vowels_nikud') == q['out'].get('vowels_nikud')
        if not same:
            bad += 1
            if bad <= 5: print(f"  differs {q['per']}:{q['ps'] + 1}: planted {q['planted']} / {idx}; server {q['out'].get('vowels_nikud')}; replay {out.get('vowels_nikud')}")
    print(f'{name} replayed as {kind} against {planted_name}: {n - bad} of {n} takes the same (the planted line, its words, the nikud notes, and all the page shows: marks, gates, vowel notes)')
    return bad == 0 and n > 0

def live(name):
    """an exam run on a server that rates its notes (v6.0): does the replay give every note the same second opinion and
       the same trust? The notes are stripped and rated again here (rule.rate_notes) — the server's own lines, but its
       numbers went through JSON and this checkout may have other weights: this is the check that they are the same"""
    import copy
    n = bad = notes = 0
    for r in load(name):
        out = r['out']
        if not out.get('vowels_trust'): continue
        n += 1; mine = copy.deepcopy(out)
        for k in ('vowels', 'vowels_nikud'):
            for ds in (mine.get(k) or {}).values():
                for d in ds:
                    for f in ('ph', 'phc', 'phd', 'p'): d.pop(f, None)
        rule.rate_notes(mine); same = all(mine.get(k) == out.get(k) for k in ('vowels', 'vowels_nikud')); notes += sum(len(ds) for k in ('vowels', 'vowels_nikud') for ds in (out.get(k) or {}).values())
        if not same:
            bad += 1
            if bad <= 3: print(f"  differs {r['per']}:{r['ps'] + 1}: server {out.get('vowels_nikud')}\n      replay {mine.get('vowels_nikud')}")
    print(f'{name}: {n - bad} of {n} takes rated by the server carry the replay\'s opinions and trust on every note ({notes} notes)')
    return live_words(name) and bad == 0 and n > 0

def live_words(name):
    """an exam run on a server that rates its words (v6.1): does every word carry the 'said' and 'gone' these lines give
       it? The numbers are stripped and made again here (words.rate_words). A server before v6.1 rates no word: nothing
       to compare, and that is said."""
    import copy, words as WD
    n = bad = nw = 0
    for r in load(name):
        out = r['out']
        if not out.get('words_said'): continue
        n += 1; mine = copy.deepcopy(out)
        for t in mine['take']['words']: t.pop('said', None); t.pop('gone', None)
        WD.rate_words(mine)
        diff = [(t.get('w'), t.get('said'), t.get('gone'), u.get('said'), u.get('gone')) for t, u in zip(out['take']['words'], mine['take']['words']) if (t.get('said'), t.get('gone')) != (u.get('said'), u.get('gone'))]
        nw += sum(1 for t in out['take']['words'] if t.get('said') is not None)
        if diff:
            bad += 1
            if bad <= 3: print(f"  differs {r['per']}:{r['ps'] + 1}: (word, the server's said and gone, the replay's) {diff[:3]}")
    print(f'{name}: {n - bad} of {n} takes rated by the server carry the replay\'s "said" and "gone" on every word ({nw} words)' if n else f'{name}: its server rated no word (before v6.1)')
    return bad == 0

def ruleset(spec):
    """'vp=.4' -> rule.RULE changed for this run"""
    for kv in (spec or '').split(','):
        if kv: k, v = kv.split('='); assert k in rule.RULE, k; rule.RULE[k] = float(v)

if __name__ == '__main__':
    if sys.argv[1] == '--check': sys.exit(0 if check(*sys.argv[2:5]) else 1)
    if sys.argv[1] == '--live': sys.exit(0 if all([live(nm) for nm in sys.argv[2:]]) else 1)
    sets = os.environ['RULESETS'].split(';') if os.environ.get('RULESETS') else ['']   # e.g. RULESETS='vp=.4;vp=.5;vp=.6'
    if os.environ.get('TRUST'):   # TRUST=<json from bench/trust.py> (weights to try before they are written into vowels.py); TRUST=off: no trust, the take's gate as in v5.9
        VW.TRUST_W = None if os.environ['TRUST'] == 'off' else json.load(open(os.environ['TRUST']))['w']
    base = dict(rule.RULE)
    for name in sys.argv[1:]:
        for sp in sets:
            rule.RULE.clear(); rule.RULE.update(base); ruleset(sp); report(name, label=f'  [{sp}]' if sp else '')
