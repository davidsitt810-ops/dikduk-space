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

# 5. (v6.5.1) a load that fails is tried again: on the Mac the model's fetch broke once (84 MB of 967) and the server
#    ran a day without Whisper. No model here: Ear is replaced by one that fails as often as it is told to.
class Net(Exception): pass
def fake(fails, exc=Net('Connection broken: IncompleteRead')):
    calls = []
    class E:
        def __init__(self, size=None):
            calls.append(size)
            if len(calls) <= fails: raise exc
            self.size = size; self.layer = 10; self.rev = 'r'
    return E, calls
def fresh(size='small'):
    WH._EAR = None; WH._WHY = None; WH._TRIED = 0; WH._AGAIN = False; WH.SIZE = size
REAL = WH.Ear, WH.SIZE
try:
    fresh(); WH.Ear, calls = fake(2); naps = []; said = []
    e = WH.load(tries=5, pause=10, sleep=naps.append, log=lambda *a, **k: said.append(a[0]))
    check('load: a fetch that breaks twice is tried a third time, and the ear is there', e is not None and WH.ready() is e and len(calls) == 3 and WH.why() is None, (len(calls), WH.why()))
    check('load: a longer wait before each new try', naps == [10.0, 20.0], naps)
    check('load: each failure is said in the log, with its reason', len(said) == 2 and all('IncompleteRead' in x for x in said), said)
    check('state: the ear that is loaded, and how many tries it took', WH.state() == {'size': 'small', 'layer': 10, 'rev': 'r', 'tries': 3}, WH.state())
    fresh(); WH.Ear, calls = fake(4); naps = []
    WH.load(tries=9, pause=25, sleep=naps.append, log=None)
    check('load: ... but never longer than PAUSE_MAX', naps == [25.0, 50.0, 60.0, 60.0] and WH.PAUSE_MAX == 60.0, naps)
    check('load: enough tries as it is set for a line that drops every 84 MB of the 967', WH.TRIES >= 12, WH.TRIES)
    fresh(); WH.Ear, calls = fake(99); naps = []; said = []
    e = WH.load(tries=4, pause=1, sleep=naps.append, log=lambda *a, **k: said.append(a[0]))
    check('load: it gives up after `tries`, and says so', e is None and len(calls) == 4 and naps == [1.0, 2.0, 3.0] and 'NOT loaded after 4 tries' in said[-1], (len(calls), naps, said[-1:]))
    check('state: why there is no ear, and that nobody is trying any more', WH.state()['size'] is None and 'IncompleteRead' in WH.state()['why'] and WH.state()['tries'] == 4 and WH.state()['again'] is False, WH.state())
    seen = []
    fresh(); WH.Ear, calls = fake(1); e = WH.load(tries=3, pause=1, sleep=lambda t: seen.append(dict(WH.state())), log=None)
    check('state: while it waits to try again it says so, with the last reason', len(seen) == 1 and seen[0]['again'] is True and 'IncompleteRead' in seen[0]['why'] and e is not None, seen)
    fresh(); WH.Ear, calls = fake(99, ImportError('No module named transformers')); naps = []
    e = WH.load(tries=5, pause=1, sleep=naps.append, log=None)
    check('load: a missing package is not tried again', e is None and len(calls) == 1 and naps == [], (len(calls), naps))
    fresh('off'); WH.Ear, calls = fake(0); naps = []
    e = WH.load(tries=5, pause=1, sleep=naps.append, log=None)
    check('load: Whisper off is off (nothing loaded, nothing tried again, nothing said)', e is None and calls == [] and naps == [] and WH.why() == 'off' and WH.state()['tries'] == 0, (calls, naps, WH.why()))
    fresh(); WH.Ear, calls = fake(0); naps = []
    e = WH.load(tries=5, pause=1, sleep=naps.append, log=None)
    check('load: a load that works is done once, with no wait', e is not None and len(calls) == 1 and naps == [], (len(calls), naps))
    check('ear(): still one answer per start by itself (the retry is load\'s)', WH.ear() is e and len(calls) == 1)
finally:
    WH.Ear, WH.SIZE = REAL; WH._EAR = None; WH._WHY = None; WH._TRIED = 0; WH._AGAIN = False
src = open(os.path.join(HERE, '..', 'app.py'), encoding='utf-8').read()
check('the server starts the ear with load (not ear), in both of its ways', src.count('WH.load') >= 2 and 'target=WH.ear' not in src and "WH.ear()" not in src)
check('/health reports the ear by wh.state()', "'whisper': WH.state()" in src)

# 6. (v6.5.1) mac/ears.py: what the Mac's update says about the ear, from a /health answer (made up here; no server)
sys.path.insert(0, os.path.join(HERE, '..', 'mac')); import ears as EARS
H = lambda w: {'ok': True, 'ears': {'whisper': w}}
check('ears: loaded', EARS.say(H({'size': 'small', 'layer': 10, 'rev': 'r', 'tries': 1})) == ('loaded', 'Whisper: loaded (small)'), EARS.say(H({'size': 'small'})))
check('ears: loading', EARS.say(H({'size': None, 'why': 'loading', 'tries': 1, 'again': False}))[0] == 'trying')
check('ears: a try failed and the server is at it again', EARS.say(H({'size': None, 'why': 'ChunkedEncodingError: broken', 'tries': 3, 'again': True}))[0] == 'trying' and 'try 3 failed' in EARS.say(H({'size': None, 'why': 'ChunkedEncodingError: broken', 'tries': 3, 'again': True}))[1])
check('ears: given up', EARS.say(H({'size': None, 'why': 'ChunkedEncodingError: broken', 'tries': 30, 'again': False})) == ('failed', 'Whisper: NOT loaded after 30 tries (ChunkedEncodingError: broken)'), EARS.say(H({'size': None, 'why': 'x', 'tries': 30, 'again': False})))
check('ears: the Mac as it was found on Dec 10 (v6.4: one try, no word of it) reads as failed', EARS.say(H({'size': None, 'why': "ChunkedEncodingError: ('Connection broken: IncompleteRead(84578579 bytes read, 882416501 more expected)'"}))[0] == 'failed')
check('ears: off, and a server before Whisper', EARS.say(H({'size': None, 'why': 'off', 'tries': 0, 'again': False}))[0] == 'off' and EARS.say({'ok': True, 'ears': {'letter_head': True}})[0] == 'none' and EARS.say({})[0] == 'none')
seq = [H({'size': None, 'why': 'loading'}), H({'size': None, 'why': 'E: x', 'tries': 1, 'again': True}), H({'size': None, 'why': 'loading', 'tries': 2}), H({'size': 'small', 'tries': 2})]
now = [0.0]; said = []
st = EARS.watch('u', 90, 5, read=lambda u: seq.pop(0), sleep=lambda t: now.__setitem__(0, now[0] + t), clock=lambda: now[0], out=lambda *a, **k: said.append(a[0]))
check('ears: watch looks until the ear is there', st == ('loaded', 'Whisper: loaded (small)') and now[0] == 15.0 and len(said) == 3, (st, now, said))
now = [0.0]; n = [0]
def down(u): n[0] += 1; raise OSError('refused')
st = EARS.watch('u', 20, 5, read=down, sleep=lambda t: now.__setitem__(0, now[0] + t), clock=lambda: now[0], out=lambda *a, **k: None)
check('ears: watch stops after its time when the server does not answer', st[0] == 'down' and n[0] == 5 and now[0] == 20.0, (st, n, now))
check('ears: the vowel hint of sung lines (v6.6) — ready, not loaded, and a server before it', EARS.hint({'sung_hint': {'on': True, 'for': 'ask', 'ears': 'abc123'}}) == 'Vowel hint (sung lines): ready, for the checks that ask for it (ears abc123)'
      and EARS.hint({'sung_hint': {'on': False, 'why': 'FileNotFoundError: sung_head.pt'}}) == 'Vowel hint (sung lines): not loaded (FileNotFoundError: sung_head.pt)' and EARS.hint({'ok': True}) is None and EARS.hint(None) is None)
# (v7.2) and what else the server runs without: until then the update ended as if all were well when a head had not loaded
W = {'ok': True, 'device': 'mps', 'ears': {'letter_head': True, 'vowel_head': True, 'classifier_v2': True, 'student': True, 'whisper': {'size': 'small'}}}
without = lambda e={}, **k: EARS.whole({**W, **k, 'ears': {**W['ears'], **e}}) or ''
check('ears: whole, on the graphics chip', without().startswith('Ears: ') and 'WITHOUT' not in without(), without())
check('ears: each ear that did not load is named, and only that one', all(without({k: False}).count('WITHOUT') == 1 and f in without({k: False}) for k, f in (('letter_head', 'letter_head.pt'), ('vowel_head', 'full_head.pt'), ('classifier_v2', 'throat_models_v2.json'), ('student', 'student.py'))))
check('ears: the slow processor is named', without(device='cpu').count('WITHOUT') == 1 and 'graphics chip (it is on the cpu)' in without(device='cpu'), without(device='cpu'))
check('ears: all of them at once', without({'letter_head': False, 'vowel_head': False, 'classifier_v2': False}, device='cpu').count('WITHOUT') == 4)
check('ears: an older server that lacks the fields is not blamed', EARS.whole({'ok': True, 'ears': {'whisper': {}}}) is None and EARS.whole({}) is None and EARS.whole(None) is None)
up = open(os.path.join(HERE, '..', 'mac', 'update.sh'), encoding='utf-8').read()
check('ears: the ear taught on singing (v6.8) and the line times it made (v7.0) — ready, not loaded, off, and a server before it', EARS.singing({'ears': {'sung_ear': '0b3cc0067b6d'}, 'ear_times': {'recordings': 718, 'used': 0}}) == "Ear for singing: ready; the hazzan's line times: 718 recordings"
      and EARS.singing({'ears': {'sung_ear': {'why': 'FileNotFoundError: sung_ear.pt'}}, 'ear_times': {'recordings': 0}}) == "Ear for singing: NOT loaded (FileNotFoundError: sung_ear.pt); the hazzan's line times: the site's own (ear_times.json was not read)"
      and EARS.singing({'ears': {'sung_ear': {'why': 'off'}}}) == 'Ear for singing: switched off (DK_SUNG_EAR=off)' and EARS.singing({'ears': {'whisper': {}}}) is None and EARS.singing({}) is None)
check('update.sh ends by saying whether the ear is there, and cannot fail on it', 'mac/ears.py" 90 || true' in up)

print('\nALL GOOD' if not bad else f'\nFAILED: {bad}'); sys.exit(1 if bad else 0)
