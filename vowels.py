"""The vowel ear: the full head (letters + the vowel classes A E I O U, trained on Rabbi Alouf's pointed Tehillim)
and a CTC aligner that allows OPTIONAL tokens, so a line without nikud can be aligned as
   letter [vowel?] letter [vowel?] ... (space) letter [vowel?] ...
where every vowel slot is a virtual column (the five vowel classes summed) that the path may skip. For every slot
the path used, the mass of each vowel class on its frames says which vowel was sung. The same template is aligned
on the hazzan's recording and on the student's; slots that disagree with a clear margin are reported.
Vowel classes: A = patah/kamatz, E = segol/tsere, I = hiriq, O = holam/kamatz katan, U = shuruk/kubutz."""
import numpy as np

VOWELS = ['A', 'E', 'I', 'O', 'U']
VOWEL_NAME = {'A': 'ah (patah / kamatz)', 'E': 'eh (segol / tsere)', 'I': 'ee (hiriq)', 'O': 'oh (holam)', 'U': 'oo (shuruk / kubutz)'}
# v5.5: "ee where the page says eh" only when the ear heard no eh at all in that vowel (at most this share of its mass).
# Hazzan Faraj Samra, never heard by the ear, says a clear eh (David listened) that the ear often takes for ee — 67 of
# his 96 false notes; those keep a trace of eh (median 1.6% of the mass), while a real ee read where the page says eh
# (his own hiriq with the page rewritten, PLANT=IE) has none (0.0% at the 90th percentile). At 0.5%: his false notes
# 50 -> 26 words of 1,300, the real ee still told 96.5% as before (tools/LAB_NOTES.md §38).
EI_MAX_E = 0.005

def expected_vowels(units, sk=None):
    """One word's vowels from the nikud (nikud.parse_word's units), each with the letter it follows (k), as
       vowel_notes wants them. (v5.6) A furtive patah (רוּחַ, לַמְנַצֵּחַ: said BEFORE the final ח / ע / הּ, so the parser
       puts it before its own consonant) is expected where it is said, in the slot after the letter before it: the
       ear's template has a vowel slot only AFTER each letter, so the "ah" lands in the slot of the vowel before it
       and the slot after the final letter is empty. That made a false "you said ah where the page says eh" on
       לַמְנַצֵּחַ, which opens more than fifty perakim, and on כֹּחַ, בוֹטֵחַ, יָרֵחַ, שָׁמֵעַ… Faraj Samra (never heard), Tehillim
       1-55 where this was found: 13 of his 198 false notes go, none is added; 56-150, held out: 11 of 170 go, 1 is
       added. Of 1,450 planted i-for-e it stops telling one, לַשְׁמִעַ, whose old note was this very artifact ("ah where
       the page says eh"); tools/LAB_NOTES.md §39.
       (v7.2) Such an "ah" is marked 'second': where the ear has one slot for the two vowels, a wrong one there is the
       MAIN vowel's ("lamnatziach" was told as "ee where the nikud says ah": 168 words of Tehillim end so).
       A doubled vav before a vav that is a vowel (קִוּוּ, הַוּוֹת) is heard as a short "oo" of its own (all three readers): it
       is listed ('glide'), so that this "oo" is not taken for the word's vowel, and it never makes a note."""
    out = []
    for j, u in enumerate(units):
        if u['kind'] != 'vowel':
            if u['c'] == 'ו' and u.get('dagesh') and j + 1 < len(units) and units[j + 1]['kind'] == 'vowel' and units[j + 1]['k'] == u['k'] + 1: out.append({'heard': 'U', 'k': u['k'], 'glide': True})
            continue
        f = furtive(units, j)
        out.append({'heard': u['c'], 'k': u['k'] - f, **({'stress': u['k'] == sk} if sk is not None else {}), **({'also': u['also']} if u.get('also') else {}), **({'second': True} if f or u.get('second') else {})})   # (v5.8) sk: vowel_context; (v7.2) also: a second vowel that is right there (nikud.py)
    return out

def furtive(units, j):
    """a vowel that is said before the consonant it is written under"""
    return units[j]['k'] > 0 and j + 1 < len(units) and units[j + 1]['kind'] == 'cons' and units[j + 1]['k'] == units[j]['k']

# (v5.8) two rules from David's listening (LAB_NOTES §41), applied where the line has nikud (vowel_context):
#  - a kamats katan said "a" is right too ("both are right" where he learns, on all four he heard: before a hataf
#    kamats, with a meteg, before a shva) — no "ah where the page / the hazzan says oh" there (qq_letters);
#  - on an unstressed vowel in a closed syllable, "eh where the page says ah" or "eh where it says ee" only when the
#    ear is very sure (its winner at least SURE_UNST of the slot's mass): Hazzan Faraj Samra's "a" there, and his "i"
#    before a shva, he heard as written or swallowed (7 of the 8), and those are where these false notes are (144 of
#    173 on two readers). Replayed: his false notes 2.64% -> 2.25% (Tehillim 1-55), 2.47% -> 2.16% (56-150), Shmuelof
#    0.85% -> 0.79%; a real "e for i" told 76.8% -> 75.8%, "e for a" 83.8% -> 82.7%, the other kinds as before.
SURE_UNST = 0.99
SURE_KINDS = {('A', 'E'), ('I', 'E')}
# (v5.9) "oo where the page says oh", on any vowel, only when the ear is sure (.97): of the false notes v5.8 left on two
# correct readers, 55 of 330 were this kind and 43 of them under .99 — while a real "u for o" is almost always heard
# at 1.00. Replayed: Faraj's false notes 2.25% -> 2.05% (1-55), 2.16% -> 1.93% (56-150), Shmuelof's 0.79% -> 0.47%; a
# real u for o told 92.7% -> 92.3% (Faraj), 90.6% -> 90.3% (Shmuelof); every other kind as before (LAB_NOTES §42)
SURE_ANY = {('O', 'U'): 0.97}
QAMATS_QATAN = '\u05C7'
NOT_STRESS = {'\u05AD', '\u059D', '\u05AE'}            # dehi (before the word), geresh muqdam, tsinnor (after it)
STRESS_MARKS = {chr(c) for c in range(0x0591, 0x05AF)} - NOT_STRESS   # (v7.2: without U+05AF, a scribe's circle)
# (v7.2) a word's own accent is the LAST one it carries (v5.8 took the first: 559 of Tehillim's words were stressed on another letter, 8 in 100 in the prose books)
HELPERS = {'\u05AB', '\u0598'}            # ole, tsinnorit: they stand before the word's own accent
AT_END = {'\u0599', '\u05A9', '\u0592'}   # pashta, telisha qetana, segolta: on the word's last letter wherever its stress is; written twice, the first is on the stress

def stress_letter(word, last):
    """the letter that carries the word's stress accent (Tehillim's poetic te'amim); silluq (a meteg) on the pasuk's
       last word; None if no accent says (a word joined by maqaf, or only dehi)"""
    i = -1; at = []; got = None; meteg = None
    for ch in word:
        if '\u05D0' <= ch <= '\u05EA': i += 1
        elif ch in STRESS_MARKS: at.append((i, ch))
        elif ch == '\u05BD': meteg = i
    at = [a for a in at if a[1] not in HELPERS] or at
    if at:
        got, c = at[-1]
        if c in AT_END: got = next((k for k, d in at if d == c and k != i), None) if got == i else None   # (once, inside the word: two siddurim's sign for a shva na)
    if got is None and last and meteg is not None: got = meteg
    return got

def vowel_context(pv):
    """per word of a pointed line (nikud.parse_verse): the stressed letter (or, with no accent, the last vowel's),
       whether a vowel after letter k closes its syllable (the next consonant doubled, or without a vowel of its own),
       and the letters that carry a kamats katan; (v6.5) and the letters whose vowel is a hataf"""
    ctx = {'stress': {}, 'closed': {}, 'qq': {}, 'hataf': {}}
    for i, (w, _, us) in enumerate(pv):
        sk = stress_letter(w, i == len(pv) - 1)
        vk = [u['k'] for j, u in enumerate(us) if u['kind'] == 'vowel' and not furtive(us, j)]   # (v7.2) a furtive "ah" is never the stressed one
        ctx['stress'][i] = sk if sk is not None else (vk[-1] if vk else None)
        closed = {}
        cons = [(j, u) for j, u in enumerate(us) if u['kind'] == 'cons']
        for j, u in enumerate(us):
            if u['kind'] != 'vowel': continue
            nxt = next(((jj, c) for jj, c in cons if jj > j), None)
            if nxt is None: closed[u['k']] = False; continue   # open at the word's end
            jj, c = nxt
            after = us[jj + 1] if jj + 1 < len(us) else None
            closed[u['k']] = bool(c.get('dagesh') and c['c'] not in 'אהחער') or after is None or after['kind'] == 'cons'
        ctx['closed'][i] = closed
        ctx['qq'][i] = qq_letters(w)
        ctx['hataf'][i] = hataf_letters(w)
    return ctx

def hataf_letters(word):
    """the letters (k, as nikud.parse_word counts them) whose vowel is a hataf: too short for the phone ear to name"""
    k = -1; out = set()
    for ch in word:
        if '\u05D0' <= ch <= '\u05EA': k += 1
        elif ch in '\u05B1\u05B2\u05B3' and k >= 0: out.add(k)
    return out

def qq_letters(word):
    """the letters (k, as nikud.parse_word counts them) whose kamats katan may be said "a": the kinds David heard
       (Faraj's "a" and Rabbi Alouf's "o" both right) — before a hataf kamats (צׇהֳרָיִם, פׇּעֳלֶךָ), with a meteg
       (שׇֽׁמְרֵנִי), before a shva inside the word (שׇׁפְטֵנִי, חׇכְמָה). Not כׇּל and the like: only "kol" is right (David) —
       (v7.2) with a meteg too: "kal" passed there, on 18 of Tehillim's 311; where "kal" is right too: nikud.KAL"""
    from pznikud import KOL_PRE
    g = []
    for ch in word:
        if '\u05D0' <= ch <= '\u05EA': g.append([ch, ''])
        elif g: g[-1][1] += ch
    q = set(); L = ''.join(a for a, _ in g); kol = L.endswith('כל') and L[:-2] in KOL_PRE
    for k, (_, ms) in enumerate(g):
        if QAMATS_QATAN not in ms or k + 1 >= len(g) or (kol and k == len(g) - 2): continue
        nxt = g[k + 1][1]
        if '\u05B3' in nxt or '\u05BD' in ms or ('\u05B0' in nxt and k + 2 < len(g)): q.add(k)
    return q

def keep_note(st, rs, i, ctx):
    """the two v5.8 rules above, for one note: st the student's slot, rs the page's vowel or the hazzan's slot"""
    X, Y = rs['heard'], st['heard']
    if X == 'O' and Y == 'A':
        q = ctx['qq'].get(i, ())
        if rs.get('k') in q or st['k'] in q: return False
    b = SURE_ANY.get((X, Y))
    if b is not None:
        mm = st['mass']
        if mm[Y] < b * max(1e-6, sum(mm.values())): return False
    if (X, Y) in SURE_KINDS:
        s = rs.get('stress')
        if s is None: s = st['k'] == ctx['stress'].get(i)
        if not s:
            cl = ctx['closed'].get(i, {})
            if cl.get(rs['k'], cl.get(st['k'])):
                mm = st['mass']
                return mm[Y] >= SURE_UNST * max(1e-6, sum(mm.values()))
    return True

def ctc_align_opt(lp, toks, blank, optional=None, band=None, skip_cost=0.0):
    """Viterbi forced alignment on the blank-interleaved trellis; `optional` = set of token positions the path may
       skip, each skip costing `skip_cost` (log-prob units). -> per token {'f0','f1','score'} (f0 = -1 when skipped)."""
    T = lp.shape[0]; N = len(toks); S = 2 * N + 1
    opt = np.zeros(N, dtype=bool)
    for j in (optional or ()): opt[j] = True
    ext = np.array([blank if s % 2 == 0 else toks[(s - 1) // 2] for s in range(S)])
    tokpos = lambda s: (s - 1) // 2                      # token index of an odd state
    # which jumps d = 2, 3, 4 are allowed INTO each state
    ok2 = np.zeros(S, dtype=bool); ok3 = np.zeros(S, dtype=bool); ok4 = np.zeros(S, dtype=bool)
    for s in range(S):
        if s >= 2:
            if s % 2 == 1: ok2[s] = ext[s] != ext[s - 2]                       # token <- token (blank between skipped)
            else: ok2[s] = opt[tokpos(s - 1)]                                   # blank <- blank, skipping an optional token
        if s >= 3:
            if s % 2 == 1: ok3[s] = opt[tokpos(s - 2)]                          # token m <- blank before token m-1 (optional)
            else: ok3[s] = opt[tokpos(s - 1)]                                   # blank 2m <- token m-2, skipping blank + optional token m-1
        if s >= 4:
            if s % 2 == 1: ok4[s] = opt[tokpos(s - 2)] and ext[s] != ext[s - 4]  # token m <- token m-2 over an optional token m-1
            else: ok4[s] = opt[tokpos(s - 1)] and opt[tokpos(s - 3)]            # blank <- blank over two optional tokens
    # the cost of the skips each jump makes: d=2 into a blank skips one token; d=3 always one; d=4 into a token one, into a blank two
    cost = {2: np.array([skip_cost if s % 2 == 0 else 0.0 for s in range(S)]), 3: np.full(S, skip_cost),
            4: np.array([skip_cost if s % 2 == 1 else 2 * skip_cost for s in range(S)])}
    W = band if band else S + 1
    NEG = -1e30
    prev = np.full(S, NEG); prev[0] = lp[0, ext[0]]
    if S > 1: prev[1] = lp[0, ext[1]]
    if N > 0 and opt[0]:
        if S > 2: prev[2] = lp[0, ext[2]] - skip_cost
        if S > 3: prev[3] = lp[0, ext[3]] - skip_cost
    lo_of = np.zeros(T, dtype=np.int64); bps = [None] * T
    for t in range(1, T):
        c = int(S * t / T); lo = max(0, c - W); hi = min(S, c + W)
        best = prev.copy(); b = np.zeros(S, dtype=np.int8)
        for d, ok in ((1, None), (2, ok2), (3, ok3), (4, ok4)):
            cand = np.concatenate(([NEG] * d, prev[:-d])) if S > d else np.full(S, NEG)
            if ok is not None: cand = np.where(ok, cand - cost[d], NEG)
            m = cand > best; best[m] = cand[m]; b[m] = d
        cur = best + lp[t, ext]
        if W <= S: cur[:lo] = NEG; cur[hi:] = NEG
        lo_of[t] = lo; bps[t] = b[lo:hi].copy()
        prev = cur
    ends = [(S - 1, 0.0), (S - 2, 0.0)] + ([(S - 3, skip_cost), (S - 4, skip_cost)] if N > 0 and opt[N - 1] else [])
    ends = [(e, c) for e, c in ends if e >= 0]
    s = max(ends, key=lambda ec: prev[ec[0]] - ec[1])[0]
    if prev[s] <= NEG / 2: return [{'f0': -1, 'f1': -1, 'score': 0.0} for _ in toks]
    path = np.zeros(T, dtype=np.int64)
    for t in range(T - 1, 0, -1):
        path[t] = s; k = s - lo_of[t]; bp = bps[t]
        s -= int(bp[k]) if 0 <= k < len(bp) else 0
    path[0] = s
    out = [{'f0': -1, 'f1': -1, 'sum': 0.0, 'n': 0} for _ in toks]
    for t in range(T):
        st = int(path[t])
        if st % 2 == 0: continue
        o = out[(st - 1) // 2]
        if o['f0'] < 0: o['f0'] = t
        o['f1'] = t + 1; o['sum'] += float(np.exp(lp[t, ext[st]])); o['n'] += 1
    return [{'f0': o['f0'], 'f1': o['f1'], 'score': (o['sum'] / o['n']) if o['n'] else 0.0} for o in out]

OPTIONAL_LETTERS = set('ויא')   # matres lectionis / a glottal catch: the path may skip the letter (its sound is then the vowel slot's)

def vowel_place(lp, words, s2i, he_read, pairs=(('ע', 'א'), ('ח', 'כ'))):
    """lp: the full head's log-probs (T, V). words: the line's words. Template per word: letter [vowel?] letter [vowel?] …
       with ו י א and a final ה optional too. -> (slots, letter score): slots[i] = the vowel slots the path used in word i,
       in order, each {k: letter the vowel follows, heard, mass{A..U}, p, f0, f1}; letter score = mean letter certainty."""
    vid = [s2i[v] for v in VOWELS if v in s2i]
    if len(vid) < 5 or ' ' not in s2i: return {}, {}
    cols = {'V': lp.shape[1]}; extra = [np.logaddexp.reduce(lp[:, vid], axis=1)]
    toks, meta, optional = [], [], set()
    for i, w in enumerate(words):
        hl = he_read(w)
        for k, c in enumerate(hl):
            if c not in s2i: continue
            pair = next((p for p in pairs if c in p), None)
            if pair:
                key = ''.join(pair)
                if key not in cols: cols[key] = lp.shape[1] + len(extra); extra.append(np.logaddexp.reduce(lp[:, [s2i[m] for m in pair]], axis=1))
                tok = cols[key]
            else: tok = s2i[c]
            if c in OPTIONAL_LETTERS or (c == 'ה' and k == len(hl) - 1): optional.add(len(toks))
            toks.append(tok); meta.append((i, k, 'L'))
            optional.add(len(toks)); toks.append(cols['V']); meta.append((i, k, 'V'))   # the optional vowel slot after the letter
        if i + 1 < len(words): toks.append(s2i[' ']); meta.append((i, -1, 'S'))
    if not toks: return {}, {}
    lp2 = np.concatenate([lp, np.stack(extra, 1)], 1)
    al = ctc_align_opt(lp2, toks, 0, optional=optional)
    slots, letters = {}, {}
    for (i, k, kind), a in zip(meta, al):
        if a['f0'] < 0 or kind == 'S': continue
        if kind == 'L': letters.setdefault(i, []).append(a['score']); continue
        mass = {v: float(np.exp(lp[a['f0']:a['f1'], s2i[v]]).sum()) for v in VOWELS}
        slots.setdefault(i, []).append({'k': k, 'heard': max(mass, key=mass.get), 'mass': {v: round(m, 3) for v, m in mass.items()}, 'p': round(a['score'], 3), 'f0': a['f0'], 'f1': a['f1']})
    return slots, {i: round(float(np.mean(v)), 3) for i, v in letters.items()}

def clear(slot, ratio):
    """a slot whose winner carries a clear majority of the vowel mass"""
    m = slot['mass']; tot = sum(m.values()); w = slot['heard']
    return tot >= 0.3 and m[w] >= ratio * max([v for k, v in m.items() if k != w] + [1e-6])

def compare_vowels(student, ref, ratio=2.0):
    """student: slots per word (vowel_place). ref: per word the expected vowels in order — the hazzan's slots, or from
       the nikud a list of {'heard': class} (no mass). Compared position by position only when both have the same
       number of vowels in the word (otherwise the word is left alone: unsure). -> per word [{k, you, ref, m}]"""
    out = {}
    for i, sl in student.items():
        r = ref.get(i)
        if not r or len(r) != len(sl): continue
        for s, rs in zip(sl, r):
            R = rs['heard']; W = s['heard']
            if R == W or not clear(s, ratio): continue
            if rs.get('mass') is not None and not clear(rs, ratio): continue   # the hazzan's own vowel must be clear too
            m = s['mass']; out.setdefault(i, []).append({'k': s['k'], 'you': W, 'ref': R, 'm': round(m[W] / max(1e-6, sum(m.values())), 2)})
    return out


def compat(a, b, letters):
    """a vowel slot after letter a and one after letter b can be the same vowel: the same letter, or neighbours where
       the later letter is a mater (ו י א) or a final ה, which the ear may pass over (holam male, hiriq male...)"""
    if a == b: return True
    hi = max(a, b)
    return abs(a - b) == 1 and hi < len(letters) and (letters[hi] in 'ויא' or (letters[hi] == 'ה' and hi == len(letters) - 1))

def compare_aligned(student, ref, letters, ratio=2.0, with_pairs=False, skip=0.5, sub=0.9, ctx=None):
    """(v5.3) student: slots per word (vowel_place); ref: per word the expected vowels with the letter each follows (k):
       the hazzan's slots, or the nikud's vowels. Each word's two lists are lined up in order — a slot may pair only
       with a vowel after a compatible letter, passing over one costs `skip`, a pair of different vowels `sub` (less
       than two skips) — so an extra vowel heard (a shva said as a vowel) or one not heard no longer leaves the whole
       word unchecked, as compare_vowels does when the counts differ. Every pair of different vowels whose slot is
       clear (and, for the hazzan, his slot too) is a note. letters: {word: its letters as read}.
       -> {word: [{k, you, ref, m}]} (and {word: {student k: the vowel it was paired with}} if with_pairs; with_pairs
          'used' (v6.5): and {word: the places in its expected list that found a slot})"""
    out, pairs, used = {}, {}, {}
    for i, sl in student.items():
        r = ref.get(i)
        if not r or not sl: continue
        L = letters.get(i, '')
        n, m = len(sl), len(r); INF = 1e9
        D = [[INF] * (m + 1) for _ in range(n + 1)]; B = [[None] * (m + 1) for _ in range(n + 1)]; D[0][0] = 0.0
        for a in range(n + 1):
            for b in range(m + 1):
                if D[a][b] >= INF: continue
                if a < n and D[a][b] + skip < D[a + 1][b]: D[a + 1][b] = D[a][b] + skip; B[a + 1][b] = (a, b, 's')
                if b < m and D[a][b] + skip < D[a][b + 1]: D[a][b + 1] = D[a][b] + skip; B[a][b + 1] = (a, b, 'r')
                if a < n and b < m and compat(sl[a]['k'], r[b]['k'], L):
                    c = D[a][b] + (0.0 if sl[a]['heard'] in (r[b]['heard'], r[b].get('also')) else sub + .01 * bool(r[b].get('second') or r[b].get('glide')))   # (v7.2) one slot, two vowels: a wrong one is the main vowel's
                    if c <= D[a + 1][b + 1]: D[a + 1][b + 1] = c; B[a + 1][b + 1] = (a, b, 'm')
        a, b = n, m; got = []
        while (a, b) != (0, 0):
            pa, pb, t = B[a][b]
            if t == 'm': got.append((pa, pb))
            a, b = pa, pb
        for a, b in reversed(got):
            st, rs = sl[a], r[b]; two = [r[b + 1]] if b + 1 < m and r[b + 1].get('second') and all(y != b + 1 for _, y in got) else []; ok = st['heard'] in (rs['heard'], rs.get('also')); pairs.setdefault(i, {})[st['k']] = st['heard'] if ok else rs['heard']; used.setdefault(i, set()).add(b)
            if ok or rs.get('glide') or not clear(st, ratio): continue
            if rs.get('mass') is not None and not clear(rs, ratio): continue
            mm = st['mass']
            if rs['heard'] == 'E' and st['heard'] == 'I' and mm.get('E', 0) > EI_MAX_E * sum(mm.values()): continue   # v5.5, below
            if ctx is not None and not all(keep_note(st, x, i, ctx) for x in [rs] + two): continue   # v5.8, above; (v7.2) in a slot of two vowels the care both of them ask for
            out.setdefault(i, []).append({'k': st['k'], 'you': st['heard'], 'ref': rs['heard'], 'm': round(mm[st['heard']] / max(1e-6, sum(mm.values())), 2)})
    return (out, pairs, used) if with_pairs == 'used' else (out, pairs) if with_pairs else out

def vowel_notes(student, hazzan, expected, letters, ctx=None):
    """(v5.3) the take's vowel notes against the hazzan and against the nikud, with the two cross-checks:
       a nikud note where the hazzan is heard saying the same vowel there is dropped (v4.9: the ear mishears some of
       the hazzan's vowels the same way, and the student who sings as he does is right), and a hazzan note where the
       student said the vowel the nikud writes is dropped (v5.1). hazzan / expected may be None. ctx (v5.8, a pointed
       line's vowel_context): the kamats-katan and very-sure rules, on both comparisons. (v7.2) Where the hazzan's one
       slot holds a word's two last vowels (לַמְנַצֵּחַ) and the ear named it by the second, his note would call the
       student's wrong vowel by that one: it is dropped, and the nikud's note, which names the main vowel, says it.
       -> (notes against the hazzan or None, notes against the nikud or None)"""
    vh = compare_aligned(student, hazzan, letters, ctx=ctx) if hazzan is not None else None
    if expected is None: return vh, None
    vn, pair = compare_aligned(student, expected, letters, with_pairs=True, ctx=ctx)
    for i in list(vn):
        hv = (hazzan or {}).get(i) or []
        vn[i] = [d for d in vn[i] if not any(h['heard'] == d['you'] and compat(h['k'], d['k'], letters.get(i, '')) for h in hv)]
        if not vn[i]: del vn[i]
    if vh:
        for i in list(vh):
            pm = pair.get(i, {}); sec = [e for e in expected.get(i) or [] if e.get('second')]
            vh[i] = [d for d in vh[i] if not (d['k'] in pm and (pm[d['k']] == d['you'] or (pm[d['k']] != d['ref'] and any(e['heard'] == d['ref'] and compat(e['k'], d['k'], letters.get(i, '')) for e in sec))))]
            if not vh[i]: del vh[i]
    return vh, vn


# ---------------------------------------------------------------- a second opinion on a vowel note (v6.0)
# The phone ear — the IPA recognizer the words are placed with, another network than the heads — writes vowels too.
# It is no vowel checker of its own (it hears a short "i" as "e" often enough), but it errs differently from the vowel
# head, and that makes it a second opinion on a note the vowel head gives: at the slot's time, did it write the vowel
# the note says the reader said, the vowel the page has, or nothing? Its IPA vowels as the five classes; a diphthong is
# both of its vowels, ɑ may be an "a" or an "o"; ə and ʌ are a murmur, no class.
PHONE_VOWEL = {'a': 'A', 'aː': 'A', 'æ': 'A', 'ɐ': 'A', 'ɑ': 'AO', 'ɑː': 'AO', 'e': 'E', 'eː': 'E', 'ɛ': 'E', 'i': 'I', 'iː': 'I', 'ɪ': 'I',
               'o': 'O', 'oː': 'O', 'ɔ': 'O', 'ɔː': 'O', 'u': 'U', 'uː': 'U', 'ʊ': 'U', 'aɪ': 'AI', 'eɪ': 'EI', 'aʊ': 'AU', 'oʊ': 'OU', 'ɔɪ': 'OI',
               'y': 'IU', 'ø': 'EO', 'œ': 'EO'}
PHONE_MURMUR = {'ə', 'ʌ', 'ɜ', 'ɜː', 'ɨ', 'ɵ'}   # a vowel with no class: it does not speak, and it does not stand in the way
PHONE_WIN = 0.25   # seconds: as far as the phone ear's vowel may be from the slot — with no consonant of its own in between
PHONE_NEAR = 0.08  # within this the two networks marked the same moment; farther is the same syllable, a weaker word

def phone_vowel_at(phones, t, win=None):
    """the phone ear's vowel that belongs to the vowel slot at time t: the nearest one it wrote with none of its own
       consonants between the two moments (the two networks put their marks at different points of a long vowel — 90 ms
       apart on David's long "aah-sar" — but not across a consonant), within win seconds.
       phones: the take's phones [{'p', 't', 'c'}] in time order. -> (its classes, e.g. 'E' or 'AO'; its confidence; how
       far its mark is from t, in seconds), or ('', None, None) when it wrote no vowel there"""
    ph = [p for p in (phones or []) if p.get('t') is not None]
    best = None; win = PHONE_WIN if win is None else win
    for j, p in enumerate(ph):
        c = PHONE_VOWEL.get(p.get('p'))
        if not c: continue
        d = abs(p['t'] - t)
        if d > win or (best is not None and d >= best[0]): continue
        lo, hi = min(p['t'], t), max(p['t'], t)
        if any(lo < q['t'] < hi and q.get('p') not in PHONE_VOWEL and q.get('p') not in PHONE_MURMUR for q in ph): continue
        best = (d, c, p.get('c'))
    return (best[1], best[2], round(best[0], 3)) if best else ('', None, None)

def second_opinion(notes, take_words, phones):
    """every vowel note ({word: [{k, you, ref, m}]}, as vowel_notes gives them) gets the phone ear's vowel at its slot:
       'ph' (classes, '' = none written there), 'phc' (confidence) and 'phd' (how far its mark is from the slot, in
       seconds). In place; a note whose slot has no time is left."""
    for i, ds in (notes or {}).items():
        sl = {s['k']: s for s in (take_words[int(i)].get('vow') or [])} if int(i) < len(take_words) else {}
        for d in ds:
            if d.get('src') == 'ph': continue   # (v6.5) a note the phone ear made itself carries what it heard
            s = sl.get(d['k'])
            if s is None or s.get('t0') is None: continue
            d['ph'], d['phc'], d['phd'] = phone_vowel_at(phones, (s['t0'] + s['t1']) / 2)
    return notes

def opinion_of(d):
    """what the phone ear says about a note: 'you' (it heard the vowel the note says the reader said, and not the
       page's), 'ref' (the page's / the hazzan's vowel, and not that one), 'none' (no vowel written there, or a server
       before v6.0), 'other' (a third vowel, or one that could be either)"""
    ph = d.get('ph')
    if not ph: return 'none'
    y, r = d['you'] in ph, d['ref'] in ph
    return 'you' if (y and not r) else 'ref' if (r and not y) else 'other'

# ---------------------------------------------------------------- the phone ear's own notes (v6.5)
# Of the planted vowel mistakes the page does not tell, the group another ear can still reach is the one where the
# vowel head placed NO slot for the vowel (three readers, ten exams: 2 to 4 of every 100 planted mistakes — LAB_NOTES
# §51). David's own "yarbesseni" (Nov 1) is one: no slot after the ב, and the phone ear wrote `r b e t e n i`.
# The phone ear's writing inside the word is lined up with the word's consonants, in order, by the letters' sounds;
# the one vowel it wrote after a consonant, before its next one, is its vowel for that letter. Where the nikud expects
# a vowel there, the vowel head has no slot for it, and the phone ear wrote "eh" where the page has another vowel, it
# makes the note itself.
#  - Only "eh": that is what a reader's mistake there is (e for i, e for a: the two kinds the page tells least), and
#    its "ee" in such a place is a false note more often than a true one (33 against 24).
#  - Not in an unstressed closed syllable, where a reader's "i" and "a" are short and the phone ear writes "e" for
#    them (the place of v5.8's very-sure rule for the vowel head): 38 false notes against 18 true ones there,
#    12 against 209 everywhere else. Not on a hataf, which is shorter still.
# Its trust is its own (PH_TRUST_W: a logistic over its confidence and the take's gate, fitted like TRUST_W — a true
# note weighed as if a reader misread 5 words in 100): .70 to .75 on a clear take, .48 to .54 on a take under the
# gate — so, with the page's two bars (rule.note_shown), it shows on a clear take and not under the gate, where it is
# right half the time (one reader's nine false notes say so; the other two readers have three between them).
# On three readers, as recorded, on a phone and in noise: 148 planted mistakes more are told (of 16,092: +0.9 in 100 —
# Faraj Samra +0.8, Shmuelof +2.6, LearnTefillah's haftarot +0.6), 5 false notes more on 31,919 right words.
PH_NOTE_YOU = ('E',)
PH_NOTE_MIN = 0.5            # under this confidence no note is made at all (not counted: the fit has none)
PH_TRUST_W = (-0.334, 0.527, 0.928)   # bias, the phone ear's confidence, the take's gate

def phone_vowels(word, phones):
    """the vowels the phone ear wrote after each consonant of a take's word (before its own next consonant), by the
       letter's place: {k: [(classes, confidence)]}. word: the take's word ('cons' with each letter's place k, 't0',
       't1'); phones: the take's phones [{'p', 't', 'c'}] in time order. A consonant the phone ear did not write (in
       order) has no entry"""
    from words import SOUNDS, VOWELISH
    if word.get('t0') is None or word.get('t1') is None or not word.get('cons'): return {}
    P = [p for p in (phones or []) if p.get('t') is not None and word['t0'] - .03 <= p['t'] <= word['t1'] + .03]
    is_cons = lambda q: bool(q) and q not in PHONE_VOWEL and q not in PHONE_MURMUR and q[0] not in VOWELISH and q not in VOWELISH
    G = [j for j, p in enumerate(P) if is_cons(p.get('p'))]; E = [(c['k'], SOUNDS.get(c.get('c'), [])) for c in word['cons']]
    n, m = len(E), len(G); L = [[0] * (m + 1) for _ in range(n + 1)]
    for a in range(1, n + 1):
        for b in range(1, m + 1):
            L[a][b] = max(L[a - 1][b], L[a][b - 1], L[a - 1][b - 1] + (1 if P[G[b - 1]]['p'] in E[a - 1][1] else 0))
    a, b = n, m; out = {}
    while a > 0 and b > 0:
        if P[G[b - 1]]['p'] in E[a - 1][1] and L[a][b] == L[a - 1][b - 1] + 1:
            j0 = G[b - 1]; j1 = G[b] if b < m else len(P)
            out[E[a - 1][0]] = [(PHONE_VOWEL[P[j]['p']], P[j].get('c')) for j in range(j0 + 1, j1) if P[j].get('p') in PHONE_VOWEL]
            a -= 1; b -= 1
        elif L[a - 1][b] >= L[a][b - 1]: a -= 1
        else: b -= 1
    return out

def phone_vowels_at(phones, t):
    """(v7.2) every vowel the phone ear wrote around time t, between two consonants of its own (its "j" in "la-yim" is none) -> their classes, '' when it wrote none"""
    from words import VOWELISH
    P = [p for p in (phones or []) if p.get('t') is not None and p.get('p')]; cs = [p['t'] for p in P if p['p'] not in PHONE_VOWEL and p['p'] not in PHONE_MURMUR and p['p'][0] not in VOWELISH]
    a = max((c for c in cs if c <= t), default=-1); z = min((c for c in cs if c > t), default=1e9)
    return ''.join(PHONE_VOWEL[p['p']] for p in P if p['p'] in PHONE_VOWEL and a < p['t'] < z)

def phone_notes(notes, take_words, phones, expected, letters, hazzan=None, ctx=None):
    """(v6.5) the nikud notes ({word: [note]}, as vowel_notes gives them — or None) with the phone ear's own added:
       a vowel the nikud expects, for which the vowel head placed no slot, where the phone ear wrote "eh" and the page
       has another vowel. Not in an unstressed closed syllable and not on a hataf (ctx: vowel_context), not where the
       hazzan is heard saying "eh" there himself (as vowel_notes' cross-check), not on a letter that has a note already. A note of its own kind: 'src': 'ph', no 'm' (there is no slot), 'ph' and
       'phc' as a second opinion would give them. -> the notes (the same dict, or a new one if there was none)"""
    if expected is None or PH_TRUST_W is None: return notes
    student = {i: w.get('vow') or [] for i, w in enumerate(take_words)}
    _, _, used = compare_aligned(student, expected, letters, with_pairs='used', ctx=ctx)
    out = notes if notes is not None else {}
    for i, r in expected.items():
        if not r or i >= len(take_words): continue
        t = take_words[i]; L = letters.get(i, ''); ph = None
        for b, e in enumerate(r):
            if e.get('second') and e['heard'] == 'I' and b in used.get(i, ()) and b - 1 not in used[i]:   # (v7.2) יְרוּשָׁלִַם, the "i" alone in the one slot of its "a" and "i": the ear's choice of the two, or "yerushalim"? A note only when the phone ear too wrote a vowel there and no "ah"
                s = next((s for s in student[i] if s['heard'] == 'I' and compat(s['k'], e['k'], L) and clear(s, 2.0) and s.get('t0') is not None), None); v = phone_vowels_at(phones, (s['t0'] + s['t1']) / 2) if s else ''; key = str(i) if any(isinstance(x, str) for x in out) else i
                if v and 'A' not in v and not any(h['heard'] == 'I' and compat(h['k'], e['k'], L) for h in ((hazzan or {}).get(i) or [])) and not any(compat(d['k'], e['k'], L) for d in out.get(key, [])):
                    out.setdefault(key, []).append({'k': s['k'], 'you': 'I', 'ref': 'A', 'm': round(s['mass']['I'] / max(1e-6, sum(s['mass'].values())), 2)})
            if b in used.get(i, ()) or e['heard'] in PH_NOTE_YOU or e.get('second'): continue   # (v7.2) second: it shares a slot, none is missing
            if ctx is not None:
                st = e.get('stress')
                if st is None: st = e['k'] == ctx['stress'].get(i)
                if (not st and ctx['closed'].get(i, {}).get(e['k'])) or e['k'] in ctx.get('hataf', {}).get(i, ()): continue
            if ph is None: ph = phone_vowels(t, phones)
            v = ph.get(e['k'])
            if not v or len(v) != 1 or v[0][0] not in PH_NOTE_YOU or (v[0][1] or 0.0) < PH_NOTE_MIN: continue
            you, c = v[0]
            if any(h['heard'] == you and compat(h['k'], e['k'], L) for h in ((hazzan or {}).get(i) or [])): continue
            key = str(i) if any(isinstance(x, str) for x in out) else i
            if any(compat(d['k'], e['k'], L) for d in out.get(key, [])): continue
            out.setdefault(key, []).append({'k': e['k'], 'you': you, 'ref': e['heard'], 'm': None, 'src': 'ph', 'ph': you, 'phc': round(float(c), 3), 'phd': 0.0})
    return out if (out or notes is not None) else notes

# ---------------------------------------------------------------- how far to trust a vowel note (v6.0)
# Until v5.9 a vowel note was shown or not by the TAKE alone (rule.vclean_of): a take under the gate showed none, also
# on a word that was heard well, and a take over it showed all, also on a word that was not. What is known about the
# note itself says more: how well the two heads heard its WORD (the letter head's score, the vowel head's own letter
# score), how much of the SLOT the winning vowel holds, and the phone ear's second opinion. note_features puts them
# in a row; TRUST_W weighs them (a logistic fitted on a never-heard reader's takes as recorded, on a phone and with
# noise: his correct reading's notes false, the planted mistakes' notes true — tools/bench/trust.py, LAB_NOTES §43);
# note_trust gives the note its number ('p'), and the page shows the notes over rule.RULE['vp'].
TRUST_NAMES = ['bias', 'gate', 'hskel', 'vskel', 'm', 'you', 'you*c', 'ref', 'ref*c', 'none', 'you far', 'ref far', 'head', 'gap']
# Fitted Nov 25 on Hazzan Faraj Samra's Tehillim 1-55 (never heard by the heads), 450 pesukim as recorded, on a phone
# and with noise: 5,074 notes on planted mistakes, 210 false notes on 11,034 right words, a true note weighed as if a
# reader misread 5 words in 100. The take's own facts (gate, head, gap) added nothing and are left at 0: under the
# old gate the page asks for more trust instead (rule.RULE['vpu']). None: no 'p' is given, the page keeps the gate.
TRUST_W = [-3.369, 0.0, 1.179, 0.535, 2.035, 0.919, 1.059, -0.625, -1.248, -0.154, -0.082, -1.147, 0.0, 0.0]

def note_features(d, word, gate, head, gap):
    """d: the note with its second opinion ('ph', 'phc'); word: the take's word it sits on ('hskel', 'vskel');
       gate: the take's vowel gate (rule.vclean_of); head: the take's letter-head median; gap: its line gap"""
    o = opinion_of(d); c = d.get('phc') or 0.0; near = (d.get('phd') or 0.0) <= PHONE_NEAR
    you, ref = o == 'you', o == 'ref'
    return [1.0, 1.0 if gate else 0.0, word.get('hskel') or 0.0, word.get('vskel') or 0.0, d.get('m') or 0.0,
            1.0 if (you and near) else 0.0, c if (you and near) else 0.0, 1.0 if (ref and near) else 0.0, c if (ref and near) else 0.0, 1.0 if o == 'none' else 0.0,
            1.0 if (you and not near) else 0.0, 1.0 if (ref and not near) else 0.0, head or 0.0, min(1.0, max(0.0, gap)) if gap is not None else 1.0]

def note_trust(d, word, gate, head, gap, w=None):
    """-> the note's trust, 0..1 (None while no weights are set)"""
    if d.get('src') == 'ph':   # (v6.5) a note the phone ear made alone: its own logistic, over its confidence
        return None if PH_TRUST_W is None else round(float(1 / (1 + np.exp(-(PH_TRUST_W[0] + PH_TRUST_W[1] * (d.get('phc') or 0.0) + PH_TRUST_W[2] * (1.0 if gate else 0.0))))), 4)
    w = TRUST_W if w is None else w
    if w is None: return None
    z = sum(a * b for a, b in zip(w, note_features(d, word, gate, head, gap)))
    return round(1 / (1 + np.exp(-z)), 4)

def letters_kept(lp, words, s2i, he_read, skip_cost=4.0, pairs=(('ע', 'א'), ('ח', 'כ'))):
    """Which letters of the line were actually heard: the line's letters aligned on the head with EVERY letter
       optional at a cost, so a letter is kept only where the head's evidence for it beats the cost of skipping it.
       -> per word {'kept': fraction of its letters kept, 'miss': [letters skipped], 'p': mean score of kept letters}"""
    toks, meta, optional, cols, extra = [], [], set(), {}, []
    for i, w in enumerate(words):
        for k, c in enumerate(he_read(w)):
            if c not in s2i: continue
            pair = next((p for p in pairs if c in p), None)
            if pair:
                key = ''.join(pair)
                if key not in cols: cols[key] = lp.shape[1] + len(extra); extra.append(np.logaddexp.reduce(lp[:, [s2i[m] for m in pair]], axis=1))
                tok = cols[key]
            else: tok = s2i[c]
            optional.add(len(toks)); toks.append(tok); meta.append((i, k, c))
        if i + 1 < len(words) and ' ' in s2i: toks.append(s2i[' ']); meta.append((i, -1, ' '))
    if not toks: return {}
    lp2 = np.concatenate([lp] + ([np.stack(extra, 1)] if extra else []), 1)
    al = ctc_align_opt(lp2, toks, 0, optional=optional, skip_cost=skip_cost)
    out = {}
    for (i, k, c), a in zip(meta, al):
        if c == ' ': continue
        o = out.setdefault(i, {'n': 0, 'kept': 0, 'miss': [], 'scores': []})
        o['n'] += 1
        if a['f0'] >= 0: o['kept'] += 1; o['scores'].append(a['score'])
        else: o['miss'].append(c)
    return {i: {'kept': round(o['kept'] / o['n'], 3), 'miss': o['miss'], 'p': round(float(np.mean(o['scores'])), 3) if o['scores'] else 0.0} for i, o in out.items()}
