"""wh.py without Whisper: what is made of its answers (the gains, the hazzan's sound read at Whisper's frames, the
facts of a take against a hazzan line on made-up frames) and how the line's words are asked of it (the Name by its
sound). No model, no audio: numpy only (runs in the push checks). What Whisper itself says is the bench's to measure
(tools/bench/wh_exam.py, LAB_NOTES §48)."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, os.path.join(HERE, 'bench'))
import numpy as np
import wh as WH, like as LK, srvtext

bad = []
def check(name, ok, got=None):
    if not ok: bad.append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else f'   got {got}'))

check('nothing is loaded by importing wh.py', WH.ready() is None and WH.why() is None)
check('a layer is named for each size', WH.LAYER == {'base': 5, 'small': 10}, WH.LAYER)

# 1. the gains: with the sound less without it; a word with no tokens has none
g = WH.gains([-1.0, -4.5, None, -2.0], [-4.0, -4.25, -3.0, None])
check('gains = lp - lp0, None where either is missing', g == [3.0, -0.25, None, None], g)

# 2. the hazzan's sound per phone-model frame, read at Whisper's frames (50 a second against 49.95)
nb = np.linspace(0, 1, 500).astype(np.float16); s = WH.sound_at(nb, 0.02002, 480)
check('sound_at: one value per Whisper frame, in order, from the same times', s.shape == (480,) and abs(float(s[0])) < 1e-6 and np.all(np.diff(s) >= 0) and abs(float(s[240]) - float(nb[int(240 * .02 / .02002)])) < 1e-6)
check('sound_at: past the end of the hazzan\'s frames the last one is read', float(WH.sound_at(nb, 0.02, 600)[-1]) == float(nb[-1]))
check('sound_at: no sound kept (an older cache) -> every frame weighs the same', np.all(WH.sound_at([], 0.02, 7) == 1.0))

# 3. the facts of a take against the hazzan's line, on made-up frames: four words of three "sounds", ten frames a sound
rng = np.random.default_rng(11); PH = rng.standard_normal((30, 768)); OFF = rng.standard_normal((1, 768))
def line(sounds): return np.concatenate([np.repeat(PH[s][None], 10, axis=0) for s in sounds])
def voice(fr, shift): return fr + shift * OFF + .25 * rng.standard_normal(fr.shape)
WORDS = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]]; flat = [s for w in WORDS for s in w]
RW = [{'t0': i * .6, 't1': (i + 1) * .6} for i in range(4)]   # thirty frames a word at 50 a second
ref = {'feat': LK.feat(voice(line(flat), 0.0)), 'lp': [-1.0, -1.5, -1.2, -0.8], 'lp0': [-4.0, -4.5, -3.9, -5.0]}
take = {'feat': LK.feat(voice(line(flat), 1.5)), 'lp': [-1.2, -1.4, -1.0, -1.1], 'lp0': [-4.0, -4.5, -3.9, -5.0]}
F = WH.facts(take, ref, np.ones(120, dtype=np.float16), 0.02, RW)
check('facts: g, gh, lp and like, one per word', all(len(F[k]) == 4 for k in ('g', 'gh', 'lp', 'like')), {k: (len(v) if isinstance(v, list) else v) for k, v in F.items()})
check('facts: the size of the Whisper that heard the take goes along', WH.facts({**take, 'size': 'small'}, ref, np.ones(120, dtype=np.float16), 0.02, RW)['size'] == 'small' and F['size'] is None)
check('facts: g is the take\'s gain, gh the hazzan\'s own', F['g'] == [2.8, 3.1, 2.9, 3.9] and F['gh'] == [3.0, 3.0, 2.7, 4.2], (F['g'], F['gh']))
check('facts: the same line in another voice is like the hazzan word by word', all(d['like'] is not None and d['like'] > .6 for d in F['like']), F['like'])
check('facts: like carries like, c and st only', all(set(d) == {'like', 'c', 'st'} for d in F['like']), F['like'][0])
# ... with the third word replaced by other sounds: that word falls, the others stay
t2 = {**take, 'feat': LK.feat(voice(line(WORDS[0] + WORDS[1] + [20, 21, 22] + WORDS[3]), 1.5))}
F2 = WH.facts(t2, ref, np.ones(120, dtype=np.float16), 0.02, RW)
check('facts: a replaced word is unlike its hazzan word; its neighbours are not', F2['like'][2]['like'] < .25 and min(F2['like'][i]['like'] for i in (0, 1, 3)) > .6, [d['like'] for d in F2['like']])
# ... and a take of another line is like nothing
t3 = {**take, 'feat': LK.feat(voice(line(list(range(12, 24))), 1.5))}
F3 = WH.facts(t3, ref, np.ones(120, dtype=np.float16), 0.02, RW)
check('facts: another line is unlike the hazzan in every word', max(d['like'] for d in F3['like'] if d['like'] is not None) < .3, [d['like'] for d in F3['like']])

# 4. the words as Whisper is asked for them (app.whisper_words, read from app.py without loading the server)
T = srvtext.load(vocab=False); ww = T['whisper_words']; NAME = T['WHISPER_NAME']
check('the Name is asked for by its sound', ww(['כתר', 'יתנו', 'לך', 'יי']) == ['כתר', 'יתנו', 'לך', NAME], ww(['כתר', 'יתנו', 'לך', 'יי']))
check('... written out too, and after a prefix', ww(['יהוה', 'ליי', 'וביהוה']) == [NAME, 'ל' + NAME, 'וב' + NAME], ww(['יהוה', 'ליי', 'וביהוה']))
check('a word is asked for by its letters as written: no nikud, the final forms kept', ww(['מֶלֶךְ', 'שלום', 'קץ־']) == ['מלך', 'שלום', 'קץ'], ww(['מֶלֶךְ', 'שלום', 'קץ־']))

print('\nALL GOOD' if not bad else f'\nFAILED: {bad}'); sys.exit(1 if bad else 0)
