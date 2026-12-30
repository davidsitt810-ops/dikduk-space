"""The lab page against a real server, end to end: Tehillim 23:1 with Rabbi Alouf's own reading — the marks, the sentence, the
throat letters, the vowels, the scorecard. Then pizmon 200 line 3 with another hazzan's singing, as an iPhone records it
(tools/take_shrem_l2.m4a), where that file is (it is no part of the repository) and the server has the site's words. Pictures
of both go to shots/. (v7.2: it fails when something is not there; before, it only printed, and stopped at the missing file.)
usage: t_live.py [address of the page, default http://127.0.0.1:7861/]"""
import json, os, re
from t_rule import HERE, STATE, TAKE, URL, ok, run
SHREM = os.path.join(HERE, 'take_shrem_l2.m4a'); SHOTS = os.path.join(HERE, '..', 'shots')
async def live(P):
    async def one(pid, title, k, take, shot):
        await P.fill('#pid', pid); await P.click('#go'); await P.wait_for_function(f"()=>document.querySelector('#ptitle').textContent.startsWith('{title} ')", timeout=60000)
        await P.click(f'.ln[data-k="{k}"]'); await P.wait_for_function("()=>!document.querySelector('#s3').hidden"); await P.set_input_files('#file', take); await P.click('#check')
        await P.wait_for_function("()=>document.querySelector('#busy').hidden&&(!document.querySelector('#s4').hidden||document.querySelector('#err').textContent)", timeout=300000)
        v = await P.evaluate(STATE); v['vowels'] = await P.evaluate("()=>document.querySelector('#vwP').hidden?'':document.querySelector('#vw').textContent.replace(/\\s+/g,' ').trim()"); print(f'\n{title}:', json.dumps(v, ensure_ascii=False)[:900])
        await P.evaluate("()=>{document.querySelector('#lab').open=true;document.querySelector('#detP').open=true}"); await P.click('#saveV'); os.makedirs(SHOTS, exist_ok=True); await P.screenshot(path=os.path.join(SHOTS, shot), full_page=True); return v
    await P.goto(URL); await P.wait_for_function("()=>/Ready/.test(document.querySelector('#srv').textContent)", timeout=60000)
    v = await one('t23', 'Tehillim 23', 0, TAKE, 'live-t23.png'); ok('23:1 read by Rabbi Alouf: six words ticked, compared with the hazzan, nothing to say against them', v['marks'] == ['ok'] * 6 and v['say'].startswith('Every word came through as the hazzan sings it') and not v['notes'] and not v['err'], v)
    ok('its ע and its ח from the throat, his and the hazzan’s', len(v['throat']) == 2 and all(t.count('from the throat') == 2 for t in v['throat']), v['throat']); ok('its vowels were compared', bool(re.search('nikud', v['vowels'])), v['vowels'][:300]); ok('the scorecard keeps it', await P.evaluate("()=>document.querySelector('#scN').textContent") == '1')
    there = await P.evaluate("()=>fetch('/lyrics').then(r=>r.json()).then(j=>!!j.s['200'])")
    if not os.path.exists(SHREM) or not there: print('(left out: pizmon 200 —', 'no tools/take_shrem_l2.m4a here)' if there else 'the server has no pizmonim)'); return
    await P.click('[data-change="s1"]'); v = await one('200', 'Pizmon 200', 2, SHREM, 'live-200.png'); ok('pizmon 200 line 3 sung by another hazzan: it is this line, heard and compared', v['marks'] and v['marks'].count('ok') > len(v['marks']) / 2 and 'does not sound like this line' not in v['say'] and 'could not' not in v['say'] and not v['err'], v)
run(live)
