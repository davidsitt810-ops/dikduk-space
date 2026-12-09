"""like.py on made-up frames: the projection is the same everywhere, the path walks the hazzan's line from end to end
and may start and stop anywhere in the take, a word that is there is like its hazzan word, a word that was skipped is
squeezed, a line that is another line is like nothing. No model, no audio: numpy only (runs in the push checks)."""
import sys, os, hashlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np
import like as LK

bad = []
def check(name, ok, got=None):
    if not ok: bad.append(name)
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else f'   got {got}'))

# 1. the projection: made by integer arithmetic — the same bytes on every machine and under every numpy (the hazzan's
#    frames are kept on disk already projected; a matrix that moved would compare takes with noise, silently)
P = LK.proj(1024)
check('the projection is 1024 x DIM of +-1/sqrt(DIM)', P.shape == (1024, LK.DIM) and np.allclose(np.abs(P), 1 / np.sqrt(LK.DIM)))
sig = hashlib.sha1((P > 0).astype(np.uint8).tobytes()).hexdigest()[:16]
check('the projection is the one the bench measured (its signs: 8ceb457ba7b11276)', sig == '8ceb457ba7b11276', sig)
check('its signs are balanced', abs(float((P > 0).mean()) - .5) < .01, float((P > 0).mean()))

rng = np.random.default_rng(5)
def voice(frames, shift=0.0):
    """frames (T, 1024) as another voice would give them: a common offset (the voice, the room) and a little noise"""
    return frames + shift * OFF + .25 * rng.standard_normal(frames.shape)
OFF = rng.standard_normal((1, 1024))
PH = rng.standard_normal((40, 1024))                      # forty "sounds"
def line(sounds, lens): return np.concatenate([np.repeat(PH[s][None], n, axis=0) for s, n in zip(sounds, lens)])

# the hazzan's line: four words of three sounds each, eight frames a sound
words = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]]
HZ = line(sum(words, []), [8] * 12); spf = .02
RW = [{'t0': k * 24 * spf, 't1': (k + 1) * 24 * spf} for k in range(4)]
nb = np.ones(HZ.shape[0], dtype=np.float16)
b = LK.feat(voice(HZ, 1.0))
check('feat: float16, DIM wide, unit rows', b.dtype == np.float16 and b.shape == (96, LK.DIM) and np.allclose(np.linalg.norm(b.astype(np.float32), axis=1), 1, atol=1e-2))

# 2. the same line by another voice, half as fast again, with silence-like frames before and after
lead, tail = rng.standard_normal((15, 1024)), rng.standard_normal((20, 1024))
TK = np.concatenate([lead, line(sum(words, []), [12] * 12), tail]); a = LK.feat(voice(TK, -1.0))
pts = LK.path(a.astype(np.float32) @ b.astype(np.float32).T)
check('the path walks every hazzan frame, first to last', [j for _, j in pts][0] == 0 and [j for _, j in pts][-1] == 95 and sorted({j for _, j in pts}) == list(range(96)))
check('the path only goes forward', all((q[0] - p[0], q[1] - p[1]) in ((1, 0), (0, 1), (1, 1)) for p, q in zip(pts, pts[1:])))
# (a take frame more at either end only adds cost, so the path takes of the first and the last sound what it needs: the
#  line's first word may begin a little late and its last end a little early — the words between are held by both sides)
check('the path starts and stops inside the take (not at its ends)', 14 <= pts[0][0] <= 27 and 147 <= pts[-1][0] <= 160, (pts[0], pts[-1]))
R = LK.against(a, b, nb, spf, spf, RW)
check('a line that was sung: every word like its hazzan word', all(r['like'] is not None and r['like'] > .5 for r in R), [r.get('like') for r in R])
check('... each word found where it is in the take', all(abs(R[k]['t0'] - (15 + k * 36) * spf) <= .06 for k in (1, 2, 3)) and all(abs(R[k]['t1'] - (15 + (k + 1) * 36) * spf) <= .06 for k in (0, 1, 2)), [(r['t0'], r['t1']) for r in R])
check('... and as long as the take sang it (1.5 times the hazzan; the two end words a little less)', all(1.3 <= R[k]['st'] <= 1.7 for k in (1, 2)) and all(1.0 <= R[k]['st'] <= 1.7 for k in (0, 3)), [r['st'] for r in R])

# 3. the third word skipped
TK2 = np.concatenate([lead, line(sum(words[:2] + words[3:], []), [12] * 9), tail]); R2 = LK.against(LK.feat(voice(TK2, -1.0)), b, nb, spf, spf, RW)
check('a skipped word is squeezed and unlike', R2[2]['st'] < .5 and R2[2]['like'] < .35 and R2[2]['c'] < .3, R2[2])
check('... and the words around it stay', all(R2[k]['like'] > .5 for k in (0, 1, 3)), [r['like'] for r in R2])

# 4. another line altogether (other sounds, the same length)
TK3 = np.concatenate([lead, line(list(range(20, 32)), [12] * 12), tail]); R3 = LK.against(LK.feat(voice(TK3, -1.0)), b, nb, spf, spf, RW)
check('another line: no word like its hazzan word', all(r['like'] < .3 for r in R3), [r['like'] for r in R3])

# 5. a hazzan frame that is blank weighs nothing: the second half of each word made blank and unlike
nb2 = np.ones(96, dtype=np.float16); HZ2 = HZ.copy()
for k in range(4): nb2[k * 24 + 12:(k + 1) * 24] = 0; HZ2[k * 24 + 12:(k + 1) * 24] = rng.standard_normal((12, 1024))
R5 = LK.against(a, LK.feat(voice(HZ2, 1.0)), nb2, spf, spf, RW)
check('frames the hazzan\'s model calls blank do not count against the word', all(r['like'] > .45 for r in R5), [r['like'] for r in R5])

# 6. nothing to compare
check('a word with no time gets no number', LK.against(a, b, nb, spf, spf, [{'t0': None, 't1': None}])[0] == {'like': None})
check('a take of one frame gets no numbers', LK.against(a[:1], b, nb, spf, spf, RW) == [{'like': None}] * 4)
check('a word past the hazzan\'s frames gets no number', LK.against(a, b, nb, spf, spf, [{'t0': 9.0, 't1': 9.5}])[0] == {'like': None})

print('ALL GOOD' if not bad else f'{len(bad)} FAILED: ' + '; '.join(bad))
sys.exit(1 if bad else 0)
