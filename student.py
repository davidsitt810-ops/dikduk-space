"""The student's own vowel ear (v5.7, his choice): his first clear, fully right takes teach a copy of the shipped vowel
head his voice, and his later takes are heard with it (the hazzan's line keeps the shipped head).

What was measured (LAB_NOTES §32-33, §39): 30 of a reader's pesukim, x5, with 300 of Rabbi Alouf's to anchor, 6 epochs
from the shipped head: on a reader the checker never heard, false vowel notes on his correct reading down a third
(Faraj Samra 2.5% -> 1.7%) or a quarter (Shmuelof 0.8% -> 0.6%), every kind of real mistake told as often or more.
A mistake he makes every time would be learned as his voice: safe3 (§33) relabels a confusion that is his USUAL way of
saying a vowel (at least half its clearly heard slots) to what the shipped head hears, so the head keeps hearing it
and the page keeps telling him; a sometimes-confusion is his voice wobbling, and is learned. On a phone in a room no
gain was shown (§39: calibrated on recordings or on the phone, no false note fewer on 1,083 words), so it is offered,
not imposed: he can switch it off, or have it forgotten.

Files under <keep dir>/students/<id>/: items.jsonl (one line per kept take: words, pron, the shipped head's vowel slots,
frames, time), items/<n>.npz (the take's Arabic layer-12 features as int8 with a scale per frame), head.pt (his head),
status.json. Rabbi Alouf's anchor pesukim are made once from the server's own Tehillim audio, in students/_anchor/.

(v7.2) Every take and every head carries which shipped vowel head it was made with (`by`, `made_from`) and which Arabic
ear its features come from (`ear`). When a newer vowel head is shipped, /student says so and his voice can be learned
again from the takes he already gave; takes and heads of another Arabic ear are left alone (they fit nothing here)."""
import os, io, re, json, time, random, shutil, threading, collections, hashlib
import numpy as np
import torch, torch.nn as nn

N_READY = 30      # takes kept before his head can be made (30 pesukim, about 4½ minutes of reading; 10 gave half the gain)
N_MAX = 40        # kept at most (a few to spare: a take whose labels do not fit the frames is left out of training)
W_STUDENT = 5     # his takes x5 ...
N_ANCHOR = 300    # ... with 300 of Rabbi Alouf's pesukim
EPOCHS, LR, BS = 6, 3e-4, 12
USUAL = 0.5       # safe3: a confusion in at least half of a vowel's clearly heard slots is his usual way: not learned
MAX_STUDENTS = 100   # voices one server keeps at most: /check is open to anyone, so a new id stops here. A voice is
                     # about 27 MB (40 takes' features 16, his head 10.5): 2.7 GB at most, and Rabbi Alouf's anchor 117 MB once
                     # (v6.5.2: that is for 8 s takes; with 37 s takes a voice is ~90 MB, so keep() also leaves 1 GB free)
IDLE_DAYS = 30      # (v6.5.2) a voice not made, with no take kept for this long, no longer counts toward MAX_STUDENTS
# (v6.5.2) new voices a sender may start a day (one clean take under each new id held one of the 100 places). (v7.2) A place
# is taken when a new voice's first take is really kept, not when it asks: five who only sang pizmonim took all five
NEW_A_DAY = int(os.environ.get('DK_STUDENT_NEW', '5'))
RESUMES = 2         # (v7.2) times a learning that a stop of the server broke off is taken up again by itself, for one voice (one that takes the server down must not do it for ever)
FIRST = {'head': '68d20fe67adf', 'ear': '12-7ea7f90fd06a'}   # (v7.2) the shipped vowel head (the one of v5.4) and the Arabic ear (app.ar_mark) of everything kept before v7.2, which carries no mark
# (v7.2) why a take was not kept for his voice (/check student_why, and in words student_say)
WHY = {'no_nikud': 'this line has no nikud', 'not_clear': 'it did not come through clearly enough', 'other_line': 'it does not sound like this line', 'not_right': 'not every word came through',
       'same': 'this recording is kept already', 'enough': 'enough takes are kept already', 'made': 'your voice is learned already', 'no_fit': 'the nikud does not fit the words of the line', 'short': 'it is too short for its words',
       'full': 'this server has no place for a new voice right now', 'network': f'{NEW_A_DAY} new voices were started from your network today; try again tomorrow', 'disk': 'the server has no room to keep it right now'}
CUT = 'it was broken off in the middle'   # (a restart, or a disk so full that not even the reason could be noted)
WAITS = 'a restart of the server broke it off; it goes on by itself as soon as nobody is checking a line'
# (v6.5.2) the first a letter or a digit, so no id is a '_' folder (_anchor's place), and \Z, which a trailing newline
# does not pass as $ did (audit NS-2: n_students left '_' folders out, and '_x…' ids kept takes past MAX_STUDENTS)
ID_RE = re.compile(r'\A[A-Za-z0-9][A-Za-z0-9_-]{7,63}\Z')
VOWELS = 'AEIOU'

def ok_id(sid): return bool(sid) and bool(ID_RE.match(sid))
def brief(sid, e): return f'{sid} {e}'.replace(sid, sid[:4] + '...')[:140]   # (v7.2) for the log: the whole id (it is in a file's path too) is what opens the voice; as app.NoKeys

class Students:
    def __init__(self, root, head_cls, sym, shipped_path, clear, pron_of, durable=True, ear=None, hear=None):
        """root: the folder; head_cls: the head's class (app.LetterHead); sym: the vowel head's symbols; shipped_path:
           the shipped vowel head; clear(slot, ratio): vowels.clear; pron_of(nikud) -> the pronounced words with their
           vowel classes, as the training manifests write them; durable: this server's disk keeps it across restarts;
           ear: a mark of the Arabic ear the features come from; hear(features, words) -> the shipped head's vowel slots"""
        self.root = os.path.join(root, 'students'); os.makedirs(self.root, exist_ok=True)
        self.Head, self.sym, self.shipped, self.clear, self.pron_of = head_cls, list(sym), shipped_path, clear, pron_of
        self.s2i = {c: i for i, c in enumerate(self.sym)}
        self.lock = threading.Lock(); self.train_lock = threading.Lock(); self.heads = collections.OrderedDict()
        self.job = None   # the one training under way: {'id', 'stage', 't'}
        self.durable = bool(durable); self.ear, self.hear = ear, hear
        with open(shipped_path, 'rb') as f: self.head_sha = hashlib.sha256(f.read()).hexdigest()[:12]   # (as /health build.files.full_head)
        self.st_lock = threading.Lock(); self.new = ['', {}]   # today's new voices by sender: {sender: ids} (memory only)
        self.waiting = set()   # voices whose learning goes on by itself in a while (broken_off, app.resume_learning)

    # ------------------------------------------------------------------ files
    def dir(self, sid): return os.path.join(self.root, sid)
    def _items(self, sid, all=False):
        """his kept takes, those of this server's Arabic ear (all: every one). A line cut short (a stop of the server in the
           middle of writing it) is left out: it made /student and every check of his fail for good"""
        p = os.path.join(self.dir(sid), 'items.jsonl'); out = []
        for l in (open(p, encoding='utf-8', errors='replace').read().split('\n') if os.path.exists(p) else []):
            try: it = json.loads(l); it['n'], it['pron'], it['slots'], it['T']
            except (ValueError, KeyError, TypeError): continue
            if all or self.fits(it.get('ear')): out.append(it)
        return out
    def fits(self, ear): return self.ear is None or (ear or FIRST['ear']) == self.ear
    def _status(self, sid):
        p = os.path.join(self.dir(sid), 'status.json')
        try: st = json.load(open(p, encoding='utf-8')); return st if isinstance(st, dict) else {}
        except Exception: return {}
    def _set_status(self, sid, **kw):
        # (v6.5.2) never a folder for an id that has none: 100 empty POST /student/use filled MAX_STUDENTS (audit NS-1)
        with self.st_lock:   # (v7.2) one at a time (his switch and the end of his learning can come together), and whole or an error
            st = {**self._status(sid), **kw}
            if not os.path.isdir(self.dir(sid)): return st
            tmp = os.path.join(self.dir(sid), 'status.json.tmp')
            with open(tmp, 'w', encoding='utf-8') as f: json.dump(st, f, ensure_ascii=False)
            os.replace(tmp, os.path.join(self.dir(sid), 'status.json'))
        return st

    def n_students(self):
        # every folder but Rabbi Alouf's anchor (v6.5.2: not every '_' one, NS-2) that is a voice in use: made (head.pt), or a
        # take kept in the last IDLE_DAYS (v6.5.2: one clean take under a new id held a place for ever; nothing is removed,
        # and an idle voice that comes back still has its folder)
        def used(p):
            if os.path.exists(os.path.join(p, 'head.pt')): return True
            try: return time.time() - os.path.getmtime(os.path.join(p, 'items.jsonl')) < IDLE_DAYS * 86400
            except OSError: return False
        try: return sum(1 for d in os.listdir(self.root) if d != '_anchor' and os.path.isdir(os.path.join(self.root, d)) and used(os.path.join(self.root, d)))
        except Exception: return 0

    def made(self, sid, st): return os.path.exists(os.path.join(self.dir(sid), 'head.pt')) and self.fits(st.get('ear'))   # his head is there, for this server's Arabic ear
    def again(self, sid, st):
        """(v7.2) why his made voice should be learned again, from the takes he already gave; None: it need not be"""
        m = self.heads.get(sid)
        if m is not None and m[1] is None: return 'your voice model cannot be used any more'   # (head(): not readable, or made for other symbols)
        return None if (st.get('made_from') or FIRST['head']) == self.head_sha else 'the checker\'s vowel ear has changed since your voice was made'
    def cut_off(self, sid, st):   # (v7.2) a learning was begun, no head has come of it, and he has not the one this server would make
        if self.made(sid, st) and not self.again(sid, st): return False
        try: return bool(st.get('learning')) and os.path.getmtime(os.path.join(self.dir(sid), 'head.pt')) < st['learning']
        except OSError: return bool(st.get('learning'))
    def new_here(self, sid): return not os.path.exists(os.path.join(self.dir(sid), 'items.jsonl'))   # nothing of his was ever kept
    def _today(self, who):
        day = time.strftime('%Y%m%d')
        if self.new[0] != day: self.new = [day, {}]
        return self.new[1].get(who, set())
    def no_room(self, sid, who=None):
        """None when a take of his can be kept here, else why not (a key of WHY): places are asked only of a new voice; who: the sender"""
        if self.new_here(sid):
            if self.n_students() >= MAX_STUDENTS: return 'full'
            if who and sid not in self._today(who) and len(self._today(who)) >= NEW_A_DAY: return 'network'
        return 'disk' if shutil.disk_usage(self.root).free < (1 << 30) else None   # (v6.5.2) a gigabyte left free, as /submit and /review (NS-2)

    def status(self, sid, who=None):
        """what the page shows: how many takes are kept, whether his head is made and in use, what it did not learn; (v7.2) why
           there is no room for him here, that a restart broke his learning off, and why he should learn again"""
        st = self._status(sid); n = len(self._items(sid)); trained = self.made(sid, st)
        job = self.job if self.job and self.job.get('id') == sid else None
        cut = self.cut_off(sid, st) and not job; waits = cut and sid in self.waiting   # broken off by a stop of the server; and it goes on by itself
        err = st.get('error') or (CUT if cut and not waits else None); no = self.no_room(sid, who)
        state = 'training' if job or waits else 'trained' if trained else 'failed' if err else 'ready' if n >= N_READY else 'enrolling'
        return {'id': sid, 'kept': n, 'need': N_READY, 'state': state, 'on': bool(trained and st.get('on', True)), 'stage': job.get('stage') if job else WAITS if waits else None,
                'not_learned': st.get('not_learned', []), 'learned': st.get('learned', []), 'trained_at': st.get('trained_at'), 'error': err, 'kept_here': self.durable,
                'room': no is None, 'room_why': WHY[no] if no else None, 'interrupted': cut or bool(job and job.get('resumed')), 'learn_again': self.again(sid, st) if trained else None}

    # ------------------------------------------------------------------ enrollment
    def keep(self, sid, h12, nikud, words, take_words, summary, sha=None, who=None):
        """keep one take as his training item when it is clear (the letter head's median >= .7), every word came through,
           and the line has nikud; -> None when kept, else why not (v7.2: a key of WHY; it was only True or False, and the
           page gave another reason). h12: the take's Arabic layer 12 (frames x 1024); sha: a hash of the take's sound
           (v6.5.2: a take already kept for him is not kept again); who: the sender (NEW_A_DAY; in memory only)"""
        if not nikud: return 'no_nikud'
        if summary.get('line_wrong') and not summary.get('no_speech'): return 'other_line'
        if not summary.get('clean') or summary.get('no_speech'): return 'not_clear'
        # every word right ('' is a word too short to judge, like יה or הוא: on Faraj's correct reading 44 of 660 clear
        # takes have one, so it does not keep a take out)
        if any(m not in ('ok', '', None) for m in summary.get('marks') or []): return 'not_right'
        if self.made(sid, self._status(sid)): return 'made'   # a new enrollment starts with forget
        pron = self.pron_of(nikud, take_words)
        if not pron or len(pron) != len(words): return 'no_fit'
        y = [self.s2i[c] for c in ' '.join(pron) if c in self.s2i]
        if not y or h12.shape[0] <= 2 * len(y): return 'short'
        slots = [[{'heard': s['heard'], 'mass': s['mass']} for s in (w.get('vow') or [])] for w in take_words]
        with self.lock:
            no, new = self.no_room(sid, who), self.new_here(sid); every = self._items(sid, all=True); items = [it for it in every if self.fits(it.get('ear'))]
            if no: return no
            if len(items) >= N_MAX: return 'enough'
            if sha and any(it.get('sha') == sha for it in items): return 'same'   # (v6.5.2) the same take again (NS-4)
            d = self.dir(sid); p = os.path.join(d, 'items.jsonl'); os.makedirs(os.path.join(d, 'items'), exist_ok=True)
            n = max([it['n'] for it in every], default=-1) + 1   # (v7.2: not their count: after a line that was left out it would write over a kept take)
            sc = np.maximum(np.abs(h12).max(1), 1e-6).astype(np.float32)
            try:
                np.savez(os.path.join(d, 'items', f'{n}.npz'), h12q=np.round(h12 / sc[:, None] * 127).astype(np.int8), h12s=sc.astype(np.float16))
                nl = '\n' if os.path.exists(p) and not open(p, 'rb').read().endswith(b'\n') else ''   # after a line cut short: on a line of its own
                with open(p, 'a', encoding='utf-8') as f:
                    f.write(nl + json.dumps({'n': n, 'words': list(words), 'pron': pron, 'slots': slots, 'T': int(h12.shape[0]), 't': int(time.time()), 'by': self.head_sha, 'ear': self.ear, **({'sha': sha} if sha else {})}, ensure_ascii=False) + '\n')
            except OSError as e: print('a take could not be kept:', brief(sid, e), flush=True); return 'disk'   # (without its line nothing of it counts)
            if new and who: self.new[1][who] = self._today(who) | {sid}   # (v7.2) a place is taken here, where a new voice's first take is really kept
        return None

    # ------------------------------------------------------------------ safe3
    def labels(self, items):
        """safe3 (§33): each item's pron, with a confusion that is his usual way of saying a vowel (>= half of that
           vowel's clearly heard slots, by the shipped head) relabeled to what the head hears -> (prons, not learned, learned)"""
        seen = []
        for it in items:
            for i, (p, sl) in enumerate(zip(it['pron'], it['slots'])):
                pv = [c for c in p if c in VOWELS]
                if len(sl) != len(pv): continue
                for j, (s, c) in enumerate(zip(sl, pv)): seen.append((it['n'], i, j, c, s['heard'], self.clear(s, 2.0)))
        n_c = collections.Counter(c for *_, c, h, cl in seen)
        f = collections.Counter((c, h) for *_, c, h, cl in seen if h != c and cl)
        usual = {(c, h) for (c, h), k in f.items() if n_c[c] < 10 or k >= USUAL * n_c[c]}
        out = {it['n']: [list(p) for p in it['pron']] for it in items}
        for n, i, j, c, h, cl in seen:
            if h != c and cl and (c, h) in usual:
                w = out[n][i]; k = [q for q, ch in enumerate(w) if ch in VOWELS][j]; w[k] = h
        prons = {n: [''.join(w) for w in ws] for n, ws in out.items()}
        nl = [{'page': c, 'heard': h, 'slots': f[(c, h)], 'of': n_c[c]} for c, h in sorted(usual)]
        ln = [{'page': c, 'heard': h, 'slots': k, 'of': n_c[c]} for (c, h), k in f.most_common() if (c, h) not in usual and k >= 2]
        return prons, nl, ln

    # ------------------------------------------------------------------ training
    def _feat(self, path):
        d = np.load(path); return torch.from_numpy(d['h12q'].astype(np.float32) * (d['h12s'].astype(np.float32)[:, None] / 127))

    def broken_off(self):
        """(v7.2) at the start: the voices whose learning the last stop of the server broke off and which go on by themselves
           (RESUMES times at most each; past that /student says it was interrupted, and he starts it again himself)"""
        S = []
        for sid in filter(ok_id, os.listdir(self.root)):
            try:
                st = self._status(sid)
                if self.cut_off(sid, st) and int(st.get('resumed') or 0) < RESUMES: S.append((int(st['learning']), sid))
            except Exception as e: print('a voice cannot be read:', brief(sid, e), flush=True)   # (his alone does not go on: one odd folder held all of them)
        L = [sid for _, sid in sorted(S)]; self.waiting = set(L); return L

    def train_async(self, sid, anchor, resume=False):
        """start making his head in a thread (one training at a time on this server); anchor() -> [(npz path, pron)] of
           Rabbi Alouf's pesukim, made once; resume: the server takes it up again by itself. -> (started, reason)"""
        if not ok_id(sid): return False, 'bad id'
        st = self._status(sid); n = int(st.get('resumed') or 0) + bool(resume)
        if len(self._items(sid)) < N_READY: return False, f'{N_READY} clear takes are needed first'
        if self.made(sid, st) and not self.again(sid, st): return False, 'already made'
        if not self.train_lock.acquire(blocking=False): return False, 'another voice is being learned: try again in a few minutes'
        # (v7.2) written before the work: so a stop of the server in the middle is known afterwards, and counted (not written: not begun)
        try: self._set_status(sid, learning=int(time.time()), resumed=n, error=None)
        except OSError as e: self.train_lock.release(); return False, f'the server could not note it down ({e.strerror})'
        self.job = {'id': sid, 'stage': 'starting', 't': time.time(), 'resumed': bool(resume)}; self.waiting.discard(sid)
        def run():
            try: self._train(sid, anchor)
            except Exception as e:
                print('student training failed:', brief(sid, e), flush=True)
                try: os.unlink(os.path.join(self.dir(sid), 'head.pt.tmp'))   # (v7.2) a full disk: its 10 MB back first, or the reason could not be noted either
                except OSError: pass
                try: self._set_status(sid, error=str(e)[:300], learning=None)
                except OSError: pass   # (then /student says it was broken off)
            finally:
                self.job = None; self.train_lock.release()
        threading.Thread(target=run, daemon=True).start()
        return True, 'started'

    def _train(self, sid, anchor):
        items = []
        for it in self._items(sid):
            try: h = self._feat(os.path.join(self.dir(sid), 'items', f"{it['n']}.npz"))
            except Exception as e: print('a kept take cannot be read:', brief(sid, f"{it['n']} {e}"), flush=True); continue   # (v7.2: it made every try fail)
            # (v7.2) its vowels as THIS server's shipped head hears them: safe3 asks what that one hears, and the take may have been kept under an older one
            if (it.get('by') or FIRST['head']) != self.head_sha and self.hear: it['slots'] = self.hear(h.numpy(), it['words'])
            items.append(it)
        if len(items) < N_READY // 2: raise ValueError(f'only {len(items)} of the kept takes can still be read')
        prons, not_learned, learned = self.labels(items)
        self.job['stage'] = 'Rabbi Alouf\'s pesukim to anchor it'; A = anchor()
        data = []
        for it in items:
            y = [self.s2i[c] for c in ' '.join(prons[it['n']]) if c in self.s2i]
            if y and it['T'] > 2 * len(y): data += [(os.path.join(self.dir(sid), 'items', f"{it['n']}.npz"), y, it['T'])] * W_STUDENT
        for path, pron, T in A:
            y = [self.s2i[c] for c in ' '.join(pron) if c in self.s2i]
            if y and T > 2 * len(y): data.append((path, y, T))
        ck = torch.load(self.shipped, map_location='cpu'); model = self.Head(d_in=ck.get('d_in', 1024), n=len(self.sym)); model.load_state_dict(ck['state'])
        opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-2); ctc = nn.CTCLoss(blank=0, zero_infinity=True)
        steps = EPOCHS * (len(data) // BS + 1); sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=LR, total_steps=steps)
        rng = random.Random(zlib_seed(sid)); cache = {}
        def feat(p):
            if p not in cache: cache[p] = self._feat(p)
            return cache[p]
        for ep in range(EPOCHS):
            self.job['stage'] = f'learning: pass {ep + 1} of {EPOCHS}'; model.train()
            srt = sorted(data, key=lambda z: z[2]); bs = [srt[i:i + BS] for i in range(0, len(srt), BS)]; rng.shuffle(bs)
            for b in bs:
                xs = nn.utils.rnn.pad_sequence([feat(p) for p, _, _ in b], batch_first=True); xl = torch.tensor([T for _, _, T in b])
                ys = torch.cat([torch.tensor(y) for _, y, _ in b]); yl = torch.tensor([len(y) for _, y, _ in b])
                lp = torch.log_softmax(model(xs), -1).transpose(0, 1)
                loss = ctc(lp, ys, xl, yl); opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 5.0); opt.step(); sched.step()
        model.eval(); tmp = os.path.join(self.dir(sid), 'head.pt.tmp'); b = io.BytesIO()   # (v7.2: in memory first; on a full disk torch's own error names no disk)
        torch.save({'state': model.state_dict(), 'sym': self.sym, 'layer': 'h12', 'd_in': ck.get('d_in', 1024), 'mode': 'full', 'student': sid, 'items': len(items), 'made_from': self.head_sha, 'ear': self.ear}, b)
        with open(tmp, 'wb') as f: f.write(b.getvalue())
        with self.lock: os.replace(tmp, os.path.join(self.dir(sid), 'head.pt')); self.heads.pop(sid, None)
        self._set_status(sid, on=True, trained_at=int(time.time()), not_learned=not_learned, learned=learned[:6], error=None, made_from=self.head_sha, ear=self.ear, learning=None, resumed=0)

    # ------------------------------------------------------------------ use
    def head(self, sid):
        """his head when it is made and switched on, else None (a few kept in memory)"""
        if not ok_id(sid): return None
        p = os.path.join(self.dir(sid), 'head.pt'); st = self._status(sid)
        if not self.made(sid, st) or not st.get('on', True): return None
        with self.lock:
            m = self.heads.get(sid)
            try: t = os.path.getmtime(p)
            except OSError: return None   # (v7.2: forgotten this very moment)
            if m is None or m[0] != t:
                try:
                    ck = torch.load(p, map_location='cpu'); h = self.Head(d_in=ck.get('d_in', 1024), n=len(ck['sym'])); h.load_state_dict(ck['state']); h.eval()
                    if list(ck['sym']) != self.sym: raise ValueError('made for other symbols')
                except Exception as e: h = None; print('a voice model cannot be used:', brief(sid, e), flush=True)   # (v7.2) then he is heard as everyone (every check of his failed); again() says so
                m = (t, h); self.heads[sid] = m
            self.heads.move_to_end(sid)
            while len(self.heads) > 8: self.heads.popitem(last=False)
            return m[1]

    def set_on(self, sid, on):
        if not ok_id(sid): return None
        self._set_status(sid, on=bool(on)); return self.status(sid)

    def forget(self, sid):
        """everything kept for him, gone (his request)"""
        if not ok_id(sid) or (self.job and self.job.get('id') == sid): return False
        with self.lock:
            self.waiting.discard(sid); self.heads.pop(sid, None); shutil.rmtree(self.dir(sid), ignore_errors=True)
        return True

def zlib_seed(s):
    import zlib; return zlib.crc32(s.encode())
