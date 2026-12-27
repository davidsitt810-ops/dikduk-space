"""Dikduk fit-score server for the pizmonim site (runs as a Hugging Face Space, CPU). No Whisper. Two ears:
a phone recognizer for the words and the ח, and an Arabic-letter recognizer for the throat sounds (see below).

The idea, in plain words. We already know the words of the line, so we never ask "what did you say?" (Whisper copies
the hint when it is unsure and mishears singing when it has no hint). We ask "how well does the audio fit the
expected sounds, word by word?" and we take the EXPECTED SOUNDS FROM THE HAZZAN'S OWN RECORDING, not from a
dictionary, so the yardstick is Sephardic singing, not Israeli speech.

The model: wav2vec2-xlsr-53-espeak-cv-ft, a phone recognizer (IPA, 20 ms frames). Measured Oct 13 on Moshe Dwek's
319 (in the browser, same weights): his line 1 came out "m z i | a z | k a l a k | ɛ s s | h ɑ z ə b i | l a m a";
aligning those phones onto the same audio gave every word a fit of .62-.94; onto the audio with עזבי cut out, עזבי
got .00; with אז and כלה swapped, אז got .00; onto line 2's audio every word got .00-.37. The same bytes always
give the same numbers. Its weakness, also measured: on his sung ayins it hears ʕ at most .17 (mostly nothing), so
the ע/ח question needs more than this model's phone head; see /check's "throat" and "emb" below.

Steps for any audio (the hazzan's line or a take):
  1. phone log-probabilities, one model run;
  2. the consonant skeleton of each word (IPA, Sephardic) force-aligned on those probabilities (CTC Viterbi): this
     puts every consonant in time, deterministically, without needing vowels (the lyrics carry no nikud);
  3. word spans from the consonant spans (the stretch between two words goes to the word whose vowel it is);
  4. the phones the model heard inside each word, and, for every ע and ח, the window where it must have been said.
For the hazzan (/ref, cached), step 4 gives the expected phones per word. For a take (/check), those expected phones
are force-aligned onto the take: each word's FIT = the mean probability of its phones along the alignment, and its
place in the take. For the throat letters, the take's window gets the model's own probabilities of ʕ ʔ ħ h x χ and,
with emb=1, the mean hidden state of the window (1024 numbers) for a classifier to be trained on David's recordings.

v4 (Oct 2026) adds Rabbi Alouf's Tehillim: a Hebrew-LETTER head and the throat classifiers retrained with his 144
perakim, a VOWEL head (letters + the five vowel classes, from the nikud of Tehillim) that compares the student's
vowels with the hazzan's — or with the nikud when the line has it — and the perakim themselves in /lyrics
(ids t1..t150, lines = pesukim, timings from forced alignment) with their audio at /tehillim/audio/<file> when the
files are in static/tehillim (or DK_TEHILLIM_BASE points at them).

v4.1 (the night after): the letter head retrained on 3,510 archive lines from 700 more recordings (every synced
recording, not just the best one per pizmon) plus 400 clips of Egyptian Arabic read speech (FLEURS, CC BY 4.0) whose
ع and ح are the same throat sounds, mapped onto Hebrew letters — held-out hazzan ayin 94% (from 85%), an Israeli ayin
still heard as ayin 12% (from 24%); a LETTERS-KEPT signal (every letter optional at a cost on the letter head: which
letters were actually heard, and "not heard" feedback per letter); a combined word score pw (logistic on the
reference-free signals, fitted on tampered clean pesukim) that the page trusts only on clean takes; the Arabic ear's
throat vote by its ع/ح peak; the hazzan's reference cache keyed by server version.

v4.2 (Oct 15, on the Hugging Face Space davidsitt/pizmonim-dikduk): the proxy in front of a Space cuts a request
that runs too long, and the first check of a line did (its hazzan line is analysed on the way) — so a check can be
queued (POST /check?…&job=1 answers at once with a job id; GET /job/<id> is polled by the page, which shows what
the server is doing); one worker thread runs the queue. The page also asks for the hazzan's line (/ref) the moment
a line is picked, so it is analysed while the person records. torch gets the container's real CPU quota as its
thread count (os.cpu_count() reports the host's cores inside a Space; too many threads crawl).

Endpoints (JSON, CORS open):  GET /health   GET /info   GET /lyrics (the site's lyrics.json + the Tehillim perakim)
  GET  /ref?f=<archive mp3 | tehillim-NNN.mp3>&t0=&t1=&words=<line>   the hazzan's line
  POST /check?words=<line>[&ref=<f>&t0=&t1=][&nikud=<pointed line>][&drill=throat|plain][&job=1]  body=audio  the
       take, against the hazzan when ref is given (fit, throat letters, vowels), against the nikud when given;
       with job=1 the answer is {"job": id} and GET /job/<id> returns {state, stage, queued: how many come before it, result} when done
  GET  /drill, /drill/export                                   the drill recordings kept here (features + labels)
  GET  /student?id=   POST /student/train?id=   POST /student/use?id=&on=   POST /student/forget?id=   a student's own
       vowel ear (v5.7, student.py); /check takes student=<id> (and enroll=1 while his takes are being kept)
  GET  /tehillim/audio/<file>                                  a Rabbi Alouf recording
Nothing here deploys or changes the site.
"""
import os, logging, random, re, sys, json, time, hashlib, subprocess, tempfile, threading, queue, uuid, shutil, urllib.parse, asyncio, ipaddress
import numpy as np
import torch
import requests, urllib3
from fastapi import FastAPI, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

T_START = time.time()

def usable_cpus():
    """the CPUs this process may really use: inside a container os.cpu_count() reports the host's cores (a Space
       says 2 vCPU, the host has dozens), and torch with more threads than cores crawls. The cgroup quota wins."""
    n = os.cpu_count() or 1
    try: n = min(n, len(os.sched_getaffinity(0)))
    except Exception: pass
    try:   # cgroup v2
        q, p = open('/sys/fs/cgroup/cpu.max').read().split()[:2]
        if q != 'max': n = min(n, max(1, -(-int(q) // int(p))))
    except Exception: pass
    try:   # cgroup v1
        q = int(open('/sys/fs/cgroup/cpu/cpu.cfs_quota_us').read()); p = int(open('/sys/fs/cgroup/cpu/cpu.cfs_period_us').read())
        if q > 0: n = min(n, max(1, -(-q // p)))
    except Exception: pass
    try: n = int(os.environ.get('DK_THREADS') or n)
    except Exception: pass
    return max(1, n)
THREADS = usable_cpus(); torch.set_num_threads(THREADS)
# DK_DEVICE=cuda runs the two big models on a GPU when one is there (a Colab T4 answers a check in a second or two);
# DK_DEVICE=mps uses an Apple-Silicon Mac's GPU (mac/bench.py compares it with the CPU: the numbers differ in the last
# digits, as CUDA's do); anything else, or a GPU that fails to load, means CPU. The heads and the aligner stay on the
# CPU either way.
DEV = 'cpu'
if os.environ.get('DK_DEVICE', '').lower().startswith('cuda') and torch.cuda.is_available(): DEV = 'cuda'
elif os.environ.get('DK_DEVICE', '').lower().startswith('mps') and getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available(): DEV = 'mps'
SR = 16000
ARCHIVE = os.environ.get('DK_ARCHIVE', '').strip() or 'https://www.pizmonim.org/MP3/'   # (v7.1) where the hazzan's recordings are read from: the address of a folder of mp3s, or a folder on this machine. The old site refuses plain programs (406): when the recordings are to be had from the new site, or as files, this is the place to say so
UA = {'User-Agent': 'Mozilla/5.0 (pizmonim dikduk checker)', 'Accept': '*/*'}
CACHE_DIR = os.environ.get('DK_CACHE', '/tmp/dkcache')
os.makedirs(CACHE_DIR, exist_ok=True)

def data_writable():
    """is /data (a Space's persistent storage) there AND writable by this process? Tried with a file, not os.access:
       a mount can be there and still refuse the app's user, and then everything would quietly go to /tmp"""
    if not os.path.isdir('/data'): return False
    p = os.path.join('/data', f'.dk_write_test_{os.getpid()}')
    try:
        with open(p, 'w') as f: f.write('ok')
        os.unlink(p); return True
    except Exception as e:
        print('/data is there but not writable:', e, flush=True); return False
# Where recordings (booth takes, drill items) are kept: /data when it works, else under DK_CACHE. Kept means: on /data,
# on a disk the owner says is kept (DK_DURABLE=1: the Mac), or mirrored to GitHub (GH_TOKEN, below). Anything else
# (a Space's /tmp, Colab) is gone at the next rebuild, restart or sleep, and the booth says so before anyone records.
DATA_OK = data_writable()
KEEP_DIR = '/data' if DATA_OK else CACHE_DIR
# On a Mac the default is "kept" unless DK_CACHE is in a temporary folder (installs made before v4.8 have no DK_DURABLE)
_MAC_KEPT = sys.platform == 'darwin' and not os.path.realpath(CACHE_DIR).startswith(('/tmp', '/private/tmp', '/var/folders', '/private/var/folders'))
DURABLE_DISK = DATA_OK or os.environ.get('DK_DURABLE', '1' if _MAC_KEPT else '') == '1'
# (v7.2) the pizmonim's words and line times: the live site, what its visitors read (its old preview address had fallen behind it: 14 words of
# nikud.json). That one is asked only when the live one does not answer and nothing is in memory: a start never loses the texts
LYRICS_URLS = [os.environ['DK_LYRICS']] if os.environ.get('DK_LYRICS') else ['https://thepizmonim.com/app/lyrics.json', 'https://holiday.thepizmonim.pages.dev/app/lyrics.json']
EMB_LAYER = int(os.environ.get('DK_EMB_LAYER', '16'))   # an extra hidden layer kept in drill features (of 24)

from contextlib import asynccontextmanager
@asynccontextmanager
async def lifespan(_app):
    housekeeping()   # defined below; runs when uvicorn starts serving, not when a tool imports this file
    yield
class NoKeys(logging.Filter):
    """(v7.2) the access log's lines without what a link carries for one person (the keys, a question's token, a booth token, a voice's id)"""
    def filter(self, r):
        if isinstance(r.args, tuple): r.args = tuple(re.sub(r'([?&](?:key|t|who|id|student)=)[^&]*', r'\1...', a) if isinstance(a, str) else a for a in r.args)
        return True
logging.getLogger('uvicorn.access').addFilter(NoKeys())
app = FastAPI(title='dikduk fit-score', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])

# ---------------------------------------------------------------- the model (loaded once)
class PageFirst:
    """the models' lock. (v6.5.2) Any thread but the job worker (plain checks, /letter, an uncached /ref, a training) waits
       for its turn, a minute at most, while a page's check waits or runs: a plain check already under way when a page
       check came kept taking the lock as often as it did (4 of them made a page check take 20-30 s, not 3).
       (v7.2) Those whose minute is over go through one at a time, and rest after each step for twice as long as it took: a third
       of the models' time is theirs at most while a page's check waits or runs, however many they are"""
    def __init__(self): self.l = threading.Lock(); self.late = threading.Lock(); self.me = threading.local(); self.rest = 0
    def __enter__(self):
        w = WORKER[0] is not None and threading.get_ident() != WORKER[0]; asked = getattr(SINCE, 't', None); t = asked or time.time(); self.me.late = False   # (None: still loading, no queue yet)
        first = lambda: page_busy() if asked else at_work()   # (a learning, which nobody waits for, gives way to a whole pizmon too)
        while True:
            while w and first() and time.time() - t < 60: time.sleep(0.05)
            if w and time.time() - t >= 60 and not self.me.late: self.late.acquire(); self.me.late = True
            while self.me.late and first() and time.monotonic() < self.rest: time.sleep(0.02)
            self.l.acquire(); self.me.t = time.monotonic()   # (not the clock: that one can be set)
            # one already waiting on the lock when a page check came: handed back (else it took the lock as often as before)
            if not (w and first() and time.time() - t < 60): return
            self.l.release()
    def __exit__(self, *a):
        if self.me.late: t = time.monotonic(); self.rest = t + 2 * (t - self.me.t)
        self.l.release()
        if self.me.late: self.me.late = False; self.late.release()
WORKER = [None]   # the job worker's thread
LOCK = PageFirst()
SINCE = threading.local()
def since(t, fn, *a):
    """(v7.2) fn(*a) for a request that came at t: it lets the pages' checks go first for a minute in all;
       a learning or the warm-up, which nobody waits for, at each"""
    SINCE.t = t
    try: return fn(*a)
    finally: SINCE.t = None
print('loading phone model ...', flush=True)
from transformers import Wav2Vec2ForCTC, Wav2Vec2FeatureExtractor
from huggingface_hub import hf_hub_download
PH_ID = os.environ.get('DK_PHONE_MODEL', 'facebook/wav2vec2-xlsr-53-espeak-cv-ft')
FE = Wav2Vec2FeatureExtractor.from_pretrained(PH_ID)
MODEL = Wav2Vec2ForCTC.from_pretrained(PH_ID).eval()
try: MODEL = MODEL.to(DEV)
except Exception as e: DEV = 'cpu'; print('GPU refused, staying on the CPU:', e, flush=True)
with open(hf_hub_download(PH_ID, 'vocab.json'), encoding='utf-8') as f:
    VOCAB = json.load(f)
ID2TOK = {v: k for k, v in VOCAB.items()}
PAD = VOCAB.get('<pad>', 0)
THROAT = ['ʕ', 'ʔ', 'ħ', 'h', 'x', 'χ', 'ɣ', 'q', 'k']
THROAT_IDS = {k: VOCAB[k] for k in THROAT if k in VOCAB}
print('phone model ready; vocab', len(VOCAB), flush=True)
# The second ear: an Arabic-LETTER recognizer with no language model behind it (Whisper's Arabic mode failed because
# its language model wrote the Arabic words it knows). Measured Oct 13 on the archive (44 pizmonim, best recordings):
# a hazzan's ע is heard as ع 45% of the time and an א as ع 16%; a ח as ح 43% / خ 29% / ه 28%, a כ never as ح.
# So "ع heard" is good evidence of a throat ayin; "nothing heard" is not evidence of a plain one.
from transformers import Wav2Vec2Processor
AR_ID = os.environ.get('DK_ARABIC_MODEL', 'jonatasgrosman/wav2vec2-large-xlsr-53-arabic')
AR_PROC = Wav2Vec2Processor.from_pretrained(AR_ID)
AR_MODEL = Wav2Vec2ForCTC.from_pretrained(AR_ID).eval()
try: AR_MODEL = AR_MODEL.to(DEV)
except Exception as e: DEV = 'cpu'; MODEL = MODEL.to('cpu'); print('GPU refused, staying on the CPU:', e, flush=True)
print('device:', DEV, flush=True)
AR_V = AR_PROC.tokenizer.get_vocab(); AR_PAD = AR_PROC.tokenizer.pad_token_id
AR = {'א': ['ع', 'ا', 'أ', 'ء'], 'ב': ['ب'], 'ג': ['ج', 'غ'], 'ד': ['د', 'ذ'], 'ה': ['ه'], 'ז': ['ز'], 'ח': ['ح', 'خ', 'ه'], 'ט': ['ط', 'ت'],
      'כ': ['ك', 'خ'], 'ל': ['ل'], 'מ': ['م'], 'נ': ['ن'], 'ס': ['س'], 'ע': ['ع', 'ا', 'أ', 'ء'], 'פ': ['ف', 'ب'], 'צ': ['ص', 'س'],
      'ק': ['ق', 'ك'], 'ר': ['ر'], 'ש': ['ش', 'س'], 'ת': ['ت', 'ث']}
AR = {h: [c for c in cs if c in AR_V] for h, cs in AR.items()}
AR_GROUPS = {'ع': ['ع'], 'alef': ['ا', 'أ', 'إ', 'آ', 'ء'], 'ه': ['ه', 'ة'], 'ح': ['ح'], 'خ': ['خ'], 'ك': ['ك']}
AR_GROUPS = {g: [AR_V[c] for c in cs if c in AR_V] for g, cs in AR_GROUPS.items()}
print('arabic ear ready; vocab', len(AR_V), flush=True)
# Throat classifiers on the phone model's hidden features, trained on the archive's hazzanim (space_test/exp_throat*.py):
# ח vs כ/ה on layer 6 (held-out recordings and words: AUC .94-.97), ע vs א on layer 10 (AUC .73: a partial ear).
# Each is a logistic regression on [mean, max] of the layer over the letter's window, scaler folded into the weights.
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'throat_models.json'), encoding='utf-8') as f:
        CLF = json.load(f)
    for k in CLF: CLF[k]['w'] = np.array(CLF[k]['w'], dtype=np.float32)
    print('throat classifiers:', {k: (v['layer'], v['n']) for k, v in CLF.items()}, flush=True)
except Exception as e:
    CLF = {}; print('no throat classifiers:', e, flush=True)
CLF_LAYERS = sorted(set(v['layer'] for v in CLF.values()) | {EMB_LAYER})
# v2 classifiers: on the ARABIC model's hidden states, windows from its own letter alignment (space_test/train_ayin.py)
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'throat_models_v2.json'), encoding='utf-8') as f:
        CLF2 = json.load(f)
    for k in CLF2: CLF2[k]['w'] = np.array(CLF2[k]['w'], dtype=np.float32)
    print('throat classifiers v2:', {k: (v['layer'], v['n'], v.get('auc_cv')) for k, v in CLF2.items()}, flush=True)
except Exception as e:
    CLF2 = {}; print('no v2 classifiers:', e, flush=True)
# The third ear: a Hebrew-LETTER head raised on the archive (space_test/train_head.py): small temporal convolutions on
# the Arabic model's hidden layer, trained with the synced lines' letters as targets, so ע/א and ח/כ are separate
# outputs it learned from hazzanim. Loaded when the file is there.
import torch.nn as nn
class LetterHead(nn.Module):
    def __init__(self, d_in=1024, h=384, n=24, k=5, layers=3):
        super().__init__(); self.inp = nn.Sequential(nn.LayerNorm(d_in), nn.Linear(d_in, h), nn.GELU(), nn.Dropout(0.15))
        self.convs = nn.ModuleList([nn.Sequential(nn.Conv1d(h, h, k, padding=k // 2), nn.GELU(), nn.Dropout(0.15)) for _ in range(layers)])
        self.norms = nn.ModuleList([nn.LayerNorm(h) for _ in range(layers)]); self.out = nn.Linear(h, n)
    def forward(self, x):
        y = self.inp(x)
        for conv, norm in zip(self.convs, self.norms):
            y = norm(y + conv(y.transpose(1, 2)).transpose(1, 2))
        return self.out(y)
HEAD = None; HEAD_SYM = []; HEAD_LAYER = 12
try:
    ck = torch.load(os.environ.get('DK_LETTER_HEAD') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'letter_head.pt'), map_location='cpu')   # DK_LETTER_HEAD: another head file (experiments)
    HEAD_SYM = ck['sym']; HEAD_LAYER = int(str(ck.get('layer', 'h12')).replace('h', ''))
    HEAD = LetterHead(d_in=ck.get('d_in', 1024), n=len(HEAD_SYM)); HEAD.load_state_dict(ck['state']); HEAD.eval()
    HEAD_S2I = {c: i for i, c in enumerate(HEAD_SYM)}
    print('letter head ready: layer', HEAD_LAYER, 'symbols', len(HEAD_SYM), flush=True)
except Exception as e:
    print('no letter head:', e, flush=True)
# The vowel ear: the same head shape, trained on Rabbi Alouf's pointed Tehillim with letters AND vowel classes
# (A E I O U) as targets (space_test/train_head2.py full); since v5.2 also on more correct readers of the community
# (v5.2: 17 — Tehillim and the megillot; v5.4: 23 — the Torah, Mishle, Iyob; tools/LAB_NOTES.md §32, §34, §36). vowels.py aligns a line as letter [vowel?] letter [vowel?] …
# and reads which vowel class was sung in each slot; the student's vowels are compared with the hazzan's (or with the
# nikud when the line has it). Loaded when the file is there.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vowels import vowel_place, compare_vowels, vowel_notes, phone_notes, letters_kept, expected_vowels, vowel_context, VOWEL_NAME, VOWELS
from order import order_evidence, order_from_tokens, rival_evidence, line_tokens, line_score, read_as, said_instead, put_back, twin_words
import shva as SH
from rule import RULE, mark_of, head_median, no_speech_in, clean_of, marks_of, strict_of, summarize, score_parts, score_marks, score_of, rate_notes   # the word rule (rule.py)
from words import rate_words, hazzan_doubt, no_hazzan   # (v6.1) was each word said: two numbers per word, 'said' and 'gone', from every ear (words.py); (v6.5) a hazzan clip that is not its line is set aside
import like as LK   # (v6.3) the take against the hazzan's own sound, frame by frame (like.py)
import linesync as LS, sing as SI   # (v7.1) a whole pizmon in one recording: which line is sung when (linesync.py), and what is made of it (sing.py)
import eartimes as EART   # (v7.0) where the ear found each line of the archive's recordings (eartimes.py)
import edges as ED  # (v6.7) where the singing really begins: the hazzan's line in his recording, and the take in its own (edges.py)
import wh as WH     # (v6.4) Whisper as a fourth ear on sung lines (wh.py): DK_WHISPER=small | base | off
# it is loaded beside the server's start, not in it (a first start fetches the model: 1 GB for small); a check that
# comes before it is there is answered without it, as v6.3 answered. DK_WHISPER_WAIT=1: loaded before the first check (the bench)
# (v6.5.1) WH.load, not WH.ear: a load that fails is tried again (the fetch broke on the Mac and Whisper stayed off a day)
if os.environ.get('DK_WHISPER_WAIT') == '1': WH.load()
else: threading.Thread(target=WH.load, daemon=True).start()
FULL = None; FULL_SYM = []; FULL_LAYER = 12
try:
    ck = torch.load(os.environ.get('DK_FULL_HEAD') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'full_head.pt'), map_location='cpu')   # DK_FULL_HEAD: another vowel head (experiments)
    FULL_SYM = ck['sym']; FULL_LAYER = int(str(ck.get('layer', 'h12')).replace('h', ''))
    FULL = LetterHead(d_in=ck.get('d_in', 1024), n=len(FULL_SYM)); FULL.load_state_dict(ck['state']); FULL.eval()
    FULL_S2I = {c: i for i, c in enumerate(FULL_SYM)}
    print('vowel head ready: layer', FULL_LAYER, 'symbols', len(FULL_SYM), flush=True)
except Exception as e:
    print('no vowel head:', e, flush=True)
# The heavy version, when David has run space_test/finetune_gpu.py on a GPU: a whole XLS-R encoder fine-tuned on
# Rabbi Alouf and the archive with its own two heads (letters; letters + vowels). DK_FT_MODEL = a folder (or a Hub
# repo id) holding encoder/ and heads.pt. When present it replaces the two CPU heads above (same outputs, same code).
FT = None; FT_HEADS = None
FT_PATH = os.environ.get('DK_FT_MODEL', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ft'))
try:
    if os.path.isdir(FT_PATH) or os.environ.get('DK_FT_MODEL'):
        from transformers import Wav2Vec2Model
        if not os.path.isdir(FT_PATH):
            from huggingface_hub import snapshot_download
            FT_PATH = snapshot_download(FT_PATH)
        FT = Wav2Vec2Model.from_pretrained(os.path.join(FT_PATH, 'encoder')).eval()
        FT_FE = Wav2Vec2FeatureExtractor.from_pretrained(os.path.join(FT_PATH, 'encoder'))
        ck = torch.load(os.path.join(FT_PATH, 'heads.pt'), map_location='cpu')
        class _Heads(nn.Module):
            def __init__(self, d, nl, nf):
                super().__init__(); self.drop = nn.Dropout(0.1); self.letters = nn.Linear(d, nl); self.full = nn.Linear(d, nf)
            def forward(self, h): return self.letters(h), self.full(h)
        FT_HEADS = _Heads(FT.config.hidden_size, len(ck['sym_letters']), len(ck['sym_full'])); FT_HEADS.load_state_dict(ck['state']); FT_HEADS.eval()
        HEAD_SYM = ck['sym_letters']; HEAD_S2I = {c: i for i, c in enumerate(HEAD_SYM)}; FULL_SYM = ck['sym_full']; FULL_S2I = {c: i for i, c in enumerate(FULL_SYM)}
        print('fine-tuned encoder ready (replaces the CPU heads):', FT_PATH, 'trained on', ck.get('n_train'), 'items', flush=True)
except Exception as e:
    FT = None; print('no fine-tuned encoder:', e, flush=True)

# (v6.6) ONE VOWEL HINT ON A SUNG LINE (sunghint.py, pznikud.py; LAB_NOTES §54-§61). Vowel notes on sung lines are off
# since v6.5 (SUNG_VOWELS, below): held against the hazzan's slots they were wrong three times in four. This is another
# check, measured on lines nobody tuned on: the site's pointed copy of the line says which vowel stands where, four ears
# taught on singing score that vowel in the take and in the hazzan's own line, and the answer carries at most ONE hint
# ("the hazzan sings 'oh' here; yours sounded like 'ah'") — on a ticked word, where every ear alone agrees and the margin
# clears a bar. Measured on voices the ears never heard (§59, corrected in §61): 7 false hints in 2,318 right words
# (one in 330), 47% of a simulated mistake told. It is never a mark and never in the score.
#   the two files (sung_head.pt, sung_ears.npz) are loaded when they are there; DK_SUNG_HINT=off: not loaded
#   a check gets the hint when it ASKS for it (hint=1: the server's own page does). The site's page does not ask, and its
#   checks cost what they cost in v6.5.2. DK_SUNG_HINT=all: every sung check with a hazzan and a pizmon id (the bench)
import pznikud as PZ, sunghint as SG
HINT = None; HINT_WHY = None; HINT_MODE = (os.environ.get('DK_SUNG_HINT') or '').strip().lower()
try:
    if HINT_MODE in ('off', '0', 'no', 'none'): HINT_WHY = 'off'
    elif FULL is None or FT is not None: HINT_WHY = 'it needs the shipped vowel head'
    else:
        _d = os.path.dirname(os.path.abspath(__file__))
        HINT = SG.Ears(os.environ.get('DK_SUNG_HEAD') or os.path.join(_d, 'sung_head.pt'), os.environ.get('DK_SUNG_EARS') or os.path.join(_d, 'sung_ears.npz'), LetterHead, FULL_SYM)
        if HINT.layer != FULL_LAYER: raise ValueError(f'the sung head reads layer {HINT.layer}, the vowel head {FULL_LAYER}')
        print('sung-vowel hint ready: ears', HINT.tag, '· bar', SG.BAR, '· for', 'every sung check' if HINT_MODE == 'all' else 'the checks that ask (hint=1)', flush=True)
except Exception as e:
    HINT = None; HINT_WHY = f'{type(e).__name__}: {str(e)[:160]}'; print('no sung-vowel hint:', HINT_WHY, flush=True)

# (v6.8) THE SUNG EAR (sungear.py; LAB_NOTES §64): every ear above was taught on speech and hears a sung word far less well
# than a read one. This one is the Arabic model's first twelve layers again with small matrices of its own beside theirs, taught
# on the archive's timed lines; it says of each word of a sung line whether anything explains its place better than the
# word does. It needs the site's pointed copy of the line (pznikud.py), so a line with no pizmon id goes without it. No file
# (sung_ear.pt), or DK_SUNG_EAR=off: the server answers as v6.7 did
import sungear as SE
SEAR = None; SEAR_WHY = None
try:
    _p = (os.environ.get('DK_SUNG_EAR') or '').strip()
    if _p.lower() in ('off', '0', 'no', 'none'): SEAR_WHY = 'off'
    elif FULL is None: SEAR_WHY = "it speaks the vowel head's alphabet, and there is no vowel head"
    else:
        SEAR = SE.Ear(_p or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sung_ear.pt'), AR_MODEL.wav2vec2, LetterHead, FULL_SYM, DEV)
        print('sung ear ready:', SEAR.tag, SEAR.meta, flush=True)
except Exception as e:
    SEAR = None; SEAR_WHY = f'{type(e).__name__}: {str(e)[:160]}'; print('no sung ear:', SEAR_WHY, flush=True)

def head_lp(AH):
    """Hebrew-letter log-probs from the head, on the Arabic model's hidden layer"""
    if HEAD is None or HEAD_LAYER not in AH: return None
    with torch.inference_mode():
        return torch.log_softmax(HEAD(torch.from_numpy(AH[HEAD_LAYER].astype(np.float32))[None]), -1)[0].numpy()

def head_place(lp, words, pairs=(('ע', 'א'), ('ח', 'כ'))):
    """the line's letters aligned on the head's output, each letter of a pair offered both members; per word the mean
       letter score (a words check on Hebrew letters, no IPA in between), per ע/ח/א/כ which member had the mass"""
    cols, toks, meta = {}, [], []
    for i, w in enumerate(words):
        hl = he_read(w)
        for k, c in enumerate(hl):
            if c not in HEAD_S2I: continue
            pair = next((p for p in pairs if c in p), None)
            if pair:
                key = ''.join(pair)
                if key not in cols: cols[key] = lp.shape[1] + len(cols)
                toks.append(cols[key]); meta.append((i, k, c, pair))
            else:
                toks.append(HEAD_S2I[c]); meta.append((i, k, c, None))
        if ' ' in HEAD_S2I and i + 1 < len(words):
            toks.append(HEAD_S2I[' ']); meta.append((i, -1, ' ', None))
    if not toks: return {}, {}
    lp2 = np.concatenate([lp, np.stack([np.logaddexp.reduce(lp[:, [HEAD_S2I[c] for c in key]], axis=1) for key in cols], 1)], 1) if cols else lp
    al = ctc_align(lp2, toks, blank=0)
    per_word, per_letter = {}, {}
    for (i, k, c, pair), a in zip(meta, al):
        if c == ' ' or a['f0'] < 0: continue
        per_word.setdefault(i, []).append(a['score'])
        if pair:
            mass = {m: float(np.exp(lp[a['f0']:a['f1'], HEAD_S2I[m]]).sum()) for m in pair}
            per_letter[(i, k)] = {'heard': max(mass, key=mass.get), 'mass': {m: round(v, 3) for m, v in mass.items()}, 'p': round(a['score'], 3), 'f0': a['f0'], 'f1': a['f1']}
    return {i: round(float(np.mean(v)), 3) for i, v in per_word.items()}, per_letter

# ---------------------------------------------------------------- Hebrew words and their consonant skeletons
# Each Hebrew consonant as the IPA sounds it may be in Sephardic reading (the lyrics have no nikud, so bet/vet,
# kaf/khaf, pe/fe, shin/sin, tsadi cannot be told apart): the aligner is given ALL of a letter's sounds at once (one
# virtual column = the sum of their probabilities) and reports which one it found. Measured Oct 13 on four hazzanim
# of 319: גפני -> ɡ f n, קץ -> k s, שורי -> ʃ, עשה -> s, and their ח -> h every time (never x). א ע י ו are left out:
# they are vowels or throat sounds the model does not hear as consonants in singing; ה is a consonant except at
# the end of a word, where it is silent (כלה, למה), and at the start, where singers hardly voice it.
ALT = {'ב': ['b', 'v'], 'ג': ['ɡ', 'ɣ'], 'ד': ['d', 'ð'], 'ז': ['z'], 'ח': ['ħ', 'h', 'x', 'χ'], 'ט': ['t'], 'כ': ['k', 'x', 'χ'],
       'ל': ['l'], 'מ': ['m'], 'נ': ['n'], 'ס': ['s'], 'פ': ['p', 'f'], 'צ': ['ts', 's'], 'ק': ['k', 'q'], 'ר': ['r', 'ɾ', 'ʁ'],
       'ש': ['ʃ', 's'], 'ת': ['t', 'θ', 's'], 'ה': ['h']}
# ת is offered 's' too, so a tav said the Ashkenazi way (sav) is found rather than missed, and reported as such
ALT = {c: [p for p in alts if p in VOCAB] for c, alts in ALT.items()}
CONSONANTS = set(ALT)
NIK = re.compile('[\u0591-\u05C7]')
FIN = {'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ'}

def he_letters(w):
    w = NIK.sub('', str(w or ''))
    return ''.join(FIN.get(c, c) for c in w if 'א' <= c <= 'ת')

NAME_RE = re.compile('^((?:[וש][בכלמ])|[ובכלמש])?(?:יהוה|יי)$')
def name_prefix(hl):
    """the prefix letters before the Name (יי / יהוה) — '' for the bare Name, None when the word is not the Name.
       (v5.1) With a prefix (לַיהוָה, בַּיהוָה, וַיהוָה, כַּיהוָה, מֵיהוָה, וּבַיהוָה, ליי, כיי, ומיי) the word was read letter by
       letter, so a reader saying "ladonai" lost the whole word: on a voice it never heard (Be'eri, 200 pesukim) 4 of
       its 6 false ✕ were ליהוה/ביהוה "left out". Tehillim has 97 such words, the pizmonim 54."""
    m = NAME_RE.match(hl)
    return (m.group(1) or '') if m else None

class ReadAs(str):
    """a word of the line with the letters it is READ with, where the nikud says they are not the usual ones: the Name
       pointed for "Elohim" (אֲדֹנָי יֱהֹוִה; read_by_nikud, v6.0). The word itself stays as written (the page shows it)"""
    read = None

def he_read(w):
    """the letters as they are READ: the Name (יי / יהוה) is said אדני, also after a prefix (ליהוה -> לאדני) — or as
       the pointed line says (ReadAs)"""
    r = getattr(w, 'read', None)
    if r: return r
    hl = he_letters(w); p = name_prefix(hl)
    return p + 'אדני' if p is not None else hl

def read_by_nikud(W, nikud):
    """the line's words with the reading its nikud gives the Name: pointed for "Elohim" (nikud.name_elohim) it is said
       אלהים, and the ears are asked for those letters. Until v6.0 every Name was "Adonai", so a reader who said
       "Adonai Elohim" as written got a doubtful word and two false vowel notes (8 pesukim of Tehillim).
       -> the same list, those words as ReadAs; unchanged when there is no nikud or it does not match the words"""
    if not nikud or parse_verse is None: return W
    try:
        from nikud import name_elohim
        pv = parse_verse(nikud)
    except Exception: return W
    if len(pv) != len(W): return W
    out = []
    for w, (pw, letters, _) in zip(W, pv):
        if name_elohim(pw) and name_prefix(he_letters(w)) is not None:
            x = ReadAs(w); x.read = letters; out.append(x)
        else: out.append(w)
    return out

def he_words(text):
    return [w for w in re.split(r"[\s,.;:!?\"'״׳()\[\]{}|/\\־-]+", str(text or '')) if he_letters(w)]

WHISPER_NAME = 'אדונאי'   # the Name as Whisper is asked for it (wh.py): by its sound. Written יי the sound adds nothing to it (a
                          # median of -0.2 nats on the sung exam's takes, -1.1 on the hazzan's own lines); asked for as "adonai",
                          # +2.6 and +2.4 — the level of the line's other words (LAB_NOTES §48)
def whisper_words(W):
    """the line's words as Whisper is asked for them: their letters AS WRITTEN (the final forms kept: it reads words, not
       sounds), without nikud; the Name by its sound, after its prefix"""
    out = []
    for w in W:
        r = getattr(w, 'read', None); p = None if r else name_prefix(he_letters(w))
        out.append(r or ((p + WHISPER_NAME) if p is not None else ''.join(c for c in NIK.sub('', str(w or '')) if 'א' <= c <= 'ת')))
    return out

def skeleton(w):
    """[(letter index, letter, [its possible sounds])] for the word's consonants; the Name reads adonay -> d n"""
    r = getattr(w, 'read', None)   # the letters the nikud says it is read with (the Name said "Elohim": l h m)
    hl = r or he_letters(w); p = None if r else name_prefix(hl)
    if p is not None:   # the Name, with or without a prefix: the prefix's consonants, then adonay's d n
        return [(k, c, ALT[c]) for k, c in enumerate(p) if c in ALT and ALT[c]] + [(len(p), 'ד', ALT['ד']), (len(p) + 1, 'נ', ALT['נ'])]
    out = []
    for k, c in enumerate(hl):
        if c == 'ה' and (k == 0 or k == len(hl) - 1):
            continue   # a final he is silent (כלה); an opening he is barely voiced in singing (האיש, הלך scored .06-.08)
        if c in ALT and ALT[c]:
            out.append((k, c, ALT[c]))
    return out

# ---------------------------------------------------------------- audio in
AUDIO_FORMATS = 'mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,w64,mp3,ogg,flac,aac,caf,amr,aiff'   # ffmpeg's demuxers a take or a hazzan's file may be in
def decode_audio(data: bytes, max_s=None) -> np.ndarray:
    """any container ffmpeg reads -> float32 mono 16 kHz; max_s: decode no more than that many seconds (a small upload
       can hold hours of silence, which would decode to gigabytes)"""
    # (v6.6) no suffix on the temp file: ffmpeg breaks a tie between its probes by the file's NAME, and '.bin' names a
    # format of its own (binary text). Five of the archive's 1,121 recordings at hand — mp3s whose tag leaves the content
    # probe at 50 — were read as that and refused (before v6.5.2's whitelist they failed another way): pizmonim 283 and
    # 391.01 never had their main recording as the hazzan. With no suffix all 1,121 decode (LAB_NOTES §61)
    fd, src = tempfile.mkstemp()
    try:
        with os.fdopen(fd, 'wb') as f: f.write(data)   # (v7.2: inside the try: on a full disk each failed write left its half file there)
        # (v6.5.2) audio containers only: ffmpeg guesses the format from the bytes, and a DASH manifest posted as a "take"
        # made the server fetch any URL (its own localhost, the LAN) or read any media file on its disk and keep it
        out = subprocess.run(['ffmpeg', '-v', 'error', '-threads', '1', '-format_whitelist', AUDIO_FORMATS, '-protocol_whitelist', 'file', '-i', src] + (['-t', str(max_s)] if max_s else []) + ['-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                             capture_output=True, timeout=120)
        if out.returncode != 0:
            raise ValueError('ffmpeg: ' + out.stderr.decode(errors='replace')[:300])
        x = np.frombuffer(out.stdout, dtype=np.float32).copy()
        # (v7.2) what is no sound is refused here, before any ear hears it
        if x.size and not (x.max() < 1e12 and x.min() > -1e12): raise ValueError('samples that are not numbers')
        return x
    finally:
        os.unlink(src)

TEHILLIM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'tehillim')
TEHILLIM_BASE = os.environ.get('DK_TEHILLIM_BASE', '')   # where the Tehillim mp3s live when they are not in static/tehillim

def tehillim_file(fname: str):
    """a Rabbi Alouf file (tehillim-NNN.mp3 / extra-*.mp3): the local copy, or None"""
    if not re.fullmatch(r'(tehillim-\d{3}|extra-[a-z0-9-]+)\.mp3', fname): return None
    p = os.path.join(TEHILLIM_DIR, fname)
    return p if os.path.exists(p) else ''

# (v6.5.2) any archive name /ref or /check is given is fetched and kept: at most DK_MP3_MB of them, the least used go
# first, and none larger than 100 MB (both were unbounded)
MP3_BYTES = int(os.environ.get('DK_MP3_MB', '2000')) << 20
def mp3_trim():
    try:
        F = sorted((st.st_mtime, st.st_size, e.path) for e in os.scandir(CACHE_DIR) if e.name.startswith('mp3_') for st in [e.stat()])
        b = sum(f[1] for f in F)
        for _, n, q in F:
            if b <= MP3_BYTES: break
            try: os.unlink(q); b -= n
            except OSError: pass
    except Exception as e: print('mp3 trim:', str(e)[:120], flush=True)
SILENT = {}   # a site that made us wait for nothing, or one file of a site that does answer -> until when it is not asked for again
class Got(bytes): whole = True   # a file of another site; whole: its answer said where it ends, so it was not cut short on the way
def get_capped(url, cap=100 << 20, limit=120, soon=15):
    """one file of another site. (v7.2) The one worker waits for it, and every check behind it: 5 s to connect (for each of the site's
       addresses), 15 s of silence and `limit` seconds in all at most (a file that cannot be here by then at the speed it comes is
       given up `soon` after its first byte), and a site that made us wait for nothing is left alone for a minute (a silent archive
       held everybody for 120 s, again with every new recording, 240 s where the hint was asked for). Where the site did answer
       (a slow 404, a recording too large for the line) it is that file alone: the others' recordings still come"""
    site = urllib.parse.urlsplit(url).netloc; t = last = time.monotonic(); t1 = None   # last: the last sign of life; t1: the first byte
    for k, why in (site, 'did not answer'), (url, 'could not give this file'):
        if t < SILENT.get(k, 0): raise ValueError(f'{site} {why} a moment ago')
    try:
        with requests.get(url, headers=UA, timeout=(5, 15), stream=True) as r:
            if r.status_code < 500: last = time.monotonic()
            r.raise_for_status(); buf = bytearray(); n = r.raw.length_remaining; whole = n is not None or r.raw.chunked
            # read1: what has come so far (a full 4 KB was waited for: a site that sent 20 bytes a second held us 205 s, not 120)
            for c in iter(lambda: r.raw.read1(1 << 16, decode_content=True), b'') if hasattr(r.raw, 'read1') else r.iter_content(1 << 12):
                buf += c; now = time.monotonic(); t1 = t1 or now; w = now - t1
                if len(buf) >= 12000 * w: last = now   # (slower is as good as silent: half the recordings could not be here in 120 s)
                if len(buf) > cap: raise ValueError(f'too large a file (over {cap >> 20} MB)')
                if now - t > limit or w > soon and len(buf) * (limit - (t1 - t)) < (n or 0) * w: raise requests.Timeout(f'{site}: too slow, {len(buf) >> 10} KB in {now - t:.0f} s')
    except (requests.RequestException, urllib3.exceptions.HTTPError):
        now = time.monotonic()
        if now - t > 4: SILENT[site if now - last > 4 else url] = now + 60   # (a quick no, a 404, costs nobody anything: not remembered)
        raise
    d = Got(buf); d.whole = whole; return d

def fetch_archive(fname: str) -> bytes:
    """an archive mp3 (or a Tehillim file), cached on disk (the archive answers 406 without a browser-like user agent)"""
    if '..' in fname.split('/'): raise ValueError('no such recording')   # (v7.2) only what lies in the archive's own folder
    tf = tehillim_file(fname)
    if tf: return open(tf, 'rb').read()
    key = os.path.join(CACHE_DIR, 'mp3_' + hashlib.sha1(fname.encode()).hexdigest())
    if os.path.exists(key):
        try:
            with open(key, 'rb') as fh: d = fh.read()
            os.utime(key); return d   # (v6.5.2) used: kept longest by mp3_trim
        except OSError: pass   # removed meanwhile: fetched again
    if tf == '':
        if not TEHILLIM_BASE: raise ValueError('no Tehillim audio on this server (put the files in static/tehillim or set DK_TEHILLIM_BASE)')
        d = get_capped(TEHILLIM_BASE.rstrip('/') + '/' + fname)
    elif not re.match(r'https?://', ARCHIVE):   # (v7.1) a folder: the file itself, and no copy of it
        p = os.path.join(ARCHIVE, os.path.basename(fname))
        if not os.path.isfile(p): raise ValueError('that recording is not in the folder of recordings')
        with open(p, 'rb') as fh: return fh.read()
    else: d = get_capped(ARCHIVE.rstrip('/') + '/' + requests.utils.quote(fname))
    tmp = f'{key}.{uuid.uuid4().hex[:6]}.part'   # (v7.2) the whole file or nothing, as write_json: half a recording was kept for good
    try:
        if not d.whole: raise OSError('its answer did not say how long it is: it may be cut short')
        with open(tmp, 'wb') as fh: fh.write(d)
        os.replace(tmp, key)
    except OSError as e:   # no room, or not surely whole: this check has the recording all the same
        print('recording not kept:', str(e)[:120], flush=True)
        try: os.unlink(tmp)
        except OSError: pass
    mp3_trim()
    return d

# ---------------------------------------------------------------- the model run
def run_model(x: np.ndarray, want_emb=False):
    """-> log-probs (T, V) as numpy, seconds per frame, and the hidden layers the classifiers use {layer: (T, 1024)}"""
    inp = FE(x, sampling_rate=SR, return_tensors='pt')
    with torch.inference_mode(), LOCK:
        out = MODEL(inp.input_values.to(DEV), output_hidden_states=True)
    lp = torch.log_softmax(out.logits[0].float(), dim=-1).cpu().numpy()
    H = {l: out.hidden_states[l][0].float().cpu().numpy() for l in sorted(set(CLF_LAYERS) | {LK.LAYER} | ({SG.LAYERS['h18']} if HINT is not None else set()))}   # (+ the layer the take is compared with the hazzan on: like.py; v6.6: + the sung-vowel hint's)
    return lp, x.shape[0] / SR / lp.shape[0], H

def arabic_lp(x: np.ndarray):
    """-> Arabic-letter log-probs (T, V), seconds per frame, hidden layers {12, 18} (T, 1024) (v6.6: and 9, for the sung-vowel hint)"""
    inp = AR_PROC(x, sampling_rate=SR, return_tensors='pt')
    with torch.inference_mode(), LOCK:
        out = AR_MODEL(inp.input_values.to(DEV), output_hidden_states=True)
    lp = torch.log_softmax(out.logits[0].float(), dim=-1).cpu().numpy()
    AH = {l: out.hidden_states[l][0].float().cpu().numpy() for l in ((SG.LAYERS['a9'], 12, 18) if HINT is not None else (12, 18)) if l < len(out.hidden_states)}
    if SEAR is not None: AH['in'] = out.hidden_states[0]   # (v6.8) what went into the first layer (a tensor, where the model is): the sung ear goes on from it
    return lp, x.shape[0] / SR / lp.shape[0], AH

def arabic_in(x: np.ndarray):
    """(v6.8) only what goes into the Arabic model's first layer (its hidden_states[0]), for the sung ear when nothing else of the model is asked for"""
    inp = AR_PROC(x, sampling_rate=SR, return_tensors='pt'); w = AR_MODEL.wav2vec2
    with torch.inference_mode(), LOCK:
        h = w.feature_projection(w.feature_extractor(inp.input_values.to(DEV)).transpose(1, 2))[0]; return h + w.encoder.pos_conv_embed(h)

def arabic_place(lp, words):
    """the words as Arabic letters (a letter with several possible sounds as one virtual column), aligned; for every
       ע / ח (and א / כ / ה, for the record) which member had the mass on its own frames"""
    sets, key, toks, meta = [], {}, [], []
    for i, w in enumerate(words):
        hl = he_read(w)
        for k, c in enumerate(hl):
            if c == 'ה' and k == len(hl) - 1: continue
            alts = AR.get(c)
            if not alts: continue
            kk = ','.join(alts)
            if kk not in key: key[kk] = len(sets); sets.append(alts)
            toks.append(lp.shape[1] + key[kk]); meta.append((i, k, c, alts))
    if not toks: return {}
    cols = [np.logaddexp.reduce(lp[:, [AR_V[c] for c in alts]], axis=1) for alts in sets]
    al = ctc_align(np.concatenate([lp, np.stack(cols, 1)], 1), toks, blank=AR_PAD)
    out = {}
    for (i, k, c, alts), a in zip(meta, al):
        if c not in ('ע', 'ח', 'א', 'כ', 'ה') or a['f0'] < 0: continue
        mass = {m: float(np.exp(lp[a['f0']:a['f1'], AR_V[m]]).sum()) for m in alts}
        out[(i, k)] = {'heard': max(mass, key=mass.get), 'mass': {m: round(v, 3) for m, v in mass.items()}, 'f0': a['f0'], 'f1': a['f1'], 'p': round(a['score'], 3)}
    return out

def greedy(lp, spf):
    ids = lp.argmax(-1)
    seq, prev = [], -1
    for t, i in enumerate(ids.tolist()):
        if i != prev and i != PAD:
            seq.append({'p': ID2TOK.get(i, '?'), 't': round(t * spf, 3), 'c': round(float(np.exp(lp[t, i])), 3)})
        prev = i
    return seq

# ---------------------------------------------------------------- CTC forced alignment (Viterbi, blank-interleaved)
def ctc_align(lp: np.ndarray, toks, blank=None):
    """lp (T, V) log-probs; toks token ids. -> per token {'f0', 'f1', 'score' = mean prob on its frames}"""
    PAD = blank if blank is not None else globals()['PAD']
    T = lp.shape[0]; S = 2 * len(toks) + 1
    ext = [PAD if s % 2 == 0 else toks[(s - 1) // 2] for s in range(S)]
    NEG = -1e30
    prev = np.full(S, NEG); prev[0] = lp[0, ext[0]]
    if S > 1: prev[1] = lp[0, ext[1]]
    bp = np.zeros((T, S), dtype=np.int8)
    ext_a = np.array(ext)
    skip_ok = np.array([s > 1 and ext[s] != PAD and ext[s] != ext[s - 2] for s in range(S)])
    for t in range(1, T):
        stay = prev
        step = np.concatenate(([NEG], prev[:-1]))
        skip = np.concatenate(([NEG, NEG], prev[:-2]))
        skip = np.where(skip_ok, skip, NEG)
        best = stay; b = np.zeros(S, dtype=np.int8)
        m = step > best; best = np.where(m, step, best); b = np.where(m, 1, b)
        m = skip > best; best = np.where(m, skip, best); b = np.where(m, 2, b)
        bp[t] = b
        prev = best + lp[t, ext_a]
    s = S - 1
    if S > 1 and prev[S - 2] > prev[S - 1]:
        s = S - 2
    path = np.zeros(T, dtype=np.int32)
    for t in range(T - 1, -1, -1):
        path[t] = s; s = int(s) - int(bp[t, s])
    out = [{'f0': -1, 'f1': -1, 'sum': 0.0, 'n': 0} for _ in toks]
    for t in range(T):
        st = int(path[t])
        if st % 2 == 0: continue
        o = out[(st - 1) // 2]
        if o['f0'] < 0: o['f0'] = t
        o['f1'] = t + 1; o['sum'] += float(np.exp(lp[t, ext[st]])); o['n'] += 1
    return [{'f0': o['f0'], 'f1': o['f1'], 'score': (o['sum'] / o['n']) if o['n'] else 0.0} for o in out]

# ---------------------------------------------------------------- words in time
def place_words(lp, spf, words):
    """consonant skeletons aligned -> per word: consonant spans (with the sound found), the word's span, the throat windows"""
    sets, key = [], {}
    toks, own, meta = [], [], []
    for i, w in enumerate(words):
        for k, c, alts in skeleton(w):
            kk = ','.join(alts)
            if kk not in key:
                key[kk] = len(sets); sets.append(alts)
            toks.append(lp.shape[1] + key[kk]); own.append(i); meta.append((k, c, alts))
    # one virtual column per set of sounds: log of the summed probability
    if sets:
        cols = [np.logaddexp.reduce(lp[:, [VOCAB[p] for p in alts]], axis=1) for alts in sets]
        lp_ext = np.concatenate([lp, np.stack(cols, axis=1)], axis=1)
        al = ctc_align(lp_ext, toks)
    else:
        al = []
    T = lp.shape[0]; end_t = T * spf
    W = []
    for i, w in enumerate(words):
        cons = []
        for j in range(len(toks)):
            if own[j] != i or al[j]['f0'] < 0: continue
            k, c, alts = meta[j]; a = al[j]
            mass = {p: float(np.exp(lp[a['f0']:a['f1'], VOCAB[p]]).sum()) for p in alts}
            heard = max(mass, key=mass.get)
            cons.append({'k': k, 'c': c, 'heard': heard, 't0': a['f0'] * spf, 't1': a['f1'] * spf, 'p': a['score'],
                         'mass': {p: round(v, 3) for p, v in mass.items()}})
        W.append({'w': w, 'cons': cons, 'n': len(cons), 'notes': []})
    # a tav said like samekh (the Ashkenazi way): the ת's own frames hold 's' and no 't' — unless an s-sound next to it
    # (the ש of עשה before אות: David's take, Oct 24) is what the aligner's ת token was put on; then no note. "Next to"
    # is within 70 ms (v5.2): 60 ms missed Rabbi Alouf's own ת in 121:1, its neighbour 3 frames of 20.02 ms = 60.06 ms away
    allc = [c for w in W for c in w['cons']]
    for j, c in enumerate(allc):
        if c['c'] != 'ת' or c['heard'] != 's' or c['mass'].get('s', 0) < 2 * max(c['mass'].get('t', 0), c['mass'].get('θ', 0), 1e-6): continue
        near = [allc[i] for i in (j - 1, j + 1) if 0 <= i < len(allc)]
        if any(n['heard'] in ('s', 'ʃ', 'ts', 'z') and n['t1'] >= c['t0'] - 0.07 and n['t0'] <= c['t1'] + 0.07 for n in near): continue
        w = next(w for w in W if c in w['cons']); w['notes'].append({'k': c['k'], 'c': 'ת', 'say': 'sav'})
    # word spans: the cut between two words is at the next word's first consonant; when the next word opens with
    # א/ע/ה (a vowel or a throat sound, not in the skeleton) the cut is right after this word's last consonant if this
    # word ends in a consonant (what follows cannot be its vowel), else halfway (both words have a vowel there).
    # Checked on Dwek's 319 line 1: קץ|עזבי cut at the end of the ץ, so עזבי keeps its "h ɑ" opening.
    # the clip's edges: the first word starts a little before its first consonant and the last word ends a little
    # after its last one, so leading silence, an announcement, or a line sung a second time (the sync events only
    # mark where a line starts) do not get swallowed into the first or last word's sounds
    first_c = min([c['t0'] for c in W[0]['cons']], default=None) if W else None
    last_c = max([c['t1'] for c in W[-1]['cons']], default=None) if W else None
    cuts = [max(0.0, first_c - 0.6) if first_c is not None else 0.0]
    for i in range(len(W) - 1):
        my_last = max([c['t1'] for c in W[i]['cons']], default=cuts[-1])
        next_start = min([c['t0'] for c in W[i + 1]['cons']], default=my_last)
        nxt = he_letters(W[i + 1]['w'])[:1]
        my_end = he_letters(W[i]['w'])[-1:]
        if nxt not in ('א', 'ע', 'ה'):
            cut = next_start
        elif my_end in CONSONANTS and my_end != 'ה':
            cut = my_last
        else:
            cut = (my_last + next_start) / 2
        cuts.append(max(cuts[-1], min(cut, end_t)))
    cuts.append(min(end_t, last_c + 0.8) if last_c is not None else end_t)
    if cuts[-1] < cuts[-2]: cuts[-1] = cuts[-2] + spf
    for i, w in enumerate(W):
        a, b = cuts[i], cuts[i + 1]
        hl = he_letters(w['w'])
        w['t0'] = round(a, 3); w['t1'] = round(max(b, a + spf), 3)
        w['skel'] = round(float(np.mean([c['p'] for c in w['cons']])), 3) if w['cons'] else None
        for c in w['cons']:
            c['t0'] = round(c['t0'], 3); c['t1'] = round(c['t1'], 3); c['p'] = round(c['p'], 3)
        # throat windows: an ע or ח between its neighbouring consonants (or the word edge)
        w['throat'] = []
        for k, ch in enumerate(hl):
            if ch not in ('ע', 'ח'): continue
            own = next((c for c in w['cons'] if c['k'] == k), None)
            if own:
                left, right = own['t0'], own['t1']
            else:
                left = max([c['t1'] for c in w['cons'] if c['k'] < k], default=w['t0'])
                right = min([c['t0'] for c in w['cons'] if c['k'] > k], default=w['t1'])
                if right <= left: right = left + 0.1
            w['throat'].append({'k': k, 'c': ch, 't0': round(max(0.0, left - 0.04), 3), 't1': round(right + 0.04, 3)})
    return W

def phone_line_tokens(lp, words):
    """each word's consonant skeleton as virtual 'either of these sounds' columns (as place_words builds them)"""
    sets, key, per_word = [], {}, []
    for w in words:
        toks = []
        for k, c, alts in skeleton(w):
            kk = ','.join(alts)
            if kk not in key: key[kk] = len(sets); sets.append(alts)
            toks.append(lp.shape[1] + key[kk])
        per_word.append(toks)
    lp_ext = np.concatenate([lp, np.stack([np.logaddexp.reduce(lp[:, [VOCAB[p] for p in alts]], axis=1) for alts in sets], 1)], 1) if sets else lp
    return lp_ext, per_word

def prefix_reached(lp_ext, toks, pad):
    """CTC Viterbi over the blank-interleaved tokens with the path free to END ANYWHERE (the audio so far may stop in
       the middle of the line) -> how many tokens it has reached: the end state with the best path score"""
    T = lp_ext.shape[0]; S = 2 * len(toks) + 1
    if not toks or T == 0: return 0
    ext = np.array([pad if s % 2 == 0 else toks[(s - 1) // 2] for s in range(S)])
    skip_ok = np.array([s > 1 and s % 2 == 1 and ext[s] != ext[s - 2] for s in range(S)])
    NEG = -1e30; prev = np.full(S, NEG); prev[0] = lp_ext[0, ext[0]]; prev[1] = lp_ext[0, ext[1]]
    for t in range(1, T):
        step = np.concatenate(([NEG], prev[:-1])); skip = np.where(skip_ok, np.concatenate(([NEG, NEG], prev[:-2])), NEG)
        prev = np.maximum(np.maximum(prev, step), skip) + lp_ext[t, ext]
    return (int(np.argmax(prev)) + 1) // 2

def heard_in(seq, t0, t1):
    return [s['p'] for s in seq if t0 <= s['t'] < t1]

def clf_prob(name, H, f0, f1):
    m = CLF.get(name)
    if not m or m['layer'] not in H: return None
    seg = H[m['layer']][f0:f1]
    if not len(seg): return None
    z = float(np.dot(m['w'], np.concatenate([seg.mean(0), seg.max(0)])) + m['b'])
    return round(1.0 / (1.0 + np.exp(-z)), 3)

def clf2_prob(name, AH, ar_hit, T):
    """v2: the Arabic model's hidden layer around the letter's own aligned frames"""
    m = CLF2.get(name)
    if not m or not ar_hit or m['layer'] not in AH: return None
    f0, f1 = max(0, ar_hit['f0'] - m['pad']), min(T, ar_hit['f1'] + m['pad'])
    seg = AH[m['layer']][f0:f1]
    if not len(seg): return None
    z = float(np.dot(m['w'], np.concatenate([seg.mean(0), seg.max(0)])) + m['b'])
    return round(1.0 / (1.0 + np.exp(-z)), 3)

def throat_probe(lp, spf, H, win, ar_lp, ar_spf, ar_hit, want_emb=False, AH=None, head_hit=None):
    """one ע or ח: the phone head's own throat sounds in the window, the classifier's probability, the Arabic ear's
       peaks in the window and its aligned winner, and a provisional verdict (thresholds to be calibrated on David)"""
    f0, f1 = int(win['t0'] / spf), max(int(win['t0'] / spf) + 1, int(win['t1'] / spf) + 1)
    names = [k for k in THROAT if k in THROAT_IDS]
    seg = np.exp(lp[f0:f1][:, [THROAT_IDS[k] for k in names]])
    out = {'peak': {n: round(float(seg[:, j].max()), 3) for j, n in enumerate(names)}}
    out['p'] = clf_prob('ayin' if win['c'] == 'ע' else 'het', H, f0, f1)
    g0, g1 = int(win['t0'] / ar_spf), max(int(win['t0'] / ar_spf) + 1, int(win['t1'] / ar_spf) + 1)
    aseg = np.exp(ar_lp[g0:g1])
    out['ar'] = {g: round(float(aseg[:, ids].sum(1).max()), 3) for g, ids in AR_GROUPS.items() if ids and len(aseg)}
    out['ar_heard'] = ar_hit['heard'] if ar_hit else None
    out['ar_mass'] = ar_hit['mass'] if ar_hit else None
    out['p2'] = clf2_prob('ayin' if win['c'] == 'ע' else 'het', AH, ar_hit, ar_lp.shape[0]) if AH is not None else None
    out['head'] = {'heard': head_hit['heard'], 'mass': head_hit['mass'], 'p': head_hit['p']} if head_hit else None
    # the verdict: three ears vote (the trained head, the v2 classifier, the Arabic ear); "throat" needs two votes for
    # and none against, "plain" the same the other way, anything else is "unsure" and said so. Numbers behind the votes
    # are in LAB_NOTES (hazzanim held out of training; Israeli speech where ע is said like א and ח like כ).
    p = out['p']; p2 = out['p2']; ar = out['ar']; heard = out['ar_heard']; hd = out['head']
    votes = {'throat': [], 'plain': []}
    if win['c'] == 'ע':
        if hd and sum(hd['mass'].values()) >= .2:   # the head votes only where it put real mass on one of the two letters
            r = hd['mass'].get('ע', 0) / sum(hd['mass'].values())
            if r >= .7: votes['throat'].append('head')
            elif r <= .3: votes['plain'].append('head')
        pc = p2 if p2 is not None else p
        if pc is not None:
            if pc >= .6: votes['throat'].append('classifier')
            elif pc <= .3: votes['plain'].append('classifier')
        # v4: the ع PEAK in the window is the vote (measured on ±4-frame windows: Rabbi Alouf's ע 82% >= .5, his א 4%,
        # Israeli ע 12%, Israeli א 6%, archive hazzanim ע 53% / א 12%); "heard" over the aligned frames was too strict
        pk = ar.get('ع', 0); al = ar.get('alef', 0)
        # v4.3: an ע where neither the Arabic ear nor the head heard any throat sound at all (an Israeli ע is often
        # nothing — a glottal catch or silence) counts as plain too, not only one where an alef was heard
        nothing = pk < .1 and (hd is None or (hd.get('mass') or {}).get('ע', 0) < .05)
        if pk >= .5: votes['throat'].append('arabic')
        elif heard != 'ع' and pk < .15 and (al >= .4 or nothing): votes['plain'].append('arabic')
    else:
        if hd and sum(hd['mass'].values()) >= .2:
            r = hd['mass'].get('ח', 0) / sum(hd['mass'].values())
            if r >= .7: votes['throat'].append('head')
            elif r <= .3: votes['plain'].append('head')
        # v4.3: the v2 classifier (trained with Alouf and Israeli negatives, AUC .98) votes for ח as it does for ע; v1 only
        # where v2 is missing. v1 alone left 8 of 79 of Rabbi Alouf's ח "unsure" while the other two ears heard the throat.
        pc = p2 if p2 is not None else p
        if pc is not None:
            if pc >= .6: votes['throat'].append('classifier')
            elif pc <= .3: votes['plain'].append('classifier')
        if ar.get('ح', 0) >= .5: votes['throat'].append('arabic')   # v4: the ح peak (Alouf ח 98%, כ 0%, ה 1%; Israeli ח 0%)
        elif heard in ('خ', 'ه') and ar.get('ح', 0) < .15 and max(ar.get('خ', 0), ar.get('ه', 0)) >= .4: votes['plain'].append('arabic')
    if len(votes['throat']) >= 2 and not votes['plain']: v = 'throat'
    elif len(votes['plain']) >= 2 and not votes['throat']: v = 'plain'
    else: v = 'unsure'
    out['votes'] = votes
    out['v'] = v
    if want_emb:
        out['feat'] = {str(l): [round(float(x), 4) for x in np.concatenate([H[l][f0:f1].mean(0), H[l][f0:f1].max(0)])] for l in CLF_LAYERS}
    return out

def ft_lps(x: np.ndarray):
    """the fine-tuned encoder's two heads over the audio -> (letters log-probs, full log-probs), 20 ms frames"""
    inp = FT_FE(x, sampling_rate=SR, return_tensors='pt')
    with torch.inference_mode(), LOCK:
        h = FT(inp.input_values).last_hidden_state; lo_l, lo_f = FT_HEADS(h)
    return torch.log_softmax(lo_l[0], -1).numpy(), torch.log_softmax(lo_f[0], -1).numpy()

def full_lp(AH, head=None):
    """the vowel head over the Arabic layer: the shipped one, or (v5.7) a student's own (student.py)"""
    if FULL is None or FULL_LAYER not in AH: return None
    with torch.inference_mode():
        return torch.log_softmax((FULL if head is None else head)(torch.from_numpy(AH[FULL_LAYER].astype(np.float32))[None]), -1)[0].numpy()

def snr_of(x: np.ndarray):
    """the take's background noise against its singing, in dB: the 95th percentile of the 20 ms frames' energy (the
       singing) minus the 10th (the floor between the words). Faraj Samra's takes as recorded: median 36 dB; through a
       phone in a room (pink noise 20 dB under the singing): 24; 10 dB under: 15; the room's echoes alone do not move it
       (LAB_NOTES §40). None for a take under a second."""
    f = int(SR * 0.02); n = x.shape[0] // f
    if n < 50: return None
    e = (x[:n * f].reshape(n, f).astype(np.float64) ** 2).mean(1) + 1e-10
    db = 10 * np.log10(e); return round(float(np.percentile(db, 95) - np.percentile(db, 10)), 1)

def name_said(hlp, words):
    """(v7.2) the Name in a pointed line, said "Hashem" by somebody who is only practicing (in a sung line: sung_facts). The ears were asked for
       "Adonai", so he was told that it was missing, in one pasuk of Tehillim in four. Where a Name does not stand as it is written, it is
       asked the other way. On 70 pesukim of two readers, with "ha-shem" of a third put in its place, the line then fits better by 29 to 66 nats and the
       word stands at .60 or more; as they were read, worse by 21 to 54; with the Name left out the shorter word fits better too, but stands
       at .29 at most, and with another word there at .35. -> (the words with the letters that were said, which of them)"""
    at = []; N = {i: name_prefix(he_letters(w)) for i, w in enumerate(words) if getattr(w, 'read', None) is None}; N = {i: p for i, p in N.items() if p is not None}
    if not N: return words, at
    stand = lambda ws, i: head_place(hlp, ws)[0].get(i) or 0
    hw, now = head_place(hlp, words)[0], None
    for i, p in N.items():
        if (hw.get(i) or 0) >= .6: continue
        x = ReadAs(words[i]); x.read = p + 'השמ'; W = [*words[:i], x, *words[i + 1:]]
        if now is None: now = line_score(hlp, words, HEAD_S2I, he_read)
        s = line_score(hlp, W, HEAD_S2I, he_read)
        if s is not None and (now is None or (s - now) * len(hlp) >= 10) and stand(W, i) >= .5: words, now = W, s; at.append(i)
    return words, at

def nikud_said(nikud, at):
    """a pointed line with the Name at these places as name_said heard it: לַיהֹוָה -> לַהַשֵּׁם"""
    from nikud import NAME, ACCENT
    return ' '.join(NAME.sub(PZ.HASHEM, ACCENT.sub('', w)) if i in at else w for i, (w, _, _) in enumerate(parse_verse(nikud)))

def how_read(hlp, words, spf):
    """(v7.2) order.read_as, believed only where the words that are left were heard: their middle letter score .5 or more
       (in silence or noise the line is "better" without most of its words too). Not for a line of more than 30 words: read
       aloud they fill the 40 s that a check hears, and longer lines were not tried (Tehillim has 20 at most)"""
    if len(words) > 30: return None
    R = read_as(hlp, words, HEAD_S2I, he_read, spf, place=head_place)
    if R is None: return None
    rest = [words[i] for i in R['read']]; hw, _ = head_place(hlp[R['keep']], rest)
    m = head_median([{'n': len(skeleton(w)), 'hskel': hw.get(i)} for i, w in enumerate(rest)])
    return R if m is not None and m >= .5 else None

def name_again(hlp, words, at, R, spf):
    """(v7.2) somebody who says "Hashem" and stops there, or begins with it: asked of the whole line (name_said) the words he never
       said are pressed onto it, and it was red, or nothing could be made out. So a Name that how_read does not count as
       read is asked for once more in the line only up to it, and only from it on; and it is believed where how_read then
       counts it as read. -> (the words, which of them were said "Hashem", how_read's answer)"""
    if len(words) > 30: return words, at, R   # (how_read takes no such line, so nothing could come of it)
    lost = lambda i, R: R is None or any(a <= i < b for a, b in R['left'])
    for i, w in enumerate(words):
        if i in at or not lost(i, R) or getattr(w, 'read', None) is not None or name_prefix(he_letters(w)) is None: continue
        for a, b in ((0, i + 1), (i, len(words))):
            if b - a in (1, len(words)): continue
            V, said = name_said(hlp, list(words[a:b]))
            if i - a not in said: continue
            V = [*words[:a], *V, *words[b:]]; r = how_read(hlp, V, spf)
            if r and not lost(i, r) and any(x == 0 or y == len(words) for x, y in r['left']): words, R, at = V, r, sorted({*at, *(a + k for k in said)}); break
    return words, at, R

_TWIN = {}
def sounds_of(nikud):
    """what each word of a pointed line is said like: the sounds of its letters and vowels, in order"""
    return [tuple((u['kind'], tuple(u['alts'] or ())) for u in us) for _, _, us in parse_verse(nikud)]

def twin_lines(W):
    """(v7.2) the pesukim of Tehillim that share more than a third of the words of the longer of the two, the nearest
       12: the ones a reader's memory slips into -> [(its place, 't108:11', its words, what they are said like)]"""
    if not _TWIN.get('all'): _TWIN['all'] = [(f'{p}:{k + 1}', w, set(w), nk) for p, s in TEHILLIM_LYR.items() for k, (w, nk) in enumerate(zip(map(he_words, s['l']), s.get('ln') or []))]
    a = set(map(str, W)); near = sorted(((len(a & st) / max(len(a), len(st)), n) for n, (_, w, st, _) in enumerate(_TWIN['all']) if a & st and w != W), key=lambda x: (-x[0], x[1])); out = []
    for share, n in near[:12]:
        at, w, _, nk = _TWIN['all'][n]
        if share < .34: break
        s = sounds_of(nk)
        if len(s) == len(w): out.append((at, read_by_nikud(w, nk), s))
    return out

def twins_heard(hlp, words, nikud, R=None):
    """(v7.2) order.twin_words against the pesukim nearest to this line. R (order.read_as): asked of the words that were
       read, and of those that something else was said for: that may be the twin's word (הגתית of 8:1 for השמינית of 12:1).
       'of': the places in the line. A pasuk pasted from a siddur is its own twin: its Name is asked as it is said, and an
       answer that is only the Name written out is none"""
    P = [w for w, _, _ in parse_verse(nikud)]; Q = [name_spelled(w) for w in P]
    if P != Q and len(P) == len(words): words = [w if a == b else he_letters(b) for w, a, b in zip(words, P, Q)]; nikud = ' '.join(Q)
    same = lambda ws: re.sub('(?<![א-ת])([ובכלמש]{0,2})ה(?![א-ת])', r'\1יי', ' '.join(map(he_letters, ws))).replace(' ', '').replace('יהוה', 'יי')
    s = sounds_of(nikud); T = twin_lines(words); at = list(range(len(words))); F = np.ones(len(hlp), bool)
    if not T or len(s) != len(words): return []
    if R:
        at, F = list(R['read']), R['keep'].copy()
        for i, j in R['left']:
            for m in R['more']:
                if not m['twice'] and i <= m['at'] <= j: at = sorted({*at, *range(i, j)}); F[m['f0']:m['f1']] = True
    return [{**d, 'of': [at[d['i']], at[d['j'] - 1] + 1]} for d in twin_words(hlp[F], [words[i] for i in at], [s[i] for i in at], T, HEAD_S2I, he_read)
            if at[d['j'] - 1] - at[d['i']] == d['j'] - 1 - d['i'] and same([words[i] for i in at[d['i']:d['j']]]) != same(d['w'].split())]

def other_line(hlp, words, alts):
    """order.rival_evidence, and is that other line heard? 'head': its words placed on the head, the median letter score
       (as head_median does for the written line)"""
    r = rival_evidence(hlp, words, alts, HEAD_S2I, he_read, 0)
    if r:
        W = alts[r['best']]; hw, _ = head_place(hlp, W); vals = sorted(v for i, v in hw.items() if len([c for c in he_read(W[i]) if c in HEAD_S2I and c not in 'אעהוי']) >= 2 and v is not None)
        if len(vals) >= 3: vals = vals[1:]
        r['head'] = round(vals[(len(vals) - 1) // 2], 3) if vals else None
    return r

def this_or_other(R, rival, n):
    """(v7.2) another line read whole is that line, not this one (of n words) with words left out and put in (118:3 read for 118:2:
       they share four words). The two tests are the word rule's and the pages' "it sounds like another line". And a line read
       with something beside it needs no other line; nor one that was only begun late or stopped early (the first half of 18:7
       was told that it sounds like 18:4, for that was held against the whole of it) -> (R, rival), one of the two at most"""
    if not R or not rival: return R, rival
    part = not R['more'] and len(R['left']) == 1 and (R['left'][0][0] == 0 or R['left'][0][1] == n)
    if not part and (rival['head'] or 0) >= RULE['hear'] and (rival['gain'] >= RULE['rival'] and rival['gap'] <= RULE['altFit'] or rival['gain'] >= .03 and rival['gap'] <= .05): return None, rival
    return R, None

def not_read(w):
    """(v7.2) a word that was left out: a word of place_words with nothing heard in it"""
    return {'w': w, 'cons': [], 'n': len(skeleton(w)), 'notes': [], 't0': None, 't1': None, 'skel': 0.0, 'throat': [], 'phones': [], 'ids': [], 'miss': [], 'vow': [], 'kept': 0.0, 'left': True,
            **{k: None for k in ('drop', 'swap', 'drop_ph', 'swap_ph', 'hskel', 'vskel')}}

def analyse(x: np.ndarray, words, want_emb=False, alts=None, full=None, keep=None, aux=None, nikud=None):
    """everything the page needs about one audio: where each word is, the phones heard in it, the throat letters, the vowels.
       nikud (v7.2, for a take of a pointed line): first what the singer did beside reading the line (how_read). What was
       said before it, after it or once more is taken out of every ear's frames, and the words are looked for in the
       rest; a run of words that was left out is not looked for at all. Until v6.61 every word had to be found somewhere
       and every sound had to belong to a word, so a line started again, a line read half-way or two skipped words put
       false notes on the words read well (LAB_NOTES §71). The times are then of the shortened recording: run_check puts
       them back (put_back, aux['cut'])"""
    if too_long(words): raise ValueError(LONG_LINE)   # (v7.2) here, where the work is, for every door
    t = time.time()
    lp, spf, H = run_model(x); ar_lp, ar_spf, AH = arabic_lp(x)
    if FT is not None: hlp, flp = ft_lps(x)
    else: hlp, flp = head_lp(AH), full_lp(AH)
    # (v5.7) a student's own vowel head gives his vowel slots only: each word's vskel (in the word marks' pw) stays the
    # shipped head's, as the word rule was measured (his head moved 6 of 234 marks of Faraj's, 5 to ok, 1 to not sure)
    flp_own = full_lp(AH, full) if (full is not None and FT is None) else None
    name = []
    if nikud and hlp is not None:
        try: words, name = name_said(hlp, words)
        except Exception as e: print('the Name:', e, flush=True)
    # does another line of the same text fit better than the one that was picked? (order.rival_evidence; v4.5)
    try: rival = other_line(hlp, words, alts) if hlp is not None and alts else None
    except Exception as e: print('rival:', e, flush=True); rival = None
    R = None; whole, hlp0 = words, hlp   # (the line and the recording as they came)
    if nikud and hlp is not None and not NAME_CUT.search(nikud):   # (where one letter stands for the Name the ear hears a word that is not in the line: 51 of 171 right pesukim)
        try: words, name, R = name_again(hlp, words, name, how_read(hlp, words, ar_spf), ar_spf); whole = words
        except Exception as e: print('how it was read:', e, flush=True)
    R, rival = this_or_other(R, rival, len(whole))
    if R:
        words = [whole[i] for i in R['read']]
        if R['more']:
            if aux is not None: aux['cut'] = {'more': [{'at': m['at'], 't0': round(m['f0'] * ar_spf, 3), 't1': round(m['f1'] * ar_spf, 3), **({'twice': list(m['twice'])} if m['twice'] else {})} for m in R['more']], 'phones': greedy(lp, spf)}
            K = R['keep']; stay = lambda a: None if a is None else a[K[np.arange(len(a)) * len(K) // len(a)]]
            lp, ar_lp, hlp, flp, flp_own = (stay(a) for a in (lp, ar_lp, hlp, flp, flp_own)); H = {l: stay(a) for l, a in H.items()}; AH = {l: stay(a) for l, a in AH.items() if l != 'in'}   # ('in': for the sung ear, which hears no pointed line)
    if aux is not None:   # (v6.3) this audio's frames, as they are compared with another's (like.py): the take's with the hazzan's
        aux['like'] = LK.feat(H[LK.LAYER]); aux['sound'] = LK.sound(lp, PAD)
    seq = greedy(lp, spf)
    W = place_words(lp, spf, words); ar_hits = arabic_place(ar_lp, words)
    if aux is not None and HINT is not None and FT is None and flp is not None:   # (v6.6) what the sung-vowel hint reads of this audio (sunghint.Ears.side)
        aux['hint'] = {'flp': flp, 'a9': AH.get(SG.LAYERS['a9']), 'a12': AH.get(FULL_LAYER), 'h18': H.get(SG.LAYERS['h18']), 'spf': ar_spf}
    if aux is not None: aux['in'] = AH.get('in')
    if keep is not None: keep['h12'] = AH.get(FULL_LAYER)   # (v5.7) the take's Arabic layer, for a student's enrollment
    hw, hl = head_place(hlp, words) if hlp is not None else ({}, {})
    # which letters were actually heard: every letter optional at a cost of 3 nats on the letter head (measured on
    # Rabbi Alouf: right words keep 98% of their letters, the words of another pasuk 33%, a skipped word 20-50%)
    kp = letters_kept(hlp, words, HEAD_S2I, he_read, 3.0) if hlp is not None else {}
    vs, vl = vowel_place(flp, words, FULL_S2I, he_read) if flp is not None else ({}, {})
    if flp_own is not None: vs, _ = vowel_place(flp_own, words, FULL_S2I, he_read)
    # whole-line evidence: does the audio prefer the line with a word left out, or two neighbours swapped? (order.py)
    try:
        ev_h = order_evidence(hlp, words, HEAD_S2I, he_read, 0) if hlp is not None else None
    except Exception as e:
        print('order (head):', e, flush=True); ev_h = None
    try:
        lp_ext, pw_ph = phone_line_tokens(lp, words); ev_p = order_from_tokens(lp_ext, pw_ph, None, PAD)
    except Exception as e:
        print('order (phones):', e, flush=True); ev_p = None
    # (v7.2) ... and does the word of a pasuk that is nearly this one fit better in its place?
    try: tw = twins_heard(hlp0, whole, nikud, R) if (hlp is not None and nikud) else []
    except Exception as e:
        print('twins:', e, flush=True); tw = []
    for i, w in enumerate(W):
        w['drop'] = ev_h['drop'][i] if ev_h else None; w['swap'] = (ev_h['swap'][i] if i < len(words) - 1 else None) if ev_h else None
        w['drop_ph'] = ev_p['drop'][i] if ev_p else None; w['swap_ph'] = (ev_p['swap'][i] if i < len(words) - 1 else None) if ev_p else None
        w['phones'] = heard_in(seq, w['t0'], w['t1'])
        w['ids'] = [VOCAB[p] for p in w['phones'] if p in VOCAB]
        w['hskel'] = hw.get(i)
        w['kept'] = kp.get(i, {}).get('kept'); w['miss'] = kp.get(i, {}).get('miss', [])
        if flp is not None and (FULL is not None or FT is not None):
            w['vow'] = [{'k': s['k'], 'heard': s['heard'], 'mass': s['mass'], 'p': s['p'], 't0': round(s['f0'] * ar_spf, 3), 't1': round(s['f1'] * ar_spf, 3)} for s in vs.get(i, [])]
            w['vskel'] = vl.get(i)
        for th in w['throat']:
            th.update(throat_probe(lp, spf, H, th, ar_lp, ar_spf, ar_hits.get((i, th['k'])), want_emb, AH, hl.get((i, th['k'])))); th['heard'] = heard_in(seq, th['t0'], th['t1'])
    if R and R['left']:   # (v7.2) the left-out words back in their places; the two words beside a gap are no pair to have been swapped
        at = dict(zip(R['read'], W)); W = [at[i] if i in at else not_read(w) for i, w in enumerate(whole)]
        for i, _ in R['left']:
            if i: W[i - 1]['swap'] = W[i - 1]['swap_ph'] = None
        for i, j in said_instead(hlp0, whole, R, HEAD_S2I, he_read):
            for w in W[i:j]: w['left'] = 'else'
    for d in tw:
        for i in range(*d['of']): W[i]['twin'] = {k: d[k] for k in ('w', 'at', 'gain', 'of')}
    name = [i for i in name if not W[i].get('left')]
    for i in name: W[i]['vow'] = []   # (its vowels are not the ones that are written: no notes)
    return {**({'left': [list(r) for r in R['left']]} if R and R['left'] else {}), **({'name': name} if name else {}), 'dur': round(x.shape[0] / SR, 3), 'snr': snr_of(x), 'spf': round(spf, 5), 'words': W, 'phones': seq, 'gap': ev_h['gap'] if ev_h else None, 'gap_ph': ev_p['gap'] if ev_p else None,
            'rival': ({'gain': rival['gain'], 'n': rival['n'], 'head': rival.get('head'), 'line': ' '.join(alts[rival['best']])} if rival else None), 'ms': int((time.time() - t) * 1000)}, lp, spf

# A combined "this word was not sung" score: logistic on the word's reference-free signals (skel, letter head, vowel
# head, consonant count, letters kept), fitted on Rabbi Alouf's held-out pesukim tampered the way a student errs
# (space_test/words_study3.py + words_rule.py). On clean reading, pw >= .9 flags 0.9% of right words and catches 92-100%
# of skipped words, 50-59% of swapped ones. On the archive's accompanied takes it misfires often (the heads hear
# little there), so the page uses it only where the line is clean (its median letter-head score >= .7) — and the
# hazzan "fit" stays in the hand rule, because a model fitted with the hazzan being the same voice over-trusts it.
WORD_MODEL = {'w': [-2.66, 0.0, -1.43, -3.36, 0.24, -2.65], 'b': 7.21}   # skel, (fit: unused), hskel, vskel, n/6, kept
def word_pw(w, fit=None):
    x = [w.get('skel') or 0.0, 0.0, w.get('hskel') or 0.0, w.get('vskel') or 0.0, min(w.get('n', 0), 6) / 6, w.get('kept') if w.get('kept') is not None else 1.0]
    z = sum(a * b for a, b in zip(WORD_MODEL['w'], x)) + WORD_MODEL['b']
    return round(1.0 / (1.0 + np.exp(-z)), 3)

def fit_against(lp, spf, ref_words, read=None):
    """the hazzan's phones per word, force-aligned onto the take -> fit per word (read, v7.2: the places of the words that
       were read, when some were left out: only these are looked for)"""
    if read is not None:
        at = dict(zip(read, fit_against(lp, spf, [ref_words[i] for i in read]))); return [at.get(i, {'fit': None}) for i in range(len(ref_words))]
    toks, own = [], []
    for i, rw in enumerate(ref_words):
        for tid in rw.get('ids', []):
            toks.append(tid); own.append(i)
    if not toks: return []
    al = ctc_align(lp, toks)
    out = []
    for i, rw in enumerate(ref_words):
        L = [al[j] for j in range(len(toks)) if own[j] == i and al[j]['f0'] >= 0]
        if not L:
            out.append({'fit': None}); continue
        sc = [a['score'] for a in L]
        out.append({'fit': round(float(np.mean(sc)), 3), 'min': round(float(min(sc)), 3),
                    't0': round(L[0]['f0'] * spf, 3), 't1': round(L[-1]['f1'] * spf, 3), 'n': len(L)})
    return out

# ---------------------------------------------------------------- one letter (the letter checker, /letter)
import letters as LT
AR_I2T = {v: k for k, v in AR_V.items()}
AR_LOOK_IDS = {g: [AR_V[c] for c in cs if c in AR_V] for g, cs in LT.AR_LOOK.items()}
AR_LOOK_IDS = {g: ids for g, ids in AR_LOOK_IDS.items() if ids}
PH_IDS = {p: VOCAB[p] for p in LT.PH if p in VOCAB}

def trim_silence(x, pad=0.15, floor_db=-35.0):
    """the take without its leading and trailing silence (20 ms energy frames; the louder of a fixed floor and 5% of
       the peak decides); -> (x, start_s, energy_on_s): the cut, where it began in the original, and where the energy
       starts inside the cut (the pad, unless the take began mid-sound)"""
    n = int(SR * 0.02)
    if x.shape[0] < 2 * n: return x, 0.0, 0.0
    fr = x[: (x.shape[0] // n) * n].reshape(-1, n)
    rms = np.sqrt((fr ** 2).mean(1) + 1e-12)
    peak = rms.max()
    if peak <= 0: return x, 0.0, 0.0
    thr = max(peak * 10 ** (floor_db / 20), peak * 0.05)
    on = np.nonzero(rms >= thr)[0]
    if not len(on): return x, 0.0, 0.0
    a = max(0, int(on[0] * n - pad * SR)); b = min(x.shape[0], int((on[-1] + 1) * n + pad * SR))
    return x[a:b], round(a / SR, 3), round((on[0] * n - a) / SR, 3)

def ar_greedy(lp, spf):
    ids = lp.argmax(-1); seq, prev = [], -1
    for t, i in enumerate(ids.tolist()):
        if i != prev and i != AR_PAD:
            tok = AR_I2T.get(i, '?')
            if tok not in ('|', ' ', '<s>', '</s>', '<unk>'): seq.append({'p': tok, 't': round(t * spf, 3), 'c': round(float(np.exp(lp[t, i])), 3)})
        prev = i
    return seq

def letter_probe(x: np.ndarray, c: str = None):
    """one short take that opens with a letter: the ears' readings of its opening consonant (letters.py decides the
       window; the verdict is letters.verdict). c: the letter the student was asked for (ע/ח/א add the throat probe)."""
    t = time.time()
    x, cut, energy_on = trim_silence(x)
    dur = x.shape[0] / SR
    if dur < 0.15: return {'dur': round(dur, 3), 'no_speech': True, 'ms': int((time.time() - t) * 1000)}
    lp, spf, H = run_model(x); seq = greedy(lp, spf)
    ar_lp, ar_spf, AH = arabic_lp(x); ar_seq = ar_greedy(ar_lp, ar_spf)
    hlp = head_lp(AH) if FT is None else ft_lps(x)[0]
    win = LT.onset_window(seq, dur, ar_seq, energy_on)
    out = {'dur': round(dur, 3), 'cut': cut, 'energy_on': energy_on, 'phones': seq[:12], 'arabic': ar_seq[:8], 'ms': 0}
    if win is None or not seq:
        out['no_speech'] = True; out['ms'] = int((time.time() - t) * 1000); return out
    t_on, t0, t1 = win
    out.update({'onset': t_on, 'win': [t0, t1]})
    out['peak'], f0, f1 = LT.peaks(lp, spf, t0, t1, PH_IDS)
    # groups of Arabic tokens: the summed probability per frame, then the max (and the sum over the window)
    g0, g1 = int(t0 / ar_spf), max(int(t0 / ar_spf) + 1, int(np.ceil(t1 / ar_spf)))
    aseg = np.exp(ar_lp[g0:g1])
    out['ar_peak'] = {g: round(float(aseg[:, ids].sum(1).max()), 3) for g, ids in AR_LOOK_IDS.items()} if len(aseg) else {}
    out['ar_mass'] = {g: round(float(aseg[:, ids].sum()), 3) for g, ids in AR_LOOK_IDS.items()} if len(aseg) else {}
    if hlp is not None:
        hseg = np.exp(hlp[g0:g1])
        out['head_mass'] = {s: round(float(hseg[:, i].sum()), 3) for s, i in HEAD_S2I.items() if 'א' <= s <= 'ת'} if len(hseg) else {}
        out['head_peak'] = {s: round(float(hseg[:, i].max()), 3) for s, i in HEAD_S2I.items() if 'א' <= s <= 'ת'} if len(hseg) else {}
    out['heard'] = [s['p'] for s in seq if t0 <= s['t'] < t1]
    if c in ('ע', 'ח', 'א'):
        cc = 'ח' if c == 'ח' else 'ע'
        alts = AR.get(cc) or []
        am = {m: float(np.exp(ar_lp[g0:g1, AR_V[m]]).sum()) for m in alts if m in AR_V} if len(aseg) else {}
        ar_hit = {'heard': max(am, key=am.get), 'mass': {m: round(v, 3) for m, v in am.items()}, 'f0': g0, 'f1': g1, 'p': None} if am else None
        head_hit = None
        if hlp is not None and len(hseg):
            pair = ('ע', 'א') if cc == 'ע' else ('ח', 'כ')
            hm = {m: float(hseg[:, HEAD_S2I[m]].sum()) for m in pair if m in HEAD_S2I}
            head_hit = {'heard': max(hm, key=hm.get), 'mass': {m: round(v, 3) for m, v in hm.items()}, 'p': round(float(max(hseg[:, HEAD_S2I[m]].max() for m in pair if m in HEAD_S2I)), 3)}
        th = throat_probe(lp, spf, H, {'c': cc, 't0': t0, 't1': t1, 'k': 0}, ar_lp, ar_spf, ar_hit, False, AH, head_hit)
        out['throat'] = {k: th.get(k) for k in ('p', 'p2', 'ar', 'ar_heard', 'ar_mass', 'head', 'votes', 'v', 'peak')}
    out['ms'] = int((time.time() - t) * 1000)
    return out

# ---------------------------------------------------------------- routes
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'index.html')

# On a Space the page (and the recording booth and its scripts) are served from the newest copy in the GitHub repo
# (refreshed at most once a minute; GitHub's own cache adds a few minutes), so they can change without rebuilding the
# Space; the files shipped in static/ are the fallback when GitHub does not answer. DK_PAGE_BASE overrides the base
# URL (empty = always the local files; locally the default).
PAGE_BASE = os.environ.get('DK_PAGE_BASE', 'https://raw.githubusercontent.com/davidsitt810-ops/dikduk-space/main/static/' if os.environ.get('SPACE_ID') else '')
_PAGES = {}
STATIC_OK = {'index.html': '<script>', 'record.html': '<script>', 'letters.html': '<script>', 'hazzan.html': '<script>', 'scripts.json': '{', 'letters.json': '{', 'embed.js': 'Dikduk'}

def static_text(name):
    """a static file by name: GitHub's copy when it answers and looks whole, else the local file"""
    assert name in STATIC_OK
    now = time.time(); P = _PAGES.setdefault(name, {'t': 0.0, 'body': None})
    if PAGE_BASE and now - P['t'] > 60:
        P['t'] = now
        try:
            r = requests.get(PAGE_BASE + name, timeout=8, headers={'Cache-Control': 'no-cache'})
            if r.ok and STATIC_OK[name] in r.text and (not name.endswith('.html') or '</script>' in r.text): P['body'] = r.text; P['ok'] = now; P['err'] = None
            else: P['err'] = f'answered {r.status_code}, not a whole {name}'
        except Exception as e:
            P['err'] = type(e).__name__; print('static from github failed:', name, e, flush=True)
    return P['body'] or open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', name), encoding='utf-8').read()

def page_body():
    return static_text('index.html')

@app.get('/', response_class=HTMLResponse)
def home():
    """the lab page itself, from the same origin so the phone's microphone works in it"""
    try:
        body = page_body()
    except Exception:
        return HTMLResponse('<p>dikduk fit-score server is running. See /health.</p>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}[hidden]{display:none!important}</style>'
            '</head><body>' + body + '</body></html>')

@app.get('/try', response_class=HTMLResponse)
def try_page():
    """the visitor page: the same lab page with the lab panels hidden (for a hazzan or a student to try the checker)"""
    return home()

@app.get('/health')
def health():
    return {'ok': True, 'version': VERSION, 'build': {'commit': COMMIT, 'commit_from': COMMIT_FROM, 'files': FILES, 'models': MODEL_REV, 'rule': RULE_HASH, 'ref_tag': REF_TAG},
            'storage': storage(), 'device': DEV, 'threads': THREADS, 'cpu_count': os.cpu_count(), 'uptime_s': int(time.time() - T_START), 'phone_model': PH_ID, 'arabic_model': AR_ID, 'vocab': len(VOCAB), 'classifiers': list(CLF),
            'jobs_taken': TAKEN[0],   # (v7.2) for the watch: a line that never gets shorter may stand still or be refilled, and only this tells
            # (v6.5.2) where the pages come from: the base, and when each page last came from it (page_from looked at index.html
            # only, so it said 'local' until someone opened /try, whatever the other pages did)
            'page_from': 'github' if any(P.get('body') for P in list(_PAGES.values())) else 'local', 'page_base': PAGE_BASE, 'pages_fetched': {n: int(P['ok']) for n, P in list(_PAGES.items()) if P.get('ok')},
            # (v7.2) ... and what the last try answered when it did not come (else as if nobody had opened it); and where the pizmonim's words come from
            'pages_failed': {n: P['err'] for n, P in list(_PAGES.items()) if P.get('err')}, 'lyrics': lyr_state(), 'jobs': {'queued': sum(1 for v in JOBS.values() if v['state'] == 'queued'), 'running': sum(1 for v in JOBS.values() if v['state'] == 'running'), 'plain': PLAIN[0], 'ref': REFN[0], 'training': training()},
            # v5.2: 'reviews' (ask a hazzan, send a hidden note) only where they are kept: on a kept disk (a GitHub mirror only
            # pushes, so after a restart /hazzan would not have them); the v5.1 embed hides both when false.
            # (v6.5.2) 'caps': what this server can do beyond v6.5.1, for the pages to test instead of the version (the live
            # 5.5 and 6.4 servers have none of these, and a version gate would have sent them what they cannot read)
            # (v6.6) 'vowel_hint': a check that asks (hint=1) gets `vowel_hint` (or `vowel_hint_off`: why not) on a sung line; (v7.0) 'him': /him says when the hazzan sings each word of a line
            'caps': ['meta_header', 'review_delete', 'hazzan_key', 'review_token_header'] + (['vowel_hint'] if HINT is not None else []) + (['him'] if EAR_TIMES else []) + (['sing'] if SEAR is not None else []),
            'letters': sorted(LT.BY_C), 'follow': True, 'reviews': DURABLE_DISK, 'sung_vowels': SUNG_VOWELS, 'sung_hint': hint_state(), 'ear_times': {'recordings': len(EAR_TIMES), 'used': EAR_USED}, 'ears': {'whisper': WH.state(), 'letter_head': HEAD is not None, 'vowel_head': FULL is not None, 'sung_ear': SEAR.tag if SEAR is not None else {'why': SEAR_WHY}, 'student': STU is not None, 'fine_tuned': FT is not None, 'classifier_v2': bool(CLF2), 'tehillim_lyrics': len(TEHILLIM_LYR), 'tehillim_audio': os.path.isdir(TEHILLIM_DIR) and len(os.listdir(TEHILLIM_DIR)) or (TEHILLIM_BASE or 0),
                     'tehillim_perakim': sorted(int(m.group(1)) for m in (re.match(r'tehillim-(\d{3})\.mp3$', f) for f in (os.listdir(TEHILLIM_DIR) if os.path.isdir(TEHILLIM_DIR) else [])) if m)}}

@app.get('/info')
def info():
    return {'phone_model': PH_ID, 'phones': list(VOCAB.keys()), 'throat': THROAT, 'alt': ALT, 'emb_layer': EMB_LAYER}

_LYR = {'t': 0, 'data': None, 'url': None, 'ok': 0, 'err': None}; _LYR_LOCK = threading.Lock()
# (v7.0) where the ear found each line in the archive's recordings, for the pages and the drill in place of the site's taps (eartimes.py). DK_EAR_TIMES=off: the site's own times, as before
EAR_TIMES = {}; EAR_USED = 0; EAR_HIM = {}
if os.environ.get('DK_EAR_TIMES', '').strip().lower() not in ('off', '0', 'no'):
    try: EAR_TIMES = EART.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ear_times.json'))
    except Exception as e: print('ear_times.json:', type(e).__name__, str(e)[:120], '- the site\'s own times are used', flush=True)
def from_site(S, urls, read, none, soon):
    """(v7.2) a file of the site into S['data'] (read(bytes): as it is kept), from the first address; from the others only while there is
       none in memory. Asked again in an hour; in five minutes when it could not be had or only an old address had it; in `soon`
       seconds while there is none (each try can wait half a minute). S['err']: what the addresses before the one in use answered"""
    bad = []
    for u in urls if none else urls[:1]:
        try: S.update({'data': read(get_capped(u, 20 << 20, 30)), 'url': u, 'ok': time.time(), 't': time.time() - (3300 if bad else 0), 'err': ' · '.join(bad) or None}); return
        except Exception as e: bad.append(f'{urllib.parse.urlsplit(u).netloc}: {type(e).__name__}: {str(e)[:120]}')
    S['err'] = ' · '.join(bad); S['t'] = time.time() - 3600 + (soon if none else 300)
# (v6.6) the site's pointed copy of the pizmonim (pznikud.py): app/nikud.json beside its lyrics.json, read when a hint is first asked for
NIKUD_URLS = [os.environ['DK_NIKUD']] if os.environ.get('DK_NIKUD') else [n for u in LYRICS_URLS for n in [re.sub(r'lyrics\.json(?=$|[?#])', 'nikud.json', u)] if n != u]
_NIK = {'t': 0, 'data': None, 'url': None, 'ok': 0, 'err': None}; _NIK_LOCK = threading.Lock()
def nik_read(b):
    L = PZ.Lines(b)
    if not len(L): raise ValueError('no pointed lines in it')
    return L
def pz_nikud():
    """the pointed lines (pznikud.Lines), refreshed once an hour; None while the file cannot be had (the last good copy is
       kept through a failed refresh, and the site is asked again in five minutes, not on every check)"""
    if (HINT is None and SEAR is None) or not NIKUD_URLS: return None
    if time.time() - _NIK['t'] > 3600:   # (v7.2: only the time: a file that was not there was asked for again on every check, against the line above)
        with _NIK_LOCK:
            if time.time() - _NIK['t'] > 3600: from_site(_NIK, NIKUD_URLS, nik_read, _NIK['data'] is None, 300)
    return _NIK['data']
def pointed(pid, W):
    """the site's pointed copy of the line that was sung -> ((the line, nikud.parse_verse of it), None), or (None, why not)"""
    if not pid: return None, 'no pizmon id came with the check'
    if parse_verse is None: return None, 'no nikud parser'
    L = pz_nikud(); data = lyrics(); s = (data.get('s') or {}).get(str(pid)) if isinstance(data, dict) else None
    nik = L.find(pid, [str(w) for w in W], (s or {}).get('l') or [], he_words) if (L is not None and s) else None
    if not nik: return None, 'no pointed copy of this line'
    from nikud import clean_verse
    pv = parse_verse(clean_verse(nik))
    return ((nik, pv), None) if len(pv) == len(W) else (None, "the pointed copy does not split into the line's words")
def hint_state():
    """for /health: the sung-vowel hint's ears, or why there are none; and the site's pointed lines as last read"""
    if HINT is None: return {'on': False, 'why': HINT_WHY}
    L = _NIK['data']
    return {'on': True, 'for': 'all' if HINT_MODE == 'all' else 'ask', 'ears': HINT.tag if SEAR is None else f'{HINT.tag}+{SEAR.tag}', 'bar': SG.BAR if SEAR is None else SG.BAR_SUNG, 'taught': {k: HINT.meta.get(k) for k in ('made', 'clips', 'vowels', 'pizmonim', 'recordings')},
            'nikud': {'url': _NIK['url'] or (NIKUD_URLS or [None])[0], 'lines': len(L) if L is not None else None, 'read': int(_NIK['ok']) or None, 'err': _NIK['err']}}

def warm_up():
    """after start: analyse Rabbi Alouf's pesukim of the perakim whose audio is here (23 first), so a visitor's first
       check does not wait a minute for the hazzan's line; cached under DK_CACHE like any reference"""
    try:
        time.sleep(5)
        for n in (23, 1, 121, 130, 150, 117, 133, 134):
            s = TEHILLIM_LYR.get(f't{n}'); f = f'tehillim-{n:03d}.mp3'
            if not s or not tehillim_file(f): continue
            ev = [tuple(map(int, x.split(','))) for x in s['t'].get(f, '').split(';') if x]; ln = s.get('ln') or []
            for i, (t, k) in enumerate(ev):
                if k < 0: continue
                t1 = ev[i + 1][0] / 10 if i + 1 < len(ev) else t / 10 + 8
                # with the line's nikud, as the pages send it: since v4.9 it is part of the cache key (v5.2: it was left out,
                # so the warm-up filled entries no page asks for)
                try: ref_line(f, t / 10, t1, he_words(s['l'][k]), nikud=(ln[k] if k < len(ln) else None) or None)
                except Exception as e: print('warm-up skip', n, k, str(e)[:80], flush=True)
            print('warm-up done: perek', n, flush=True)
    except Exception as e:
        print('warm-up stopped:', e, flush=True)
if not os.environ.get('DK_NO_WARM'): threading.Thread(target=warm_up, daemon=True).start()

TEHILLIM_LYR = {}
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lyrics_tehillim.json'), encoding='utf-8') as f:
        TEHILLIM_LYR = json.load(f).get('s', {})
    print('tehillim lyrics:', len(TEHILLIM_LYR), 'perakim', flush=True)
except Exception as e:
    print('no tehillim lyrics:', e, flush=True)
try:
    from nikud import parse_verse, name_spelled, NAME_CUT
except Exception as e:
    parse_verse = None; print('no nikud parser:', e, flush=True)

# ---------------------------------------------------------------- the student's own vowel ear (v5.7, student.py)
def pron_of(nikud, take=()):
    """a pointed line -> its words as the vowel head's training labels (letters with their vowel classes), or None. (v7.2) take: the words of
       the take these labels are for: a kamats that is right as "ah" and as "oh" ('also') is labelled as it was heard, or his "oh" would be taught to his ear as an "ah" there"""
    try:
        from nikud import clean_verse
        said = lambda i, u: next((s['heard'] for s in (take[i].get('vow') or [] if i < len(take) else []) if s['k'] == u['k'] and s['heard'] == u['also']), u['c'])
        return [''.join(said(i, u) if u.get('also') else u['c'] for u in us) for i, (_, _, us) in enumerate(parse_verse(clean_verse(nikud)))]
    except Exception:
        return None
def ar_mark():
    """(v7.2) which Arabic ear a kept take's features come from: the layer the heads read and the network's own weights just below it
       (not its revision: a new README at the model's home changes that too); None where it cannot be told: then every take fits"""
    try: return f'{FULL_LAYER}-' + hashlib.sha256(AR_MODEL.wav2vec2.encoder.layers[FULL_LAYER - 1].feed_forward.output_dense.weight.detach().float().cpu().numpy().tobytes()).hexdigest()[:12]
    except Exception as e: print('no mark of the Arabic ear:', e, flush=True); return None
def shipped_slots(h, words):
    """(v7.2) the vowels the shipped head hears in a kept take, as analyse() gives them (w['vow'])"""
    vs, _ = vowel_place(full_lp({FULL_LAYER: h}), words, FULL_S2I, he_read)
    return [[{'heard': s['heard'], 'mass': s['mass']} for s in vs.get(i, [])] for i in range(len(words))]
STU = None
try:
    import student as student_mod
    if FULL is not None and parse_verse is not None:
        from vowels import clear as vowel_clear
        STU = student_mod.Students(KEEP_DIR, LetterHead, FULL_SYM, os.environ.get('DK_FULL_HEAD') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'full_head.pt'), vowel_clear, pron_of, DURABLE_DISK, ear=ar_mark(), hear=shipped_slots)
        print('student ears: on · made from', STU.ear, '' if STU.fits(None) else '· NOT the Arabic ear of the voices kept before v7.2: those are left alone', flush=True)
except Exception as e:
    print('no student ears:', e, flush=True)
def STUDENT_OK(sid): return STU is not None and student_mod.ok_id(sid)

def student_anchor():
    """Rabbi Alouf's pesukim that anchor a student's head: student.N_ANCHOR lines of his Tehillim (seeded), their Arabic
       layer made once from this server's own audio and kept under students/_anchor -> [(npz path, pron, frames)].
       (v7.2) Each file is there whole or not at all and is named by its line and the Arabic ear, so a stop of the server loses
       one line of the work and not all of it (the list was written at the very end: 12 of 14 minutes)"""
    d = os.path.join(KEEP_DIR, 'students', '_anchor'); os.makedirs(d, exist_ok=True); idx = os.path.join(d, 'index.json')
    def frames(p):   # of a file that can be read to its end, for this server's ear (the ones made before v7.2 are named by a number); else 0
        try:
            if not STU.fits(os.path.basename(p).split('_')[0] if '_' in os.path.basename(p) else None): return 0
            with np.load(p) as z: return int(z['h12s'].shape[0]) if z['h12q'].shape[0] == z['h12s'].shape[0] else 0
        except Exception: return 0
    try:
        L = [(os.path.join(d, os.path.basename(p)), pron, T) for p, pron, T in json.load(open(idx, encoding='utf-8'))]; L = [a for a in L if frames(a[0]) == a[2]]
        if len(L) >= student_mod.N_ANCHOR * 0.9: return L
    except Exception: pass
    lines = []
    for key in sorted(TEHILLIM_LYR, key=lambda k: int(k[1:]) if k[1:].isdigit() else 0):
        s_ = TEHILLIM_LYR[key]; n = int(key[1:]) if key[1:].isdigit() else 0; f = f'tehillim-{n:03d}.mp3'
        if not n or not tehillim_file(f) or f not in (s_.get('t') or {}): continue
        ev = [tuple(map(int, e.split(','))) for e in s_['t'][f].split(';') if e]
        for i, (t, k) in enumerate(ev):
            if k < 0 or k >= len(s_.get('ln') or []) or i + 1 >= len(ev): continue
            a_, b_ = t / 10, ev[i + 1][0] / 10
            if 1.5 <= b_ - a_ <= 25: lines.append((f, k, a_, b_, s_['ln'][k]))
    random.Random(2).shuffle(lines); pick = []   # the first N_ANCHOR in that order (with a few to spare for a line too short)
    for f, k, a_, b_, nik in lines:
        if len(pick) >= student_mod.N_ANCHOR + 20: break
        pron = pron_of(nik)
        if pron: pick.append((len(pick), f, a_, b_, pron))
    got = []
    for f in sorted({p[1] for p in pick}):   # each mp3 decoded once
        x_all = None
        for j, _, a_, b_, pron in (p for p in pick if p[1] == f):
            path = os.path.join(d, f"{STU.ear}_{hashlib.sha1(f'{f}|{a_}|{b_}'.encode()).hexdigest()[:16]}.npz"); T = frames(path)
            if STU.job: STU.job['stage'] = f"Rabbi Alouf's pesukim to anchor it, {len(got)} of {len(pick)}"
            if not T:
                if x_all is None: x_all = decode_audio(open(tehillim_file(f), 'rb').read())
                x = x_all[int(a_ * SR):int(b_ * SR)]
                if x.shape[0] < SR: continue
                _, _, AH = arabic_lp(x); h = AH.get(FULL_LAYER)
                if h is None: continue
                sc = np.maximum(np.abs(h).max(1), 1e-6).astype(np.float32); T = int(h.shape[0])
                save_npz(path, h12q=np.round(h / sc[:, None] * 127).astype(np.int8), h12s=sc.astype(np.float16))
            got.append((j, path, pron, T))
    out = [g[1:] for g in sorted(got)][:student_mod.N_ANCHOR]
    if len(out) < student_mod.N_ANCHOR // 2: raise ValueError(f'only {len(out)} of Rabbi Alouf\'s pesukim to anchor the head (the Tehillim audio is not on this server?)')
    write_json(idx, out)
    return out

def resume_learning():
    """(v7.2) after a restart: the voices whose learning it broke off are learned on by themselves, one after the other, each once no
       check has come for a minute (student.RESUMES times at most for one voice)"""
    for sid in STU.broken_off():
        t = time.time()
        while sid in STU.waiting:   # (he can forget it, or start it himself, meanwhile)
            time.sleep(1)
            if training() or PLAIN[0] or REFN[0] or any(v['state'] in ('queued', 'running') for v in list(JOBS.values())): t = time.time()
            elif time.time() - t > 60:
                try: ok, why = STU.train_async(sid, student_anchor, resume=True)
                except Exception as e: ok, why = False, student_mod.brief(sid, e)   # (a voice that cannot be read: the others still go on)
                if ok or not training(): STU.waiting.discard(sid); print('a voice whose learning the restart broke off:', why, flush=True)   # (else another one was started this very second)

def _sid_err(): return JSONResponse({'err': 'a student id is 8-64 letters, digits, - or _, the first a letter or a digit (and this server needs its vowel head)'}, status_code=400)
@app.get('/student')
def student_get(id: str, request: Request):
    """how far his own vowel ear is: takes kept of the 30 needed, made or not, in use or not, what it did not learn"""
    return STU.status(id, client_of(request)) if STUDENT_OK(id) else _sid_err()
@app.post('/student/train')
def student_train(id: str):
    """make his head now (one at a time on this server; a few minutes), from his kept takes"""
    if not STUDENT_OK(id): return _sid_err()
    # (v6.5.2) not while checks wait or run beside the queue: it slowed every check 2x for minutes (audit NS-4)
    if queued() or PLAIN[0] or REFN[0]: return JSONResponse({**STU.status(id), 'started': False, 'why': 'the server is checking takes right now: try again in a minute'}, status_code=503)
    ok, why = STU.train_async(id, student_anchor)
    return JSONResponse({**STU.status(id), 'started': ok, 'why': why}, status_code=202 if ok else 409)
@app.post('/student/use')
def student_use(id: str, on: int = 1):
    """switch his own head on or off for his checks"""
    return STU.set_on(id, bool(on)) if STUDENT_OK(id) else _sid_err()
@app.post('/student/forget')
def student_forget(id: str):
    """everything kept for him, gone"""
    return {'forgotten': STU.forget(id)} if STUDENT_OK(id) else _sid_err()

@app.get('/tehillim/audio/{fname}')
def tehillim_audio(fname: str):
    tf = tehillim_file(fname)
    if tf: return FileResponse(tf, media_type='audio/mpeg')
    if tf == '' and TEHILLIM_BASE: return RedirectResponse(TEHILLIM_BASE.rstrip('/') + '/' + fname)
    return JSONResponse({'err': 'no such Tehillim file here'}, status_code=404)

def lyr_read(b):
    """lyrics.json as it is kept: with the ear's line times (v7.0), and the Tehillim beside its pizmonim"""
    J = json.loads(b)
    if not (isinstance(J, dict) and isinstance(J.get('s'), dict) and J['s']): raise ValueError('no pizmonim in it')
    global EAR_USED, EAR_HIM
    if EAR_TIMES:
        try: EAR_HIM = EART.him(J, EAR_TIMES); J, EAR_USED = EART.put(J, EAR_TIMES)
        except Exception as e: EAR_USED = 0; EAR_HIM = {}; print('the ear\'s times could not be put in:', type(e).__name__, str(e)[:120], flush=True)
    return {**J, 's': {**J['s'], **TEHILLIM_LYR}, '_th': bool(TEHILLIM_LYR)}
def lyr_state(): return {k: _LYR[k] for k in ('url', 'err')} | {'read': int(_LYR['ok']) or None, 'pizmonim': sum(not k.startswith('t') for k in (_LYR['data'] or {}).get('s', {}))}   # for /health

@app.get('/lyrics')
def lyrics():
    """the site's lyrics.json (445 pizmonim: lines, and for each recording the line start times), passed through with
       CORS so a page on another origin can read it; refreshed once an hour. (v7.0) The recordings' line times are the ear's where it has them (eartimes.py)"""
    # (v7.2) one asks the site; the others have the copy in memory meanwhile, and wait only while there is none at all
    if (_LYR['data'] is None or time.time() - _LYR['t'] > 3600) and _LYR_LOCK.acquire(blocking=_LYR['data'] is None):
        try:
            if _LYR['data'] is None or time.time() - _LYR['t'] > 3600:
                from_site(_LYR, LYRICS_URLS, lyr_read, _LYR['data'] is None or bool(_LYR['data'].get('_fallback')), 30)
                if _LYR['data'] is None and TEHILLIM_LYR: _LYR['data'] = {'v': 1, 's': {**TEHILLIM_LYR}, '_fallback': True, '_th': True}   # no pizmonim yet: the Tehillim of this server
        finally: _LYR_LOCK.release()
    return _LYR['data'] if _LYR['data'] is not None else JSONResponse({'err': 'lyrics: ' + str(_LYR['err'])}, status_code=502)

# ---- what this server is: the code, the heads and the models it runs, so every verdict can be traced to them
VERSION = 7.2   # what a singer does beside reading the line (order.read_as), and the server's faults of the read of the whole project (LAB_NOTES §71); 7.1: a whole pizmon in one recording (/sing: sing.py; LAB_NOTES §69); 7.0: the hazzan's line cut where the ear found it, not where somebody tapped (eartimes.py; LAB_NOTES §68); 6.9: the vowel hint of a sung line made with the sung ear, and shown on the site's page too (LAB_NOTES §65); 6.8: an ear taught on singing hears every line of a pizmon (sungear.py, sung_ear.pt; LAB_NOTES §64); 6.7: the hazzan's line cut where he begins it, a take cut at its edge has no "missing" word there (edges.py; §63)
HERE_DIR = os.path.dirname(os.path.abspath(__file__))

def file_sha(path, n=12):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()[:n]

def write_json(path, obj):
    """the whole file or nothing: a crash or a full disk mid-write must not leave half a JSON file that every later read
       fails on (written next to it, then renamed over it)"""
    tmp = f'{path}.{uuid.uuid4().hex[:6]}.tmp'
    # (v6.5.2) dumps, the C encoder: json.dump's Python one stops ~1000 deep, below what a page's meta can parse to
    # (jstrict, C): such a question was a 500 that left its audio behind with no JSON, counted by no cap
    try:
        with open(tmp, 'w', encoding='utf-8') as f: f.write(json.dumps(obj, ensure_ascii=False))
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def save_npz(path, **a):
    """(v7.2) as write_json; under a name of its own meanwhile (two threads can keep the same line at once)"""
    tmp = f'{path[:-4]}.{uuid.uuid4().hex[:6]}.part.npz'
    try: np.savez(tmp, **a); os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def write_wav(path, x):
    """16 kHz mono float audio -> a 16-bit wav file"""
    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())

def build_commit():
    """the GitHub commit this code came from: DK_COMMIT; else BUILD_COMMIT beside this file (the Dockerfile writes it
       from the tarball it copied the code from); else the git checkout (the Mac, Colab); else the commit feed the
       Dockerfile fetched while building (/tmp/github_main.atom, newest first: readable only when the Dockerfile makes it
       so) -> (sha, where it came from)"""
    if os.environ.get('DK_COMMIT'): return os.environ['DK_COMMIT'], 'DK_COMMIT'
    try:
        c = open(os.path.join(HERE_DIR, 'BUILD_COMMIT'), encoding='utf-8').read().strip()
        if re.fullmatch(r'[0-9a-f]{40}', c): return c, 'build'
    except Exception: pass
    try:
        r = subprocess.run(['git', '-C', HERE_DIR, 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and re.fullmatch(r'[0-9a-f]{40}', r.stdout.strip()):
            d = subprocess.run(['git', '-C', HERE_DIR, 'status', '--porcelain', '--untracked-files=no'], capture_output=True, text=True, timeout=10)
            return r.stdout.strip(), 'git, with local changes' if d.stdout.strip() else 'git'
    except Exception: pass
    try:
        m = re.search(r'Grit::Commit/([0-9a-f]{40})', open('/tmp/github_main.atom', encoding='utf-8').read())
        if m: return m.group(1), 'build feed'
    except Exception: pass
    return None, None

_FILES = {'app.py': 'app.py', 'rule.py': 'rule.py', 'order.py': 'order.py', 'vowels.py': 'vowels.py', 'nikud.py': 'nikud.py', 'shva.py': 'shva.py', 'letters.py': 'letters.py', 'words.py': 'words.py', 'like.py': 'like.py', 'wh.py': 'wh.py', 'edges.py': 'edges.py', 'sungear.py': 'sungear.py', 'eartimes.py': 'eartimes.py', 'linesync.py': 'linesync.py', 'sing.py': 'sing.py', 'ear_times.json': 'ear_times.json', 'pznikud.py': 'pznikud.py', 'sunghint.py': 'sunghint.py',
          'letter_head': os.environ.get('DK_LETTER_HEAD') or 'letter_head.pt', 'full_head': os.environ.get('DK_FULL_HEAD') or 'full_head.pt', 'throat_models.json': 'throat_models.json', 'throat_models_v2.json': 'throat_models_v2.json',
          'sung_head': os.environ.get('DK_SUNG_HEAD') or 'sung_head.pt', 'sung_ears': os.environ.get('DK_SUNG_EARS') or 'sung_ears.npz', 'sung_ear': os.environ.get('DK_SUNG_EAR') or 'sung_ear.pt'}
if FT is not None: _FILES['ft_heads'] = os.path.join(FT_PATH, 'heads.pt')
FILES = {}
for k, p in _FILES.items():
    try: FILES[k] = file_sha(p if os.path.isabs(p) else os.path.join(HERE_DIR, p))
    except Exception: FILES[k] = None
COMMIT, COMMIT_FROM = build_commit()
if not COMMIT: print('build: the commit is not known here (see build_commit); the file fingerprints in /health still say what runs', flush=True)
MODEL_REV = {'phone': getattr(MODEL.config, '_commit_hash', None), 'arabic': getattr(AR_MODEL.config, '_commit_hash', None)}
RULE_HASH = FILES['rule.py']
LINE_FROM = os.environ.get('DK_LINE_FROM', '').strip().lower() or 'both'   # (v6.7) his line is cut where he begins and ends it (line_span), not at the site's times; 'start': its beginning only; 'off': as before (the bench)
# The hazzan-line cache key: everything an analysis of his line depends on (the analysis code, the heads, the
# classifiers, the two models and the device), so a change to any of them re-analyses his lines instead of quietly
# comparing students with an older reading of the hazzan. It was a hand-typed 'v4.1' until v4.8 and never moved.
REF_TAG = hashlib.sha256(json.dumps([FILES.get(k) for k in ('app.py', 'order.py', 'vowels.py', 'nikud.py', 'shva.py', 'like.py', 'wh.py', 'edges.py', 'letter_head', 'full_head', 'throat_models.json', 'throat_models_v2.json', 'ft_heads')]
                                    + [PH_ID, AR_ID, MODEL_REV, DEV, FT_PATH if FT is not None else None, LINE_FROM]).encode()).hexdigest()[:12]
REF_DIR = os.path.join(CACHE_DIR, 'ref', REF_TAG); os.makedirs(REF_DIR, exist_ok=True)
STAMP = {'version': VERSION, 'commit': COMMIT, 'rule': RULE_HASH, 'ref_tag': REF_TAG}   # kept with every take and drill item
# (v6.5) Vowel notes on a SUNG line — a line with no nikud, where the student's vowels can only be held against the
# hazzan's own sung vowels — are OFF. Counted for the first time (LAB_NOTES §52): on words that were sung right the
# vowel ear makes 35 such notes for every 100 words (two voices and a melody; either may be the one misheard); the
# page showed 28 false ones on 677 right words and told 9 real differences in 100; and no fact at hand sorts the true
# from the false. David, Dec 10: "turn them off but we will be turning them back on, fix this, make it way better".
# The answer then has no `vowels` and says `vowels_off: 'sung'`; the pages show no vowel note and no "not checked"
# line there. A line WITH nikud (Tehillim) is as it was. DK_SUNG_VOWELS=1 turns them on again (the lab; and the day
# they can be trusted).
SUNG_VOWELS = os.environ.get('DK_SUNG_VOWELS') == '1'

def drop_old_refs():
    """the hazzan analyses made by another build are never read again: remove them (and the flat ref_*.json of before
       v4.8) — a folder only when nothing was written in it for a day, since another server on the same cache (the
       Mac's bench on the GPU, a test) can be using it right now"""
    n = 0
    try:
        for d in os.listdir(os.path.join(CACHE_DIR, 'ref')):
            if d != REF_TAG and os.path.isdir(os.path.join(CACHE_DIR, 'ref', d)) and time.time() - os.path.getmtime(os.path.join(CACHE_DIR, 'ref', d)) > 86400:
                for fn in os.listdir(os.path.join(CACHE_DIR, 'ref', d)): os.unlink(os.path.join(CACHE_DIR, 'ref', d, fn)); n += 1
                os.rmdir(os.path.join(CACHE_DIR, 'ref', d))
        for fn in os.listdir(CACHE_DIR):
            if fn.startswith('ref_') and fn.endswith('.json'): os.unlink(os.path.join(CACHE_DIR, fn)); n += 1
    except Exception as e:
        print('old hazzan analyses not removed:', e, flush=True)
    if n: print('removed', n, 'hazzan analyses made by another build', flush=True)
print('build:', COMMIT and COMMIT[:12], COMMIT_FROM, '· ref tag', REF_TAG, '· rule', RULE_HASH, flush=True)

REF_MAX = 60   # seconds of the hazzan's recording analysed at most (a line is 3-20 s; t1=0 used to mean the whole file)
# hazzan analyses kept at most (one a line). (v6.5.2) An entry is his analysis (ref_<hash>.json) and the files kept beside
# it, his frames (.like.npz, v6.3) and Whisper's (.wh_<size>.npz, v6.4): 100-200 KB a line, not the 8 KB v5.2 counted
# on for its 50000, so 10000 (1-2 GB; all of Tehillim is 2,527 pesukim). And at most DK_REF_MB in all: the caller picks
# an entry's size (a whole minute of the recording, 0.8 MB; 1.5 MB with emb), so the count alone allowed 15 GB
REF_KEEP = int(os.environ.get('DK_REF_KEEP', '10000')); REF_BYTES = int(os.environ.get('DK_REF_MB', '2000')) << 20
def ref_touch(p):
    # a hit marks the entry as used, so the trim below keeps the lines people sing (a millisecond ahead: a write in the
    # same clock tick must not tie with it)
    try: t = time.time_ns() + 1_000_000; os.utime(p, ns=(t, t))
    except OSError: pass
def ref_trim():
    """past REF_KEEP entries (or REF_BYTES) the least recently used go, down to 90% (v5.2: the key holds the raw t0/t1, so
       anyone could add an entry a call for ever; a cap that only stopped writing left the real lines uncached for good).
       (v6.5.2) ENTRIES, not files: a json and its companions (all ref_<hash>.*) count as one, as old as the newest of them
       (a hit touches the json; one being written is new), and go together, the json first, so it is never a hit without
       them. Companions with no json (a write cut short) are an entry too, and go the same way."""
    try:
        G = {}   # entry -> [bytes, newest mtime, files]
        for e in os.scandir(REF_DIR):
            if not e.name.startswith('ref_'): continue
            try: st = e.stat()
            except OSError: continue
            g = G.setdefault(e.name.split('.', 1)[0], [0, 0.0, []]); g[0] += st.st_size; g[1] = max(g[1], st.st_mtime); g[2].append(e.path)
        n, b = len(G), sum(g[0] for g in G.values())
        if n <= REF_KEEP and b <= REF_BYTES: return
        for e in sorted(G, key=lambda e: G[e][1]):
            if n <= int(REF_KEEP * 0.9) and b <= REF_BYTES * 0.9: break
            for q in sorted(G[e][2], key=lambda q: not q.endswith('.json')):
                try: os.unlink(q)
                except OSError: pass
            n -= 1; b -= G[e][0]
    except Exception as e: print('ref trim:', str(e)[:120], flush=True)

def shva_heard(lp, nikud, nw):
    """the shvas of a pointed line as heard on the phone ear (shva.probe) -> {word index (str): [slots]}, or None when
       the pointed text does not split into the same words"""
    res, n = SH.probe(lp, nikud, VOCAB, PAD)
    return {str(i): v for i, v in res.items()} if n == nw else None

def ref_key(f, t0, t1, words, want_emb=False, nikud=None):
    # (a pointed line adds the hazzan's shvas: its own cache entry, so the plain one stays valid)
    return os.path.join(REF_DIR, 'ref_' + hashlib.sha1((f'{f}|{t0}|{t1}|{" ".join(words)}|{int(want_emb)}' + (f'|{nikud}' if nikud else '')).encode()).hexdigest() + '.json')

_SND = {}   # (v6.7) the last recording or two, decoded: a new hazzan line reads its recording three or four times (where it begins, the line, its frames, Whisper), and decoding five minutes takes longer than hearing six seconds of it on a GPU
def archive_sound(f):
    """a recording, decoded. (v7.2) A file that is not sound (a web page answered in its place) is not kept: it was read again for
       ever, and that recording had no hazzan for anybody until the file was deleted by hand; now the next check asks again"""
    x = _SND.get(f)
    if x is None:
        try: x = decode_audio(fetch_archive(f))
        except ValueError as e:
            if str(e).startswith('ffmpeg:') and not tehillim_file(f):
                try: os.unlink(os.path.join(CACHE_DIR, 'mp3_' + hashlib.sha1(f.encode()).hexdigest()))
                except OSError: pass
            raise
        if x.shape[0] <= 900 * SR:   # (15 minutes: 58 MB)
            for k in list(_SND)[:-1]: _SND.pop(k, None)
            _SND[f] = x
    return x

def ref_seg(f, t0, t1):
    x = archive_sound(f)
    a = max(0.0, t0); end = min(t1, a + REF_MAX) if t1 > 0 else a + REF_MAX
    seg = x[int(a * SR):int(end * SR)]
    if seg.shape[0] < SR * 0.3:
        raise ValueError('the line is empty at those times')
    return seg

# ---- (v6.7) where the hazzan really begins a line of a pizmon (edges.py; LAB_NOTES §63)
_EV = {'data': None, 'by': {}}
def events_in(f):
    """the site's line events in recording f: [(second, line)], in order — from the lyrics at hand"""
    d = lyrics()
    if not isinstance(d, dict): return []
    if _EV['data'] is not d: _EV.update(by=ED.events(d), data=d)
    return _EV['by'].get(f, [])

def line_span(f, t0, t1, words, want_emb=False, nikud=None):
    """where his line is cut: (t0, t1), the site's times — or from where he begins it, when the two ears agree that that is
       earlier, to where he ends it, when they agree that that is before the next line's time. A time is a tap, and a tap
       comes after the sound: on about half the lines it took the beginning of his first word, and let in the next line's.
       Listened to once a line and kept beside his analysis (ref_<hash>.span.json). A pointed line (Tehillim, timed by
       its own alignment) keeps its times"""
    if LINE_FROM == 'off' or nikud or t0 <= 0 or t1 <= t0 or f in PHR_TIMES or f.startswith(('tehillim-', 'extra-')): return t0, t1
    key = ref_key(f, t0, t1, words, want_emb, nikud); p = key[:-5] + '.span.json'
    try: J = json.load(open(p, encoding='utf-8')); return float(J['a']), float(J['b'])
    except (OSError, ValueError, KeyError, TypeError): pass
    J = {'a': t0, 'b': t1}
    # not before the line before it began (its own time): a line sung twice would be found in its first singing
    floor = max([0.0, t0 - ED.BACK] + [t for t, k in events_in(f) if k >= 0 and t < t0 - .05][-1:]); end = min(t1, t0 + 16.0) + .25
    x = archive_sound(f)[int(floor * SR):int(end * SR)]
    if x.shape[0] >= SR and t0 - floor >= .1:
        lp, spf, _ = run_model(x); _, ar_spf, AH = arabic_lp(x); hlp = head_lp(AH)
        if hlp is not None:
            sk = [skeleton(w) for w in words]; lp2, per = phone_line_tokens(lp, words); hp2, hper, space = line_tokens(hlp, words, HEAD_S2I, he_read)
            ears = [dict(lp=lp2, best=np.maximum(lp.max(1), lp2.max(1)), per_word=per, letters=[[k for k, _, _ in s] for s in sk], blank=PAD, spf=spf),
                    dict(lp=hp2, best=np.maximum(hlp.max(1), hp2.max(1)), per_word=hper, letters=[[k for k, c in enumerate(he_read(w)) if c in HEAD_S2I] for w in words], blank=0, spf=ar_spf, space=space)]
            C = ED.span(ears, x, SR, t0 - floor, min(t1, t0 + 16.0) - floor); at = lambda v: round(floor + v, 2)
            J = {k: at(v) if k in ('a', 'b', 'on', 'last') else v for k, v in C.items()}
            if J['a'] >= t0 - .005: J['a'] = t0
            if J['b'] >= t1 - .005 or t1 > t0 + 16.0 or LINE_FROM == 'start': J['b'] = t1   # (a line longer than what was listened to: its end was not heard)
    if room_ok(REF_DIR):
        try: os.makedirs(os.path.dirname(key), exist_ok=True); write_json(p, J)
        except Exception as e: print("where the hazzan's line begins not kept:", str(e)[:120], flush=True)
    return J['a'], J['b']

def save_like(key, aux):
    """(v6.3) the hazzan's frames next to his analysis (ref_<hash>.like.npz, about 100 KB a line), for like.against:
       the whole file or nothing"""
    save_npz(key[:-5] + '.like.npz', a=aux['like'], nb=aux['sound'])

def ref_like(f, t0, t1, words, want_emb=False, nikud=None):
    """the hazzan's frames and their sound (like.feat, like.sound) — made now if his line's analysis is there without
       them (a failed write; an analysis that another server on the same cache made), or if they cannot be read (v7.2: a file
       cut short, by a power cut, was never made again, and his line was judged with an ear less for everybody)"""
    key = ref_key(f, t0, t1, words, want_emb, nikud); p = key[:-5] + '.like.npz'
    if os.path.exists(p):
        try:
            with np.load(p) as z: return z['a'], z['nb']
        except Exception: pass
    lp, _, H = run_model(ref_seg(f, *line_span(f, t0, t1, words, want_emb, nikud))); L = {'like': LK.feat(H[LK.LAYER]), 'sound': LK.sound(lp, PAD)}
    # (v6.5.2) kept only beside its analysis and with room to spare: never a companion with no json (ref_trim)
    if os.path.exists(key) and room_ok(REF_DIR):
        try: save_like(key, L)
        except Exception as e: print('the hazzan\'s frames not kept:', str(e)[:120], flush=True)
    return L['like'], L['sound']

def ref_wh(E, f, t0, t1, words, want_emb=False, nikud=None):
    """(v6.4) the hazzan's line as Whisper heard it (wh.Ear.heard: its frames, his words' log-probabilities with the sound
       and without) — kept beside his analysis (ref_<hash>.wh_<size>.npz, about 100 KB a line); None when his line is
       longer than Whisper's window"""
    key = ref_key(f, t0, t1, words, want_emb, nikud); p = f'{key[:-5]}.wh_{E.size}.npz'; num = lambda a: [None if np.isnan(v) else float(v) for v in a]
    if os.path.exists(p):
        try:
            with np.load(p) as z: return {'feat': z['feat'], 'lp': num(z['lp']), 'lp0': num(z['lp0']), 'size': E.size}
        except Exception: pass   # (v7.2) as ref_like: made again
    h = E.hear(ref_seg(f, *line_span(f, t0, t1, words, want_emb, nikud)), whisper_words(words))
    if h is None: return None
    if not (os.path.exists(key) and room_ok(REF_DIR)): return h   # (v6.5.2) as ref_like: only beside its analysis
    arr = lambda v: np.array([np.nan if a is None else a for a in v], dtype=np.float32)
    try: save_npz(p, feat=h['feat'], lp=arr(h['lp']), lp0=arr(h['lp0']))
    except Exception as e: print('the hazzan\'s line as Whisper heard it not kept:', str(e)[:120], flush=True)
    return h

# ---- (v6.8) the sung ear's facts (sungear.py)
def ref_se(f, t0, t1, words, want_emb, nik, y, units):
    """the hazzan's own line as the sung ear hears it (sungear.facts) — kept beside his analysis (ref_<hash>.se_<tag>.json; the tag is
       the ear, its code and the pointed line)"""
    key = ref_key(f, t0, t1, words, want_emb, None); tag = hashlib.sha1('|'.join([SEAR.tag, str(FILES['sungear.py']), nik]).encode()).hexdigest()[:10]; p = f'{key[:-5]}.se_{tag}.json'
    try: return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError): pass
    h = arabic_in(ref_seg(f, *line_span(f, t0, t1, words, want_emb, None)))
    with LOCK: lp = SEAR.hear(h)
    F = SE.facts(lp, y, units)
    if os.path.exists(key) and room_ok(REF_DIR):   # as ref_like: only beside its analysis, with room to spare
        try: write_json(p, F)
        except Exception as e: print("the hazzan's line for the sung ear not kept:", str(e)[:120], flush=True)
    return F
# somebody who is only practicing says "Hashem" for the Name. Tried on 30 lines that hold it (§64): sung "Adonai", the line fits worse the other way, by 10 nats
# or more on 28 of 30; with the word "hashem" of another singer in its place it fits better by 6 to 29, and the word stands at -3 a unit or better on 27 of 30; with
# the Name cut out the shorter word fits better too, but it does not stand there (-3.6 to -11): then the line is asked as it is written, and the word is missing
HASHEM_NATS = 3.0; HASHEM_LR = -3.2
def sung_facts(h, W, ref, t0, t1, want_emb, pid, keep=None):
    """-> {'se': the sung ear's facts of each word of the take ('lr', 'need'; 'line': the whole line's score a unit), and with a hazzan the
       same of his own line ('lrh', 'needh', 'lineh')}, or {'se_off': why there are none}"""
    p, why = pointed(pid, W)
    if p is None: return {'se_off': why}
    nik, pv = p; y, units = SEAR.units(pv)
    with LOCK: lp = SEAR.hear(h)
    if keep is not None: keep['sung'] = lp   # (v6.9) for the vowel hint
    F = SE.facts(lp, y, units)
    if F is None: return {'se_off': 'the take is too short for the line'}
    # the Name: was it sung "Hashem"? Then those words are named in 'name', and words.rate_words goes by this ear alone for them
    said = []; nik2, at = PZ.hashem(nik)
    if at:
        from nikud import clean_verse
        y2, u2 = SEAR.units(parse_verse(clean_verse(nik2))); G = SE.facts(lp, y2, u2) if len(u2) == len(units) else None
        if G is not None and G['line'] * len(y2) >= F['line'] * len(y) + HASHEM_NATS and min(G['lr'][i] for i in at) >= HASHEM_LR: F, y, units, said = G, y2, u2, at
    out = {'ear': SEAR.tag, 'lr': F['lr'], 'need': F['need'], 'line': F['line'], 'wrote': SE.wrote(lp, y, units, F['at'], SEAR.letters), **({'name': said} if said else {})}
    y, units = SEAR.units(pv); R = ref_se(ref, t0, t1, W, want_emb, nik, y, units) if ref else None   # (his line: as it is written)
    if R: out.update(lrh=R['lr'], needh=R['need'], lineh=R['line'])
    return {'se': out}

# ---- (v6.6) one vowel hint on a sung line (sunghint.py)
HINT_WORDS = (3, 8); HINT_LINE_S = (3.0, 16.0); HINT_TAKE_S = (2.0, WH.MAX_S)   # the lines it was measured on (§59): 3-8 words, 3-16 s in the hazzan's recording; a take within Whisper's window
HINT_PAD = 0.25   # the hazzan's line is heard with a quarter second more on either side, as a take is recorded (and as the bench cut both)
HINT_ALL = os.environ.get('DK_HINT_ALL') in ('1', '2')   # the bench: every vowel that passed the guards in the answer, not only the hint (2: and both sides' scores, to hold against the bench's tables)

def hint_inputs(x, E, pre=None, w6=None):
    """what sunghint.Ears.side reads of an audio: the shipped vowel head's log-probs, the Arabic model's layers 9 and 12,
       the phone model's layer 18, Whisper's layer 6. pre: what analyse() kept of it (aux['hint']); w6: Whisper's layer
       from the pass that heard the take — None: run now (the hazzan's clip)"""
    if pre is None:
        _, _, H = run_model(x); _, ar_spf, AH = arabic_lp(x)
        pre = {'flp': full_lp(AH), 'a9': AH.get(SG.LAYERS['a9']), 'a12': AH.get(FULL_LAYER), 'h18': H.get(SG.LAYERS['h18']), 'spf': ar_spf}
        if SEAR is not None:
            with LOCK: pre['sung'] = SEAR.hear(AH['in'])
    if w6 is None:
        k = {}; E.encode(x, keep=k); w6 = k.get(SG.LAYERS['w6'])
    return pre, w6

def hint_seg(f, t0, t1):
    """(cut by the site's times still, as the hint was measured: not by line_span)"""
    x = archive_sound(f); a = max(0.0, t0)
    return x[int(max(0.0, a - HINT_PAD) * SR):int((min(t1, a + REF_MAX) + HINT_PAD) * SR)]

def ref_hint(E, f, t0, t1, words, want_emb, nik, pv):
    """the hazzan's side of the hint for his line under its pointed text (sunghint.Ears.side: four ears' scores for each
       vowel, and how long each is placed) — kept beside his analysis (ref_<hash>.hint_<tag>.npz, a few KB; the tag is
       the ears, the code and the pointed line). None when the pointed line cannot be laid over his clip"""
    key = ref_key(f, t0, t1, words, want_emb, None); tag = hashlib.sha1(f"{HINT.tag}|{SEAR.tag if SEAR is not None else None}|{FILES.get('sunghint.py')}|{HINT_PAD}|{nik}".encode()).hexdigest()[:10]; p = f'{key[:-5]}.hint_{tag}.npz'
    if os.path.exists(p):
        try:
            with np.load(p) as z: return {'P': z['P'], 'dur': z['dur'], 'V': [tuple(v) for v in json.loads(str(z['V']))]} if int(z['ok']) else None
        except Exception: pass   # a file cut short, or removed meanwhile (ref_trim): made again
    x = hint_seg(f, t0, t1)
    if x.shape[0] < SR * HINT_LINE_S[0]: return None
    pre, w6 = hint_inputs(x, E)
    side = HINT.side(pv, pre['flp'], pre['a9'], pre['a12'], pre['h18'], w6, pre['spf'], pre.get('sung'))
    if os.path.exists(key) and room_ok(REF_DIR):   # as ref_like: only beside its analysis, with room to spare
        try:
            if side is None: save_npz(p, ok=0)
            else: save_npz(p, ok=1, P=side['P'].astype(np.float32), dur=side['dur'].astype(np.float32), V=json.dumps(side['V']))
        except Exception as e: print("the hazzan's side of the vowel hint not kept:", str(e)[:120], flush=True)
    return side

def sung_hint(out, x, W, ref, t0, t1, want_emb, pid, aux, w6, sm):
    """-> {'vowel_hint': {...}} when the check was made (its 'hint' is the one hint, or None: nothing to say), else
       {'vowel_hint_off': why}. The hint: {'i': the word, 'k': the letter the vowel follows, 'page': the page's vowel
       class, 'haz' / 'you': what the hazzan and the take were heard to sing (A E I O U), 'fam': their families
       ('ah' | 'eh-ee' | 'oh-oo'), 'margin': how far over the bar's scale (nats)}"""
    off = lambda why: {'vowel_hint_off': why}
    if not pid: return off('no pizmon id came with the check')
    if 'ref' not in out: return off("no hazzan's line to hold the take against" + (' (his clip was set aside)' if out.get('ref_doubt') else ''))
    if not sm or sm.get('cant_hear') or sm.get('no_speech') or sm.get('line_wrong'): return off('the take was not heard well enough')
    if not (HINT_WORDS[0] <= len(W) <= HINT_WORDS[1] and HINT_LINE_S[0] <= t1 - t0 <= HINT_LINE_S[1] and HINT_TAKE_S[0] <= x.shape[0] / SR <= HINT_TAKE_S[1]):
        return off(f'a line outside those it was measured on ({HINT_WORDS[0]}-{HINT_WORDS[1]} words, {HINT_LINE_S[0]:g}-{HINT_LINE_S[1]:g} s; a take of {HINT_TAKE_S[0]:g}-{HINT_TAKE_S[1]:g} s)')
    E = WH.ready()
    if E is None or E.size != HINT.whisper or w6 is None or not aux.get('hint') or parse_verse is None: return off('an ear is missing (Whisper ' + HINT.whisper + ')')
    p, why = pointed(pid, W)
    if p is None: return off(why)
    nik, pv = p; h = aux['hint']; own = aux.get('sung')
    if SEAR is not None and own is None: return off('the sung ear did not hear the take')
    take = HINT.side(pv, h['flp'], h['a9'], h['a12'], h['h18'], w6, h['spf'], own); bar = SG.BAR if own is None else SG.BAR_SUNG
    haz = ref_hint(E, ref, t0, t1, W, want_emb, nik, pv) if take is not None else None
    if take is None or haz is None: return off('the pointed line could not be laid over the sound')
    one, found = SG.decide(take, haz, sm['marks'], bar)
    vh = {'bar': bar, 'vowels': len(take['V']), 'ears': HINT.tag if own is None else f'{HINT.tag}+{SEAR.tag}', 'hint': one}
    if one is not None:
        # the word as the page has it and the pointed word the ears were asked for (never shown as text to read: a machine pointed it)
        vh['hint'] = {**{k: v for k, v in one.items() if k != 'over'}, 'word': str(W[one['i']]), 'pointed': pv[one['i']][0]}
    if HINT_ALL: vh['all'] = found; vh['nik'] = nik
    if os.environ.get('DK_HINT_ALL') == '2': vh['sides'] = {n: {'P': np.round(np.asarray(sd['P'], dtype=np.float64), 4).tolist(), 'dur': np.round(np.asarray(sd['dur'], dtype=np.float64), 4).tolist(), 'V': [list(v) for v in sd['V']]} for n, sd in (('take', take), ('haz', haz))}
    return {'vowel_hint': vh}

def ref_line(f: str, t0: float, t1: float, words, want_emb=False, nikud=None):
    key = ref_key(f, t0, t1, words, want_emb, nikud)
    if os.path.exists(key):
        try: J = json.load(open(key, encoding='utf-8')); ref_touch(key); return J   # (v5.2: a hit marks it used)
        except (OSError, ValueError): pass   # (v6.5.2) removed meanwhile (ref_trim): analysed again below
    a, b = line_span(f, t0, t1, words, want_emb, nikud); seg = ref_seg(f, a, b); aux = {}
    res, lp, spf = analyse(seg, words, want_emb, aux=aux)
    res['f'] = f; res['t0'] = t0; res['t1'] = t1; res['from'] = a; res['till'] = b   # (v6.7) where his line was cut; the words' times count from 'from' (edges.page_ref gives them to a page from t0)
    if nikud:
        try: res['shva'] = shva_heard(lp, nikud, len(words))
        except Exception as e: res['shva_err'] = str(e)[:200]
    # the hazzan against himself: the ceiling each word can reach
    self_fit = fit_against(lp, spf, res['words'])
    for w, s in zip(res['words'], self_fit): w['selffit'] = s.get('fit')
    os.makedirs(os.path.dirname(key), exist_ok=True)   # another server on the same cache may have removed it (drop_old_refs)
    if room_ok(REF_DIR):   # v5.2: kept only with room to spare, and at most REF_KEEP entries, the least used go first
        try: save_like(key, aux)
        except Exception as e: print('the hazzan\'s frames not kept:', e, flush=True)   # (ref_like makes them again)
        write_json(key, res); ref_trim()
    return res

@app.get('/ref')
async def ref(f: str, words: str, t0: float = 0, t1: float = 0, emb: int = 0, nikud: str = None, key: str = None):
    W = he_words(words)
    if not W:
        return JSONResponse({'err': 'no words'}, status_code=400)
    if too_long(W, nikud): return JSONResponse({'err': LONG_LINE}, status_code=400)
    if no_time(t0, t1): return no_time(t0, t1)
    if emb and not key_ok(key): return need_key(key)   # v5.2: no page asks for it, and its cache entry is 12x the size
    k = ref_key(f, t0, t1, W, bool(emb), nikud or None)
    if os.path.exists(k):   # already analysed: a file read, never refused as busy
        try: J = json.load(open(k, encoding='utf-8')); ref_touch(k); return ED.page_ref(J)
        except Exception: pass   # half-written or removed meanwhile: analysed below
    # v5.2: an uncached one runs the models; it is the pages' best-effort prefetch (a check analyses its line itself), so it
    # has its own small budget and is refused past it, never queued ahead of what someone tapped
    if too_busy() or REFN[0] >= REF_CONC: return busy()
    REFN[0] += 1
    try:
        return ED.page_ref(await run_in_threadpool(since, time.time(), ref_line, f, t0, t1, W, bool(emb), nikud or None))
    except Exception as e:
        return JSONResponse({'err': str(e)[:300]}, status_code=502)
    finally: REFN[0] -= 1

@app.get('/him')
def him(f: str, t0: float, words: str = ''):
    """(v7.0) when the hazzan sings each word of the line that begins at t0 (seconds) in recording f: seconds from t0, null for a word that was not heard — as the ear that found the line heard it (eartimes.py); None where the line's time
       is the site's own. words: the line, to be sure that it is the one that is meant. No model is run"""
    lyrics(); w = EAR_HIM.get((f, round(10 * t0))) if 0 <= t0 < 1e5 else None
    return {'him': [None if x is None else round(x / 10 - t0, 1) for x in w] if w and len(words.split()) in (0, len(w)) else None}

DRILL_DIR = os.path.join(KEEP_DIR, 'drill'); os.makedirs(DRILL_DIR, exist_ok=True)   # beside the booth's takes (/data when the Space has it)

@app.get('/drill')
def drill_list(key: str = None):
    """the drill recordings kept on this server (features + David's label), newest last — with the key"""
    d = need_key(key)
    if d: return d
    items = []
    for fn in sorted(f for f in os.listdir(DRILL_DIR) if f.endswith('.json')):
        try:
            d = json.load(open(os.path.join(DRILL_DIR, fn), encoding='utf-8'))
            items.append({'id': fn[:-5], 'word': d['word'], 'style': d['style'], 'c': d['c'], 'v': d.get('v'), 'p': d.get('p'), 'ar_heard': d.get('ar_heard'), 't': d['t']})
        except Exception: pass
    return {'n': len(items), 'items': items}

@app.get('/drill/export')
def drill_export(key: str = None):
    """everything, features included (for training the next classifier) — with the key"""
    d = need_key(key)
    if d: return d
    return [json.load(open(os.path.join(DRILL_DIR, fn), encoding='utf-8')) for fn in sorted(os.listdir(DRILL_DIR)) if fn.endswith('.json')]

# ---- jobs: a check can take longer than the reverse proxy in front of a Space allows one request (the first check of
# a line analyses the hazzan's line too; on 2 vCPUs that is 30–60 s). With job=1 the check is queued, the request
# returns at once with a job id, and the page polls /job/<id> every second or two until the result is there. One
# worker thread runs the queue, so two visitors never run the models at the same time (which would slow both).
# (v6.5.2) the pages' checks first, then the booth's gradings, each in the order they came: 20 anonymous /submit made the
# next page check wait 31 s behind them (up to GRADE_MAX, tens of minutes)
JOBS = {}; JOB_Q = queue.PriorityQueue(); JOB_LOCK = threading.Lock(); TAKEN = [0]   # (v7.2) TAKEN: how many the worker has taken up since the start (/health jobs_taken)
JOB_MAX = int(os.environ.get('DK_JOB_MAX', '40'))   # checks waiting at most: one visitor (or a script) cannot queue the server for hours
# v5.2: the checks without job=1 (scripts, older pages), /letter, /follow and the uncached /ref analyses run in the thread
# pool, outside the queue, and wait for the same model LOCK: they count against JOB_MAX too (3 plain checks made a page
# check take 40 s while /health said queued 0). Only the event loop changes the counts, so plain list cells need no lock.
# At most DK_PLAIN_MAX of the plain ones run at once and the rest WAIT for a turn here, on the event loop, holding no
# thread (40 of them waiting in the pool froze /health, the job polls and every other route); refusing them at once
# instead made the letters page answer "busy" while one person clicked through lines. /ref has its own budget (DK_REF_CONC).
# And at most DK_PLAIN_WAIT more wait, so plain calls from one script cannot take every place the pages' checks need.
PLAIN = [0]; PLAIN_MAX = max(1, int(os.environ.get('DK_PLAIN_MAX', '4'))); PLAIN_SEM = asyncio.Semaphore(PLAIN_MAX)
PLAIN_WAIT = max(0, int(os.environ.get('DK_PLAIN_WAIT', '8')))
REFN = [0]; REF_CONC = int(os.environ.get('DK_REF_CONC', '2'))
# (v6.5.2) a student's voice being learned (student.py, a thread of its own: 3 cores for minutes, and the Arabic model on
# Rabbi Alouf's pesukim the first time) counts too, and shows in /health; it is not started while checks wait (/student/train)
def training(): return int(bool(STU is not None and STU.job))
def busy(): return JSONResponse({'err': 'the server is busy — try again in a minute'}, status_code=503)
def too_busy(plain=False): return queued() + PLAIN[0] + REFN[0] + training() >= JOB_MAX or (plain and PLAIN[0] >= PLAIN_MAX + PLAIN_WAIT)
def gone(): return JSONResponse({'err': 'the connection was closed'}, status_code=499)
# (v6.5.2) a page's check waiting or running: plain work waits for it (60 s at most) and /follow is refused (4 plain checks
# from one sender made a page check take 44-168 s instead of 1.6: the model LOCK is not handed out in turn)
# (v7.2) not a whole pizmon (/sing), which goes on for minutes in pieces: a letter and a new hazzan line take turns with it. /follow is refused beside one as before (at_work)
def page_busy(): return any(v['state'] in ('queued', 'running') and not v.get('bg') and not v.get('sing') for v in list(JOBS.values()))
def at_work(): return any(v['state'] in ('queued', 'running') and not v.get('bg') for v in list(JOBS.values()))
# (v6.5.2) a sender's page checks waiting or running at most (one script took every JOB_MAX place: every student got "busy")
JOB_PER = int(os.environ.get('DK_JOB_PER', '4'))
def jobs_of(who): return sum(1 for v in list(JOBS.values()) if v.get('who') == who and v['state'] in ('queued', 'running') and not v.get('sing'))
def many_jobs(): return JSONResponse({'err': 'several checks from your network are being heard right now — try again in a moment'}, status_code=429)   # (v7.2: the count is by network: the fifth singer in one room was told that he had several waiting)
MAX_WORDS = 60   # (v6.5.2) a line's words at most (a check's cost grows with them: 60 took 69 s; the longest pasuk has 43)
LONG_LINE = f'a line of at most {MAX_WORDS} words ({10 * MAX_WORDS} letters)'
def too_long(W, nikud=None): return len(W) > MAX_WORDS or sum(len(he_letters(w)) for w in W) > 10 * MAX_WORDS or len(nikud or '') > 100 * MAX_WORDS   # (v7.2) words, letters and pointed text; the longest line there is has 122 letters
def no_time(*t): return None if np.isfinite(t).all() else JSONResponse({'err': 'a time that is not a number'}, status_code=400)   # (v7.2) said at the door
# (v6.5.2) uploads decoded a few at a time, waiting on the event loop and holding no thread: 48 refused uploads that were
# slow to decode made /health take 5 s and every job poll 0.5 s
DEC = asyncio.Semaphore(4)
async def decode_async(data, max_s):
    async with DEC: return await run_in_threadpool(decode_audio, data, max_s)
async def plain_run(fn, *a, request=None):
    """fn(*a) in the thread pool, counted in PLAIN from now on; at most PLAIN_MAX run at once, the others wait their turn;
       None when the caller hung up while it waited (its work is not done for nobody)"""
    PLAIN[0] += 1; t = time.time()
    try:
        # (v6.5.2) asked before the wait too: uvicorn stops reading a connection whose body came in a big piece (over 64 KB),
        # and only a read sees the caller go; the ask reads again, so the one after the wait can tell (a 220 KB take that
        # had hung up was still checked: tested with 6 such behind 4)
        if request is not None and await request.is_disconnected(): return None
        async with PLAIN_SEM:
            if request is not None and await request.is_disconnected(): return None
            while page_busy() and time.time() - t < 60:   # (v6.5.2) the pages' checks first
                await asyncio.sleep(0.25)
                if request is not None and await request.is_disconnected(): return None
            return await run_in_threadpool(since, t, fn, *a)
    finally: PLAIN[0] -= 1

GRADE_MAX = int(os.environ.get('DK_GRADE_MAX', '200'))   # booth takes waiting to be graded at most (beyond that /submit asks to try again)

def queued(bg=False):
    """jobs waiting: the visitors' checks (bg=False) or the booth's grading (bg=True), counted apart, so a backlog of
       booth takes never makes the lab page or the embed say "busy" (and the other way round)"""
    return sum(1 for v in list(JOBS.values()) if v['state'] == 'queued' and bool(v.get('bg')) == bg)

# The largest upload each route reads (bytes): a phone take of a line is well under 1 MB, a booth perek (8 min) under
# 20 MB. Bigger is refused before it is read into memory.
MAX_BODY = {'check': 20 << 20, 'letter': 5 << 20, 'submit': 40 << 20}

async def read_body(request, cap):
    """the request's body, or None when it is larger than cap (read in pieces, so a huge upload is cut off early)"""
    n = request.headers.get('content-length')
    if n and n.isdigit() and int(n) > cap: return None
    buf = bytearray()
    async for chunk in request.stream():
        buf += chunk
        if len(buf) > cap: return None
    return bytes(buf)

@app.exception_handler(ClientDisconnect)
async def upload_cut(request, e):
    """(v7.2) the sender went away in the middle of his upload: one line in the log"""
    print('an upload broke off:', request.method, request.url.path, flush=True); return gone()

def too_big(cap): return JSONResponse({'err': f'the recording is too large (at most {cap >> 20} MB)'}, status_code=413)

def new_job(fn, bg=False, who=None):
    jid = uuid.uuid4().hex[:12]
    with JOB_LOCK:
        JOBS[jid] = {'state': 'queued', 'stage': 'waiting for the server', 't': time.time(), 'bg': bg, 'who': who}   # who: the sender (memory only)
    JOB_Q.put((int(bool(bg)), time.time(), jid, fn))
    return jid

class More:
    """(v7.1) what a long job gives back when a piece of it is done: what can be shown so far, and the rest of it (a function like the job's own)"""
    def __init__(self, part, rest): self.part = part; self.rest = rest

def job_worker():
    WORKER[0] = threading.get_ident()
    while True:
        _, _, jid, fn = JOB_Q.get(); TAKEN[0] += 1
        J = JOBS.get(jid)
        if J is None: continue
        if J.get('stop'): J['state'] = 'error'; J['err'] = 'a newer recording took its place'; J['t'] = time.time(); J.pop('part', None); continue   # (v7.1)
        J.pop('q', None)
        if J['state'] != 'running': J['state'] = 'running'; J['stage'] = 'starting'   # (a long job's next piece: it is running already)
        try:
            r = fn(lambda s: J.__setitem__('stage', s))
            if isinstance(r, More): J['part'] = r.part; J['q'] = time.time(); JOB_Q.put((int(bool(J.get('bg'))), J['q'], jid, r.rest)); continue   # (v7.1) its next piece waits behind the checks that came meanwhile; it is 'running' until its last. (v7.2) 'q': since when that piece waits (ahead)
            J['result'] = r; J['state'] = 'done'; J.pop('part', None)
        except Exception as e:
            J['err'] = str(e)[:300]; J['state'] = 'error'
        J['t'] = time.time()
        with JOB_LOCK:   # results are kept a quarter of an hour
            for k in [k for k, v in JOBS.items() if v['state'] in ('done', 'error') and time.time() - v['t'] > 900]: JOBS.pop(k, None)
threading.Thread(target=job_worker, daemon=True).start()

def ahead(jid):
    """(v7.2) how many jobs come before this one: the one being heard now, and those waiting that come first (the pages' checks before
       the booth's gradings, each in the order they came); 0 once it is heard itself. It was everybody who waited, also those who came later"""
    J = JOBS.get(jid)
    if J is None or J['state'] != 'queued': return 0
    me = (bool(J.get('bg')), J['t'])   # (a whole pizmon between two of its pieces, 'q', is not being heard: it comes first only when that piece was there first)
    first = lambda v: v['state'] == 'running' and 'q' not in v or v['state'] in ('queued', 'running') and not v.get('stop') and (bool(v.get('bg')), v.get('q', v['t'])) < me
    return sum(1 for k, v in list(JOBS.items()) if k != jid and first(v))

@app.get('/job/{jid}')
def job_status(jid: str):
    J = JOBS.get(jid)
    if J is None:
        return JSONResponse({'err': 'no such job (the server may have restarted); check again', 'state': 'gone'}, status_code=404)
    n = ahead(jid); out = {'state': J['state'], 'stage': J.get('stage'), 'queued': n, 'ahead': n}   # queued: the pages of before v7.2 read it ("N ahead of you", "N in the queue": one is heard at a time, so both are true)
    if J['state'] == 'done': out['result'] = J['result']
    elif J.get('part') is not None: out['part'] = J['part']   # (v7.1) a long job, as far as it is
    if J['state'] == 'error': out['err'] = J.get('err')
    return out

@app.post('/check')
async def check(request: Request, words: str = Query(...), ref: str = None, t0: float = 0, t1: float = 0, emb: int = 0, drill: str = None, nikud: str = None, job: int = 0, pid: str = None, alts: str = None, key: str = None, vc: str = None, student: str = None, enroll: int = 0, hint: int = 0):
    W = he_words(words)
    VC = voice_card(vc)
    # a drill take is kept for training: only with the key, so nobody else can add to (or poison) the training data
    drill_err = None
    if drill in ('throat', 'plain') and not key_ok(key):
        drill, drill_err = None, 'not saved: the throat drill needs the key (open the lab page once as /?key=… with the Space secret DK_KEY)'
    ALT = [he_words(a) for a in alts.split('|') if he_words(a) and he_words(a) != W][:60] if alts else pid   # a list of lines (60 at most, as other_lines), or the text's id (its lines are looked up in the worker, off the event loop)
    if not W:
        return JSONResponse({'err': 'no words'}, status_code=400)
    if too_long(W, nikud): return JSONResponse({'err': LONG_LINE}, status_code=400)
    if no_time(t0, t1): return no_time(t0, t1)
    if emb and not key_ok(key): emb = 0   # (v6.5.2) as /ref: no page asks for it, and it doubles the hazzan's cache entry
    who = client_of(request)
    if job and jobs_of(who) >= JOB_PER: return many_jobs()
    if too_busy(not job): return busy()   # v5.2: both paths (the plain one was not counted)
    data = await read_body(request, MAX_BODY['check'])
    if data is None: return too_big(MAX_BODY['check'])
    if len(data) < 1000:
        return JSONResponse({'err': 'no audio'}, status_code=400)
    try:
        x = await decode_async(data, 41)
    except Exception as e:
        return JSONResponse({'err': 'decode: ' + str(e)[:200]}, status_code=400)
    if x.shape[0] < SR * 0.5:
        return JSONResponse({'err': 'too short'}, status_code=400)
    if x.shape[0] > SR * 40:
        x = x[:SR * 40].copy()
    def work(progress):
        out = run_check(x, W, ref, t0, t1, emb, drill, nikud, progress, ALT, VC, student if student and STUDENT_OK(student) else None, (who or True) if enroll else False, pid=pid, hint=bool(hint))
        if drill_err: out['drill_err'] = drill_err
        return out
    if await request.is_disconnected(): return gone()   # (v7.2) nobody is there to be told the job's number
    if too_busy(not job):   # again: others were let in while this one was read and decoded (no await between here and new_job / PLAIN)
        return busy()
    if job:
        if jobs_of(who) >= JOB_PER: return many_jobs()
        return JSONResponse({'job': new_job(work, who=who)}, status_code=202)
    # the plain path (scripts, older pages): the same work in a thread, so /health and the polls keep answering
    return await plain_run(work, lambda s: None, request=request) or gone()

# ---- (v7.1) the whole pizmon in one recording (sing.py; LAB_NOTES §69)
SING_MAX = int(os.environ.get('DK_SING_MAX', '480')); SING_JOBS = 3 if DEV == 'cpu' else 6   # seconds of singing at most; whole pizmonim in work or waiting at most (each takes the server for a minute or more, in pieces; a graphics chip a third of that)
def sing_text(pid):
    """the pizmon's lines as they are checked -> [(its words, its units for the sung ear, each word's place in them)]; no units for a line with no pointed copy: it cannot be followed"""
    s = (lyrics().get('s') or {}).get(str(pid)); out = []
    for t in (s or {}).get('l') or []:
        W = he_words(t); p, _ = pointed(pid, W) if W else (None, None); out.append((W, *(SEAR.units(p[1]) if p else ([], []))))
    return out

def sing_work(x, pid, ref):
    """the job, in pieces: the recording is heard, about a minute of it a piece; it is laid over the pizmon's words; then each line that was found is checked, one a piece"""
    win = LS.windows(x.shape[0], SR); n = len(win); got = []; L = []
    def listen(progress):
        if not L:
            L.extend(sing_text(pid))
            if not any(u for _, u, _ in L): raise ValueError('the words of this pizmon are not here with their vowels, so a whole recording of it cannot be followed. Check it line by line')
        for i, j, u, v in [win.pop(0) for _ in range(min(4, len(win)))]:
            progress('listening to the whole recording' + (f': {100 * len(got) // n}%' if got else '')); h = arabic_in(x[i:j])
            with LOCK: got.append(np.asarray(SEAR.hear(h))[u:v])
        return More(None, listen if win else find)
    def find(progress):
        progress('finding the lines'); lp = np.concatenate(got); P = SI.pieces(LS.track(lp, [u for _, u, _ in L], [w for _, _, w in L]), x.shape[0] / SR, [u for _, u, _ in L], [w for _, _, w in L]); P = SI.holes(lp, P, [u for _, u, _ in L], [w for _, _, w in L])
        s = lyrics()['s'][str(pid)]; at = {k: v for k, v in EART.places((s.get('t') or {}).get(ref) or '').items()} if ref else {}
        out = {'pid': str(pid), 'ref': ref, 'dur': round(x.shape[0] / SR, 1), 'lines': [SI.bare(p, L[p['k']][0]) for p in P], 'lost': SI.lost(lp, P), 'unheard': SI.unheard(P, [u for _, u, _ in L]), 'followed': sum(1 for _, u, _ in L if u), 'of': len(L), 'server': STAMP}
        todo = [i for i, p in enumerate(P) if p['kind'] == 'line']; out['todo'] = len(todo); out['done'] = 0
        def one(progress):
            if not todo: out['count'] = SI.count(out['lines']); return out
            i = todo.pop(0); p = P[i]; W = L[p['k']][0]; h = at.get(p['k']); progress(f"checking line {out['done'] + 1} of {out['todo']}")
            try:
                q = x[int(p['a'] * SR):int(p['b'] * SR)]; j = run_check(q, W, ref if h else None, h[0] if h else 0, h[1] if h else 0, False, None, None, pid=pid)
                out['lines'][i] = SI.line(j, summarize(j), p, h[0] if h and not j.get('ref_err') else None)
            except Exception as e: out['lines'][i]['err'] = f'{type(e).__name__}: {str(e)[:200]}'
            out['done'] += 1; return More(dict(out), one)
        return More(dict(out), one)
    return listen

@app.post('/sing')
async def sing(request: Request, pid: str = Query(...), ref: str = None, me: str = None):
    """(v7.1) a recording of a whole pizmon, or of as much of it as was sung -> a job: /job/<id> gives its 'part' while it goes on (the lines that were found, and those that are checked already), and at the end the same with
       'count' (sing.line, sing.lost). ref: the hazzan's recording the lines are held against and played from (none: the pizmon's main one). me: a name
       the page made up for itself: a new recording from the same page takes the place of the one before it (a class behind one address is many pages). The recording is not kept"""
    if SEAR is None: return JSONResponse({'err': 'this server cannot follow a whole pizmon: check it line by line'}, status_code=501)
    d = await run_in_threadpool(lyrics); s = (d.get('s') or {}).get(str(pid)) if isinstance(d, dict) else None
    if not isinstance(s, dict) or not s.get('l') or str(pid).startswith('t'): return JSONResponse({'err': 'no such pizmon'}, status_code=404)
    if ref not in (s.get('t') or {}): ref = s.get('b') if s.get('b') in (s.get('t') or {}) else None
    who = client_of(request); me = str(me or '')[:40]; now = lambda: [v for v in list(JOBS.values()) if v.get('sing') and v['state'] in ('queued', 'running') and not v.get('stop')]
    for v in now():
        if me and v.get('me') == me and v.get('who') == who: v['stop'] = True
    if len(now()) >= SING_JOBS or too_busy(): return busy()
    data = await read_body(request, MAX_BODY['submit'])
    if data is None: return too_big(MAX_BODY['submit'])
    if len(data) < 1000: return JSONResponse({'err': 'no audio'}, status_code=400)
    try: x = await decode_async(data, SING_MAX + 1)
    except Exception as e: return JSONResponse({'err': 'decode: ' + str(e)[:200]}, status_code=400)
    if x.shape[0] < SR * 2: return JSONResponse({'err': 'too short'}, status_code=400)
    if x.shape[0] > SR * SING_MAX: x = x[:SR * SING_MAX].copy()
    if await request.is_disconnected(): return gone()   # (as /check)
    if len(now()) >= SING_JOBS or too_busy(): return busy()   # (as /check: others were let in meanwhile)
    j = new_job(sing_work(x, str(pid), ref), who=None); JOBS[j].update(sing=True, who=who, me=me)
    return JSONResponse({'job': j}, status_code=202)

@app.get('/sing', response_class=HTMLResponse)
def sing_page():
    """(v7.1) the whole pizmon in one recording, on a page of its own: the site's checker (embed.js) opened that way. /sing?pz=313 opens a pizmon"""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Sing the whole pizmon</title>'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px);color-scheme:dark}body{margin:0;background:#2A1317;color:#F3E6CF;font:16px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}main{max-width:560px;margin:0 auto;'
            'padding:16px max(16px,env(safe-area-inset-right,0px)) 40px max(16px,env(safe-area-inset-left,0px))}h1{font-size:24px;line-height:1.2;margin:4px 0 14px}</style></head><body><main><h1>Sing the whole pizmon</h1>'
            '<div data-dikduk data-api="" data-whole="1" id="dk"></div></main><script>document.getElementById("dk").dataset.pz=new URLSearchParams(location.search).get("pz")||""</script><script src="/embed.js"></script></body></html>')

# The voice card (v5, after Kriah Listener's "voice card"): a person reads Tehillim 23:1-2 once, carefully; the vowel
# notes that reading gets against the nikud are the vowel ear mishearing THAT voice, and later checks leave those
# notes out. Only the ear's own confusions can be calibrated away — kubutz/holam (U<->O) and hiriq/tsere (I<->E), 9
# of the 12 vowel notes on Rabbi Alouf's own reading — never a real dikduk mistake such as "a" for a kamatz katan.
VC_PAIRS = {'U>O', 'O>U', 'E>I', 'I>E'}
def voice_card(vc):
    return {p for p in re.split(r'[\s,]+', str(vc or '')) if p in VC_PAIRS}

def drop_card(vn, VC):
    """vowel notes {word: [{you, ref, ...}]} without the pairs the voice card names -> (kept, how many dropped)"""
    if not VC or not vn: return vn, 0
    out, n = {}, 0
    for i, ds in vn.items():
        keep = [d for d in ds if f"{d['ref']}>{d['you']}" not in VC]; n += len(ds) - len(keep)
        if keep: out[i] = keep
    return out, n

def run_check(x, W, ref, t0, t1, emb, drill, nikud, progress=lambda s: None, alts=None, VC=None, student=None, enroll=False, pid=None, hint=False):
    if pid is None and isinstance(alts, str): pid = alts   # (callers of before v6.6 pass the text's id as alts)
    # (v7.2) a pointed line that is nobody's text here ("Any line": nikud, no pid, no ref) is read as a pizmon's is: the Name written יי, and the
    # kamats katan a siddur does not tell from the other one (pznikud.any_line). For the vowel notes, the shva notes and "Learn my voice" alike
    if nikud and not pid and not ref: nikud = PZ.any_line(nikud)
    if isinstance(alts, str): alts = other_lines(alts, W)   # the text's id -> its other lines (may fetch the site's lyrics: not on the event loop)
    W = read_by_nikud(W, nikud)   # (v6.0) the Name pointed for "Elohim" is listened for as it is said
    progress('listening to your take')
    # (v5.7) a student with a head of his own is heard with it (the hazzan keeps the shipped one); while he enrolls,
    # the take's Arabic layer is kept aside, to be saved if the take turns out clear and every word right
    mine = STU.head(student) if (STU and student) else None
    keep = {} if (STU and student and enroll and mine is None) else None
    aux = {}
    # (v6.6) the one vowel hint of a sung line, when the check asks for it (or DK_SUNG_HINT=all): sung_hint, at the end
    want_hint = HINT is not None and (hint or HINT_MODE == 'all') and bool(ref) and not nikud; wk = {} if want_hint else None
    take, lp, spf = analyse(x, W, bool(emb) or bool(drill), alts, full=mine, keep=keep, aux=aux, nikud=None if drill else nikud)
    take['edge'] = ED.take_edges(x, SR)   # (v6.7) does the recording begin or end in the middle of the singing? (words.edge_guard)
    read = [i for i, w in enumerate(take['words']) if not w.get('left')] if take.get('left') else None   # (v7.2) the words that were read, when some were left out
    name = take.get('name') or []   # (v7.2) the Name said "Hashem" (name_said): the hazzan says it as it is written, so there he is no measure for it
    out = {'words': W, 'take': take, 'server': STAMP}
    for w in take['words']: w['pw'] = word_pw(w, None)
    if drill in ('throat', 'plain'):
        # a drill recording: one word, said from the throat or plain; kept with its features for the next classifier,
        # and with its audio (16 kHz wav), so the next model can listen to it again instead of reusing today's features
        wav = f"{int(time.time())}_{uuid.uuid4().hex[:6]}.wav"
        try: write_wav(os.path.join(DRILL_DIR, wav), x)
        except Exception as e: wav = None; print('drill audio not kept:', e, flush=True)
        for w in take['words']:
            for th in w['throat']:
                rec = {'t': int(time.time()), 'word': w['w'], 'k': th['k'], 'c': th['c'], 'style': drill, 'v': th.get('v'), 'p': th.get('p'),
                       'ar_heard': th.get('ar_heard'), 'ar': th.get('ar'), 'peak': th.get('peak'), 'feat': th.get('feat'), 'win': [th['t0'], th['t1']], 'audio': wav, 'server': STAMP}
                fn = f"{rec['t']}_{abs(hash((w['w'], th['k'], drill))) % 100000}.json"
                write_json(os.path.join(DRILL_DIR, fn), rec)
                th.pop('feat', None)
        out['drill_saved'] = sum(1 for f in os.listdir(DRILL_DIR) if f.endswith('.json'))
    if ref:
        try:
            progress("listening to the hazzan's line")
            R = ref_line(ref, t0, t1, W, bool(emb), nikud or None)
            out['ref'] = ED.page_ref(R)
            out['fit'] = fit_against(lp, spf, R['words'], [i for i in (read or range(len(W))) if i not in name] if name else read)
            rnb = None
            try:
                # (v6.3) ... and against his sound itself, frame by frame: nothing written down in between (like.py)
                ra, rnb = ref_like(ref, t0, t1, W, bool(emb), nikud or None)
                out['like'] = [{'like': None} if i in name else v for i, v in enumerate(LK.against(aux['like'], ra, rnb, spf, R['spf'], R['words']))]
            except Exception as e:
                out['like_err'] = str(e)[:200]
            E = WH.ready() if not nikud else None
            if E is not None:
                # (v6.4) a SUNG line (no nikud) is heard by a fourth ear: Whisper's opinion of each word given the sound,
                # in the take and in the hazzan's own line, and its frames against his (wh.py; words.py's 'sungw')
                try:
                    tw = E.hear(x, whisper_words(W), keep=wk); rw = ref_wh(E, ref, t0, t1, W, bool(emb), None) if tw is not None else None
                    # (v6.5: a hazzan line over Whisper's window — the take's own facts all the same)
                    if tw is not None: out['wh'] = WH.facts(tw, rw, rnb, R['spf'], R['words'])
                except Exception as e:
                    out['wh_err'] = str(e)[:200]
            if (FULL is not None or FT is not None) and not (nikud or SUNG_VOWELS):
                # (v6.5) a SUNG line (no nikud): its vowels are not checked — the notes against the hazzan are off (SUNG_VOWELS, above)
                out['vowels_off'] = 'sung'
            elif FULL is not None or FT is not None:
                # (v5.3) the take's vowel slots lined up with the hazzan's by the letter each follows (vowels.vowel_notes)
                out['vowels'], _ = vowel_notes({i: w.get('vow', []) for i, w in enumerate(take['words'])}, {i: w.get('vow', []) for i, w in enumerate(R['words'])},
                                               None, {i: he_read(w) for i, w in enumerate(W)})
        except Exception as e:
            out['ref_err'] = str(e)[:300]
    if ref and not nikud:
        # (v6.5) the guard against a hazzan clip that is NOT this line (the archive's line times are off on 1 line in 18:
        # LAB_NOTES §49): Whisper heard his clip under the page's words, and where the sound adds nothing to them
        # (words.hazzan_doubt) the clip is set aside — the take is checked as a line with no hazzan, and the answer says so
        try:
            d = hazzan_doubt(out)
            if d: no_hazzan(out, d)
        except Exception as e:
            out['doubt_err'] = str(e)[:200]
    if not nikud and 'wh' not in out and 'wh_err' not in out and WH.ready() is not None:
        # (v6.5) a line with no nikud and NO hazzan (a pizmon with no synced recording, words typed in; or his line could
        # not be had): Whisper's opinion of the take's words alone — words.py's 'sungn'
        try:
            tw = WH.ready().hear(x, whisper_words(W))
            if tw is not None: out['wh'] = WH.facts(tw)
        except Exception as e:
            out['wh_err'] = str(e)[:200]
    if SEAR is not None and not nikud and aux.get('in') is not None:
        # (v6.8) a line of a pizmon, heard by the ear that was taught on singing (sungear.py): two facts a word, for words.py
        try: out.update(sung_facts(aux['in'], W, ref if 'ref' in out else None, t0, t1, bool(emb), pid, keep=aux))
        except Exception as e: out['se_err'] = f'{type(e).__name__}: {str(e)[:200]}'
    if nikud and (FULL is not None or FT is not None):
        # a pointed line (Tehillim): the vowels expected from the nikud, word by word, each with the letter it follows.
        # (v5.3) vowels.vowel_notes lines the take's slots up with the nikud's vowels (and with the hazzan's) by those
        # letters, so a shva heard as a vowel or a vowel heard after a mater (holam male, hiriq male) no longer leaves
        # the whole word unchecked; and it keeps the two cross-checks: a nikud note where the hazzan is heard saying
        # the same vowel there is dropped (v4.9: the ear hears some of Rabbi Alouf's vowels as others, and the student
        # who sings as he does is right), and a hazzan note where the student said the nikud's vowel is dropped (v5.1).
        # Readers' correct pesukim and a planted "o for u" (tools/vowel_rules.py, LAB_NOTES §35): planted mistakes told
        # 79-85% -> 83-96%, false notes 139 -> 131 words on 5 readers.
        try:
            pv = parse_verse(nikud)
            vctx = vowel_context(pv)   # (v5.8) the stressed letters, closed syllables, kamats katan: vowels.keep_note
            exp = {i: [] if i in name else expected_vowels(us, vctx['stress'][i]) for i, (_, _, us) in enumerate(pv)}   # (v5.6) a furtive patah where it is said
            if len(exp) == len(W):
                RW = (out.get('ref') or {}).get('words') or []
                haz = {i: w.get('vow', []) for i, w in enumerate(RW)} if RW else None
                vh, vn = vowel_notes({i: w.get('vow', []) for i, w in enumerate(take['words'])}, haz, exp, {i: l for i, (_, l, _) in enumerate(pv)}, vctx)
                # (v6.5) ... and where the vowel head placed NO slot for a vowel the nikud expects, the phone ear's own note:
                # the "eh" it wrote there (vowels.phone_notes; David's "yarbesseni" of Nov 1 is one such)
                vn = phone_notes(vn, take['words'], take.get('phones'), exp, {i: l for i, (_, l, _) in enumerate(pv)}, haz, vctx)
                out['vowels_nikud'] = vn
                if haz is not None and 'vowels' in out: out['vowels'] = vh
        except Exception as e:
            out['nikud_err'] = str(e)[:200]
    if nikud:
        # shva na / nah (v4.9): the take's shvas as heard, and where they clearly differ from the hazzan / the rules
        try:
            nk = nikud_said(nikud, name) if name else nikud   # ("Hashem" has no shva; the one of its prefix, וְלַיהוה, stays)
            if read is None: sv = shva_heard(lp, nk, len(W))
            else:   # (v7.2) only the words that were read
                sv = shva_heard(lp, ' '.join(w for i, (w, _, _) in enumerate(parse_verse(nk)) if i in read), len(read)); sv = {str(read[int(i)]): v for i, v in sv.items()} if sv is not None else None
            if sv is not None:
                out['shva_heard'] = sv
                out['shva'] = SH.notes(sv, (out.get('ref') or {}).get('shva'))
        except Exception as e:
            out['shva_err'] = str(e)[:200]
    if VC:
        n = 0
        for k in ('vowels', 'vowels_nikud'):
            if k in out: out[k], d = drop_card(out[k], VC); n += d
        out['voice_card'] = {'pairs': sorted(VC), 'dropped': n}
    # (v6.0) every vowel note gets the phone ear's second opinion ('ph', 'phc') and, on a line with nikud, its own trust
    # ('p'): the page shows the notes over rule.RULE['vp'] instead of all or none by the take (rule.rate_notes, note_shown)
    try: rate_notes(out)
    except Exception as e:
        out['opinion_err'] = str(e)[:200]
    # (v6.1) every word gets 'said' and 'gone' (0..1: how sure that it was there, how sure that it was not): a tick,
    # "missing" or "couldn't hear" on the page by two bars (rule.rated_mark). After the hazzan's fit and the vowel notes
    # are in the answer (they are among the facts), before the score reads the marks
    try: rate_words(out)
    except Exception as e:
        out['said_err'] = str(e)[:200]
    if aux.get('cut'): take['more'] = aux['cut']['more']; put_back(out, take['more'], aux['cut']['phones'])   # (v7.2) after the last step that reads sounds by their time
    out['vowel_names'] = VOWEL_NAME
    # (v5.1) the line's score out of 100 and how sure: the parts other than the words here, the words part from the
    # marks the page shows (strict moves it) — rule.score_parts / score_of, embed.js scoreOf
    sm = None
    try:
        sm = summarize(out)
        out['score_parts'] = score_parts(out, sm, (nikud or '').count('\u05b0'))
        out['score'] = score_of(out['score_parts'], score_marks(take['words'], sm['marks']))
    except Exception as e:
        out['score_err'] = str(e)[:200]
    if want_hint:
        # (v6.6) after the marks (it speaks only of a ticked word) and after the score (it is not in it)
        try:
            progress('one more listen: the vowels')
            out.update(sung_hint(out, x, W, ref, t0, t1, bool(emb), pid, aux, (wk or {}).get(SG.LAYERS['w6']), sm))
        except Exception as e:
            out['vowel_hint_off'] = 'it could not be made'; out['hint_err'] = f'{type(e).__name__}: {str(e)[:200]}'
    if STU and student:
        try:
            # (v6.5.2) with the take's own sound by its hash: the same take twice is kept once (audit NS-4: 30 copies of one clip made a voice)
            who = enroll if isinstance(enroll, str) else None   # (v7.2) the sender: the voices one network may start a day are counted where a take is really kept
            if keep is not None and keep.get('h12') is not None:
                why = STU.keep(student, keep['h12'], nikud_said(nikud, name) if name else nikud, W, take['words'], summarize(out), sha=hashlib.sha1(np.ascontiguousarray(x).tobytes()).hexdigest()[:20], who=who)
                out['student_kept'] = why is None
                if why: out['student_why'] = why; out['student_say'] = student_mod.WHY[why]   # (v7.2) why this take teaches nothing, in a word and in a sentence
            out['student'] = {**STU.status(student, who), 'heard_with_own': mine is not None}
        except Exception as e:
            out['student_err'] = str(e)[:200]
    return out

# ================================================================= the recording booth (/record)
# A page that walks a person through a list of short recordings — read this line right; read it with the ayin in
# this word said like alef; leave a word out and tap which — and keeps every recording with its label. Nothing is
# judged on the page: the person records, the server checks each take in the background and keeps the verdicts
# next to the audio, and the scoreboard (/score) compares the two. That is the training and testing data in one.
# Recordings live in TAKES_DIR: /data/takes when the Space has persistent storage (and it is writable), else under
# DK_CACHE (gone on a rebuild) — and every file is mirrored to a private GitHub repo when GH_TOKEN is set (a
# fine-grained token with "Contents: read and write" on that one repo). /health and the booth say which it is.
import base64, uuid as _uuid
TAKES_DIR = os.path.join(KEEP_DIR, 'takes')
FEEDBACK_DIR = os.path.join(KEEP_DIR, 'feedback'); os.makedirs(FEEDBACK_DIR, exist_ok=True)   # v5: hidden notes sent with a yes
REVIEW_DIR = os.path.join(KEEP_DIR, 'reviews'); os.makedirs(REVIEW_DIR, exist_ok=True)       # v5: 'ask a hazzan'
os.makedirs(TAKES_DIR, exist_ok=True)
GH_TOKEN = os.environ.get('GH_TOKEN', '') if os.environ.get('DK_MIRROR', 'github' if os.environ.get('SPACE_ID') else '') == 'github' else ''

MIRROR_ERR = None   # the mirror's last failure, until a pass goes through: then the copies are not being made

def storage():
    """where this server keeps recordings, and whether they outlive a restart (the booth warns when they do not)"""
    out = {'takes': 'persistent' if DURABLE_DISK else 'temporary', 'mirror': bool(GH_TOKEN), 'durable': DURABLE_DISK or (bool(GH_TOKEN) and not MIRROR_ERR)}
    if MIRROR_ERR: out['mirror_err'] = MIRROR_ERR
    return out
GH_REPO = os.environ.get('GH_REPO', 'davidsitt810-ops/dikduk-recordings')
# Other people's recordings and names are not public: listing them, fetching their audio and the all-hands scoreboard
# need the key David sets as the Space secret DK_KEY. A person sees their own scoreboard with the token their phone
# made (sent with each take). Locally, with no key set, everything is open; on a Space with no key set, it is closed.
DK_KEY = os.environ.get('DK_KEY', '')

def key_ok(key):
    if DK_KEY: return key == DK_KEY
    return not os.environ.get('SPACE_ID') and not os.environ.get('DK_PUBLIC')   # open only on a private machine; a home server behind a tunnel sets DK_PUBLIC=1 (mac/install.sh)

def need_key(key):
    if not key_ok(key): return JSONResponse({'err': 'this needs the key (the Space secret DK_KEY)' if DK_KEY or os.environ.get('SPACE_ID') else 'no key set'}, status_code=403)
# v5.2: a key for a hazzan who answers questions (/hazzan) and nothing else: DK_KEY also opens every booth recording,
# the drill, the feedback and the report card, so it is not one to hand to a teacher. DK_KEY still works here too.
HZ_KEY = os.environ.get('DK_HAZZAN_KEY', '')
def hz_ok(key): return key_ok(key) or (bool(HZ_KEY) and key == HZ_KEY)
def need_hz(key):
    if not hz_ok(key): return JSONResponse({'err': 'this needs the hazzan key (DK_HAZZAN_KEY) or the key (DK_KEY)'}, status_code=403)
PHR_TIMES = {"md cd08 15.mp3": [[0.35, 6.9, 0], [7.4, 14, 1], [20.75, 27.7, 2], [28.1, 34.35, 3], [41.4, 50.25, 4], [50.5, 55.25, 5], [55.7, 61.35, 6], [61.85, 66.5, 7]]}

def sync_lines(s, f):
    """line k -> (t0, t1) from a recording's sync events, as the page computes them"""
    if f in PHR_TIMES: return {k: (a, b) for a, b, k in PHR_TIMES[f]}
    ev = [tuple(map(int, x.split(','))) for x in ((s.get('t') or {}).get(f) or '').split(';') if x]; out = {}
    for i, (t, k) in enumerate(ev):
        if k < 0 or k in out: continue
        out[k] = (t / 10, ev[i + 1][0] / 10 if i + 1 < len(ev) else t / 10 + 8)
    return out

def other_lines(pid, W):
    """the other lines of pizmon <pid> / Tehillim 't<n>' as word lists (for the rival-line evidence); [] when unknown"""
    if not pid: return []
    try:
        data = lyrics(); S = data.get('s', {}) if isinstance(data, dict) else {}; s = S.get(str(pid))
        if not s: return []
        out = []
        for l in s.get('l') or []:
            ws = he_words(l)
            if len(ws) >= 1 and ws != W and ws not in out: out.append(ws)
        return out[:60]
    except Exception as e:
        print('other_lines:', e, flush=True); return []

def resolve_text(spec: str):
    """'t23:1' (Tehillim perek:pasuk) or '200:3' (pizmon:line) or plain Hebrew words -> what a check needs"""
    data = lyrics(); S = data.get('s', {}) if isinstance(data, dict) else {}
    m = re.fullmatch(r't(\d+):(\d+)', spec.strip())
    if m:
        n, k = int(m.group(1)), int(m.group(2)) - 1; s = S.get(f't{n}')
        if not s or k >= len(s['l']): raise ValueError(f'no Tehillim {n}:{k + 1}')
        out = {'label': f'Tehillim {n}:{k + 1}', 'words': s['l'][k], 'nikud': (s.get('ln') or [None] * len(s['l']))[k], 'ref': None, 't0': None, 't1': None, 'pid': f't{n}'}
        f = f'tehillim-{n:03d}.mp3'
        if tehillim_file(f) and f in (s.get('t') or {}):
            L = sync_lines(s, f)
            if k in L: out.update({'ref': f, 't0': L[k][0], 't1': L[k][1]})
        return out
    m = re.fullmatch(r't(\d+)', spec.strip())
    if m:
        n = int(m.group(1)); s = S.get(f't{n}')
        if not s: raise ValueError(f'no Tehillim {n}')
        return {'label': f'Tehillim {n}, the whole perek', 'words': ' '.join(s['l']), 'nikud': ' '.join(s.get('ln') or []), 'ref': None, 't0': None, 't1': None, 'lines': s['l'], 'nlines': s.get('ln')}
    m = re.fullmatch(r'(\d+):(\d+)', spec.strip())
    if m:
        pid, k = m.group(1), int(m.group(2)) - 1; s = S.get(pid)
        if not s or k >= len(s['l']): raise ValueError(f'no pizmon {pid} line {k + 1}')
        out = {'label': f'pizmon {pid} line {k + 1}', 'words': s['l'][k], 'nikud': None, 'ref': None, 't0': None, 't1': None, 'pid': pid}
        recs = list((s.get('t') or {}).keys()); b = s.get('b') if s.get('b') in recs else (recs[0] if recs else None)
        if b:
            L = sync_lines(s, b)
            if k in L: out.update({'ref': b, 't0': L[k][0], 't1': L[k][1]})
        return out
    return {'label': 'words', 'words': spec, 'nikud': None, 'ref': None, 't0': None, 't1': None}

@app.get('/record', response_class=HTMLResponse)
def record_page():
    """the booth"""
    body = static_text('record.html')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}[hidden]{display:none!important}</style>'
            '</head><body>' + body + '</body></html>')

@app.get('/letters', response_class=HTMLResponse)
def letters_page():
    """the letter checker"""
    body = static_text('letters.html')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}[hidden]{display:none!important}</style>'
            '</head><body>' + body + '</body></html>')

@app.get('/letters.json')
def letters_json():
    """the letters offered, with Rabbi Alouf's example words (static/letters.json, made by space_test/make_letters.py)"""
    try: return JSONResponse(json.loads(static_text('letters.json')), headers={'Cache-Control': 'no-store'})
    except Exception as e: return JSONResponse({'err': 'letters: ' + str(e)[:200]}, status_code=500)

LETTERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'letters')

@app.get('/letters/audio/{fname}')
def letters_audio(fname: str):
    """one of Rabbi Alouf's example words (a second-long mp3); GitHub's copy when the file is not in this build"""
    if not re.fullmatch(r'[a-z0-9-]+\.mp3', fname): return JSONResponse({'err': 'no such file'}, status_code=404)
    p = os.path.join(LETTERS_DIR, fname)
    if os.path.exists(p): return FileResponse(p, media_type='audio/mpeg', headers={'Cache-Control': 'public, max-age=86400'})
    return RedirectResponse('https://raw.githubusercontent.com/davidsitt810-ops/dikduk-space/main/static/letters/' + fname)

@app.post('/letter')
async def letter(request: Request, c: str = Query(...), want: str = None, strict: int = 0):
    """one short take that opens with the letter c (ע ח א ק ט צ ר ב כ פ ש ת; want = the variant for ב כ פ ש):
       the verdict on its opening sound, what was heard, and the ears' numbers (letters.py)"""
    c = he_letters(c)[:1]
    if c not in LT.BY_C: return JSONResponse({'err': 'not a letter I check'}, status_code=400)
    if too_busy(True): return busy()   # v5.2: it runs the models under the LOCK too, so it counts with the plain checks
    data = await read_body(request, MAX_BODY['letter'])
    if data is None: return too_big(MAX_BODY['letter'])
    if len(data) < 500: return JSONResponse({'err': 'no audio'}, status_code=400)
    try: x = await decode_async(data, 7)
    except Exception as e: return JSONResponse({'err': 'decode: ' + str(e)[:200]}, status_code=400)
    if x.shape[0] > SR * 6: x = x[:SR * 6]
    if too_busy(True): return busy()   # again after the decode, then counted (no await in between)
    P = await plain_run(letter_probe, x, c, request=request)
    if P is None: return gone()
    V = LT.verdict(c, want, P, bool(strict))
    P.update(V); P['c'] = c; P['want'] = want
    return P

@app.get('/embed.js')
def embed_js():
    """the drop-in checker for a site page (see the top of static/embed.js)"""
    from fastapi.responses import Response
    return Response(static_text('embed.js'), media_type='application/javascript; charset=utf-8', headers={'Cache-Control': 'public, max-age=300'})

@app.get('/scripts')
def scripts():
    """the recording lists (sets), each task with its text resolved"""
    try:
        J = json.loads(static_text('scripts.json'))
    except Exception as e:
        return JSONResponse({'err': 'scripts: ' + str(e)[:200]}, status_code=500)
    for name, st in J.items():
        for t in st.get('tasks', []):
            try:
                R = resolve_text(t['text']); t['label'] = R['label']; t['words'] = R['words']; t['nikud'] = R['nikud']; t['ref'] = R['ref']; t['t0'] = R['t0']; t['t1'] = R['t1']
                if R.get('lines'): t['lines'] = R['lines']; t['nlines'] = R.get('nlines')
            except Exception as e:
                t['error'] = str(e)[:120]
    return J

def safe_name(x, n=40):
    return re.sub(r'[^\w֐-׿-]+', '_', str(x or ''))[:n].strip('_') or 'anon'

def gh_put(path, data: bytes, message: str):
    """one file into the mirror repo (GitHub contents API: a new path needs no sha; one already there is overwritten)"""
    r = requests.put(f'https://api.github.com/repos/{GH_REPO}/contents/{requests.utils.quote(path)}',
                     headers={'Authorization': 'Bearer ' + GH_TOKEN, 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'},
                     json={'message': message, 'content': base64.b64encode(data).decode(), 'branch': 'main'}, timeout=60)
    if r.status_code == 422 and 'sha' in r.text:   # it is already there (a retry): fetch the sha and overwrite
        g = requests.get(f'https://api.github.com/repos/{GH_REPO}/contents/{requests.utils.quote(path)}', headers={'Authorization': 'Bearer ' + GH_TOKEN}, timeout=60)
        if g.ok:
            r = requests.put(f'https://api.github.com/repos/{GH_REPO}/contents/{requests.utils.quote(path)}', headers={'Authorization': 'Bearer ' + GH_TOKEN, 'Accept': 'application/vnd.github+json'},
                             json={'message': message, 'content': base64.b64encode(data).decode(), 'branch': 'main', 'sha': g.json().get('sha')}, timeout=60)
    r.raise_for_status()

def mirror_pending():
    """push every take and drill file not pushed since it last changed. A take's JSON goes up at once (with its labels)
       and again when its verdicts land, so a restart before the grading cannot lose what the person said they did.
       The .pushed marker holds the file's modification time as it was pushed."""
    global MIRROR_ERR
    if not GH_TOKEN: return 0
    n = 0
    for base, prefix in ((TAKES_DIR, 'takes/'), (DRILL_DIR, 'drill/'), (FEEDBACK_DIR, 'feedback/'), (REVIEW_DIR, 'reviews/')):
        for root, _, files in os.walk(base):
            for fn in sorted(files):
                if fn.endswith('.pushed') or fn.endswith('.tmp'): continue
                full = os.path.join(root, fn); mark = full + '.pushed'
                try: mt = os.path.getmtime(full)
                except OSError: continue
                try:
                    if float(open(mark).read().strip() or 0) >= mt: continue
                except (OSError, ValueError): pass
                rel = os.path.relpath(full, base).replace(os.sep, '/')
                if fn.endswith('.json'):
                    try: json.load(open(full, encoding='utf-8'))   # a whole file only
                    except Exception: continue
                try:
                    gh_put(prefix + rel, open(full, 'rb').read(), prefix.rstrip('/') + ' ' + rel); open(mark, 'w').write(repr(mt)); n += 1
                except Exception as e:
                    MIRROR_ERR = f'{time.strftime("%Y-%m-%d %H:%M")}: ' + str(getattr(getattr(e, 'response', None), 'status_code', '') or type(e).__name__)   # no paths: /health is public and they hold names
                    print('mirror failed:', rel, str(e)[:120], flush=True); return n
    MIRROR_ERR = None
    return n

def mirror_ok():
    """is the mirror repo reachable with this token? (checked once at start; a wrong token or a missing repo turns the mirror off, loudly)"""
    global GH_TOKEN
    if not GH_TOKEN: return False
    try:
        r = requests.get(f'https://api.github.com/repos/{GH_REPO}', headers={'Authorization': 'Bearer ' + GH_TOKEN, 'Accept': 'application/vnd.github+json'}, timeout=20)
        if r.ok and r.json().get('permissions', {}).get('push'): print('mirror: recordings go to github.com/' + GH_REPO, flush=True); return True
        print('mirror OFF: github answered', r.status_code, flush=True)
    except Exception as e:
        print('mirror OFF:', e, flush=True)
    GH_TOKEN = ''
    return False

def mirror_loop():
    if not mirror_ok(): return
    while True:
        try: mirror_pending()
        except Exception as e: print('mirror loop:', e, flush=True)
        time.sleep(60)
if GH_TOKEN: threading.Thread(target=mirror_loop, daemon=True).start()

# ================================================================= feedback and "ask a hazzan" (v5)
# Feedback (after Tarteel's "remove a wrong flag"): a person who thinks a note is wrong can hide it, and — only if
# they say yes — send the recording with the note they hid. That is labelled data where the checker is weakest:
# a voice it misjudged. Reviews (after Qara'a's "send it to a teacher"): a take with a question, kept until a hazzan
# with the key answers on /hazzan; the person's browser keeps the id and a token and shows the answer when it is
# there. Both live beside the booth's takes (KEEP_DIR: /data on the Space when it has it, the Mac's own disk) and go
# to the GitHub mirror with them when that is set up.
# v5.2: only where they are kept (not on the Space's temporary disk, where they were lost at the next restart); the
# upload is decoded and only the server's own 16 kHz wav is kept (the raw body was: any bytes, a phone video with a
# face, a program served back from /review/<id>/audio); the questions waiting and the notes kept are capped; a hazzan
# key (DK_HAZZAN_KEY) answers and removes questions; v5.2 pages send the meta in a header, out of the access log.
AUDIO_EXT = ('.m4a', '.mp4', '.webm', '.wav', '.mp3', '.ogg', '.bin')
AUDIO_MIME = {'m4a': 'audio/mp4', 'mp4': 'audio/mp4', 'webm': 'audio/webm', 'wav': 'audio/wav', 'mp3': 'audio/mpeg', 'ogg': 'audio/ogg'}   # by extension; anything else goes out as bytes
def ext_of(mime):
    mime = str(mime or '')
    return '.m4a' if 'mp4' in mime or 'm4a' in mime else '.webm' if 'webm' in mime else '.wav' if 'wav' in mime else '.ogg' if 'ogg' in mime else '.mp3' if 'mpeg' in mime else '.bin'
LIST_META = {'notes': (300, 30), 'marks': (20, 100)}   # lists of short strings (the hazzan page maps over notes): (chars, items)
def shallow(v, n=6):
    """(v6.5.2) no list or dict nested deeper than n (counted without recursion): a value 1500 deep is 3 KB, and the route
       that lists it (/reviews, /feedback, /takes: FastAPI's encoder recurses) answered 500 for everyone"""
    st = [(v, 0)]
    while st:
        x, d = st.pop()
        if isinstance(x, (list, dict)):
            if d >= n: return False
            st.extend((y, d + 1) for y in (x.values() if isinstance(x, dict) else x))
    return True
def clip_meta(M, keys, n=4000):
    """only the expected fields, each JSON-sized: what a page sends is not trusted to be small or well formed. notes and
       marks are kept only as lists; a string too long is cut to n characters, any other value too long (or too deep,
       v6.5.2) is dropped (v5.2: a cut-off JSON string was kept instead, and one question whose notes were a string
       blanked /hazzan)"""
    out = {}
    for k in keys:
        if k not in M: continue
        v = M[k]
        if k in LIST_META:
            if isinstance(v, list): out[k] = [str(x)[:LIST_META[k][0]] for x in v][:LIST_META[k][1]]
        elif len(json.dumps(v, ensure_ascii=False)) <= n:
            if shallow(v): out[k] = v
        elif isinstance(v, str): out[k] = v[:n]
    return out
def meta_of(request, meta):
    """the page's meta -> a dict, or None: from the x-dk-meta header (v5.2 pages: encodeURIComponent of the JSON, so a
       name, a contact and a question are not written into the access log with the URL), else the query (older pages)"""
    h = request.headers.get('x-dk-meta')
    try: M = jstrict(urllib.parse.unquote(h) if h else meta)
    except Exception: return None
    return M if isinstance(M, dict) else None
def finite(s):
    v = float(s)
    if not np.isfinite(v): raise ValueError('not a number JSON can keep: ' + s)
    return v
# what a page sends, without NaN, Infinity or 1e999: Python's json takes them, and one kept in a question, a note or a
# take made the whole list a 500 (JSONResponse refuses them), so /hazzan showed nothing (v5.2)
def jstrict(s): return json.loads(s, parse_float=finite, parse_constant=finite)
def bad_meta(): return JSONResponse({'err': 'bad meta'}, status_code=400)
def not_kept(): return JSONResponse({'err': 'questions are not kept on this server'}, status_code=503)
async def sound_of(data):
    """an upload decoded (at most 41 s) -> the sound, or None when it is not at least half a second of audio"""
    try: x = await decode_async(data, 41)
    except Exception: return None
    return x if x.shape[0] >= SR * 0.5 else None
def quiet(x): return float(np.std(x)) < 3e-4   # silence or a constant level (~-70 dB; a 15 KB flac of it is kept as a 1.3 MB wav); a soft voice passes
def silent(): return JSONResponse({'err': 'there is no sound in the recording'}, status_code=400)
def room_ok(d): return shutil.disk_usage(d).free >= (1 << 30)
def client_of(request):
    """the sender as well as the server can tell: Cloudflare's header when the request came through the Mac's tunnel (cloudflared
       on this machine), else the proxy's (a Space), else the connection; an IPv6 address by its /64 (one home line has a whole
       /64 to rotate through). Best effort: where no Cloudflare sits in front, a client can send x-forwarded-for itself."""
    h = request.headers; peer = request.client.host if request.client else ''; LOOP = ('127.0.0.1', '::1')
    xs = [x.strip() for x in (h.get('x-forwarded-for') or '').split(',') if x.strip()]
    # through the tunnel, the peer is cloudflared on this machine, or the visitor uvicorn already took from cloudflared's
    # x-forwarded-for (it trusts a loopback proxy): then Cloudflare's header names the visitor, and nobody can forge it.
    # Otherwise the nearest proxy's entry (the last one; the first is whatever the visitor wrote), else the peer.
    tunnel = peer in LOOP or peer in xs
    a = (h.get('cf-connecting-ip') if tunnel else None) or next((x for x in reversed(xs) if x not in LOOP), '') or peer
    try:
        ip = ipaddress.ip_address(a)
        if ip.version == 6 and not ip.ipv4_mapped: return str(ipaddress.ip_network(f'{a}/64', strict=False))
    except ValueError: pass
    return a
# v5.2: one sender could fill a cap for everyone (2000 silent posts and nobody could ask a hazzan). Each sender's ids
# that still hold a place (a question waiting, a note this month) are counted apart: in memory only, so no address is
# written to disk, and a restart forgets them (the caps on disk still hold).
MINE = {}
def mine(kind, request, holds):
    k = (kind, client_of(request)); L = [i for i in MINE.pop(k, []) if holds(i)]
    if L: MINE[k] = L
    return k, L
KEEP_LOCK = asyncio.Lock()   # a count and the write after it, with no other upload let in between (12 at once all passed a cap of 5)
def keep_pair(audio, write, jpath, rec):
    """the audio, then its JSON; the audio removed again when the JSON cannot be written (v6.5.2: it stayed, counted by no cap)"""
    write(audio)
    try: write_json(jpath, rec)
    except BaseException:
        try: os.unlink(audio)
        except OSError: pass
        raise
REVIEW_PER = int(os.environ.get('DK_REVIEW_PER', '20')); FEEDBACK_PER = int(os.environ.get('DK_FEEDBACK_PER', '200'))
# (v6.5.2) booth takes without the key, a day: a sender's (count and MB), and everyone's MB (counted in memory, as MINE)
SUBMIT_PER = int(os.environ.get('DK_SUBMIT_PER', '300')); SUBMIT_PER_MB = int(os.environ.get('DK_SUBMIT_PER_MB', '300')); SUBMIT_MB = int(os.environ.get('DK_SUBMIT_MB', '2000')); SUB = ['', 0]
FB_KEYS = ('pid', 'line', 'words', 'nikud', 'ref', 't0', 't1', 'dismissed', 'marks', 'notes', 'strict', 'voice_card', 'server', 'device', 'who')
RV_KEYS = ('pid', 'line', 'words', 'nikud', 'ref', 't0', 't1', 'note', 'contact', 'marks', 'notes', 'say', 'server', 'device', 'who')

@app.post('/feedback')
async def feedback(request: Request, meta: str = None):
    """a hidden note and, with the person's yes, the recording it was about -> kept for the next round of training"""
    M = meta_of(request, meta)
    if M is None: return bad_meta()
    if not DURABLE_DISK: return not_kept()
    data = await read_body(request, MAX_BODY['check'])
    if data is None: return too_big(MAX_BODY['check'])
    if len(data) < 1000: return JSONResponse({'err': 'no audio'}, status_code=400)
    if not room_ok(FEEDBACK_DIR): return JSONResponse({'err': 'the server is out of room'}, status_code=507)
    x = await sound_of(data)
    if x is None: return JSONResponse({'err': 'not audio'}, status_code=400)
    if quiet(x): return silent()
    # the caps, counted with no await before the write: this month's notes (a cap on every note ever closed the route
    # for good: nothing frees a note), and this sender's (v6.5.2: under KEEP_LOCK as /review, so an await added here
    # one day cannot let another note in between the count and the write)
    async with KEEP_LOCK:
        mo = time.strftime('%Y%m'); d = os.path.join(FEEDBACK_DIR, mo)
        if os.path.isdir(d) and sum(1 for f in os.listdir(d) if f.endswith('.json')) >= int(os.environ.get('DK_FEEDBACK_MAX', 2000)):
            return JSONResponse({'err': 'too many notes have been sent here this month — try again later'}, status_code=503)
        k, L = mine('fb', request, lambda i: i.startswith(mo + '/'))
        if len(L) >= FEEDBACK_PER: return JSONResponse({'err': 'many notes have come from your network this month — thank you; try again later'}, status_code=429)
        fid = time.strftime('%Y%m/%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:8]; full = os.path.join(FEEDBACK_DIR, fid)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        rec = {'id': fid, 't': int(time.time()), 'kind': 'dismissed', **clip_meta(M, FB_KEYS), 'audio': os.path.basename(full + '.wav'), 'bytes': len(data), 'stamp': STAMP}
        keep_pair(full + '.wav', lambda p: write_wav(p, x[:SR * 40]), full + '.json', rec); MINE[k] = L + [fid]
    return JSONResponse({'id': fid, 'saved': True}, status_code=201)

@app.get('/feedback')
def feedback_list(key: str = None):
    d = need_key(key)
    if d: return d
    items = []
    for root, _, files in os.walk(FEEDBACK_DIR):
        for fn in files:
            if fn.endswith('.json'):
                try: items.append(json.load(open(os.path.join(root, fn), encoding='utf-8')))
                except Exception: pass
    items.sort(key=lambda j: -j.get('t', 0))
    return {'n': len(items), 'items': items}

def review_path(rid):
    if not re.fullmatch(r'[0-9a-f]{12}', str(rid or '')): return None
    p = os.path.join(REVIEW_DIR, rid + '.json')
    return p if os.path.isfile(p) else None

def reviews_waiting():
    """the questions not answered yet (v5.2: the cap counted the answered ones too, so after 2000 questions ever it refused everyone)"""
    n = 0
    for f in os.listdir(REVIEW_DIR):
        if not f.endswith('.json'): continue
        try: n += json.load(open(os.path.join(REVIEW_DIR, f), encoding='utf-8')).get('state') == 'waiting'
        except Exception: pass
    return n
def is_waiting(rid):
    try: return json.load(open(review_path(rid), encoding='utf-8')).get('state') == 'waiting'
    except Exception: return False

@app.post('/review')
async def review_ask(request: Request, meta: str = None):
    """'ask a hazzan': the take and the person's question, kept until a hazzan answers -> {id, token}"""
    M = meta_of(request, meta)
    if M is None: return bad_meta()
    if not DURABLE_DISK: return not_kept()
    data = await read_body(request, MAX_BODY['check'])
    if data is None: return too_big(MAX_BODY['check'])
    if len(data) < 1000: return JSONResponse({'err': 'no audio'}, status_code=400)
    if not room_ok(REVIEW_DIR): return JSONResponse({'err': 'the server is out of room'}, status_code=507)
    x = await sound_of(data)
    if x is None: return JSONResponse({'err': 'not audio'}, status_code=400)
    if quiet(x): return silent()
    async with KEEP_LOCK:   # the questions waiting, then this sender's, then the write, with no other question let in between
        if await run_in_threadpool(reviews_waiting) >= int(os.environ.get('DK_REVIEW_MAX', 2000)):
            return JSONResponse({'err': 'too many questions are waiting — try again later'}, status_code=503)
        k, L = mine('rv', request, is_waiting)
        if len(L) >= REVIEW_PER: return JSONResponse({'err': f'{len(L)} questions from your network are already waiting for a hazzan — please try again once some are answered'}, status_code=429)
        rid = uuid.uuid4().hex[:12]; tok = uuid.uuid4().hex[:16]
        keep_pair(os.path.join(REVIEW_DIR, rid + '.wav'), lambda p: write_wav(p, x[:SR * 40]), os.path.join(REVIEW_DIR, rid + '.json'),
                  {'id': rid, 'token': tok, 't': int(time.time()), 'state': 'waiting', **clip_meta(M, RV_KEYS), 'audio': rid + '.wav', 'stamp': STAMP})
        MINE[k] = L + [rid]
    return JSONResponse({'id': rid, 'token': tok}, status_code=201)

@app.get('/review/{rid}')
def review_get(rid: str, request: Request, t: str = None, key: str = None):
    """the person's view (their token) or the hazzan's (the key): the question and, once there, the answer"""
    t = request.headers.get('x-dk-token') or t   # (v6.5.2, caps 'review_token_header') the token out of the access log too
    p = review_path(rid)
    if not p: return JSONResponse({'err': 'no such question'}, status_code=404)
    J = json.load(open(p, encoding='utf-8'))
    if not (hz_ok(key) or (t and t == J.get('token'))): return JSONResponse({'err': 'not yours'}, status_code=403)
    J = dict(J); J.pop('token', None)
    if not hz_ok(key): J.pop('before', None)   # (v7.2) the answers that made room are not for the singer
    return J

@app.get('/review/{rid}/audio')
def review_audio(rid: str, request: Request, t: str = None, key: str = None):
    t = request.headers.get('x-dk-token') or t
    p = review_path(rid)
    if not p: return JSONResponse({'err': 'no such question'}, status_code=404)
    J = json.load(open(p, encoding='utf-8'))
    if not (hz_ok(key) or (t and t == J.get('token'))): return JSONResponse({'err': 'not yours'}, status_code=403)
    a = os.path.join(REVIEW_DIR, os.path.basename(J.get('audio') or ''))
    if not os.path.isfile(a): return JSONResponse({'err': 'no audio'}, status_code=404)
    # always as audio (a .wav since v5.2; questions kept before by their extension), never sniffed into something else
    return FileResponse(a, media_type=AUDIO_MIME.get(a.rsplit('.', 1)[-1], 'application/octet-stream'), headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})

@app.get('/reviews')
def reviews_list(key: str = None):
    """the hazzan's queue (with the hazzan key or the key): waiting questions first, newest first"""
    d = need_hz(key)
    if d: return d
    items = []
    for fn in os.listdir(REVIEW_DIR):
        if fn.endswith('.json'):
            try: J = json.load(open(os.path.join(REVIEW_DIR, fn), encoding='utf-8')); J.pop('token', None); items.append(J)
            except Exception: pass
    items.sort(key=lambda j: (j.get('state') != 'waiting', -j.get('t', 0)))
    return {'n': len(items), 'waiting': sum(1 for j in items if j.get('state') == 'waiting'), 'items': items}

@app.post('/review/{rid}/reply')
async def review_reply(rid: str, request: Request, key: str = None):
    """the hazzan's answer: {text, by, words?: {index: 'ok'|'fix'}, over?: the answer that he knows to stand there}"""
    d = need_hz(key)
    if d: return d
    p = review_path(rid)
    if not p: return JSONResponse({'err': 'no such question'}, status_code=404)
    try: A = jstrict(await request.body())
    except Exception: return JSONResponse({'err': 'bad answer'}, status_code=400)
    A = A if isinstance(A, dict) else {}; text = str(A.get('text') or '').strip()[:4000]; by = str(A.get('by') or '')[:80]
    if not text: return JSONResponse({'err': 'an empty answer'}, status_code=400)
    J = json.load(open(p, encoding='utf-8')); old = J['reply'] if isinstance(J.get('reply'), dict) else {}
    # (v7.2) another hazzan answered while this page stood open: the later answer took the place of the first, without a word to either. Now
    # only when the page names the one that stands there (over; a page from before v7.2 sends none), and that one is kept beside it
    if J.get('state') == 'answered' and old.get('text') and old['text'] != text:
        if 'over' in A and A['over'] != old['text']:
            w = str(old.get('by') or ''); say = 'your earlier answer had arrived. This one' if w and w == by else f"answered meanwhile{' by ' + w if w else ''}. Yours"
            return JSONResponse({'err': say + ' would take its place: send it again if it should', 'answered': old['text']}, status_code=409)
        J['before'] = (J['before'] if isinstance(J.get('before'), list) else [])[-8:] + [old]
    J['reply'] = {'text': text, 'by': by, 't': int(time.time()), 'words': A.get('words') if isinstance(A.get('words'), dict) and shallow(A.get('words')) else None}
    J['state'] = 'answered'; write_json(p, J)
    return {'ok': True}

@app.post('/review/{rid}/delete')
def review_delete(rid: str, key: str = None):
    """the hazzan removes a question (spam, or done with): its JSON, its audio and the mirror's markers, the JSON last
       (v5.2; a copy already pushed to the GitHub mirror stays there)"""
    d = need_hz(key)
    if d: return d
    if not review_path(rid): return JSONResponse({'err': 'no such question'}, status_code=404)
    for fn in sorted((f for f in os.listdir(REVIEW_DIR) if f.startswith(rid + '.')), key=lambda f: f.endswith('.json')):
        try: os.unlink(os.path.join(REVIEW_DIR, fn))
        except OSError as e: print('review not removed:', fn, e, flush=True)
    return {'ok': True}

@app.post('/follow')
async def follow(request: Request, words: str = Query(...)):
    """live follow-along (v5, after Tarteel's real-time reading): the recording so far -> how many of the line's words
       it has reached (the phone ear and the consonant skeleton only, the path free to end anywhere). The embed asks
       every 1.5 s while recording, and only on a fast server (the Mac's GPU); it never waits behind a check."""
    W = he_words(words)
    if not W: return JSONResponse({'err': 'no words'}, status_code=400)
    if too_long(W): return JSONResponse({'err': LONG_LINE}, status_code=400)
    def follow_busy(): return at_work() or PLAIN[0] > 0 or REFN[0] > 0 or training()   # (v5.2: nor a plain check or a /ref; v6.5.2: nor a page's check running, nor a training)
    if follow_busy(): return JSONResponse({'busy': True}, status_code=429)
    data = await read_body(request, MAX_BODY['check'])
    if data is None: return too_big(MAX_BODY['check'])
    if len(data) < 500: return {'done': 0, 'n': len(W)}
    try: x = await decode_async(data, 41)
    except Exception: return {'done': 0, 'n': len(W), 'err': 'not decodable yet'}
    if x.shape[0] < SR * 0.3: return {'done': 0, 'n': len(W)}
    def work():
        t = time.time(); lp, spf, _ = run_model(x[:SR * 40]); lp_ext, per = phone_line_tokens(lp, W)
        toks = [k for p in per for k in p]; got = prefix_reached(lp_ext, toks, PAD)
        done, end = 0, 0
        for p in per:
            end += len(p)
            if end <= got: done += 1
            else: break
        return {'done': done, 'n': len(W), 'tokens': got, 'ms': int((time.time() - t) * 1000)}
    # again after the decode, and counted (v5.2: any number of follows ran at once, uncounted, and a page check waited
    # behind all of them): one follow at a time, and never beside a page's check (waiting or running: v6.5.2), a plain
    # check, an uncached /ref or a student's training. A booth grading may run beside it (it waits for the model LOCK).
    if follow_busy(): return JSONResponse({'busy': True}, status_code=429)
    PLAIN[0] += 1
    try: return await run_in_threadpool(work)
    finally: PLAIN[0] -= 1

@app.get('/hazzan', response_class=HTMLResponse)
def hazzan_page():
    """the hazzan's page: the questions waiting, each with the recording, the line and the machine's notes"""
    body = static_text('hazzan.html')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}[hidden]{display:none!important}</style>'
            '</head><body>' + body + '</body></html>')

def take_paths(tid):
    """id -> (json path, audio path); the id is the json's path relative to TAKES_DIR without .json"""
    tid = tid.replace('..', '').strip('/'); jp = os.path.join(TAKES_DIR, tid + '.json')
    if not os.path.isfile(jp): return None, None
    base = jp[:-5]; aud = [p for p in (base + e for e in ('.m4a', '.mp4', '.webm', '.wav', '.mp3', '.ogg', '.bin')) if os.path.isfile(p)]
    return jp, (aud[0] if aud else None)

@app.post('/submit')
async def submit(request: Request, meta: str = None, key: str = None):
    """one recording from the booth: body = audio; meta = JSON {set, task, name, text, do, labels, note, mime, device}
       (in the x-dk-meta header from v5.2 pages, else in the query). Saved at once, checked in the background (the
       verdicts land in the take's JSON), mirrored to GitHub if set up."""
    M = meta_of(request, meta)
    if M is None: return bad_meta()
    if M.get('check', True) and queued(True) >= GRADE_MAX:
        return JSONResponse({'err': 'the server has many recordings to check — try again in a few minutes'}, status_code=503)
    try:
        if shutil.disk_usage(TAKES_DIR).free < (1 << 30): return JSONResponse({'err': 'the server is out of room for recordings'}, status_code=507)
    except Exception: pass
    data = await read_body(request, MAX_BODY['submit'])
    if data is None: return too_big(MAX_BODY['submit'])
    if len(data) < 1000:
        return JSONResponse({'err': 'no audio'}, status_code=400)
    # v5.2: a take was stored as it came, up to 40 MB of any bytes from anyone (checked or not: the grader's failure left
    # it there): without the key it must decode to sound first (v6.5.2: and not be silence, as /review). The original
    # bytes are still what is kept (for training).
    nokey = not key_ok(key)
    if nokey:
        x = await sound_of(data)
        if x is None: return JSONResponse({'err': 'not audio'}, status_code=400)
        if quiet(x): return silent()
    try:
        R = await run_in_threadpool(resolve_text, M.get('text', ''))   # may fetch the site's lyrics: not on the event loop
    except Exception as e:
        return JSONResponse({'err': str(e)[:200]}, status_code=400)
    mime = str(M.get('mime') or ''); ext = '.m4a' if 'mp4' in mime or 'm4a' in mime else '.webm' if 'webm' in mime else '.wav' if 'wav' in mime else '.ogg' if 'ogg' in mime else '.bin'
    C = clip_meta(M, ('set', 'task', 'name', 'text', 'do', 'labels', 'note'))   # (v6.5.2) JSON-sized and shallow, as a question's
    async with KEEP_LOCK:   # (v6.5.2) what anyone without the key leaves here a day: per sender, and from everyone (no cap at all:
        # any bytes behind a WAV header decode as noise, kept byte for byte, 40 MB a request)
        if nokey:
            day = time.strftime('%Y%m%d'); k, L = mine('sub', request, lambda i: i[0] == day)
            if SUB[0] != day: SUB[:] = [day, 0]
            if len(L) >= SUBMIT_PER or sum(i[1] for i in L) + len(data) > SUBMIT_PER_MB << 20:
                return JSONResponse({'err': 'many recordings have come from your network today — thank you; try again tomorrow'}, status_code=429)
            if SUB[1] + len(data) > SUBMIT_MB << 20: return JSONResponse({'err': 'the server has taken many recordings today — try again tomorrow'}, status_code=503)
        ts = time.strftime('%Y%m%d-%H%M%S'); tid = f"{safe_name(C.get('set'))}/{safe_name(C.get('name'))}/{ts}-{safe_name(C.get('task'), 24)}-{_uuid.uuid4().hex[:6]}"
        full = os.path.join(TAKES_DIR, tid); os.makedirs(os.path.dirname(full), exist_ok=True)
        rec = {'id': tid, 't': int(time.time()), 'set': C.get('set'), 'task': C.get('task'), 'name': C.get('name'), 'who': str(M.get('who') or '')[:40], 'text': C.get('text'), 'label': R['label'], 'words': R['words'],
               'do': C.get('do'), 'labels': C.get('labels'), 'note': C.get('note'), 'mime': mime, 'bytes': len(data), 'device': str(M.get('device') or '')[:200], 'check': bool(M.get('check', True)),
               'graded': False, 'result': None, 'server': STAMP}
        if not rec['check']: rec['graded'] = True
        def raw(p):
            with open(p, 'wb') as f: f.write(data)
        keep_pair(full + ext, raw, full + '.json', rec)
        if nokey: MINE[k] = L + [(day, len(data))]; SUB[1] += len(data)
    if rec['check']: new_job(grade_job(full, ext), bg=True)
    return JSONResponse({'id': tid, 'saved': True, 'durable': storage()['durable']}, status_code=202)

def grade_job(full, ext):
    """the job that checks one saved take (full = its path without the extension) and writes the verdicts into its JSON"""
    def grade(progress):
        rec = json.load(open(full + '.json', encoding='utf-8'))
        rec['tries'] = rec.get('tries', 0) + 1; write_json(full + '.json', rec)   # before the work: a take that stops the server is not tried for ever
        try:
            R = resolve_text(rec.get('text') or '')
            x = decode_audio(open(full + ext, 'rb').read(), 41)
            if x.shape[0] > SR * 40: x = x[:SR * 40]
            if x.shape[0] < SR * 0.5: raise ValueError('too short')
            out = run_check(x, he_words(R['words']), R['ref'], R['t0'] or 0, R['t1'] or 0, 0, None, R['nikud'], progress, other_lines(R.get('pid'), he_words(R['words'])), pid=R.get('pid'))   # (v7.2: the text's id too: without it a sung take went without the sung ear, and a pasuk without a recording was read as a pasted line)
            rec['summary'] = summarize(out)
            out.pop('ref', None)   # the hazzan's analysis is big and lives in the reference cache anyway
            rec['result'] = out
        except Exception as e:
            rec['error'] = str(e)[:200]
        rec['graded'] = True; rec['graded_by'] = STAMP; write_json(full + '.json', rec)
        return {'ok': True}
    return grade

def regrade_waiting():
    """after a restart: the takes that were saved but not yet checked (the queue lives in memory) go back in the queue
       — twice at most: a take whose checking stopped the server twice is marked failed instead"""
    n = 0
    for root, _, files in os.walk(TAKES_DIR):
        for fn in files:
            if not fn.endswith('.json'): continue
            jp = os.path.join(root, fn)
            try: J = json.load(open(jp, encoding='utf-8'))
            except Exception: continue
            if J.get('graded', True) or not J.get('check', True): continue
            if J.get('tries', 0) >= 2:
                J['graded'] = True; J['error'] = 'not checked: the server stopped while checking it, twice'; write_json(jp, J); continue
            _, ap = take_paths(os.path.relpath(jp, TAKES_DIR)[:-5])
            if ap: new_job(grade_job(ap.rsplit('.', 1)[0], '.' + ap.rsplit('.', 1)[1]), bg=True); n += 1
    if n: print('re-queued', n, 'takes saved before the restart and not checked yet', flush=True)

def housekeeping():
    """when the server starts serving: remove other builds' hazzan analyses, put the takes that were waiting back in
       the queue, and go on with a voice whose learning the restart broke off (v7.2). DK_SIDE=1 (a second server on the same folders: the Mac's bench, a test) leaves the takes alone."""
    drop_old_refs()
    if not os.environ.get('DK_SIDE'):
        threading.Thread(target=regrade_waiting, daemon=True).start()
        if STU is not None: threading.Thread(target=resume_learning, daemon=True).start()

def list_takes(set_=None, name=None, who=None):
    items = []
    for root, _, files in os.walk(TAKES_DIR):
        for fn in files:
            if not fn.endswith('.json'): continue
            try: J = json.load(open(os.path.join(root, fn), encoding='utf-8'), parse_constant=lambda c: None)   # (v7.2: what JSON has not is read as nothing)
            except Exception: continue
            if set_ and J.get('set') != set_: continue
            if name and J.get('name') != name: continue
            if who and J.get('who') != who: continue
            J.pop('result', None); items.append(J)
    items.sort(key=lambda j: j.get('t', 0))
    return items

@app.get('/takes')
def takes(set_: str = Query(None, alias='set'), name: str = None, key: str = None):
    """every recording's label and verdicts (no audio) — with the key"""
    d = need_key(key)
    if d: return d
    items = list_takes(set_, name)
    return {'n': len(items), 'dir': 'persistent' if TAKES_DIR.startswith('/data') else 'temporary', 'mirror': bool(GH_TOKEN), 'items': items}

@app.get('/takes/full/{tid:path}')
def take_full(tid: str, key: str = None):
    d = need_key(key)
    if d: return d
    jp, _ = take_paths(tid)
    if not jp: return JSONResponse({'err': 'no such take'}, status_code=404)
    return json.load(open(jp, encoding='utf-8'), parse_constant=lambda c: None)

@app.get('/takes/audio/{tid:path}')
def take_audio(tid: str, key: str = None):
    d = need_key(key)
    if d: return d
    jp, ap = take_paths(tid)
    if not ap: return JSONResponse({'err': 'no such take'}, status_code=404)
    return FileResponse(ap, media_type=AUDIO_MIME.get(ap.rsplit('.', 1)[-1], 'application/octet-stream'), filename=os.path.basename(ap), headers={'X-Content-Type-Options': 'nosniff'})

def score_take(J):
    """one take: what the person did (its labels) against what the machine claimed -> verdict lines and tallies"""
    S = J.get('summary'); do = J.get('do') or 'right'; L = J.get('labels') or {}; W = he_words(J.get('words') or '')
    if not J.get('check', True): return {'state': 'stored'}
    if not J.get('graded'): return {'state': 'waiting'}
    if not S: return {'state': 'error', 'why': J.get('error') or 'no result'}
    M = list(S.get('marks') or []); claims = []; tally = {'false_alarm': 0, 'caught': 0, 'missed': 0, 'unsure': 0, 'planted_unsure': 0, 'claims': 0}   # planted_unsure (v7.2): those of `unsure` that are planted mistakes
    changed = set(he_letters(w) for w in (L.get('words') or []))
    if do in ('skip', 'wrong', 'swap', 'free', 'vowel') and L.get('word'): changed.add(he_letters(L['word']))
    if do == 'swap': changed |= set(he_letters(w) for w in (L.get('pair') or []))
    told_only = do == 'free' and not changed   # (v7.2) what he changed stands in his note alone: what the machine says is a claim to look at, not a false alarm
    # words, by position (a line can repeat a word); a changed word that occurs more than once is judged on its best instance
    seen = set()
    for i, w in enumerate(W):
        m = M[i] if i < len(M) else ''; key = he_letters(w)
        if key in changed and do in ('skip', 'wrong', 'swap', 'free'):
            if key in seen: continue
            seen.add(key); ms = [M[k] if k < len(M) else '' for k, x in enumerate(W) if he_letters(x) == key]
            # (v7.2) in a free take he writes what he changed: a throat letter, a vowel or a shva of that word named is that mistake told
            told = do == 'free' and (any(he_letters(t['w']) == key and t['v'] == 'plain' and t.get('hazzan') != 'plain' for t in S.get('throat') or []) or any(he_letters(v['w']) == key for v in (S.get('vowels') or []) + (S.get('shva') or [])))
            if 'off' in ms or told: tally['caught'] += 1; claims.append(f'{w}: you changed it, machine said {"not heard" if "off" in ms else "so (its letters or vowels)"} ✓')
            elif 'unsure' in ms: tally['unsure'] += 1; tally['planted_unsure'] += 1; claims.append(f'{w}: you changed it, machine said not sure ~')
            else: tally['missed'] += 1; claims.append(f'{w}: you changed it, machine passed it ✕')
        else:
            if m == 'off' and told_only: tally['claims'] += 1; claims.append(f'{w}: machine said not heard — right or wrong?')
            elif m == 'off': tally['false_alarm'] += 1; claims.append(f'{w}: you sang it, machine said not heard ✕ (false alarm)')
            elif m == 'unsure': tally['unsure'] += 1; claims.append(f'{w}: you sang it, machine said not sure ~')
    # throat letters
    for th in (S.get('throat') or []):
        if th.get('mark') == 'off' or (he_letters(th['w']) in changed and do in ('skip', 'wrong', 'swap', 'free')): continue   # the word was not there, or was changed: its letters are not judged
        planted = (do == 'ayin' and th['c'] == 'ע' or do == 'het' and th['c'] == 'ח') and (not L.get('word') or he_letters(L.get('word')) == he_letters(th['w'])) and L.get('done', True)
        if planted:
            if th['v'] == 'plain': tally['caught'] += 1; claims.append(f"{th['c']} in {th['w']}: you said it plain, machine heard plain ✓")
            elif th['v'] == 'unsure': tally['unsure'] += 1; tally['planted_unsure'] += 1; claims.append(f"{th['c']} in {th['w']}: you said it plain, machine not sure ~")
            else: tally['missed'] += 1; claims.append(f"{th['c']} in {th['w']}: you said it plain, machine heard the throat ✕")
        else:
            if th['v'] == 'plain' and th.get('hazzan') == 'plain': claims.append(f"{th['c']} in {th['w']}: plain, as the hazzan says it there (not counted)")
            elif th['v'] == 'plain' and told_only: tally['claims'] += 1; claims.append(f"{th['c']} in {th['w']}: machine said plain — right or wrong?")
            elif th['v'] == 'plain': tally['false_alarm'] += 1; claims.append(f"{th['c']} in {th['w']}: machine said plain ✕ (false alarm, unless you did say it plain)")
            elif th['v'] == 'unsure': tally['unsure'] += 1; claims.append(f"{th['c']} in {th['w']}: machine not sure ~")
    # vowels
    notes = lambda k: [v for v in (S.get(k) or []) if not (do == 'free' and he_letters(v['w']) in changed)]   # (v7.2: in a free take those of the word he changed are counted above)
    vw = notes('vowels')
    if do == 'vowel' and L.get('word'):
        hit = [v for v in vw if he_letters(v['w']) == he_letters(L['word'])]
        if hit: tally['caught'] += 1; claims.append(f"{L['word']}: you changed a vowel, machine heard {hit[0]['you']} for {hit[0]['ref']} ✓")
        else: tally['missed'] += 1; claims.append(f"{L['word']}: you changed a vowel, machine heard nothing ✕")
        vw = [v for v in vw if he_letters(v['w']) != he_letters(L['word'])]
    for v in vw:
        tally['claims'] += 1; claims.append(f"{v['w']}: machine says you sang {v['you']} where the {v.get('against', 'hazzan')} has {v['ref']} — right or wrong?")
    # shva na / nah (v4.9): a planted one (swallowed / an extra "e") is caught or missed; any other note on a take read
    # right is a false alarm; on other takes it is a claim to look at
    sv = notes('shva'); say = lambda v: 'no short e' if v == 'none' else 'a short e'
    if do in ('shvana', 'shvanah') and L.get('word') and L.get('done', True):
        want = 'vowel' if do == 'shvana' else 'none'
        hit = [v for v in sv if he_letters(v['w']) == he_letters(L['word']) and v['want'] == want]
        if hit: tally['caught'] += 1; claims.append(f"{L['word']}: you said {say(hit[0]['you'])} there, machine heard it ✓")
        else: tally['missed'] += 1; claims.append(f"{L['word']}: you changed its shva, machine heard nothing ✕")
        sv = [v for v in sv if he_letters(v['w']) != he_letters(L['word'])]
    for v in sv:
        if do == 'right': tally['false_alarm'] += 1; claims.append(f"{v['w']}: machine says {say(v['you'])} after the {v['c']}, wants {say(v['want'])} ✕ (false alarm, unless you did)")
        else: tally['claims'] += 1; claims.append(f"{v['w']}: machine says {say(v['you'])} after the {v['c']}, wants {say(v['want'])} — right or wrong?")
    return {'state': 'scored', 'claims': claims, 'tally': tally, 'clean': S.get('clean'), 'hazzan': S.get('hazzan'), 'cant_hear': bool(S.get('cant_hear')), 'no_speech': bool(S.get('no_speech')), 'line_wrong': bool(S.get('line_wrong'))}

@app.get('/score')
def score(set_: str = Query(None, alias='set'), name: str = None, who: str = None, key: str = None):
    """the scoreboard: every take scored against its own label, and the totals. A person's own takes with the
       token their phone sent (who); everyone's with the key."""
    if not who:
        d = need_key(key)
        if d: return d
    items = list_takes(set_, name, who); rows = []; tot = {'false_alarm': 0, 'caught': 0, 'missed': 0, 'unsure': 0, 'claims': 0, 'waiting': 0, 'error': 0, 'stored': 0}
    for J in items:
        if not isinstance(J, dict) or 'id' not in J: continue
        try: sc = score_take(J)
        except Exception as e: sc = {'state': 'error', 'why': 'scoring: ' + str(e)[:120]}
        rows.append({'id': J['id'], 'task': J.get('task'), 'label': J.get('label'), 'words': J.get('words'), 'do': J.get('do'), 'labels': J.get('labels'), 'note': J.get('note'), 'name': J.get('name'), 't': J.get('t'), **sc})
        if sc['state'] == 'scored':
            for k, v in sc['tally'].items(): tot[k] = tot.get(k, 0) + v
        else: tot[sc['state']] += 1
    return {'n': len(rows), 'totals': tot, 'rows': rows}

@app.get('/report')
def report(set_: str = Query(None, alias='set'), key: str = None):
    """the report card (after Iqra'Eval's planted-mistake test sets): every graded booth take scored against what the
       person said they did, summed per kind of take and per person. caught / missed / planted_unsure count the planted
       mistakes, and caught_rate is over those three (v7.2: a word read right that was not heard clearly counted as a mistake
       that got away: a right take with one such word had a rate of 0); false alarms count notes on things done right;
       claims are notes nobody has judged yet."""
    d = need_key(key)
    if d: return d
    by_do, by_who = {}, {}
    def add(D, k, sc):
        R = D.setdefault(k, {'takes': 0, 'scored': 0, 'false_alarm': 0, 'caught': 0, 'missed': 0, 'unsure': 0, 'claims': 0})
        R['takes'] += 1
        if sc.get('state') == 'scored':
            R['scored'] += 1
            for kk, v in sc['tally'].items(): R[kk] = R.get(kk, 0) + v
    for J in list_takes(set_):
        if not isinstance(J, dict) or 'id' not in J: continue
        try: sc = score_take(J)
        except Exception: continue
        add(by_do, str(J.get('do') or 'right'), sc); add(by_who, str(J.get('name') or '?'), sc)   # (v7.2: as text)
    for D in (by_do, by_who):
        for R in D.values():
            planted = R['caught'] + R['missed'] + R.get('planted_unsure', 0)
            R['caught_rate'] = round(R['caught'] / planted, 3) if planted else None
    right = by_do.get('right') or {}
    return {'set': set_, 'by_do': by_do, 'by_who': by_who,
            'false_alarms_per_right_take': round(right.get('false_alarm', 0) / right['scored'], 3) if right.get('scored') else None}
