"""Was the word said? Two numbers per word of a take, from everything the ears give for it (v6.1):
'said' — how sure the checker is that the word was there; 'gone' — how sure it is that the word was not.

David, Nov 26: "only tell me i didnt say a word if u know i didnt say it your wrong with that alot". Until v6.0 a
word's mark came from a hand rule over absolute scores (rule.mark_of) and a small model fitted on Rabbi Alouf's clean
reading (app.word_pw). On a voice or a recording the heads hear less well, every score of a word that WAS said sinks,
and the word went "not sure it was there": on a hazzan's correct reading through a phone, a word not ticked in a
third of the takes; with noise, in five takes of six (tools/bench/wordmarks.py; LAB_NOTES §44).

What tells a word that was not said from one that was poorly heard is the CONTRAST inside the take — a hole in a line
that is otherwise heard. So a word is described by its own scores AND the take's (the median over the other words),
by the two whole-line tests (is the line better without this word: on the letter head, on the phone ear), by the
hazzan's sounds for it, by how long it lasts against the take's pace, by the consonants the phone ear wrote in its
place that are not its own, and (for the tick) by its vowels against the nikud. Two logistics over these facts:
  - 'said' answers "was it there?" for the TICK: fitted with the words that were not said weighed as much as the
    said, so that few of them are ticked — and given only where some ear heard the word itself (the best of the ears
    at MODEL['hear'] or more: no tick on a word that nothing heard);
  - 'gone' answers "was it missing?" for the RED: fitted with the said words weighed up, so that none of them is
    called missing — and given only to a word of two consonants or more whose two whole-line tests both ran.
Both speak only where the rest of the line was heard as this line (the other words' best ear, their median, at
MODEL['line'] or more): a hole needs a line around it, and so does a word that stands out — in a take of ANOTHER line
the ears find a consonant here and there, and no word of it may be ticked for that.
The page ticks a word at RULE['said'] or where the rule of v6.0 ticked it, calls it missing at RULE['gone'], and in
between says that it could not hear the word — not that the word was missing (rule.rated_mark).

No models here: plain Python, so the server, the bench (tools/bench/wordfit.py fits the weights; replay) and the
tests share these lines."""
import math

def med(a):
    """the lower middle of the values that are there (as rule.head_median)"""
    a = sorted(x for x in a if x is not None)
    return a[(len(a) - 1) // 2] if a else None

def _fit(F, i):
    f = F[i] if F and i < len(F) else None
    return (f.get('fit') if isinstance(f, dict) else f) if f is not None else None

# Each Hebrew consonant as the sounds the phone ear may write for it — app.ALT, copied (this file loads no model;
# tools/t_words.py checks the two tables against each other). א ע י ו are not consonants to that ear.
SOUNDS = {'ב': ['b', 'v'], 'ג': ['ɡ', 'ɣ'], 'ד': ['d', 'ð'], 'ז': ['z'], 'ח': ['ħ', 'h', 'x', 'χ'], 'ט': ['t'], 'כ': ['k', 'x', 'χ'],
          'ל': ['l'], 'מ': ['m'], 'נ': ['n'], 'ס': ['s'], 'פ': ['p', 'f'], 'צ': ['ts', 's'], 'ק': ['k', 'q'], 'ר': ['r', 'ɾ', 'ʁ'],
          'ש': ['ʃ', 's'], 'ת': ['t', 'θ', 's'], 'ה': ['h']}
VOWELISH = set('aeiouɑɛɪɔʊəʌæɐɒøyɨɯœ') | {'j', 'w', 'ʔ', 'ʕ', 'ː'}   # vowels, glides and throat stops: not counted for or against a word's consonants

def other_sounds(t):
    """how much of what the phone ear wrote inside the word's span is NOT the word: of the consonants it heard there
       (t['phones'], its own free writing), the share that the word's consonants, in their order, do not account for.
       A word that was said, however poorly heard, has few; another word said in its place has its own consonants
       there. -> (share 0..1, consonants heard) or (None, 0) when the answer has no phones"""
    if t.get('phones') is None or t.get('cons') is None: return None, 0
    G = [p for p in t['phones'] if p and p[0] not in VOWELISH and p not in VOWELISH]
    E = [SOUNDS.get(c.get('c'), []) for c in t['cons']]
    if not G: return 0.0, 0
    # the longest run of the word's consonants found in order among the sounds heard
    L = [[0] * (len(G) + 1) for _ in range(len(E) + 1)]
    for i in range(1, len(E) + 1):
        for j in range(1, len(G) + 1):
            L[i][j] = max(L[i - 1][j], L[i][j - 1], L[i - 1][j - 1] + (1 if G[j - 1] in E[i - 1] else 0))
    return (len(G) - L[len(E)][len(G)]) / len(G), len(G)

def _lk(LK, i, k='like'):
    d = LK[i] if LK and i < len(LK) else None
    return d.get(k) if isinstance(d, dict) else None

WH_SIZE = 'small'   # the Whisper whose facts MODEL['sungw'] was fitted on (wh.py: DK_WHISPER); another size's facts are not read

def _wh(WH, k, i):
    v = (WH or {}).get(k)
    return v[i] if isinstance(v, list) and i < len(v) else None

def _se(SE, k, i, n):
    v = (SE or {}).get(k); return v[i] if isinstance(v, list) and len(v) == n else None

def take_facts(TW, F=None, VN=None, LK=None, gain=None, WH=None, SE=None):
    """TW: the take's words as analyse() gives them (n, skel, hskel, vskel, kept, drop, drop_ph, t0, t1 — or dur);
       F: the hazzan's fit per word, or None; VN: the answer's vowel notes against the nikud ({word: [note]}; None where
       the line has no nikud); LK (v6.3): the word against the hazzan's own sound (like.against: like, c, st), or None;
       gain: the rival-line test's number for the take (take.rival.gain), or None; WH (v6.4): Whisper's facts for the
       take (wh.facts: g, gh, lp per word and like = its frames against the hazzan's), or None; SE (v6.8): the sung ear's
       (sungear.facts: lr, need per word of the take; lrh, needh: of the hazzan's own line), or None
       -> the facts of each word: its own, and the take's without it"""
    # the vowels count where the line has nikud. Against a hazzan alone they are not used: on read Tehillim his notes
    # fall like the nikud's (a note on 2.3 said words in 100, on 72 replaced ones), but on a SUNG line, two voices and
    # a melody, nobody has counted yet — a pizmon's words are rated as "vowels not known" (the fit learned that case)
    n = len(TW); V = VN
    dur = [(t['dur'] if t.get('dur') is not None else (t['t1'] - t['t0'] if t.get('t0') is not None and t.get('t1') is not None else None)) for t in TW]
    per = [(d / ((t.get('n') or 0) + 1)) if d is not None else None for d, t in zip(dur, TW)]   # seconds per consonant (+1: a word is never all consonants)
    # the ear that heard the word best — the phone ear's consonants in place, the letter head, the vowel head's letters,
    # the hazzan's sounds: a word is there when ANY of them has it, and gone only when none does
    best3 = [max([v for v in (t.get('skel'), t.get('hskel'), t.get('vskel')) if v is not None], default=None) for t in TW]   # (the three that need no hazzan)
    best = [max([v for v in (best3[i], _fit(F, i)) if v is not None], default=None) for i in range(n)]
    lk = [_lk(LK, i) for i in range(n)]
    if WH and (WH.get('size') or WH_SIZE) != WH_SIZE: WH = None   # (a server run with another Whisper: its numbers are on another scale)
    wg = [_wh(WH, 'g', i) for i in range(n)]; wl = [_lk((WH or {}).get('like'), i) for i in range(n)]
    sl = [_se(SE, 'lr', i, n) for i in range(n)]; sn = [_se(SE, 'need', i, n) for i in range(n)]; sw = [_se(SE, 'wrote', i, n) for i in range(n)]
    out = []
    for i, t in enumerate(TW):
        oth = [j for j in range(n) if j != i and (TW[j].get('n') or 0) >= 2] or [j for j in range(n) if j != i]
        m = lambda k: med([TW[j].get(k) for j in oth])
        xt, ng = other_sounds(t)
        # its vowels: the share of the word's vowel slots where the vowel ear heard another vowel than the page's (the
        # notes app.run_check made, before any is hidden). A word that was said has the page's vowels — a note on 2 to 4
        # said words in 100, on a phone, in noise, on a voice the heads hear poorly alike; another word in its place has
        # its own (73 in 100); a word that is not there has, half the time, no slot at all
        vs = len(t['vow']) if t.get('vow') is not None else None
        vm = None if (V is None or vs is None) else ((len(V.get(str(i)) or V.get(i) or []) / vs) if vs else None)
        out.append({'xtra': xt, 'ng': ng, 'vslots': vs if V is not None else None, 'vmis': vm, 'n': t.get('n') or 0, 'skel': t.get('skel'), 'hskel': t.get('hskel'), 'vskel': t.get('vskel'), 'kept': t.get('kept'), 'fit': _fit(F, i),
                    'drop': t.get('drop'), 'drop_ph': t.get('drop_ph'), 'dur': dur[i], 'per': per[i], 'best': best[i], 'm_best': med([best[j] for j in oth]),
                    'best3': best3[i], 'm_best3': med([best3[j] for j in oth]),
                    'm_skel': m('skel'), 'm_hskel': m('hskel'), 'm_vskel': m('vskel'), 'm_drop': m('drop'), 'm_drop_ph': m('drop_ph'),
                    'm_per': med([per[j] for j in oth]), 'm_fit': med([_fit(F, j) for j in oth]) if F else None,
                    'lk': lk[i], 'lkc': _lk(LK, i, 'c'), 'lkst': _lk(LK, i, 'st'), 'm_lk': med([lk[j] for j in oth]), 'gain': gain,
                    'wg': wg[i], 'm_wg': med([wg[j] for j in oth]), 'wgh': _wh(WH, 'gh', i), 'wlp': _wh(WH, 'lp', i),
                    'wl': wl[i], 'm_wl': med([wl[j] for j in oth]), 'wlc': _lk((WH or {}).get('like'), i, 'c'), 'wlst': _lk((WH or {}).get('like'), i, 'st'),
                    'sl': sl[i], 'm_sl': med([sl[j] for j in oth]), 'sn': sn[i], 'm_sn': med([sn[j] for j in oth]), 'slh': _se(SE, 'lrh', i, n), 'snh': _se(SE, 'needh', i, n), 'sw': sw[i], 'm_sw': med([sw[j] for j in oth]),
                    'nw': n, 'first': i == 0, 'last': i == n - 1})
    return out

def clip(x, lo, hi): return max(lo, min(hi, x))
def nz(x, d=0.0): return d if x is None else x

# every fact the fit may use (tools/bench/wordfit.py FEATS=...); MODEL below names the ones in use
FEATS = {
    'bias': lambda x: 1.0,
    'skel': lambda x: nz(x['skel']), 'hskel': lambda x: nz(x['hskel']), 'vskel': lambda x: nz(x['vskel']), 'kept': lambda x: nz(x['kept'], 1.0),
    'm_skel': lambda x: nz(x['m_skel'], .8), 'm_hskel': lambda x: nz(x['m_hskel'], .8), 'm_vskel': lambda x: nz(x['m_vskel'], .8),
    'fit': lambda x: nz(x['fit']), 'nofit': lambda x: 1.0 if x['fit'] is None else 0.0, 'm_fit': lambda x: nz(x['m_fit']),
    'best': lambda x: nz(x['best']), 'm_best': lambda x: nz(x['m_best'], .8),
    'drop': lambda x: clip(nz(x['drop']), -40, 40) / 20, 'm_drop': lambda x: clip(nz(x['m_drop'], -20), -40, 40) / 20,
    'drop_ph': lambda x: clip(nz(x['drop_ph']), -20, 20) / 10, 'm_drop_ph': lambda x: clip(nz(x['m_drop_ph'], -10), -20, 20) / 10,
    'nodp': lambda x: 1.0 if x['drop_ph'] is None else 0.0,
    'n': lambda x: min(x['n'], 6) / 6, 'one': lambda x: 1.0 if x['n'] <= 1 else 0.0,
    'pace': lambda x: clip(math.log(max(1e-3, nz(x['per'], .2)) / max(1e-3, nz(x['m_per'], .2))), -2.5, 1.5),
    'edge': lambda x: 1.0 if (x['first'] or x['last']) else 0.0,
    # how far under the take's own level each ear has the word (0 when it is at that level or over it)
    'sh_s': lambda x: max(0.0, nz(x['m_skel'], .8) - nz(x['skel'])), 'sh_h': lambda x: max(0.0, nz(x['m_hskel'], .8) - nz(x['hskel'])),
    'sh_v': lambda x: max(0.0, nz(x['m_vskel'], .8) - nz(x['vskel'])), 'sh_f': lambda x: max(0.0, nz(x['m_fit']) - nz(x['fit'])) if x['fit'] is not None else 0.0,
    'sh_b': lambda x: max(0.0, nz(x['m_best'], .8) - nz(x['best'])),
    # an ear that is SURE of the word: it has the word's letters in place AND its own whole-line test needs the word
    # (the line is worse without it, by about 3 nats a letter on the phone ear, 6 on the letter head). Either alone is
    # loose — another word's consonants can fall in place by chance — together they are a word that was there
    'ph': lambda x: min(nz(x['skel']), clip(-nz(x['drop_ph']) / (3.0 * (x['n'] + 1)), 0.0, 1.0)),
    'hd': lambda x: min(nz(x['hskel']), clip(-nz(x['drop']) / (6.0 * (x['n'] + 1)), 0.0, 1.0)),
    # another word's consonants inside the span (other_sounds): the share, and the same counted in consonants
    'xtra': lambda x: nz(x.get('xtra')), 'xn': lambda x: min(4.0, nz(x.get('xtra')) * (x.get('ng') or 0)) / 4.0, 'noph': lambda x: 1.0 if x.get('xtra') is None else 0.0,
    # the word's vowels against the page's: the share that differ; no vowel slot at all; not known (a line with no nikud)
    'vmis': lambda x: min(1.0, nz(x.get('vmis'))), 'vnone': lambda x: 1.0 if x.get('vslots') == 0 else 0.0, 'vunk': lambda x: 1.0 if x.get('vslots') is None else 0.0,
    # the same counted in vowels (each vowel is its own piece of evidence: one that differs in a word of one vowel is
    # one note, not "all of its vowels"): how many differ, how many agree — up to three of each
    'vk': lambda x: min(3, int(round(nz(x.get('vmis')) * (x.get('vslots') or 0)))) / 3.0,
    'vok': lambda x: min(3, (x.get('vslots') or 0) - int(round(nz(x.get('vmis')) * (x.get('vslots') or 0)))) / 3.0,
    # (v6.3) the word against the hazzan's own sound, frame by frame (like.py): its likeness along the path, the take's
    # (the median of the other words), how far the word is under its take, its likeness against what the hazzan's
    # frames are like to the whole take, how much of the take the path gives it; and the rival-line test's number
    'lk': lambda x: nz(x.get('lk')), 'm_lk': lambda x: nz(x.get('m_lk'), .4), 'lk_u': lambda x: max(0.0, nz(x.get('m_lk'), .4) - nz(x.get('lk'))),
    'lkc': lambda x: nz(x.get('lkc')), 'lkst': lambda x: min(2.0, nz(x.get('lkst'), 1.0)), 'nolk': lambda x: 1.0 if x.get('lk') is None else 0.0,
    'gain': lambda x: clip(nz(x.get('gain')), -.5, .5) * 2, 'nogain': lambda x: 1.0 if x.get('gain') is None else 0.0,
    # (v6.4) Whisper's facts (wh.py): what the SOUND adds to the word's likelihood (nats; a said sung word: a median of
    # +2.4, a word of another line: 0), the same for the take's other words and in the hazzan's own line, the word's raw
    # log-probability; and the word against the hazzan on Whisper's frames — as lk, m_lk, lkc, lkst on the phone model's
    'wg': lambda x: clip(nz(x.get('wg')), -8, 8) / 4, 'm_wg': lambda x: clip(nz(x.get('m_wg')), -8, 8) / 4, 'wgh': lambda x: clip(nz(x.get('wgh')), -8, 8) / 4,
    'wlp': lambda x: clip(nz(x.get('wlp')), -12, 0) / 4,
    'wl': lambda x: nz(x.get('wl')), 'm_wl': lambda x: nz(x.get('m_wl'), .4), 'wlc': lambda x: nz(x.get('wlc')), 'wlst': lambda x: min(2.0, nz(x.get('wlst'), 1.0)),
    # (v6.8) the sung ear's facts (sungear.py), nats a unit of the word: how much better anything else explains the word's place
    # (0: nothing does), what the line loses without the word; the same for the take's other words, and in the hazzan's own line
    'sl': lambda x: clip(nz(x.get('sl')), -8, 0) / 4, 'm_sl': lambda x: clip(nz(x.get('m_sl')), -8, 0) / 4, 'slh': lambda x: clip(nz(x.get('slh')), -8, 0) / 4,
    'sn': lambda x: clip(nz(x.get('sn')), -8, 4) / 4, 'm_sn': lambda x: clip(nz(x.get('m_sn')), -8, 4) / 4, 'snh': lambda x: clip(nz(x.get('snh')), -8, 4) / 4,
    'sw': lambda x: nz(x.get('sw')), 'm_sw': lambda x: nz(x.get('m_sw')),   # ... and the share of the word's letters that it wrote there itself
    'sl2': lambda x: max(0.0, -clip(nz(x.get('sl')), -8, 0) - 2) / 4,   # (what is under -2: the far end has a slope of its own)
    'sure': lambda x: max(min(nz(x['skel']), clip(-nz(x['drop_ph']) / (3.0 * (x['n'] + 1)), 0.0, 1.0)), min(nz(x['hskel']), clip(-nz(x['drop']) / (6.0 * (x['n'] + 1)), 0.0, 1.0))),
}
# the two logistics and the two guards, as tools/bench/wordfit.py fitted them (None: the server rates no word, and the
# page keeps the rule of v6.0): {'said': {'names': [...], 'w': [...]}, 'gone': {...}, 'hear': .., 'line': ..}
# >>> MODEL (this block is written by: tools/bench/wordfit.py ship <model.json>)
MODEL = {'said': {'names': ['bias', 'best', 'm_best', 'skel', 'hskel', 'vskel', 'kept', 'm_skel', 'm_hskel', 'm_vskel', 'fit', 'nofit', 'm_fit', 'drop', 'm_drop', 'drop_ph', 'm_drop_ph', 'n', 'pace', 'xtra', 'xn', 'ph', 'hd', 'vk', 'vok', 'vnone', 'vunk'],
              'w': [-1.2993, 1.189, 0.2701, 0.1715, 0.3964, 4.135, 3.1713, -0.6852, -2.2927, -0.8111, 7.2591, 0.0827, -4.4907, -1.6245, 1.5574, -1.8296, 0.7987, 4.6776, 0.4728, 1.7605, -5.4392, -0.0919, -1.1216, -10.9274, 0.0445, -0.8963, -1.201]},
         'gone': {'names': ['bias', 'best', 'm_best', 'skel', 'hskel', 'vskel', 'kept', 'm_skel', 'm_hskel', 'm_vskel', 'fit', 'nofit', 'm_fit', 'drop', 'm_drop', 'drop_ph', 'm_drop_ph', 'n', 'pace', 'xtra', 'xn', 'ph', 'hd', 'vnone', 'vunk'],
              'w': [4.2415, 1.5733, -0.5714, -0.4897, -0.1342, 4.3962, 1.9542, -0.9782, -1.731, -0.8917, 5.0341, 0.2454, -2.3762, -1.9317, 1.6248, -1.6072, 0.9722, 2.1968, 0.3805, 0.83, -4.3984, 0.0342, -1.4443, -0.4946, -0.1821]},
         'sung': {'names': ['bias', 'best', 'vskel', 'fit', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'lk', 'm_lk', 'lkc', 'lkst'],
              'w': [-1.8795, -0.8612, 1.563, 0.1826, 2.7144, -0.1643, -0.7976, 0.3372, 0.1652, -1.7977, -0.697, 4.9917, -2.9366, 4.2746, -0.7976]},
         'sungw': {'names': ['bias', 'best', 'vskel', 'fit', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'lk', 'm_lk', 'lkc', 'lkst', 'wg', 'm_wg', 'wgh', 'wlp', 'wl', 'm_wl', 'wlc', 'wlst'],
              'w': [-1.9218, -2.1162, 1.2821, 0.0776, 1.6921, -0.1971, -0.6561, 0.4683, 0.5843, -1.4979, -0.2689, 2.5623, -2.4949, 2.9981, -0.903, 4.0173, 0.7452, -1.393, -0.2273, 4.052, -1.7057, 3.0715, 0.1333]},
         'sungn': {'names': ['bias', 'best', 'm_best', 'vskel', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'wg', 'm_wg', 'wlp'],
              'w': [2.0697, -1.8926, -3.581, 1.4371, 1.6544, -0.0477, -0.9018, 0.1121, 0.9328, -1.2952, -0.5252, 3.568, 1.1712, 0.859]},
         'sungs': {'names': ['bias', 'best', 'vskel', 'fit', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'lk', 'm_lk', 'lkc', 'lkst', 'wg', 'm_wg', 'wgh', 'wlp', 'wl', 'm_wl', 'wlc', 'wlst', 'sl', 'm_sl', 'sn', 'm_sn', 'sl2', 'sw', 'm_sw'],
              'w': [1.5873, -0.4473, -0.4443, 0.862, 1.6068, 0.3817, -0.301, 0.9667, 1.1399, -0.5868, 0.52, 3.1901, -1.3436, 2.0767, -0.1504, 3.3255, -0.8263, -1.6138, 0.1254, 3.0057, -0.3344, 1.0206, 0.1746, 3.7363, 0.0377, 1.468, 1.8226, 0.7227, 1.4614, -0.6499]},
         'sgone': {'names': ['bias', 'best', 'vskel', 'fit', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'lk', 'm_lk', 'lkc', 'lkst', 'wg', 'm_wg', 'wgh', 'wlp', 'wl', 'm_wl', 'wlc', 'wlst', 'sl', 'm_sl', 'sn', 'm_sn', 'sl2', 'sw', 'm_sw'],
              'w': [2.7564, -0.133, 0.0347, 0.2035, 1.6726, 0.2401, -0.1643, 1.0944, 0.4212, -0.4059, 0.1436, 2.5242, -1.1656, 2.051, 0.1059, 2.3995, -0.7698, -1.3917, 0.5612, 3.1586, -0.1761, 1.1333, 0.0856, 3.061, 0.1869, 1.0528, 1.3777, 0.5765, 0.9522, 0.0557]},
         'sungsn': {'names': ['bias', 'best', 'm_best', 'vskel', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'wg', 'm_wg', 'wlp', 'sl', 'm_sl', 'sn', 'm_sn', 'sl2', 'sw', 'm_sw'],
              'w': [4.9232, 0.0641, -2.5708, -0.6295, 1.9078, 0.2937, -0.3291, 0.7383, 1.2251, -0.7952, 0.0032, 2.766, 0.0137, 0.981, 3.9791, 0.0263, 1.657, 1.6611, 0.8753, 1.5045, -0.2705]},
         'sgonen': {'names': ['bias', 'best', 'm_best', 'vskel', 'ph', 'hd', 'drop', 'drop_ph', 'n', 'xtra', 'gain', 'wg', 'm_wg', 'wlp', 'sl', 'm_sl', 'sn', 'm_sn', 'sl2', 'sw', 'm_sw'],
              'w': [6.6005, 0.076, -1.9109, 0.2048, 2.3917, 0.3636, -0.184, 1.1336, 1.243, -0.8193, -0.4738, 2.174, -0.0426, 1.0936, 3.5659, 0.3542, 0.8636, 1.2306, 1.0051, 1.0238, -0.0201]},
         'hear': 0.4, 'line': 0.6, 'rival': -0.05, 'floor': 0.4, 'lkgone': 0.4, 'lkhole': [0.4, 0.15], 'whmin': 1.0, 'ghmin': 0.5, 'sline': -1.5, 'swrote': 0.5}
# <<< MODEL

def logit(x, m):
    z = sum(a * FEATS[k](x) for a, k in zip(m['w'], m['names']))
    return 1.0 / (1.0 + math.exp(-clip(z, -40, 40)))

def rate(x, model=None, fits=False):
    """a word's facts (take_facts) -> (said, gone): how sure that it was there, how sure that it was not.
       fits: the rival-line test says this line is the one sung (line_fits)"""
    m = MODEL if model is None else model
    # the tick's number is given where some ear heard the word AND the rest of the line was heard as this line. In a
    # take of ANOTHER line (the student read the wrong pasuk; the wrong line of a pizmon) the ears still find a
    # consonant here and there, and against so low a level such a word stands out: without this guard 33 of 72
    # wrong-line takes of the sung archive showed half their words ticked or more (the rule of v6.0: 2; with it: 3)
    heard = x['m_best'] is None or x['m_best'] >= m.get('tline', m['line'])   # (a line of one word has no rest to ask)
    # (v6.2) ... or heard less well, but as THIS line: no other line of the pizmon or the perek fits the take as well
    # (line_fits) and the rest of the line is not under the floor. A sung line is heard poorly — half of a second
    # hazzan's sung lines are under the level above — and the other lines of the pizmon are the better witness there
    heard = heard or (fits and x['m_best'] >= m.get('floor', 1.0))
    said = logit(x, m['said']) if (x['best'] is not None and x['best'] >= m['hear'] and heard) else 0.0
    # (v6.3) a SUNG line with its hazzan — no nikud, and the take was compared with his sound (like.py): the ears hear
    # singing poorly (LAB_NOTES §45) and the two guards above keep half of a right take's words from their tick. Such
    # a word has a logistic of its own, fitted on sung lines — the right line, another line of the pizmon, a word cut
    # out, another word sung in its place — over fifteen facts, the rival-line number and the likeness to the hazzan among
    # them (§46); its bias is set so that .5 is the bar the fit chose. It adds ticks to the reading logistic's
    sg = m.get('sung')
    # (v6.4) ... and where Whisper heard the take too (wh.py), the sung logistic that was fitted with its facts
    if m.get('sungw') and x.get('wg') is not None and x.get('wl') is not None: sg = m['sungw']
    # (v6.5) ... and a line with NO hazzan that Whisper heard (no nikud: a pizmon with no synced recording, words typed
    # in, a hazzan clip set aside): the sung logistic over the ears and Whisper's opinion of the words alone ('sungn').
    # It speaks only where Whisper itself heard the word — the sound adds 'whmin' nats to it or more: with no hazzan to
    # hold the word against, a tick needs evidence FOR the word, and the logistic alone gives a word of a take in which
    # nothing at all is heard a number over the bar (its facts say what is against a word; there, nothing is). With the
    # floor a word replaced by another passes 7 times in 92 out of fold, as before v6.5; without it 12 (LAB_NOTES §50)
    if (m.get('sungn') and x.get('lk') is None and x.get('wg') is not None and x['wg'] >= m.get('whmin', 0.0)
            and x.get('vslots') is None and x['best'] is not None):
        said = max(said, logit(x, m['sungn']))
    if sg and x.get('lk') is not None and x.get('vslots') is None and x['best'] is not None:
        s2 = logit(x, sg); v = m.get('lkhole')
        # ... but where the take is LIKE the hazzan and this word is not (under its take by the model's gap), the reading
        # logistic is not asked: a word that is not the hazzan's word in a line that is his line — sung instead of it,
        # or not sung — is the sung logistic's to judge alone
        hole = bool(v) and x.get('m_lk') is not None and x['m_lk'] >= v[0] and x['lk'] <= x['m_lk'] - v[1]
        said = s2 if hole else max(said, s2)
    # (and both whole-line tests must be there: without the phone ear's a word of a poorly heard voice looks missing —
    # the older exams of Israeli readers, which have none: 11 of 3,203 right words)
    gone = (1.0 - logit(x, m['gone'])) if (x['n'] >= 2 and x['m_best'] is not None and x['m_best'] >= m['line'] and x['drop'] is not None and x['drop_ph'] is not None) else 0.0
    # (v6.3) ... and on a sung line a word that is LIKE the hazzan's own word at that place is not called missing: of
    # the 18 cut words v6.2 called missing on the sung exam, 17 are under .35 of likeness; of the 9 said words, 3 are
    # at .45 or more
    if gone and m.get('lkgone') is not None and x.get('lk') is not None and x.get('vslots') is None and x['lk'] >= m['lkgone']: gone = 0.0
    # (v6.8) a SUNG line that the sung ear heard (sungear.py): the tick and "missing" each have a logistic of their own over everything above and
    # that ear's two facts, fitted on sung lines (§64) — with the hazzan ('sungs', 'sgone'), and without one ('sungsn', 'sgonen')
    if x.get('sl') is not None and x.get('vslots') is None and x['best'] is not None and x.get('wg') is not None:
        z = '' if (x.get('lk') is not None and x.get('wl') is not None) else 'n' if x.get('lk') is None else None
        if z is not None and m.get('sungs' + z): said = max(said, logit(x, m['sungs' + z])) if m.get('keep') else logit(x, m['sungs' + z])
        # "missing" is said only in a line that this ear hears: the middle of the take's other words at 'sline' or more
        if z is not None and m.get('sgone' + z): gone = (1.0 - logit(x, m['sgone' + z])) if (x['n'] >= 2 and x.get('m_sl') is not None and x['m_sl'] >= m.get('sline', -1.5)) else 0.0
        # ... and never of a word half of whose letters this ear itself wrote where the word should be (sungear.wrote): something of it is there (cut off, or
        # sung another way), and that is "couldn't hear". On the older sets it costs 3 of the 147 cut words told and 5 of the 104 replaced ones (§64)
        if gone and x.get('sw') is not None and m.get('swrote') is not None and x['sw'] >= m['swrote']: gone = 0.0
    return said, gone

def line_fits(take, model=None):
    """does the rival-line test say that this line is the one sung: the take fits it better than the best other line
       the page sent along (the pizmon's lines, the perek's pesukim), by the model's margin. take['rival'] is the
       server's {'gain': ...} (under zero: this line is ahead); no rival lines sent, or no margin in the model: no"""
    m = MODEL if model is None else model; rv = take.get('rival')
    g = rv.get('gain') if isinstance(rv, dict) else rv
    return bool(m) and m.get('rival') is not None and g is not None and g < m['rival']

def hazzan_doubt(out, model=None):
    """(v6.5) does the hazzan's clip hold the page's line at all? The archive's line times are off on 1 line in 18 — the
       clip is the line before or after, or half a line (LAB_NOTES §49) — and a student measured against another
       line's sound is not ticked for words he sang. Whisper heard the hazzan's clip under the page's words (wh.py:
       'gh', what the sound adds to each word, in nats): in his own line the mean over its words is +2.6 (the middle
       clip); in a clip of another line -0.1, and under MODEL['ghmin'] in 96 of 100. A clip under it — two words or
       more heard — is doubted: -> {'mean', 'n'}, else None (no Whisper, another Whisper than the fitted one, a line
       with nikud, a line of one word: never)"""
    m = MODEL if model is None else model; wh = out.get('wh') or {}; bar = (m or {}).get('ghmin')
    if bar is None or out.get('vowels_nikud') is not None or (wh.get('size') or WH_SIZE) != WH_SIZE: return None
    v = [g for g in (wh.get('gh') or []) if g is not None]
    if len(v) < 2 or sum(v) / len(v) >= bar: return None
    return {'mean': round(sum(v) / len(v), 3), 'n': len(v)}

HAZZAN_KEYS = ('ref', 'ref_err', 'fit', 'like', 'like_err', 'vowels', 'vowels_2nd')
def no_hazzan(out, doubt=None):
    """the answer as a server gives it for the same take with NO hazzan: nothing of his line, of the fit to his sounds,
       of the likeness to his sound, of the vowel notes against him, and of Whisper's facts only what it made of the
       take itself. In place (app.run_check sets a doubted clip aside with it — 'ref_doubt' says so in the answer;
       the bench reads kept answers through it: replay.no_hazzan)"""
    for k in HAZZAN_KEYS: out.pop(k, None)
    if out.get('wh'): out['wh'] = {k: v for k, v in out['wh'].items() if k in ('size', 'g', 'lp')}
    if out.get('se'): out['se'] = {k: v for k, v in out['se'].items() if not k.endswith('h')}
    if doubt: out['ref_doubt'] = doubt
    return out

NAME_SAID = 0.9
def rate_words(out, model=None):
    """the server's last step on a take's words (app.run_check; the bench replays answers through the same lines):
       'said' and 'gone' on every word that has letters to hear"""
    TW = out['take']['words']; m = MODEL if model is None else model
    if m is None or not TW: return out
    fits = line_fits(out['take'], m); rv = out['take'].get('rival')
    gain = rv.get('gain') if isinstance(rv, dict) else rv
    F, VN, LK, RW = out.get('fit') or None, out.get('vowels_nikud'), out.get('like') or None, TW
    if any(t.get('left') for t in TW):
        # (v7.2) words the whole line says were left out (order.read_as): sure, and no measure for the words beside them (a pointed line: 'wh' and 'se' are a sung one's)
        for t in TW:
            if t.get('left'): t['said'] = 0.0; t['gone'] = 1.0
        ix = [i for i, t in enumerate(TW) if not t.get('left')]; at = lambda a: [a[i] for i in ix if i < len(a)] if a else a
        RW, F, LK = at(TW), at(F), at(LK); VN = VN and {str(j): VN.get(str(i)) or VN.get(i) or [] for j, i in enumerate(ix)}
    for t, x in zip(RW, take_facts(RW, F, VN, LK, gain, out.get('wh') or None, out.get('se') or None)):
        if (t.get('n') or 0) >= 1 and t.get('skel') is not None:
            sd, gn = rate(x, m, fits); t['said'] = round(sd, 4); t['gone'] = round(gn, 4)
            if t.get('twin'):   # (v7.2) another word was said there (order.twin_words). A page before v7.2 does not know 'twin' and goes by these two: with 'said' alone it still ticked 15 of 30 such words, now 1
                t['said'] = 0.0
                if t.get('kept') is not None: t['kept'] = min(t['kept'], .49)
    # (v6.8) the Name, sung "Hashem" by somebody who is only practicing (app.sung_facts found that this way the line fits the sound better): the
    # other ears were asked for "Adonai", so the sung ear alone speaks for it, and where the word stands well in its place it was said
    sl = (out.get('se') or {}).get('lr') or []
    for i in (out.get('se') or {}).get('name') or []:
        if i < len(TW) and i < len(sl) and sl[i] is not None and TW[i].get('said') is not None:
            if sl[i] >= m.get('sline', -1.5): TW[i]['said'] = max(TW[i]['said'], NAME_SAID)
            TW[i]['gone'] = 0.0
    for i in out['take'].get('name') or []:   # (v7.2) and in a pointed line, where the letter ear found it so (app.name_said)
        if i < len(TW) and TW[i].get('said') is not None: TW[i]['said'] = max(TW[i]['said'], NAME_SAID); TW[i]['gone'] = 0.0
    # (v6.8) does the sung ear hear this LINE in the take (the middle of its words' lr)? Then the page does not call the take one it could not hear
    for t in TW: t.pop('lheard', None)
    lr = [v for v, t in zip((out.get('se') or {}).get('lr') or [], TW) if v is not None and (t.get('n') or 0) >= 2]
    if m.get('sungs') and len(lr) >= 2 and med(lr) >= m.get('sline', -1.5):
        for t in TW: t['lheard'] = 1
    edge_guard(out)
    out['words_said'] = True
    return out

HEARD = 0.5   # 'said' at the page's tick (rule.RULE['said']: tools/t_edges.py holds the two together)
def edge_guard(out):
    """(v6.7) the recording begins, or ends, in the middle of the singing (take['edge'], edges.take_edges): the person sang
       before the microphone was open, or tapped Stop on the last word. The words of that edge which no ear heard, up to
       the first one that was heard, may simply not be in the recording, and what is not in it is never called missing:
       their 'gone' is 0, and 'cut' says which edge ('start' | 'end'), for the page's own line about it"""
    TW = out['take']['words']; hot = (out['take'].get('edge') or {}).get('hot')
    for t in TW: t.pop('cut', None)
    for side in ('start', 'end'):
        if hot not in (side, 'both'): continue
        for t in (TW if side == 'start' else TW[::-1]):
            if t.get('said') is None: continue   # (a word with no letters to hear: היא)
            if t['said'] >= HEARD or t.get('left') == 'else': break   # ('else', order.said_instead: something else at least as long was said in its place)
            t['cut'] = side; t['gone'] = 0.0
