"""a Tehillim perek whose words are there but whose recording is not — 69, which Rabbi Alouf did not record (nor 87, 89, 104, 120,
139), and 94, taken off the server's list here: the page must say so, disable the play buttons and ask for no sound that
is not there; perek 23 beside them plays. (v7.2: it fails when that is not so; before, it only printed, and it took 94
as it was, whose recording is in the repository since Oct 23.) Checks no take."""
from t_rule import URL, ok, run
async def quiet(P):
    asked = []; P.on('response', lambda r: asked.append((r.status, r.url[-60:])) if r.status >= 400 else None); hear = "()=>[...document.querySelectorAll('.hear')].map(b=>b.disabled)"
    async def perek(n): await P.click('#kindTh'); await P.fill('#pid', str(n)); await P.click('#go'); await P.wait_for_function(f"()=>/Tehillim {n}\\b/.test(document.querySelector('#ptitle').textContent)", timeout=60000)
    async def less(route): r = await route.fetch(); j = await r.json(); j['ears']['tehillim_perakim'].remove(94); await route.fulfill(response=r, json=j)
    await P.route('**/health', less); await P.goto(URL); await P.wait_for_function("()=>/Ready/.test(document.querySelector('#srv').textContent)", timeout=60000)
    for n, lines in ((69, 37), (94, 23)):
        await perek(n); said = await P.evaluate("()=>document.querySelector('#recs').textContent"); off = await P.evaluate(hear)
        ok(f'perek {n}: it says that there is no hazzan to hear', 'recording of this perek is not on the server' in said, said); ok('... and no line can be played', len(off) == lines and all(off), off)
        await P.click('.ln[data-k="0"]'); await P.wait_for_function("()=>!document.querySelector('#s3').hidden"); ok('... nor on the card of the line', await P.evaluate("()=>{const b=document.querySelector('#hearLine');return b.hidden||b.disabled}"))
        await P.wait_for_timeout(1500); await P.click('[data-change="s1"]')
    ok('nothing was asked for that is not there', not asked, asked)
    await perek(23); off = await P.evaluate(hear); ok('perek 23: every line can be played', len(off) == 6 and not any(off), off)
run(quiet)
