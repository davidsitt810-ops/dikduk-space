"""v6.1, no models needed: was the word said (words.py), and the mark the page gives it (rule.mark_of) — on David's
own two unclear phone takes of Nov 1, with the numbers the server gave their words (no audio here), and on small
made-up takes whose answers follow from the design:
  - a word some ear heard is ticked, whatever the weakest ear says of it (his דשא: "not sure it was there" until v6.0);
  - a hole in a line that is otherwise heard is "missing"; the same scores in a line the ears barely hear are not;
  - a word of one consonant is never missing; a word nothing heard is never ticked;
  - in a take of another line no word gets a number (the tick asks that the rest of the line was heard — or, v6.2,
    heard half-well and ahead of every other line of the pizmon or the perek);
  - a line with no hazzan is judged by the other facts; a server with no weights rates nothing, and the page keeps
    the rule of v6.0 under the new words;
  - (v6.5) a hazzan clip in which Whisper does not find the page's words is doubted and set aside: the take is then
    rated as a line with no hazzan (words.hazzan_doubt, no_hazzan; MODEL['ghmin'])
  - (v6.5) a sung line with NO hazzan that Whisper heard has its own sung logistic (MODEL['sungn']): the ears and Whisper's
    opinion of the words, nothing of a hazzan; it adds ticks, never a "missing", and a line with nikud is not asked
  - (v6.4) where Whisper heard the sung take too (wh.py), the sung logistic fitted with its facts answers (MODEL['sungw'])
  - (v6.3) a sung line with its hazzan has a logistic of its own for the tick, with the take's likeness to his own
    sound among its facts: it adds ticks to the reading logistic's, judges alone a word that is unlike the hazzan's
    in a take that is like him, never calls a word missing (a word like the hazzan's is not missing), and a line
    with nikud is not asked."""
import os, sys, copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import words as WD, rule
fails = []
def need(ok, *what):
    if not ok: fails.append(what)
    print('  ', 'ok ' if ok else 'BAD', *what)

# David's takes of Tehillim 23:2 (Nov 1; his phone, a quiet room; the letter head hears them at .56 and .54):
# word, n, skel, hskel, vskel, kept, pw, drop, drop_ph, swap, t0, t1, the hazzan's fit
T3 = [('בנאות', 3, .771, .497, .555, .8, .642, -8.7, -8.69, -41.69, 0.0, 1.042, .416), ('דשא', 2, .63, .298, .459, .333, .941, 9.6, -7.93, -42.3, 1.042, 1.844, .642),
      ('ירביצני', 4, .976, .563, .741, .857, .312, 2.72, -22.81, -14.6, 1.844, 2.956, .717), ('על', 1, 0.0, .483, .496, .5, .973, 11.4, 3.28, -17.62, 2.956, 3.367, .485),
      ('מי', 1, .985, .5, .992, .5, .322, 19.32, -4.43, -8.08, 3.367, 3.768, .896), ('מנחות', 4, .933, .646, .755, .8, .334, 7.73, -18.97, -58.44, 3.768, 5.271, .524),
      ('ינהלני', 4, .92, .654, .808, .833, .282, -19.27, -21.73, None, 5.271, 6.813, .609)]
T4 = [('בנאות', 3, .702, .537, .659, .8, .589, -2.49, -11.84, -33.89, 0.0, .861, .381), ('דשא', 2, .776, .324, .469, .333, .909, 14.45, -5.12, -36.45, .861, 1.562, .803),
      ('ירביצני', 4, .784, .897, .877, 1.0, .169, -22.37, -23.68, -23.7, 1.562, 3.035, .524), ('על', 1, .779, .457, .411, .5, .86, 6.69, -1.32, -16.9, 3.035, 3.586, .396),
      ('מי', 1, .989, .829, .992, 1.0, .072, .1, -5.26, -25.54, 3.586, 3.886, .882), ('מנחות', 4, .835, .737, .677, .8, .426, -1.87, -18.76, -55.92, 3.886, 5.448, .626),
      ('ינהלני', 4, .954, .536, .601, .667, .569, -1.31, -23.83, None, 5.448, 6.829, .606)]
# ... and what the phone ear wrote inside each word (the word's consonants as the server lists them; the sounds heard)
T3_PH = [('בנת', 'b e n o t'), ('דש', 'd e ʃ e a'), ('רבצנ', 'r b i s e n i'), ('ל', 'a'), ('מ', 'm e'), ('מנחת', 'm e n u h ɑ t i a'), ('נהלנ', 'n h e l e n i')]
T4_PH = [('בנת', 'b i n ɑ'), ('דש', 'd e ʃ e j a'), ('רבצנ', 'r b e t e n i'), ('ל', 'e l'), ('מ', 'm e'), ('מנחת', 'm e n o h o t j a'), ('נהלנ', 'n h e l e n i')]
# ... and the vowels: how many of each word's vowels the vowel ear placed, and the notes it made against the nikud
# (take 3: none; take 4: "eh" for the patah of על, "oh" for the shuruk of מנחות — the two the page showed him)
T3_VOW, T3_NOTES = [2, 1, 4, 1, 1, 3, 3], {}
T4_VOW, T4_NOTES = [1, 1, 4, 1, 1, 3, 3], {'3': [{'you': 'E', 'ref': 'A'}], '5': [{'you': 'O', 'ref': 'U'}]}
KEYS = ('w', 'n', 'skel', 'hskel', 'vskel', 'kept', 'pw', 'drop', 'drop_ph', 'swap', 't0', 't1')
def answer(rows, fit=True, ph=None, vow=None, notes=None):
    TW = [dict(zip(KEYS, r[:12])) for r in rows]
    for t, (cs, heard) in zip(TW, ph or []): t['cons'] = [{'c': c} for c in cs]; t['phones'] = heard.split(' ')
    for t, k in zip(TW, vow or []): t['vow'] = [{'k': i} for i in range(k)]
    return {'words': [t['w'] for t in TW], 'fit': [{'fit': r[12]} for r in rows] if fit else None, **({'vowels_nikud': notes} if notes is not None else {}),
            'take': {'words': TW, 'gap': .2, 'dur': 8.5, 'snr': 43.0, 'phones': [{'p': 'a', 't': i / 4, 'c': .9} for i in range(36)]}}
def marks(out): return rule.summarize(out)['marks']

print('the facts of a word (words.take_facts):')
F = WD.take_facts(answer(T4, ph=T4_PH)['take']['words'], [{'fit': r[12]} for r in T4]); d = F[1]
need(d['best'] == .803 and d['best3'] == .776, 'the ear that heard דשא best: the hazzan\'s sounds (.80); without a hazzan the phone ear (.78)', d['best'], d['best3'])
need(d['m_hskel'] == .537 and d['m_skel'] == .784, 'the take\'s own level is the median over the OTHER words of two consonants or more (the lower middle)', d['m_hskel'], d['m_skel'])
need(abs(d['per'] - (1.562 - .861) / 3) < 1e-9 and d['m_per'] is not None, 'its pace: seconds per consonant (+1)', round(d['per'], 3))
need(WD.take_facts([{'n': 2, 'skel': .5}])[0]['m_best'] is None, 'a line of one word has no level of its own')

import ast
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app.py'), encoding='utf-8').read(); i0 = src.index("ALT = {'ב'"); i1 = src.index('}', src.index("'ה': ['h']", i0)) + 1
need(ast.literal_eval(src[i0 + 6:i1]) == WD.SOUNDS, 'the letters\' sounds are the server\'s own table (app.ALT, copied into words.SOUNDS)')
P = lambda *ps: list(ps); C = lambda *cs: [{'c': c} for c in cs]
need(WD.other_sounds({'phones': P('d', 'e', 'ʃ', 'e', 'a'), 'cons': C('ד', 'ש')}) == (0.0, 2), 'דשא heard as d-e-sh-e-a: none of its consonants is another word\'s')
need(WD.other_sounds({'phones': P('ɡ', 'a', 'd', 'o'), 'cons': C('ח', 'ש')}) == (1.0, 2), 'חושה with g-a-d-o in its place: all of what was heard there is another word')
need(WD.other_sounds({'phones': P('r', 'e', 'l', 'e'), 'cons': C('ר', 'ב')}) == (0.5, 2), 'רבו with r-e-l-e: one consonant its own, one not')
need(WD.other_sounds({'phones': P('a', 'j', 'i'), 'cons': C('מ')}) == (0.0, 0) and WD.other_sounds({'cons': C('מ')}) == (None, 0), 'only vowels heard: nothing against the word; no phones in the answer: not known')

print('a server with no weights rates nothing (the page keeps the rule of v6.0):')
keep = WD.MODEL; WD.MODEL = None
out = WD.rate_words(answer(T4, ph=T4_PH)); m = marks(out)
need('said' not in out['take']['words'][1] and not out.get('words_said') and m[1] == 'unsure', 'no number on the words; דשא "could not hear" by the old rule (pw .91)', m)
WD.MODEL = keep

if WD.MODEL is None:
    print('\n(no weights in words.py yet: the rest is not run)'); sys.exit(1 if fails else 0)

print('David\'s own takes (v6.0: דשא "not sure it was there" in both, על in the first):')
for name, rows, ph, vow, notes in (('take 3 (read right)', T3, T3_PH, T3_VOW, T3_NOTES), ('take 4 ("yarbesseni", "menohot")', T4, T4_PH, T4_VOW, T4_NOTES)):
    out = WD.rate_words(answer(rows, ph=ph, vow=vow, notes=notes)); m = marks(out); TW = out['take']['words']
    need(m[1] == 'ok' and TW[1]['said'] >= rule.RULE['said'], f'{name}: דשא is ticked — the phone ear and the hazzan\'s sounds have it', TW[1]['said'], m)
    need('off' not in m and all(TW[i]['gone'] < rule.RULE['gone'] for i in range(7)), f'{name}: no word called missing', [t['gone'] for t in TW])
    need(sum(x == 'ok' for x in m) >= 6, f'{name}: at least six of the seven words ticked', m)
out = WD.rate_words(answer(T4, fit=False, ph=T4_PH, vow=T4_VOW, notes=T4_NOTES)); m = marks(out)
need('off' not in m and sum(x == 'ok' for x in m) >= 6, 'take 4 with no hazzan to compare with: nothing missing, six words of seven ticked', out['take']['words'][1]['said'], m)
out = WD.rate_words(answer(T4, ph=T4_PH, vow=T4_VOW, notes=T4_NOTES)); TW = out['take']['words']; m = marks(out)
need(m[5] == 'ok' and m[3] == 'ok' and TW[5]['gone'] < .1 and TW[3]['gone'] < .1, 'take 4: the two words with a vowel note (על, מנחות) keep their tick — a vowel heard differently is never "missing"', TW[3]['said'], TW[5]['said'], m)
a_ = WD.rate_words(answer(T4, ph=T4_PH, vow=T4_VOW, notes={}))['take']['words'][5]['said']
need(TW[5]['said'] <= a_, '... though it makes the server less sure of the word by itself (the vowels count for the tick only)', TW[5]['said'], a_)
x0 = WD.take_facts(answer(T3, ph=T3_PH)['take']['words'], [{'fit': r[12]} for r in T3])[1]; x1 = WD.take_facts(answer(T3, ph=T3_PH, vow=T3_VOW, notes={})['take']['words'], [{'fit': r[12]} for r in T3], {})[1]
need(x0['vslots'] is None and x0['vmis'] is None and x1['vslots'] == 1 and x1['vmis'] == 0, 'a line with no nikud: the word\'s vowels are "not known" (a pizmon); with nikud and no note: all as the page has them')
out = WD.rate_words(answer(T3, ph=T3_PH)); m = marks(out)
need('off' not in m and sum(x == 'ok' for x in m) >= 6, 'take 3 as a line with no nikud: nothing missing, six words of seven ticked', out['take']['words'][1]['said'], m)

print('a hole in a line that is otherwise heard, and the same scores in a line that is not:')
W = lambda w, n, s, t0, d, drop=-25.0, dph=-12.0: (w, n, s, s, s, min(1.0, s + .1), .1, drop, dph, -30.0, t0, t0 + d, s)
clear = [W('אבגד', 3, .92, 0.0, .9), W('הוזח', 3, .9, .9, .9), W('טיכל', 3, .05, 1.8, .08, drop=42.0, dph=9.0), W('מנסע', 3, .93, 1.88, .9), W('פצקר', 3, .9, 2.78, .9)]
out = WD.rate_words(answer(clear)); m = marks(out); t = out['take']['words'][2]
need(m == ['ok', 'ok', 'off', 'ok', 'ok'] and t['gone'] >= rule.RULE['gone'] and t['said'] == 0, 'a clear line, one word nothing heard, squeezed, the line better without it: missing', t['said'], t['gone'], m)
poor = [W('אבגד', 3, .32, 0.0, .9, drop=4.0, dph=-3.0), W('הוזח', 3, .3, .9, .9, drop=6.0, dph=-2.0), W('טיכל', 3, .05, 1.8, .5, drop=14.0, dph=3.0), W('מנסע', 3, .33, 2.3, .9, drop=5.0, dph=-3.0), W('פצקר', 3, .3, 3.2, .9, drop=3.0, dph=-4.0)]
tw = answer(clear); tw['take']['words'][1]['twin'] = {'w': 'x', 'at': '1:1', 'gain': 9.0, 'of': [1, 2]}; tw = WD.rate_words(tw); m2 = marks(tw)
was = [rule.mark_of(t, f, True) for t, f in zip(tw['take']['words'], tw['fit'])]; need(was[1] == 'unsure' and was[0] == was[3] == was[4] == 'ok', 'a word of a nearly equal pasuk, on a page that does not know of such words (before v7.2: the old signs give a tick, whatever the server says): no tick there', was)
need([t['said'] for t in tw['take']['words']] == [0.0 if i == 1 else t['said'] for i, t in enumerate(out['take']['words'])] and m2 == ['ok', 'unsure', 'off', 'ok', 'ok'], 'the word of a nearly equal pasuk said in its place (v7.2): no tick, and nothing else moves', m2)
nm = answer(clear); nm['take']['name'] = [2]; m2 = marks(WD.rate_words(nm)); t = nm['take']['words'][2]
need(m2 == ['ok'] * 5 and t['said'] == WD.NAME_SAID and t['gone'] == 0, 'the Name said "Hashem" in a pointed line (v7.2, app.name_said): the ears that were asked for "Adonai" do not call it missing', t['said'], t['gone'], m2)
out = WD.rate_words(answer(poor)); m = marks(out); t = out['take']['words'][2]
need('off' not in m and t['gone'] == 0, 'a line the ears barely hear (the other words at .3): the same word is not called missing — there is no line around the hole', t['gone'], m)
need(all(x['said'] == 0 for x in out['take']['words']) and 'ok' not in m, '... and no word of it is ticked: nothing heard any of them (the best ear under the bar)', [x['said'] for x in out['take']['words']], m)
one = copy.deepcopy(clear); one[2] = W('או', 1, .0, 1.8, .08, drop=42.0, dph=9.0)
out = WD.rate_words(answer(one)); m = marks(out)
need(m[2] == 'unsure' and out['take']['words'][2]['gone'] == 0, 'a word of one consonant with nothing heard: "could not hear", never missing', m)
out = WD.rate_words(answer(clear, fit=False)); m = marks(out)
need(m == ['ok', 'ok', 'off', 'ok', 'ok'], 'the same hole with no hazzan: missing all the same', m)
low = copy.deepcopy(clear); low[2] = W('טיכל', 3, .38, 1.8, .7, drop=6.0, dph=-1.0)
out = WD.rate_words(answer(low)); m = marks(out); t = out['take']['words'][2]
need(m[2] != 'ok' and t['said'] == 0, 'a word every ear has under the bar (.38) in a clear line is not ticked', t['said'], t['gone'], m)

print('a take of ANOTHER line (the ears find a consonant here and there; against so low a level such a word stands out):')
other = [W('אבגד', 3, .30, 0.0, .9, drop=4.0, dph=1.0), W('הוזח', 3, .62, .9, .9, drop=-6.0, dph=-3.0), W('טיכל', 3, .25, 1.8, .9, drop=8.0, dph=2.0), W('מנסע', 3, .35, 2.7, .9, drop=3.0, dph=1.0), W('פצקר', 3, .58, 3.6, .9, drop=-5.0, dph=-2.0)]
out = WD.rate_words(answer(other)); TW = out['take']['words']; x = WD.take_facts(TW, out['fit'])[1]
need(x['m_best'] < WD.MODEL['line'] and all(t['said'] == 0 and t['gone'] == 0 for t in TW), 'a line whose other words were not heard: the server gives no number to any word of it — neither "said" for the two a little heard (.62, .58) nor "gone" for the rest', x['m_best'], [t['said'] for t in TW])
need(WD.rate({**x, 'm_best': WD.MODEL['line']})[0] > .5 > WD.rate(x)[0], '... the same word in a line that WAS heard gets its number (the guard is the line, not the word)', round(WD.rate({**x, 'm_best': WD.MODEL['line']})[0], 3))
solo = WD.rate_words(answer([W('אבגד', 3, .9, 0.0, .9)]))['take']['words'][0]
need(solo['said'] > .5 and solo['gone'] == 0, 'a line of one word has no rest to ask: its tick stands on the word alone, and it is never "missing"', solo['said'], solo['gone'])

print('(v6.2) a line heard less well, but as THIS line — the other lines of the pizmon are the witness (words.line_fits):')
low = [W('אבגד', 3, .52, 0.0, .9, drop=-4.0, dph=-3.0), W('הוזח', 3, .78, .9, .9, drop=-9.0, dph=-5.0), W('טיכל', 3, .50, 1.8, .9, drop=-3.0, dph=-2.0), W('מנסע', 3, .55, 2.7, .9, drop=-5.0, dph=-3.0), W('פצקר', 3, .48, 3.6, .9, drop=-2.0, dph=-2.0)]
def rated_with(rival):
    a = answer(low); a['take']['rival'] = rival
    return WD.rate_words(a)['take']['words']
R, FL = WD.MODEL['rival'], WD.MODEL['floor']
need(WD.line_fits({'rival': {'gain': R - .01}}) and not WD.line_fits({'rival': {'gain': R + .01}}) and not WD.line_fits({'rival': None}) and not WD.line_fits({}), 'the line fits when it is ahead of the best other line by the margin; with no other line sent there is no witness', R)
A = answer(low); x = WD.take_facts(A['take']['words'], A['fit'])[1]
need(FL <= x['m_best'] < WD.MODEL['line'], '(the made-up line: its other words between the floor and the level guard)', x['m_best'])
a, b, c = rated_with(None), rated_with({'gain': R + .1}), rated_with({'gain': R - .1})
need(a[1]['said'] == 0 and b[1]['said'] == 0 and c[1]['said'] > .5, 'the best-heard word of it gets its tick\'s number only when the rival lines agree that this is the line', a[1]['said'], b[1]['said'], c[1]['said'])
need(all(t['gone'] == 0 for t in c), '... and "missing" stays shut: a hole needs a line that was HEARD around it, not only named', [t['gone'] for t in c])
deep = [W('אבגד', 3, .30, 0.0, .9, drop=-4.0, dph=-3.0), low[1], W('טיכל', 3, .28, 1.8, .9, drop=-3.0, dph=-2.0), W('מנסע', 3, .32, 2.7, .9, drop=-5.0, dph=-3.0), W('פצקר', 3, .25, 3.6, .9, drop=-2.0, dph=-2.0)]
aa = answer(deep); aa['take']['rival'] = {'gain': R - .1}; xd = WD.take_facts(aa['take']['words'], aa['fit'])[1]
d = WD.rate_words(aa)['take']['words']
need(xd['m_best'] < FL and d[1]['said'] == 0, 'under the floor the rival lines are not asked: a take of some line that was not among them fits "best" by chance', xd['m_best'], d[1]['said'])

print('(v6.3) a SUNG line with its hazzan: the take against his own sound (like.py), and a logistic of its own for the tick (MODEL["sung"]):')
# a sung line as the ears hear one: every word half heard, the line under the tick's level guard, the rival lines not sure
sung = [W('אבגד', 3, .45, 0.0, .9, drop=2.0, dph=-2.0), W('הוזח', 3, .55, .9, .9, drop=-4.0, dph=-4.0), W('טיכל', 3, .42, 1.8, .9, drop=3.0, dph=-1.0), W('מנסע', 3, .5, 2.7, .9, drop=-2.0, dph=-3.0), W('פצקר', 3, .44, 3.6, .9, drop=1.0, dph=-2.0)]
def sung_words(likes, rival=-.02, notes=None, st=None, rows=None):
    a = answer(rows or sung, notes=notes, vow=[2] * 5 if notes is not None else None); a['take']['rival'] = {'gain': rival}
    if likes is not None: a['like'] = [({'like': v, 'c': round(v - .05, 3), 'st': (st or [1.0] * 5)[i]} if v is not None else {'like': None}) for i, v in enumerate(likes)]
    return WD.rate_words(a)['take']['words']
SG = WD.MODEL.get('sung')
need(bool(SG) and SG['names'][0] == 'bias' and all(k in WD.FEATS for k in SG['names']) and {'lk', 'm_lk', 'gain'} <= set(SG['names']), 'the sung logistic is there, over facts the module knows: the likeness to the hazzan and the rival-line number among them')
F5 = WD.take_facts(answer(sung)['take']['words'], [{'fit': r[12]} for r in sung], None, [{'like': .7, 'c': .6, 'st': 1.1}, {'like': .5}, {'like': None}, {'like': .6, 'c': .5, 'st': .9}, {'like': .4, 'c': .3, 'st': .8}], -.1)
need(F5[0]['lk'] == .7 and F5[0]['lkc'] == .6 and F5[0]['lkst'] == 1.1 and F5[0]['m_lk'] == .5 and F5[2]['lk'] is None and F5[2]['m_lk'] == .5 and F5[1]['gain'] == -.1,
     'the facts of a word: its likeness, the take\'s (the median of the other words that have one), the rival number', F5[0]['m_lk'], F5[2]['m_lk'])
base = sung_words(None)
need(all(t['said'] == 0 for t in base), '(the made-up sung line: under the level guard, the rival lines not sure — v6.2 gives no word of it a number)', [t['said'] for t in base])
# (the rival number stays inside v6.2's margin in all of these, so that only the sung logistic can speak)
hi = sung_words([.75, .8, .7, .78, .72])
# another line sung: the ears find a consonant here and there, the hazzan's sounds are not found, the path is like nothing
wrong = [W('אבגד', 3, .22, 0.0, .9, drop=20.0, dph=4.0), W('הוזח', 3, .35, .9, .9, drop=12.0, dph=2.0), W('טיכל', 3, .18, 1.8, .9, drop=25.0, dph=5.0), W('מנסע', 3, .3, 2.7, .9, drop=15.0, dph=3.0), W('פצקר', 3, .2, 3.6, .9, drop=22.0, dph=4.0)]
lo = sung_words([.2, .25, .15, .22, .18], rival=.15, rows=wrong)
need(sum(t['said'] >= .5 for t in hi) >= 4, 'every word like the hazzan\'s own: the sung logistic gives the words their tick', [t['said'] for t in hi])
need(all(t['said'] < .5 for t in lo), 'another line sung (the ears low, nothing like the hazzan, another line ahead): no tick', [t['said'] for t in lo])
gap = copy.deepcopy(sung); gap[2] = W('טיכל', 3, .12, 1.8, .1, drop=30.0, dph=6.0)   # a word that is not there: nothing heard, squeezed, the line better without it
hole = sung_words([.75, .8, .12, .78, .72], st=[1.0, 1.0, .2, 1.0, 1.0], rows=gap)
need(hole[2]['said'] < .5 and sum(t['said'] >= .5 for t in hole) >= 3, 'a hole in a line that is like him (nothing heard there, unlike its hazzan word, squeezed by the path): that word is not ticked, the others are', [t['said'] for t in hole])
pointed = sung_words([.75, .8, .7, .78, .72], notes={})
need(all(t['said'] == 0 for t in pointed), 'the same take on a line WITH nikud (Tehillim): the sung logistic is not asked — read lines keep the rule they were measured with', [t['said'] for t in pointed])
need(all(t['gone'] == 0 for t in hi + lo + hole), '... and it never calls a word missing', [t['gone'] for t in lo])
clear_like = answer(clear); clear_like['like'] = [{'like': .1, 'c': .0, 'st': .3}] * 5; cl = WD.rate_words(clear_like)['take']['words']; c0 = WD.rate_words(answer(clear))['take']['words']
need(all(a['said'] >= b['said'] for a, b in zip(cl, c0)), 'a word the reading logistic is sure of keeps its number where the whole take is unlike the hazzan (his clip may be off): the sung logistic adds, it does not take', [a['said'] for a in cl], [b['said'] for b in c0])

# ... a hole in a take that is like the hazzan (MODEL['lkhole']): the reading logistic is not asked about that word
HT, HG = WD.MODEL['lkhole']
x0 = WD.take_facts(answer(clear)['take']['words'], [{'fit': r[12]} for r in clear], None, [{'like': HT + .2, 'c': .5, 'st': 1.0}] * 5, -.2)[0]   # a word every ear has (the reading logistic: sure)
x_in = {**x0, 'lk': HT + .2, 'm_lk': HT + .2}; x_hole = {**x0, 'lk': HT + .2 - HG - .05, 'lkc': .1, 'lkst': .4, 'm_lk': HT + .2}; x_low = {**x_hole, 'm_lk': HT - .05}
sg_only = lambda x: WD.logit(x, WD.MODEL['sung'])
need(WD.rate(x_in)[0] == max(WD.logit(x_in, WD.MODEL['said']), sg_only(x_in)), 'a word like its take: the better of the two logistics, as before', WD.rate(x_in)[0])
need(WD.rate(x_hole)[0] == sg_only(x_hole) < WD.logit(x_hole, WD.MODEL['said']), 'a word under a take that is like the hazzan, by the gap: the sung logistic alone (the reading one would have said more)', WD.rate(x_hole)[0], WD.logit(x_hole, WD.MODEL['said']))
need(WD.rate(x_low)[0] == max(WD.logit(x_low, WD.MODEL['said']), sg_only(x_low)), '... in a take that is NOT like the hazzan (his clip may be off) the reading logistic still speaks', WD.rate(x_low)[0])
need(WD.rate({**x_hole, 'vslots': 2, 'vmis': 0.0})[0] == WD.logit({**x_hole, 'vslots': 2, 'vmis': 0.0}, WD.MODEL['said']), '... and never on a line with nikud')

# ... and a word that is like the hazzan's own word is not called missing on a sung line (MODEL['lkgone'])
LG = WD.MODEL['lkgone']
def gone_of(like, notes=None):
    a = answer(clear, notes=notes, vow=[2] * 5 if notes is not None else None); a['like'] = [{'like': .7, 'c': .6, 'st': 1.0}] * 2 + [{'like': like, 'c': like - .05, 'st': .3}] + [{'like': .7, 'c': .6, 'st': 1.0}] * 2
    return WD.rate_words(a)['take']['words'][2]['gone']
need(gone_of(LG - .1) >= rule.RULE['gone'] and gone_of(LG + .05) == 0, 'the hole of the clear line: missing while it is unlike the hazzan\'s word, not missing when it is like it (a sung line)', gone_of(LG - .1), gone_of(LG + .05))
need(gone_of(LG + .05, notes={}) >= rule.RULE['gone'], '... on a line with nikud the likeness is not asked: missing as before', gone_of(LG + .05, notes={}))

print('(v6.4) Whisper heard the sung take too (wh.py): its facts, and the sung logistic that was fitted with them (MODEL["sungw"]):')
SW = WD.MODEL.get('sungw')
need(bool(SW) and all(k in WD.FEATS for k in SW['names']) and set(SG['names']) < set(SW['names']) and {'wg', 'm_wg', 'wgh', 'wl', 'm_wl'} <= set(SW['names']),
     'the logistic with Whisper\'s facts is there: v6.3\'s fifteen and Whisper\'s word and frames', SW and SW['names'])
def wh_of(g, like, gh=None): return {'g': g, 'gh': gh or [3.0] * len(g), 'lp': [None if v is None else -4.0 + v for v in g], 'like': [({'like': v, 'c': round(v - .05, 3), 'st': 1.0} if v is not None else {'like': None}) for v in like]}
F6 = WD.take_facts(answer(sung)['take']['words'], None, None, None, -.1, wh_of([3.0, 2.0, None, 1.0, -0.5], [.7, .5, None, .6, .2]))
need(F6[0]['wg'] == 3.0 and F6[0]['m_wg'] == 1.0 and F6[2]['wg'] is None and F6[0]['wgh'] == 3.0 and F6[0]['wlp'] == -1.0 and F6[0]['wl'] == .7 and F6[0]['m_wl'] == .5 and F6[4]['wlc'] == .15 and F6[1]['wlst'] == 1.0,
     'the facts of a word: what the sound adds to it, the take\'s other words\' (the median), the hazzan\'s own, its frames against his', F6[0])
need(all(F5[0].get(k) is None for k in ('wg', 'm_wg', 'wgh', 'wlp', 'wl', 'm_wl', 'wlc', 'wlst')), 'an answer without Whisper: none of its facts', {k: F5[0].get(k) for k in ('wg', 'wl')})
F7 = WD.take_facts(answer(sung)['take']['words'], None, None, None, -.1, {**wh_of([3.0, 2.0, None, 1.0, -0.5], [.7, .5, None, .6, .2]), 'size': 'base'})
need(F7[0]['wg'] is None and F7[0]['wl'] is None and WD.take_facts(answer(sung)['take']['words'], None, None, None, -.1, {**wh_of([3.0] * 5, [.7] * 5), 'size': WD.WH_SIZE})[0]['wg'] == 3.0,
     'the facts of another Whisper than the one the weights were fitted on (DK_WHISPER=base) are not read; the fitted size\'s are', F7[0]['wg'])
def sungw_words(likes, g, wl, rival=-.02, notes=None, rows=None, st=None):
    a = answer(rows or sung, notes=notes, vow=[2] * 5 if notes is not None else None); a['take']['rival'] = {'gain': rival}
    a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': (st or [1.0] * 5)[i]} for i, v in enumerate(likes)]
    if g is not None: a['wh'] = wh_of(g, wl)
    return WD.rate_words(a)['take']['words']
# a take the phone model's frames find only half like the hazzan (another voice, another key): v6.3 leaves its words unticked
mid = [.3, .32, .28, .31, .29]; v63 = sungw_words(mid, None, None)
need(sum(t['said'] >= .5 for t in v63) <= 2, '(a sung take a third like the hazzan on the phone model\'s frames — another voice, another key: v6.3\'s logistic ticks two of its five words at most)', [t['said'] for t in v63])
heard = sungw_words(mid, [3.0, 2.5, 2.8, 3.2, 2.6], [.6, .62, .58, .65, .6])
need(all(t['said'] >= .5 for t in heard), 'the same take with Whisper hearing every word (the sound adds 2.5 to 3 nats to each, its frames like the hazzan\'s): every word ticked', [t['said'] for t in heard])
deaf = sungw_words(mid, [0.0, -.2, .1, -.1, 0.0], [.2, .22, .18, .25, .2], rival=.15, rows=wrong)
need(all(t['said'] < .5 for t in deaf), 'another line sung, and Whisper finds none of the page\'s words in it: no tick', [t['said'] for t in deaf])
one = sungw_words(mid, [3.0, 2.5, -.3, 3.2, 2.6], [.6, .62, .15, .65, .6], st=[1.0, 1.0, .2, 1.0, 1.0], rows=gap)
need(one[2]['said'] < .5 <= min(one[i]['said'] for i in (0, 1, 3, 4)), 'a word that is not there (nothing heard, the sound adds nothing to it, squeezed): not ticked, the line\'s other words are', [t['said'] for t in one])
need(all(t['said'] == 0 for t in sungw_words([.75, .8, .7, .78, .72], [3.0] * 5, [.6] * 5, notes={})), 'a line WITH nikud is not asked of the sung logistics, Whisper or no Whisper', None)
xw = {**x0, 'lk': .45, 'm_lk': .45, 'lkc': .4, 'lkst': 1.0, 'wg': 3.0, 'm_wg': 3.0, 'wgh': 3.0, 'wlp': -1.0, 'wl': .6, 'm_wl': .6, 'wlc': .5, 'wlst': 1.0}
need(WD.rate(xw)[0] == max(WD.logit(xw, WD.MODEL['said']) if (xw['best'] >= WD.MODEL['hear'] and xw['m_best'] >= WD.MODEL['line']) else 0.0, WD.logit(xw, SW)), 'with Whisper\'s facts the tick is the reading logistic\'s or sungw\'s, whichever says more', WD.rate(xw)[0], WD.logit(xw, SW))
need(WD.rate({**xw, 'wg': None})[0] == max(WD.logit(xw, WD.MODEL['said']) if (xw['best'] >= WD.MODEL['hear'] and xw['m_best'] >= WD.MODEL['line']) else 0.0, WD.logit(xw, SG)), '... and without them (Whisper not loaded, a clip over its window) v6.3\'s sung logistic answers', WD.rate({**xw, 'wg': None})[0], WD.logit(xw, SG))

print('(v6.5) a sung line with NO hazzan that Whisper heard: the sung logistic over the ears and its opinion of the words alone (MODEL["sungn"]):')
SN = WD.MODEL.get('sungn'); HAZ = {'fit', 'm_fit', 'nofit', 'lk', 'm_lk', 'lkc', 'lkst', 'wgh', 'wl', 'm_wl', 'wlc', 'wlst'}
need(bool(SN) and SN['names'][0] == 'bias' and all(k in WD.FEATS for k in SN['names']) and not (HAZ & set(SN['names'])) and {'wg', 'm_wg', 'wlp', 'm_best'} <= set(SN['names']),
     'the logistic is there: the ears, Whisper\'s opinion of the word and of the take, and no fact that needs a hazzan', SN and SN['names'])
def wh_take(g): return {'size': WD.WH_SIZE, 'g': g, 'lp': [None if v is None else -4.0 + v for v in g]}   # (wh.facts with no hazzan: no 'gh', no 'like')
def sungn_words(g, rival=-.02, notes=None, rows=None, likes=None):
    a = answer(rows or sung, fit=False, notes=notes, vow=[2] * 5 if notes is not None else None); a['take']['rival'] = {'gain': rival}
    if g is not None: a['wh'] = wh_take(g)
    if likes is not None: a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': 1.0} for v in likes]
    return WD.rate_words(a)['take']['words']
F8 = WD.take_facts(answer(sung, fit=False)['take']['words'], None, None, None, -.1, wh_take([3.0, 2.0, None, 1.0, -0.5]))
need(F8[0]['wg'] == 3.0 and F8[0]['m_wg'] == 1.0 and F8[0]['wlp'] == -1.0 and all(F8[0][k] is None for k in ('wgh', 'wl', 'm_wl', 'wlc', 'wlst', 'lk', 'fit')) and F8[0]['best'] == F8[0]['best3'],
     'the facts of a word with no hazzan: what the sound adds to it, the take\'s, its log-probability — and nothing of a hazzan', {k: F8[0][k] for k in ('wg', 'm_wg', 'wlp', 'wgh', 'wl', 'lk')})
none = sungn_words(None)
need(all(t['said'] == 0 for t in none), '(the made-up sung line with no hazzan and no Whisper: no word of it gets a number — as v6.4 and before)', [t['said'] for t in none])
heard = sungn_words([3.0, 2.5, 2.8, 3.2, 2.6])
need(all(t['said'] >= .5 for t in heard), 'the same take with Whisper hearing every word (the sound adds 2.5 to 3 nats to each): every word ticked, with no hazzan', [t['said'] for t in heard])
deaf = sungn_words([0.0, -.2, .1, -.1, 0.0], rival=.15, rows=wrong)
need(all(t['said'] < .5 for t in deaf), 'another line sung, and Whisper finds none of the page\'s words in it: no tick', [t['said'] for t in deaf])
one = sungn_words([3.0, 2.5, -.3, 3.2, 2.6], rows=gap)
need(one[2]['said'] < .5 <= min(one[i]['said'] for i in (0, 1, 3, 4)), 'a word that is not there (nothing heard, the sound adds nothing to it): not ticked, the line\'s other words are', [t['said'] for t in one])
need(all(t['said'] == 0 for t in sungn_words([3.0] * 5, notes={})), 'a line WITH nikud is not asked of it', None)
need(all(a['gone'] == b['gone'] for a, b in zip(heard + deaf + one, none + sungn_words(None, rival=.15, rows=wrong) + sungn_words(None, rows=gap))), '... and it never changes "missing": the same number with Whisper\'s facts and without', [t['gone'] for t in one])
xn = {**x0, 'fit': None, 'm_fit': None, 'best': x0['best3'], 'm_best': x0['m_best3'], 'lk': None, 'm_lk': None, 'lkc': None, 'lkst': None, 'wg': 3.0, 'm_wg': 3.0, 'wlp': -1.0}
rd = lambda x: WD.logit(x, WD.MODEL['said']) if (x['best'] >= WD.MODEL['hear'] and x['m_best'] >= WD.MODEL['line']) else 0.0
need(WD.rate(xn)[0] == max(rd(xn), WD.logit(xn, SN)), 'with no hazzan the tick is the reading logistic\'s or sungn\'s, whichever says more', WD.rate(xn)[0], WD.logit(xn, SN))
need(WD.rate({**xn, 'wg': None})[0] == rd(xn), '... without Whisper\'s opinion the reading logistic alone, as before', WD.rate({**xn, 'wg': None})[0])
xh = {**xn, 'lk': .45, 'm_lk': .45, 'lkc': .4, 'lkst': 1.0}   # a hazzan whose line Whisper could not hear (over its window): his likeness is there, Whisper's frames against him are not
need(WD.rate(xh)[0] == max(rd(xh), WD.logit(xh, SG)), 'with a hazzan and only the take\'s facts from Whisper (his line over its window): v6.3\'s sung logistic, not sungn', WD.rate(xh)[0], WD.logit(xh, SG))
# ... the floor on Whisper's own evidence (MODEL['whmin']): a take in which NOTHING is heard — no ear has a consonant, the sound adds nothing
FL = WD.MODEL.get('whmin')
xz = {**xn, 'best': 0.0, 'best3': 0.0, 'm_best': 0.0, 'skel': 0.0, 'hskel': 0.0, 'vskel': 0.0, 'kept': .5, 'drop': 5.0, 'drop_ph': 1.0, 'xtra': 0.0, 'gain': 0.0, 'wg': 0.0, 'm_wg': 0.0, 'wlp': -6.0}
need(FL is not None and FL > 0 and WD.logit(xz, SN) >= .5 and WD.rate(xz)[0] == 0, 'a word of a take in which nothing is heard: the logistic alone would tick it (nothing speaks against it), the floor on what the sound adds does not let it', FL, round(WD.logit(xz, SN), 3), WD.rate(xz)[0])
need(WD.rate({**xn, 'wg': FL - .01})[0] == rd(xn) and WD.rate({**xn, 'wg': FL})[0] == max(rd(xn), WD.logit({**xn, 'wg': FL}, SN)), '... under the floor the reading logistic alone; at the floor sungn speaks', FL)
import wh as WHM
tk = {'size': 'small', 'lp': [-1.0, -2.5, None], 'lp0': [-4.0, -3.0, None], 'feat': None}
need(WHM.facts(tk) == {'size': 'small', 'g': [3.0, 0.5, None], 'lp': [-1.0, -2.5, None]}, 'wh.facts with no hazzan: the take\'s own numbers and no more (app.run_check sends them for a line with no nikud and no hazzan)', WHM.facts(tk))

print('(v6.5) the guard against a hazzan clip that is not this line (words.hazzan_doubt, no_hazzan):')
GH = WD.MODEL.get('ghmin')
def clip_answer(gh, g=(3.0, 2.5, 2.8, 3.2, 2.6), likes=(.2, .22, .18, .25, .2), notes=None, size=None):
    a = answer(sung, notes=notes, vow=[2] * 5 if notes is not None else None); a['take']['rival'] = {'gain': -.02}; a['ref'] = {'words': [{'w': r[0]} for r in sung]}; a['vowels'] = {'1': [{'you': 'E', 'ref': 'A'}]}
    a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': 1.0} for v in likes]; a['wh'] = {**wh_of(list(g), [v + .05 for v in likes], gh=list(gh)), **({'size': size} if size else {})}
    return a
off = clip_answer([0.1, -.3, 0.0, .2, -.1]); d = WD.hazzan_doubt(off)
need(GH is not None and d == {'mean': -0.02, 'n': 5}, 'a hazzan clip in which Whisper finds none of the page\'s words (the sound adds nothing to them): doubted', GH, d)
need(WD.hazzan_doubt(clip_answer([3.0, 2.0, 2.5, 1.5, 2.8])) is None and WD.hazzan_doubt(clip_answer([3.0, -.5, None, .2, 2.0])) is None, 'his own line (the sound adds 2 to 3 nats a word), or a line with a word or two he is not heard in: not doubted')
need(WD.hazzan_doubt(clip_answer([GH - .01] * 5)) is not None and WD.hazzan_doubt(clip_answer([GH] * 5)) is None, 'the bar is the mean over the words heard', GH)
need(WD.hazzan_doubt(clip_answer([0.0, None, None, None, None])) is None, 'one word heard is not enough to doubt a clip')
need(WD.hazzan_doubt(clip_answer([0.0] * 5, notes={})) is None and WD.hazzan_doubt(clip_answer([0.0] * 5, size='base')) is None and WD.hazzan_doubt(answer(sung)) is None,
     'a line with nikud, another Whisper than the fitted one, an answer without Whisper: never doubted')
aside = WD.no_hazzan(clip_answer([0.1, -.3, 0.0, .2, -.1]), d)
need(not any(k in aside for k in WD.HAZZAN_KEYS) and aside['ref_doubt'] == d and set(aside['wh']) <= {'size', 'g', 'lp'} and aside['wh']['g'] == [3.0, 2.5, 2.8, 3.2, 2.6],
     'set aside: nothing of the hazzan left in the answer (his line, the fit, the likeness, the vowel notes against him), Whisper\'s opinion of the take kept, and the answer says so', sorted(aside))
# what a wrong clip does (LAB_NOTES §50): it does not take ticks from the words that were sung — it makes the checker LENIENT. The sung
# logistic reads "Whisper does not hear the hazzan sing this word" as "lean on the take alone", for every word of the line; a word that
# is NOT there (nothing heard, the sound adds under a nat to it) then gets a number ten times what his own clip gives it
def hole_answer(gh, likes):
    a = answer(gap); a['take']['rival'] = {'gain': -.02}; a['ref'] = {'words': [{'w': r[0]} for r in gap]}
    a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': 1.0} for v in likes]; a['wh'] = wh_of([3.0, 2.5, .9, 3.2, 2.6], [v + .05 for v in likes], gh=gh); return a
own = [t['said'] for t in WD.rate_words(hole_answer([3.0, 2.8, 2.9, 3.1, 2.7], [.6, .62, .15, .65, .6]))['take']['words']]
other = hole_answer([0.1, -.3, 0.0, .2, -.1], [.2, .22, .18, .25, .2]); wrong = [t['said'] for t in WD.rate_words(other)['take']['words']]
after = [t['said'] for t in WD.rate_words(WD.no_hazzan(hole_answer([0.1, -.3, 0.0, .2, -.1], [.2, .22, .18, .25, .2]), WD.hazzan_doubt(other)))['take']['words']]
need(own[2] < .1 and wrong[2] >= 5 * own[2] and after[2] < own[2] and all(min(v[i] for i in (0, 1, 3, 4)) >= .5 for v in (own, wrong, after)),
     'a word that is not there: against his own clip a number near 0; against another line\'s clip many times that (the checker turned lenient); with the clip set aside 0 again — and the four sung words ticked all three times', own, wrong, after)

print('(v6.8) the ear that was taught on singing (sungear.py) heard the line: a logistic of its own for the tick and one for "missing", over every fact and its two:')
MS_ = WD.MODEL; NEWF = {'sl', 'm_sl', 'sn', 'm_sn'}; OLD_M = {k: v for k, v in MS_.items() if k not in ('sungs', 'sgone', 'sungsn', 'sgonen', 'sline', 'swrote')}
need(all(MS_.get(k) and all(n in WD.FEATS for n in MS_[k]['names']) and NEWF <= set(MS_[k]['names']) for k in ('sungs', 'sgone', 'sungsn', 'sgonen')) and not any(HAZ & set(MS_[k]['names']) for k in ('sungsn', 'sgonen')),
     'the four are there: with the hazzan and without one (no fact of his in those), each with the ear\'s facts of the word and of the take')
def se_of(lr, nd, h=True): return {'ear': 'x', 'lr': lr, 'need': nd, 'line': -1.0, 'wrote': [None if v is None else 1.0 if v > -2 else 0.0 for v in lr], **({'lrh': [0.1] * len(lr), 'needh': [.5] * len(lr), 'lineh': -1.0} if h else {})}
def se_words(lr, nd, g=(3.0, 2.5, 2.8, 3.2, 2.6), likes=(.6, .62, .58, .65, .6), notes=None, rows=None, haz=True, model=None):
    a = answer(rows or sung, fit=haz, notes=notes, vow=[2] * 5 if notes is not None else None); a['take']['rival'] = {'gain': -.02}
    if haz: a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': 1.0} for v in likes]; a['wh'] = wh_of(list(g), [v + .05 for v in likes])
    else: a['wh'] = wh_take(list(g))
    if lr is not None: a['se'] = se_of(list(lr), list(nd), haz)
    return WD.rate_words(a, model)
GOOD, GN = [.2, 0.0, .3, .1, .2], [.5, .3, .6, .4, .5]; HOLE, HN = [.2, 0.0, -7.0, .1, .2], [.5, .3, -5.0, .4, .5]; HG, HL = (3.0, 2.5, -.3, 3.2, 2.6), (.6, .62, .12, .65, .6)
F9 = WD.take_facts(answer(sung)['take']['words'], None, None, None, -.1, None, se_of([-1.0, -2.0, None, .5, -9.0], [0.0, .5, None, 1.0, -6.0]))
need(F9[0]['sl'] == -1.0 and F9[0]['m_sl'] == -2.0 and F9[4]['sn'] == -6.0 and F9[2]['sl'] is None and F9[0]['slh'] == .1 and WD.FEATS['sl'](F9[4]) == -2.0 and WD.FEATS['sl'](F9[3]) == 0.0 and WD.FEATS['sl2'](F9[4]) == 1.5,
     'the facts of a word: its own two, the middle of the take\'s other words\', the hazzan\'s; nothing counts over 0 or under -8', {k: F9[0][k] for k in ('sl', 'm_sl', 'sn', 'm_sn', 'slh')})
need(WD.take_facts(answer(sung)['take']['words'], None, None, None, -.1, None, se_of([0.0] * 4, [0.0] * 4))[0]['sl'] is None, 'facts for another count of words than the take\'s are not read')
S0, G0 = rule.RULE['said'], rule.RULE['gone']
for haz in (True, False):
    w = 'with the hazzan' if haz else 'with no hazzan'; hole, hn, hg = (HOLE, HN, HG) if haz else ([.2, 0.0, -8.0, .1, .2], [.5, .3, -7.0, .4, .5], (3.0, 2.5, -1.5, 3.2, 2.6))   # (with no hazzan to hold the word against, "missing" asks for more)
    al = se_words(GOOD, GN, haz=haz)['take']['words']; ho = se_words(hole, hn, hg, HL, rows=gap, haz=haz)['take']['words']; none = se_words(None, None, hg, HL, rows=gap, haz=haz)['take']['words']
    need(all(t['said'] >= S0 and t['gone'] < G0 for t in al), f'{w}: every word sung, every word ticked', [t['said'] for t in al])
    need(ho[2]['gone'] >= G0 and ho[2]['said'] < S0 and all(t['said'] >= S0 for i, t in enumerate(ho) if i != 2), f'{w}: a word left out of a sung line that this ear hears: missing; the others ticked', [(t['said'], t['gone']) for t in ho])
    need(all((x['said'], x['gone']) == (y['said'], y['gone']) for x, y in zip(none, se_words(None, None, hg, HL, rows=gap, haz=haz, model=OLD_M)['take']['words'])), f'{w}: an answer without this ear\'s facts (no pizmon id, no pointed copy, no file) is rated as v6.7 rated it')
    far = se_words([-5.0, -4.0, -7.0, -6.0, -5.0], [-4.0] * 5, (0.0,) * 5, (.2,) * 5, rows=gap, haz=haz)['take']['words']
    need(all(t['gone'] == 0 for t in far) and not any('lheard' in t for t in far), f'{w}: a take in which this ear does not hear the line: no word of it is called missing', [t['gone'] for t in far])
def half(w):
    a = answer(gap); a['take']['rival'] = {'gain': -.02}; a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': 1.0} for v in HL]; a['wh'] = wh_of(list(HG), [v + .05 for v in HL]); a['se'] = {**se_of(HOLE, HN), 'wrote': w}; return WD.rate_words(a)['take']['words'][2]
need(half([1.0, .67, .33, .5, 1.0])['gone'] >= G0 and half([1.0, .67, .5, .5, 1.0])['gone'] == 0 and half([1.0, .67, None, .5, 1.0])['gone'] >= G0, 'a word half of whose letters this ear itself wrote where the word should be is never called missing; under half: missing as before', MS_.get('swrote'))
need(all(t.get('lheard') == 1 for t in se_words(GOOD, GN)['take']['words']) and not any('lheard' in t for t in se_words(None, None)['take']['words']), 'a line that this ear hears is marked so on its words (lheard)')
al = se_words(GOOD, GN, notes={}); need(all(a['said'] == b['said'] and a['gone'] == b['gone'] for a, b in zip(al['take']['words'], se_words(None, None, notes={})['take']['words'])), 'a line WITH nikud is not asked of it')
nh = WD.no_hazzan(se_words(GOOD, GN)); need(set(nh['se']) == {'ear', 'lr', 'need', 'line', 'wrote'}, 'a hazzan clip set aside: nothing of his line stays in this ear\'s facts', sorted(nh['se']))
def named(lr, name):
    a = answer(gap); a['take']['rival'] = {'gain': -.02}; a['like'] = [{'like': v, 'c': round(v - .05, 3), 'st': 1.0} for v in HL]; a['wh'] = wh_of(list(HG), [v + .05 for v in HL]); a['se'] = {**se_of(lr, GN), **({'name': name} if name else {})}; return WD.rate_words(a)['take']['words'][2]
t1, t2, t3 = named([.2, 0.0, -.2, .1, .2], [2]), named([.2, 0.0, -5.0, .1, .2], [2]), named([.2, 0.0, -7.0, .1, .2], None)
need(t1['said'] >= S0 and t1['gone'] == 0 and t2['said'] < S0 and t2['gone'] == 0 and t3['gone'] >= 0, 'the Name sung "Hashem" (this ear finds it so; the others were asked for "Adonai" and heard nothing): ticked; where even so it does not stand there, not ticked and never missing', (t1['said'], t1['gone']), (t2['said'], t2['gone']))
pair = [{'n': 3, 'skel': .8, 'hskel': .8, 'kept': .8, 'pw': .5, 'swap': None, 'drop': -10.0, 'said': 1.0, 'gone': 0.0}, {'n': 2, 'skel': .7, 'hskel': .67, 'kept': .67, 'pw': .7, 'swap': 29.9, 'drop': 26.3, 'said': 1.0, 'gone': 0.0}, {'n': 2, 'skel': 0.0, 'hskel': 0.0, 'kept': 0.0, 'pw': 1.0, 'swap': None, 'drop': 77.3, 'said': .07, 'gone': .97}]
need(rule.marks_of(pair, None, .3, False)[0] == ['ok', 'off', 'off'] and rule.marks_of([{**t, 'lheard': 1} for t in pair], None, .3, False)[:2] == (['ok', 'ok', 'off'], [None, None, None]), 'the last word left out (200, line 12): the swap test turned the word before it red too; in a line that this ear heard, a word the server is sure of stays ticked')
low = [{'n': 3, 'skel': .3, 'hskel': .1, 'kept': .3, 'pw': .9, 'swap': None, 'drop': 1.0, 'said': .1, 'gone': g} for g in (.2, .95, .3)]
need(rule.marks_of(low, None, .3, False)[3] is True and rule.marks_of([{**t, 'lheard': 1} for t in low], None, .3, False)[::3] == (['unsure', 'off', 'unsure'], False), 'a take the letter head cannot make out: "could not hear it" — unless this ear heard the line: then its words are told one by one')

print('the rule for a rated word (rule.rated_mark): the two bars, and the tick of v6.0 kept:')
S, G = rule.RULE['said'], rule.RULE['gone']
for y, old, want in (({'n': 3, 'said': S, 'gone': 1.0}, 'off', 'ok'), ({'n': 3, 'said': S - .0001, 'gone': G}, 'ok', 'off'), ({'n': 3, 'said': S - .0001, 'gone': G - .0001}, 'unsure', 'unsure'),
                     ({'n': 3, 'said': 0.0, 'gone': G - .0001}, 'ok', 'ok'), ({'n': 3, 'said': 0.0, 'gone': 0.0}, 'off', 'unsure'), ({'n': 1, 'said': 0.0, 'gone': 1.0}, 'unsure', 'unsure'),
                     ({'n': 3, 'said': 0.0}, 'unsure', 'unsure'), ({'n': 3}, 'off', 'off'), ({'n': 0, 'said': 1.0, 'gone': 0.0}, '', '')):
    need(rule.rated_mark(y, old) == want, y, 'v6.0 says', repr(old), '->', repr(rule.rated_mark(y, old)), '(wanted', repr(want) + ')')
L = lambda **kw: [dict({'n': 3, 'skel': .9, 'hskel': .9, 'kept': 1.0, 'pw': .1, 'swap': None, 'drop': -5.0}, **a) for a in kw['words']]
need(rule.marks_of(L(words=[{'said': 1.0, 'gone': 0.0, 'drop': 30.0, 'skel': .3, 'swap': -9.0}, {'said': 1.0, 'gone': 0.0}, {'said': 1.0, 'gone': 0.0}]), None, .05, True)[0] == ['ok', 'ok', 'ok'],
     'a word the old drop test would call dropped (the line 30 nats better without it) is ticked when the server is sure it was said')
need(rule.marks_of(L(words=[{'said': 0.0, 'gone': 0.5, 'drop': 30.0, 'skel': .3, 'swap': -9.0}, {'said': 1.0, 'gone': 0.0}, {'said': 1.0, 'gone': 0.0}]), None, .05, True)[:2] == (['unsure', 'ok', 'ok'], [None, None, None]),
     '... and is "could not hear", not red, when the server is not sure it was missing (no "dropped" either)')
need(rule.marks_of(L(words=[{'drop': 30.0, 'skel': .3, 'swap': -9.0}, {}, {}]), None, .05, True)[:2] == (['off', 'ok', 'ok'], ['dropped', None, None]), '... while a server before v6.1 (no numbers) keeps the rule of v6.0: red, dropped')
sc = rule.score_of({'skip': False, 'p': {'throat': None, 'vowels': None, 'shva': None, 'clarity': None}, 'sure': 1.0}, ['ok', 'ok', 'unsure', 'ok'])
need(sc == {'score': 100, 'sure': 75}, 'the score: a word the checker could not hear is left out of the words part, and the score is that much less sure', sc)
print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
