"""An exam's kept answers as a committed row file (one row per word), for tools/rule_baseline.py — the accuracy alarm
reads every tools/*_rows.json through today's rules and fails when a tally moves. The sung exams of v6.3 go in this
way (tools/exam_sung_rows.json), so that the sung line's own logistic and the likeness to the hazzan (words.py)
cannot move the measured numbers without someone deciding it should.

usage: rows_out.py <out rows.json> <exam> [<exam> ...]        DK_LAB_V = where the exams are
A row: the word's facts as the server sent them (what words.take_facts and rule.marks_of read), the take's (gap,
rival, rival_head — on every row, as the older row files have them), 'lk' / 'lkc' / 'lkst' (the word against the
hazzan's own sound), 'wg' / 'wgh' / 'wlp' / 'wl' / 'wlc' / 'wlst' (v6.4: Whisper's facts, where the answer has them), 'case' (right, wrongline, skip, replace), 'bad' (the word was not said), 'pid', 'line', 'rec', 'k'."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as RP
KEEP = ('w', 'n', 'skel', 'hskel', 'vskel', 'kept', 'pw', 'drop', 'swap', 'drop_ph', 'swap_ph', 't0', 't1')
def rows_of(name):
    out = []
    for r in RP.load(name):
        o = r['out']; TW = o['take']['words']; tk = o['take']; rv = tk.get('rival') or {}; F = o.get('fit') or []; LK = o.get('like') or []; WH = o.get('wh') or {}; WL = WH.get('like') or []
        case = 'skip' if 'skip_t' in r else 'replace' if 'repl' in r else 'wrongline' if 'wline' in r else 'right'
        P = set(range(len(TW))) if case == 'wrongline' else set(r.get('planted') or [])
        for k, t in enumerate(TW):
            d = {a: t.get(a) for a in KEEP}
            d['cons'] = ''.join(c.get('c') or '' for c in (t.get('cons') or [])); d['phones'] = ' '.join(t.get('phones') or []) if t.get('phones') is not None else None
            f = F[k] if k < len(F) else None; lk = LK[k] if k < len(LK) else {}
            d.update(fit=(f or {}).get('fit'), lk=lk.get('like'), lkc=lk.get('c'), lkst=lk.get('st'), gap=tk.get('gap'), rival=rv.get('gain'), rival_head=rv.get('head'),
                     case=case, bad=int(k in P), pid=str(r['per']), line=r['ps'], rec=name, k=k)
            if WH:   # (v6.4) Whisper's facts for the word (wh.facts)
                wl = WL[k] if k < len(WL) else {}; g = lambda a: (WH.get(a) or [None] * (k + 1))[k] if k < len(WH.get(a) or []) else None
                d.update(wg=g('g'), wgh=g('gh'), wlp=g('lp'), wl=wl.get('like'), wlc=wl.get('c'), wlst=wl.get('st'))
            out.append(d)
    return out
if __name__ == '__main__':
    R = [x for name in sys.argv[2:] for x in rows_of(name)]
    json.dump(R, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'{len(R)} words of {len({(x["rec"], x["pid"], x["line"]) for x in R})} takes -> {sys.argv[1]} ({os.path.getsize(sys.argv[1]) // 1024} KB)')
