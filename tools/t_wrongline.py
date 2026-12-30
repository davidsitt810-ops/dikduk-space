"""the page with line 1 of Tehillim 23 picked and Rabbi Alouf's pasuk 2 uploaded: the verdict must be 'not this line' (the rival
evidence); his pasuk 1 on line 1 and his pasuk 2 on line 2 must not get it. (v7.2: it fails when that is not so; before,
it only printed.) Needs a server with the models."""
import os
from t_rule import HERE, TAKE, check, ok, run
SAYS = 'This does not sound like this line'; TWO = os.path.join(HERE, 'take_alouf_23_2.wav')
async def lines(P):
    v = await check(P, 1, TWO); ok('pasuk 2 on line 1: not this line', SAYS in v['say'], v)
    v = await check(P, 1, TAKE); ok('pasuk 1 on line 1: this line, nothing red', v['say'] and SAYS not in v['say'] and 'off' not in v['marks'], v)
    v = await check(P, 2, TWO); ok('pasuk 2 on line 2: this line, nothing red', v['say'] and SAYS not in v['say'] and 'off' not in v['marks'], v)
run(lines)
