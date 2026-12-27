"""v6.62: the hazzan's page (static/hazzan.html) in random order, against a made-up server, with a second hazzan at another phone.
Six readings in a row found faults in that page's list which its writer had not seen (LAB_NOTES §70): what goes wrong there is
an ORDER of things. An answer sent on a poor line, a list that comes late or before an older one, another hazzan who
answers or removes the same question, a new question meanwhile. So this test does them in random order, a thousand
times, and after every step asks:
  nothing he typed is lost, changed, or shown as sent when it was not; the name he typed stays
  one tap on Send or Remove, one request; nothing can be added to an answer that is on its way
  Remove says which question it means, and does nothing in the second after another card has come to stand under the finger
  (after a quick answer to a Remove he may go on at once)
  no card twice, none that he removed is back, no empty list without a word
  new questions lead somewhere: an offer, whose tap brings them, or nothing else is left to answer and they are shown
  after a request that failed its card says so, its button can be pressed again, and every card stands where it stood (else the
  same tap again meets another card); an older list that comes late does not hide what a newer one brought
and, once all is quiet and he has sent one more answer over a good line:
  the number at the top is what really waits, what is new is offered, and a question answered or removed elsewhere says so
and (v7.2) his answer takes the place of another one only when he had been told of that very one
Tried on 31 copies of the page with one fault each: it told every one.
The "server" is an object in the page and keeps to app.py's routes (/reviews, /review/<id>/reply, /review/<id>/delete), so no server is needed.
  python3 tools/t_hazzan_ui.py [orders, 1000: ten seconds] [first seed, 1]          DK_PAGE=<file>: another copy of the page; DK_ENGINE=webkit: Safari's engine"""
import asyncio, os, sys
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); PAGE = os.environ.get('DK_PAGE', os.path.join(HERE, '..', 'static', 'hazzan.html'))
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 1000; SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1

IN_PAGE = r"""async ({body, script, runs, seed0}) => {
  const later = () => new Promise(r => { const c = new MessageChannel(); c.port1.onmessage = () => r(); c.port2.postMessage(0); });
  const bad = {}, stat = {orders: 0, answers: 0, seconds: 0, removals: 0, offers: 0, lists: 0};
  const TEXTS = [' ', 'Good', 'Very nice', 'Listen to the ayin', 'Yes', 'The het is missing'], OPEN = '#list .card:not(.other):not(.gone) .send';
  for (let seed = seed0; seed < seed0 + runs; seed++) {
    let a = seed * 7919 + 13; const rnd = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const pick = l => l[Math.floor(rnd() * l.length)], trace = [], say = (...x) => trace.push(x.join(' '));
    const wrong = (what, detail) => { bad[what] = bad[what] || {n: 0, first: 'seed ' + seed + ': ' + detail + '\n      ' + trace.join('\n      ')}; bad[what].n++; };
    /* the server: q.all = every answer it was ever sent */
    const Q = new Map(); let last = 0; const ask = () => { const id = 'q' + (++last); Q.set(id, {id, t: 1000 + last, state: 'waiting', words: 'line of ' + id, say: 's', notes: [], note: id, reply: null, all: []}); return id; };
    for (let i = 0; i < 1 + Math.floor(rnd() * 3); i++) ask();
    const answer = (s, b) => ({ok: s < 400, status: s, json: async () => JSON.parse(JSON.stringify(b))});
    const serve = r => { const m = r.u.match(/\/review\/([^/]+)\/(reply|delete)/); if (/\/health/.test(r.u)) return answer(200, {caps: ['review_delete']});
      if (/\/reviews\?/.test(r.u)) { stat.lists++; const l = [...Q.values()].sort((a, b) => (a.state !== 'waiting') - (b.state !== 'waiting') || b.t - a.t); return answer(200, {n: l.length, items: l}); }
      const q = Q.get(m[1]); if (!q) return answer(404, {err: 'no such question'}); if (m[2] === 'delete') { Q.delete(m[1]); return answer(200, {ok: true}); }
      const b = JSON.parse(r.o.body); if (q.state === 'answered' && q.reply.text !== b.text.trim()) {   /* another answer stands there */
        const by = q.reply.by, own = by && by === b.by, c = d.querySelector(`.card[data-id="${m[1]}"]`);
        if (b.over !== q.reply.text) { stat.seconds++; return answer(409, {err: (own ? 'your earlier answer had arrived. This one' : 'answered meanwhile' + (by ? ' by ' + by : '') + '. Yours') + ' would take its place: send it again if it should', answered: q.reply.text}); }
        if (c && ['Rabbi Y', 'Rabbi Z'].includes(by) && !(c._told || '').includes('nswered meanwhile by ' + by + '.')) wrong('takes the place of an answer that he was not told of', m[1] + ', of ' + by + '; he read: ' + c._told); }
      q.reply = {text: b.text.trim(), by: b.by, t: 5000}; q.all.push(b.text.trim() + '|' + b.by); q.state = 'answered'; return answer(200, {ok: true}); };
    /* the page, in a frame of its own, with a network that the test holds in its hand: each request goes up, then its answer comes down, in any order, or is lost on the way */
    localStorage.clear(); localStorage.setItem('dk.hzkey', 'k');
    const all = q => [...d.querySelectorAll(q)], settle = async () => { await later(); await later(); };
    const f = document.createElement('iframe'); document.body.append(f); const w = f.contentWindow, d = f.contentDocument, net = [], errs = []; d.body.innerHTML = body;
    w.onerror = m => { errs.push(String(m)); return true; }; w.addEventListener('unhandledrejection', e => { errs.push(String(e.reason)); e.preventDefault(); });
    let clock = 1e12, moved = 0, box = ''; w.Date.now = () => clock; w.confirm = t => { box = t; return true; }; w.scrollTo = () => {}; let asked = 0, list = {k: 0, items: []}; w.fetch = (u, o) => new Promise((ok, no) => net.push({u: String(u), o, ok, no, up: true, k: ++asked}));
    const ids = () => all('#list .card').map(c => c.dataset.id).join();
    const step = async (i, lose) => { const r = net[i], was = ids(), name = r.u.replace(/^.*?\/(health|review)/, '/$1').replace(/\?.*/, '');
      if (r.up && !lose) { r.answer = serve(r); r.up = false; say('the server gets', name, r.o && r.o.body || ''); return; }
      net.splice(i, 1); say(lose ? 'LOST on the way ' + (r.up ? 'up:' : 'back:') : 'the page gets', name); if (lose) r.no(new TypeError('Failed to fetch')); else r.ok(r.answer);
      await settle(); if (ids() !== was && (ids().split(',').some(i => i && !was.split(',').includes(i)) || !(clock - r.at <= 700))) moved = clock;   /* another card stands there now */
      const m = name.match(/^\/review\/(.+)\/(reply|delete)$/); if (!lose && name === '/reviews' && r.k > list.k) list = {k: r.k, items: (await r.answer.json()).items};
      if (!lose && (r.answer.ok || r.answer.status === 404 && m[2] === 'delete')) return;
      if (ids() !== was) wrong('the cards moved after a request that failed', name + ': ' + was + ' / ' + ids());
      const c = m && d.querySelector(`.card[data-id="${m[1]}"]`);   /* none: he removed it while his answer was on its way */
      if (c) { const b = c.querySelector(m[2] === 'reply' ? '.send' : '.rm'); if (!b || b.disabled || m[2] === 'reply' && c.querySelector('textarea').readOnly || !/^Not (sent|removed): ./.test(c.querySelector('.msg').textContent)) wrong('a request that failed: nothing says so, or its button stays off', name); } };
    const s = d.createElement('script'); s.textContent = script; d.body.append(s); await later(); const draft = new Map(), names = new Map(), removed = new Set();
    if (errs.length) { wrong('the page does not start: ' + errs[0], ''); break; }
    while (net.length) await step(0); moved = 0;   /* the opening always goes through */
    all('#list .card.done').forEach(c => { c._old = 1; });
    const check = () => { for (const c of all('#list .card:not(.none)')) { const t = c.querySelector('textarea'), m = c.querySelector('.msg').textContent + (t && !t.value ? t.placeholder : ''); if (!(c._told || '').includes(m)) c._told = (c._told || '') + m + ' | '; }   /* what he has read on that card so far */
      const here = all('#list .card').map(c => c.dataset.id), n = w.eval('NEW').length, links = all('#list .lnk');
      if (new Set(here).size !== here.length) wrong('a card twice', here.join()); here.forEach(i => { if (removed.has(i)) wrong('a question that he removed is back', i); }); if (!here.length) wrong('an empty list without a word', '');
      for (const q of list.items) if (q.state === 'waiting' && !removed.has(q.id) && !here.includes(q.id) && !w.eval('NEW').some(x => x.id === q.id)) wrong('an older list that came late hides a new question', q.id);
      if (links.length > 1) wrong('two offers', ''); if (n && !links.length && !d.querySelector(OPEN)) wrong('new questions, and nothing leads to them', n);
      if (links.length && links[0].textContent !== `Show ${n} new question${n > 1 ? 's' : ''}`) wrong('the number in the offer', links[0].textContent + ' / ' + n);
      for (const [i, text] of [...draft]) { const c = d.querySelector(`.card[data-id="${i}"]`); if (!c) { wrong('a card he was writing in is gone', i); draft.delete(i); continue; } const t = c.querySelector('textarea');
        if (t) { if (t.value !== text) { wrong('what he typed was changed', i); draft.set(i, t.value); } continue; }
        const shown = c.querySelector('.ans').textContent; draft.delete(i); if (!c._sent) wrong('what he never sent became "Sent."', i + ' "' + shown + '"'); if (shown !== text) wrong('what he typed is lost', i + ' "' + text + '" / "' + shown + '"'); }
      for (const [i, name] of [...names]) { const b = d.querySelector(`.card[data-id="${i}"] .by`); if (b && b.value !== name) wrong('the name he typed was changed', i + ': ' + name + ' / ' + b.value); if (!b || b.value !== name) names.delete(i); }
      for (const c of all('#list .card.done')) { if (c._old) continue; const p = c.querySelector('.ans'), q = Q.get(c.dataset.id), what = p.textContent + '|' + p.nextElementSibling.textContent.split(' · ')[0]; if (q && !q.all.includes(what)) wrong('shown as sent, and the server never had it', c.dataset.id + ' ' + what); }
      while (errs.length) wrong('error in the page: ' + errs.shift(), ''); };
    const type = (c, text) => { c.querySelector('textarea').value = text; draft.set(c.dataset.id, text); if (rnd() < .8) names.set(c.dataset.id, c.querySelector('.by').value = pick(['Rabbi X', 'X. Cohen'])); say('he writes in', c.dataset.id + ':', text); };
    const send = c => { const n = net.length, b = c.querySelector('.send'); c._sent = 1; say('he sends', c.dataset.id); b.click(); b.click(); stat.answers++; if (net.length !== n + 1) wrong('one tap on Send, ' + (net.length - n) + ' requests', c.dataset.id);
      if ([...c.querySelectorAll('textarea, .by')].some(i => !i.readOnly)) wrong('he can go on writing in an answer that is on its way', c.dataset.id); };
    const tap = b => { const n = w.eval('NEW').map(q => q.id); say('he taps', b.textContent); b.click(); stat.offers++; moved = clock; const no = n.filter(i => !d.querySelector(`.card[data-id="${i}"]`)); if (no.length) wrong('he taps the offer, and the new questions do not come', no.join()); };
    check();
    for (let k = 0; k < 45; k++) { clock += rnd() < .7 ? 200 : 3000; const r = rnd(), cards = all('#list .card').filter(c => c.querySelector('textarea') && !c.querySelector('.send').disabled), waiting = [...Q.values()].filter(q => q.state === 'waiting');
      if (r < .13) { const l = all('#list .card').filter(c => c.querySelector('textarea') && !c.querySelector('textarea').readOnly); if (l.length) type(pick(l), pick(TEXTS)); }   /* also where an answer is on its way, if the box lets him */
      else if (r < .30) { const c = cards.length && pick(cards); if (c && c.querySelector('textarea').value.trim()) send(c); }
      else if (r < .36) { const l = all('#list .btn.rm').filter(b => !b.disabled && !all('#list .send:disabled').some(x => x.closest('.card') === b.closest('.card')));
        if (l.length) { const b = pick(l), id = b.closest('.card').dataset.id; say('he removes', id); const had = net.length, due = clock - moved < 1000 ? 0 : 1; b.click(); stat.removals++; if (net.length !== had + due) wrong(due ? 'one tap on Remove, ' + (net.length - had) + ' requests' : 'a question is removed by a tap meant for the one that stood there before', id);
          if (net.length > had) { if (!box.includes('line of ' + id)) wrong('Remove does not say which question it means', id); const q = net[net.length - 1], ok = q.ok; q.at = clock; q.ok = x => { if (x.ok || x.status === 404) { removed.add(id); draft.delete(id); } ok(x); }; } } }
      else if (r < .42) { const b = d.querySelector('#list .lnk'); if (b) tap(b); }
      else if (r < .48) say('a new question', ask());
      else if (r < .54) { if (waiting.length) { const q = pick(waiting); q.state = 'answered'; q.reply = {text: pick(TEXTS.slice(1)), by: 'Rabbi Y', t: 4000}; q.all.push(q.reply.text + '|Rabbi Y'); say('Rabbi Y answers', q.id + ':', q.reply.text); }
        else { const l = [...Q.values()].filter(q => q.state === 'answered'); if (l.length) { const q = pick(l); q.reply = {text: pick(TEXTS.slice(1)) + '!', by: 'Rabbi Z', t: 4500}; q.all.push(q.reply.text + '|Rabbi Z'); say('Rabbi Z puts his in the place of the answer to', q.id + ':', q.reply.text); } } }
      else if (r < .57) { if (Q.size > 1) { const id = pick([...Q.keys()]); Q.delete(id); say('Rabbi Y removes', id); } }
      else if (net.length) await step(Math.floor(rnd() * net.length), rnd() < .12);
      await settle(); check(); }
    while (net.length) { await step(0); check(); }
    const c = all('#list .card').find(c => c.querySelector('.send') && Q.has(c.dataset.id));
    if (c) { type(c, 'last'); send(c); for (let g = 0; g < 12 && (net.length || g < 3); g++) { if (net.length) await step(0); else await settle(); } check();
      if (/^Not sent: (answered meanwhile|your earlier)/.test(c.querySelector('.msg').textContent)) { send(c); for (let g = 0; g < 12 && (net.length || g < 3); g++) { if (net.length) await step(0); else await settle(); } check(); }   /* another hazzan was first: he sends it all the same */
      const top = parseInt(d.querySelector('#pill').textContent), real = [...Q.values()].filter(q => q.state === 'waiting').length; if (top !== real) wrong('the number at the top', top + ', really ' + real);
      for (const c of all('#list .card')) { const q = Q.get(c.dataset.id); if (c.querySelector('textarea') && (!q || q.state === 'answered') && !/meanwhile|removed|Not sent/.test(c.querySelector('.msg').textContent + c.querySelector('textarea').placeholder)) wrong('answered or removed elsewhere, and nothing says so', c.dataset.id); }
      const b = d.querySelector('#list .lnk'); if (b) tap(b); else if (w.eval('NEW').length) wrong('new questions, and he is not told', w.eval('NEW').length); }
    stat.orders++; f.remove(); }
  return {bad, stat}; }"""

async def main():
    src = open(PAGE, encoding='utf-8').read(); a = src.index('<script>') + 8
    async with async_playwright() as pw:
        b = await getattr(pw, os.environ.get('DK_ENGINE', 'chromium')).launch(); p = await b.new_page()
        await p.route('**/*', lambda r: r.fulfill(content_type='text/html', body='<!doctype html><html><body></body></html>')); await p.goto('http://hazzan.test/')   # an address of its own: localStorage needs one
        out = await p.evaluate(IN_PAGE, {'body': src[src.index('<div class="wrap">'):a - 8], 'script': src[a:src.rindex('</script>')], 'runs': RUNS, 'seed0': SEED}); await b.close()
    print('  ', ', '.join(f'{v} {k}' for k, v in out['stat'].items()))
    if RUNS >= 100: out['bad'].update({f'not one of the {k} was tried': {'n': RUNS, 'first': '-'} for k, v in out['stat'].items() if not v})
    for k, v in out['bad'].items(): print('   BAD', f"{v['n']} x {k}; the first,", v['first'])
    print('ALL GOOD' if not out['bad'] else 'FAILED'); sys.exit(1 if out['bad'] else 0)
asyncio.run(main())
