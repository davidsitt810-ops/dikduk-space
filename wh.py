"""Whisper as a fourth ear, for SUNG lines (v6.4).

The three ears hear a sung word far less well than a read one (LAB_NOTES §45), and v6.3 answered by comparing the
take with the hazzan's own sound (like.py). Whisper (OpenAI's; Apache-2.0) brings two things more (§48):

  its opinion of the WORDS — it reads Hebrew. The decoder is handed the line's own words and asked, word by word,
      how likely each is GIVEN THE SOUND; the same question with no sound says what the words alone make likely.
      'g' is the difference: what the sound adds to the word (nats, the mean over the word's tokens). No alignment,
      no table of letters to sounds, no nikud — the unpointed line as the archive has it.
  its FRAMES — the encoder's layer LAYER, compared with the hazzan's along like.py's path, exactly as the phone
      model's layer is ('like', 'c', 'st').

On the sung exam's words, alone: a said word against a word of another line at AUC .90 by 'g' and .89 by its frames
(the best of the three ears .81, the phone model's frames .84).

The model is optional: DK_WHISPER = small (the default) | base | off. When it is off, or cannot be loaded, the
server answers as v6.3 did (words.py rates with the facts it is given). Whisper's window is 30 seconds whatever the
clip; here the window is cut to the clip (+ WIN_PAD of the padding's own silence, at least WIN_MIN) and the
encoder's layers are run on the shorter input: a quarter of the time, the same facts (§48).

(v6.5, §50) Its opinion of the words needs no hazzan: a line that comes without nikud and without one is heard too
(facts() with the take alone: 'g' and 'lp'; words.py's 'sungn'). And what it makes of the HAZZAN's clip under the
page's words ('gh') is the server's guard against a clip that is not the line (words.hazzan_doubt).

(v6.5.1) A load that fails is tried again (load()): the first start fetches the model, 1 GB for small, and a home
line can drop it. On David's Mac it broke at 84 MB of 967 (Dec 9) and v6.4 ran a day with no Whisper."""
import os, threading, time
import numpy as np
import like as LK

SIZE = (os.environ.get('DK_WHISPER') or 'small').strip().lower()
LAYER = {'base': 5, 'small': 10}      # of the encoder's 6 / 12: the layer whose frames tell a said word best (§48)
SR = 16000; SPF = 0.02                # Whisper's frames: 50 a second
MAX_S = 30.0; WIN_PAD = 1.0; WIN_MIN = 6.0
KEEP = (6,)                           # (v6.6) the encoder layers a caller may ask encode() to keep beside `layer` (sunghint.py: small's 6th of 12)


class Ear:
    def __init__(self, size=None, threads=None):
        import torch
        from transformers import WhisperFeatureExtractor, WhisperTokenizer, WhisperForConditionalGeneration
        if threads: torch.set_num_threads(threads)
        self.torch = torch; self.size = size or SIZE; name = os.environ.get('DK_WHISPER_MODEL') or ('openai/whisper-' + self.size)
        self.fe = WhisperFeatureExtractor.from_pretrained(name); self.tok = WhisperTokenizer.from_pretrained(name, language='he', task='transcribe')
        self.m = WhisperForConditionalGeneration.from_pretrained(name).eval()
        self.layer = LAYER.get(self.size, max(1, self.m.config.encoder_layers - 2)); self.rev = getattr(self.m.config, '_commit_hash', None)
        self.pre = list(self.tok.prefix_tokens); self.eot = self.tok.eos_token_id; self.lock = threading.Lock(); self._tok = {}; self._lp0 = {}
        self.null = self.encode(np.zeros(2 * SR, dtype=np.float32), full=True)[0]   # no sound (the full window, as the model was made)

    def encode(self, x, full=False, keep=None):
        """a clip -> (the encoder's last layer (1, T, width), layer `layer` over the clip's own length (n, width) as numpy).
           (v6.6) keep: a dict that gets the frames of the layers in KEEP too ({6: (n, width)}), for the sung-vowel hint
           (sunghint.py's 'w6' ear) — the same pass, nothing run twice"""
        torch = self.torch; x = np.asarray(x, dtype=np.float32)[:int(MAX_S * SR)]; n = max(1, min(1500, int(np.ceil(x.shape[0] / 320)))); enc = self.m.model.encoder
        feat = self.fe(x, sampling_rate=SR, return_tensors='pt').input_features
        with torch.inference_mode(), self.lock:
            if full:
                e = enc(feat, output_hidden_states=True); return e.last_hidden_state, e.hidden_states[self.layer][0, :n].float().numpy()
            m = int(min(feat.shape[-1], max(WIN_MIN * 100, np.ceil(x.shape[0] / 160) + WIN_PAD * 100))); m += m % 2
            h = torch.nn.functional.gelu(enc.conv1(feat[:, :, :m])); h = torch.nn.functional.gelu(enc.conv2(h)).permute(0, 2, 1)
            h = h + enc.embed_positions.weight[:h.shape[1]]; mid = None
            for i, layer in enumerate(enc.layers, 1):
                h = layer(h, None, None)[0]
                if i == self.layer: mid = h
                if keep is not None and i in KEEP: keep[i] = h[0, :n].float().numpy()
            last = enc.layer_norm(h)
            return last, (last if self.layer == len(enc.layers) else mid)[0, :n].float().numpy()

    def toks(self, w):
        if w not in self._tok: self._tok[w] = self.tok.encode(' ' + w, add_special_tokens=False)
        return self._tok[w]

    def words(self, enc, words):
        """per word: the mean log-probability of its tokens, given the sound (enc) and the words before it"""
        torch = self.torch; T = [self.toks(w) for w in words]; flat = [t for ts in T for t in ts]
        if not flat: return [None] * len(words)
        with torch.inference_mode(), self.lock:
            # (use_cache=False: the decoder's cache is not asked for; kept, its tensors were freed only when Python's collector came round)
            lg = torch.log_softmax(self.m(encoder_outputs=(enc,), decoder_input_ids=torch.tensor([self.pre + flat]), use_cache=False).logits[0].float(), -1).numpy()
        out = []; p = len(self.pre) - 1
        for ts in T:
            out.append(round(float(np.mean([lg[p + k, t] for k, t in enumerate(ts)])), 4) if ts else None); p += len(ts)
        return out

    def words0(self, words):
        """the same with no sound: what the words alone make likely (kept per line)"""
        k = tuple(words)
        if k not in self._lp0:
            if len(self._lp0) > 2000: self._lp0.clear()
            self._lp0[k] = self.words(self.null, words)
        return self._lp0[k]

    def heard(self, enc, words):
        """what encode() gave for a clip, and the line's words as Whisper is asked for them (app.whisper_words: the Name
           by its sound) -> {'feat': the layer's frames as like.feat keeps them (n, DIM) float16, 'lp': [...], 'lp0': [...]}"""
        last, mid = enc
        return {'feat': LK.feat(mid), 'lp': self.words(last, words), 'lp0': self.words0(words), 'size': self.size}

    def hear(self, x, words, keep=None):
        """a clip and its line's words -> heard(); None when the clip is longer than Whisper's window (or has no sound to speak of)"""
        if len(x) > MAX_S * SR or len(x) < 0.3 * SR: return None
        return self.heard(self.encode(x, keep=keep), words)


def gains(lp, lp0):
    return [None if (a is None or b is None) else round(a - b, 3) for a, b in zip(lp, lp0)]


def sound_at(nb, spf_ref, n):
    """the hazzan's sound per frame (like.sound, at the phone model's frame rate) read at Whisper's n frames"""
    nb = np.asarray(nb, dtype=np.float32)
    if nb.shape[0] == 0: return np.ones(n, dtype=np.float32)
    return nb[np.minimum((np.arange(n) * SPF / spf_ref).astype(int), nb.shape[0] - 1)]


def facts(take, ref=None, nb=None, spf_ref=None, ref_words=None):
    """take, ref: what hear() gave for the take and for the hazzan's line (ref None: a line with no hazzan, or one whose
       line Whisper could not hear — v6.5); nb, spf_ref: the hazzan's sound per frame of the phone model and that
       model's seconds per frame; ref_words: the hazzan's words with their times in his line
       -> {'size': which Whisper heard it, 'g': what the sound adds to each word in the take, 'lp': the take's
           log-probabilities — and with a hazzan: 'gh': the same as g in the hazzan's own line, 'like': per word
           {'like', 'c', 'st'} on Whisper's frames}"""
    out = {'size': take.get('size'), 'g': gains(take['lp'], take['lp0']), 'lp': [None if v is None else round(v, 3) for v in take['lp']]}
    if ref is not None:
        lk = LK.against(take['feat'], ref['feat'], sound_at(nb if nb is not None else [], spf_ref or SPF, ref['feat'].shape[0]), SPF, SPF, ref_words)
        out['gh'] = gains(ref['lp'], ref['lp0']); out['like'] = [{k: d.get(k) for k in ('like', 'c', 'st')} for d in lk]
    return out


_EAR = None; _WHY = None; _LOAD = threading.Lock(); _TRIED = 0; _AGAIN = False
TRIES = int(os.environ.get('DK_WHISPER_TRIES') or 30); PAUSE = float(os.environ.get('DK_WHISPER_PAUSE') or 15.0); PAUSE_MAX = 60.0
NO_RETRY = ('ImportError', 'ModuleNotFoundError')   # a missing package does not mend itself

def ear():
    """the ear, loaded on first use; None when Whisper is off or could not be loaded (why() says which)"""
    global _EAR, _WHY, _TRIED
    if _EAR is not None or _WHY is not None: return _EAR
    with _LOAD:
        if _EAR is None and _WHY is None:
            if SIZE in ('', 'off', '0', 'no', 'none'): _WHY = 'off'
            else:
                _TRIED += 1
                try: _EAR = Ear(SIZE)
                except Exception as e: _WHY = f'{type(e).__name__}: {str(e)[:200]}'
    return _EAR

def load(tries=None, pause=None, sleep=time.sleep, log=print):
    """(v6.5.1) the server's start: the ear, and a load that FAILED is tried again — `tries` times in all, a longer
    wait before each (pause, 2 x pause, ... up to PAUSE_MAX: half an hour of trying as it is set). ear() keeps its
    first answer, and that was the fault: a fetch that broke once left the server without Whisper until its next
    start, and only /health said so. A fetch that is tried again goes on where it stopped (the hub keeps the part
    it has), so many tries are worth having: a line that drops every 84 MB needs twelve of them for the 967.
    Not tried again: Whisper off, a missing package. A check that comes while it waits is answered without Whisper."""
    global _WHY, _AGAIN
    tries = TRIES if tries is None else int(tries); pause = PAUSE if pause is None else float(pause)
    try:
        for k in range(max(1, tries)):
            e = ear()
            if e is not None or _WHY == 'off' or (_WHY or '').startswith(NO_RETRY) or k + 1 >= tries: break
            _AGAIN = True
            nap = min(pause * (k + 1), max(pause, PAUSE_MAX))
            if log: log(f'whisper: not loaded ({_WHY}); try {k + 2} of {tries} in {nap:.0f} s', flush=True)
            sleep(nap)
            with _LOAD:
                if _EAR is None: _WHY = None
    finally: _AGAIN = False
    if log and _EAR is None and _WHY != 'off': log(f'whisper: NOT loaded after {_TRIED} tries ({_WHY}); the server answers without it', flush=True)
    return _EAR

def why(): return _WHY

def state():
    """for /health: the ear that is loaded, or why there is none (and whether load() is still at it)"""
    e = _EAR
    if e is not None: return {'size': e.size, 'layer': e.layer, 'rev': e.rev, 'tries': _TRIED}
    return {'size': None, 'why': _WHY or 'loading', 'tries': _TRIED, 'again': bool(_AGAIN)}

def ready():
    """the ear if it is loaded already (a server answers the checks that come before it is, without it)"""
    return _EAR
