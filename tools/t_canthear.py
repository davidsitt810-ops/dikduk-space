"""a take that is only noise: the page must say that it could not make out the words (or heard no singing), show no red word
and no letter notes. (v7.2: it fails when the page does not; before, it only printed.) Needs a server with the models."""
import os
from t_rule import HERE, check, ok, run
async def noise(P):
    v = await check(P, 1, os.path.join(HERE, 'take_noise.wav')); print('the page says:', v['say'])
    ok('it says that it could not hear it', any(x in v['say'] for x in ('I could not make out the words', 'I did not hear any singing')), v)
    ok('nothing ticked and nothing red', len(v['marks']) == 6 and not {'ok', 'off'} & set(v['marks']), v['marks']); ok('no note on any letter', not v['notes'] and not v['throat'], (v['notes'], v['throat']))
run(noise)
