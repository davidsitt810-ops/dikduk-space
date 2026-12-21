"""A take as a phone in a room would send it — exam_voice.py's DEGRADE, as a module for the other runners (the same
lines; exam_voice.py keeps its own copy for now): a small room's early echoes, pink noise under the singing, Opus.
  parts('phone') -> room, snr=20, kbps=24      parts('noisy') -> room, snr=10, kbps=24      or 'room,snr=15,kbps=64' ...
  degrade(wav bytes, seed, DG) -> wav bytes (16 kHz mono)
Trials on SUNG takes (LAB_NOTES §46) — the take itself changed first, before any room or noise:
  tempo=1.25 (faster, the pitch kept: ffmpeg atempo), pitch=-3 (semitones, the tempo kept: rubberband), hp=200 (high-pass, Hz)
(Dec 20, LAB_NOTES §60) A take as a PHONE CALL carries it — the kids' hotline question:
  parts('tel') -> the telephone line alone: the band (300 to 3,400 Hz, fourth-order skirts), 8 kHz, a mobile codec (GSM 06.10
  full rate, 13 kbit/s: the nearest ffmpeg's libgsm has to a cell call), then G.711 mu-law as the network and a call
  recording carry it; back to 16 kHz. No noise, no room. 'room,snr=20,tel': a phone in a room, then the line (in Opus's place)."""
import subprocess

def _ff(args, data):
    r = subprocess.run(['ffmpeg', '-v', 'error'] + args, input=data, capture_output=True, timeout=120)
    if r.returncode != 0 or not r.stdout: raise RuntimeError('ffmpeg: ' + r.stderr.decode('utf-8', 'replace')[:200])
    return r.stdout
def tel_line(pcm):
    """pcm s16le 16 kHz mono -> the same through the telephone line (the same number of samples, to a frame)"""
    gsm = _ff(['-f', 's16le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0', '-af', 'highpass=f=300,highpass=f=300,lowpass=f=3400,lowpass=f=3400', '-ar', '8000', '-ac', '1', '-c:a', 'libgsm', '-f', 'gsm', 'pipe:1'], pcm)
    mu = _ff(['-f', 'gsm', '-ar', '8000', '-i', 'pipe:0', '-ar', '8000', '-ac', '1', '-c:a', 'pcm_mulaw', '-f', 'mulaw', 'pipe:1'], gsm)
    return _ff(['-f', 'mulaw', '-ar', '8000', '-ac', '1', '-i', 'pipe:0', '-ar', '16000', '-ac', '1', '-f', 's16le', 'pipe:1'], mu)
def _wav(pcm): return _ff(['-f', 's16le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0', '-f', 'wav', 'pipe:1'], pcm)

def pre(wav, DG):
    af = []
    if DG.get('pitch'): af.append(f"rubberband=pitch={2 ** (DG['pitch'] / 12):.5f}")
    if DG.get('tempo') and DG['tempo'] != 1: af.append(f"atempo={DG['tempo']}")
    if DG.get('hp'): af.append(f"highpass=f={int(DG['hp'])}")
    if not af: return wav
    return subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-af', ','.join(af), '-ac', '1', '-ar', '16000', '-f', 'wav', 'pipe:1'], input=wav, capture_output=True, timeout=120).stdout

def parts(spec):
    DG = {}
    for part in {'phone': 'room,snr=20,kbps=24', 'noisy': 'room,snr=10,kbps=24'}.get(spec, spec).split(','):
        k, _, v = part.partition('='); DG[k] = float(v) if v else 1.0
    assert DG and set(DG) <= {'room', 'snr', 'kbps', 'tempo', 'pitch', 'hp', 'tel'} and not ('tel' in DG and 'kbps' in DG), f'phone, noisy, tel, or parts of room,snr=<dB>,kbps=<n>,tempo=<x>,pitch=<semitones>,hp=<Hz>,tel: {spec}'
    return DG

def degrade(wav, seed, DG):
    import numpy as np
    wav = pre(wav, DG)
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 's16le', 'pipe:1'], input=wav, capture_output=True, timeout=120).stdout
    if set(DG) == {'tel'}: return _wav(tel_line(pcm))   # the line alone, the take's own level untouched (as §60 ran it)
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32); sr = 16000
    if len(x) < sr // 10: return wav
    y = x.copy()
    if DG.get('room'):
        for ms, g in ((11, .35), (23, .22), (37, .14), (53, .08)):   # early reflections of a small room
            d = int(sr * ms / 1000); y[d:] += g * x[:-d]
    if 'snr' in DG:
        n = len(y); rng = np.random.default_rng(seed); f = np.fft.rfftfreq(n, 1 / sr)
        spec = rng.normal(size=len(f)) + 1j * rng.normal(size=len(f)); spec[0] = 0; spec[1:] /= np.sqrt(f[1:])   # pink: power 1/f
        noise = np.fft.irfft(spec, n).astype(np.float32)
        e = (y[: n // 320 * 320].reshape(-1, 320) ** 2).mean(1); act = e[e >= .2 * np.percentile(e, 95)]   # the singing's own level
        y = y + noise * np.sqrt(float(act.mean()) / max(1e-9, float((noise ** 2).mean())) / 10 ** (DG['snr'] / 10))
    y = y * min(1.0, 30000 / max(1.0, float(np.abs(y).max())))
    raw = np.clip(y, -32768, 32767).astype(np.int16).tobytes()
    if DG.get('tel'): return _wav(tel_line(raw))
    if 'kbps' in DG:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0', '-c:a', 'libopus', '-b:a', f'{int(DG["kbps"])}k', '-f', 'ogg', 'pipe:1'],
                             input=raw, capture_output=True, timeout=120).stdout
        return subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 'wav', 'pipe:1'], input=raw, capture_output=True, timeout=120).stdout
    return subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0', '-f', 'wav', 'pipe:1'], input=raw, capture_output=True, timeout=120).stdout
