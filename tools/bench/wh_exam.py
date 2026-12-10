"""Whisper's facts for sung exams that were run on a server without Whisper (v6.3's answers) — made here with the
server's own lines (wh.py: encode, heard, facts; app.whisper_words) on the same audio the exam sent, and written
into a copy of the exam, so wordfit.py, wordmarks.py and replay.py read it as the answers of a v6.4 server.

    wh_exam.py <second recordings dir> <the server's cache dir> <feat dir> '<exam>[:<DEGRADE as it was run>][><out name>]' ...

<feat dir>: like_lab.py feat's (the hazzan's sound per frame of the phone model: 'post', 'blank', 'spf' of H_<key>.npz;
a hazzan line without it is weighed evenly). The out name is the exam's with pz3 -> pz4 unless given. A take already
in the out file is skipped. Needs torch and the Whisper model in HF_HOME (DK_WHISPER=small | base).  THREADS=1"""
import sys, os, json, hashlib, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import numpy as np
import srvtext, like_lab as LL, exam_pizmon as EP, replay as RP
import wh as WH
SR = 16000; V = os.environ.get('DK_LAB_V') or '.'

def main(mp3, cache, FD, specs):
    import degrade as DGM
    T = srvtext.load(); he_words, whisper_words = T['he_words'], T['whisper_words']; E = WH.Ear(threads=int(os.environ.get('THREADS', '1')))
    print(f'Whisper {E.size} (layer {E.layer}; rev {str(E.rev)[:8]})', flush=True)
    jobs = []
    for spec in specs:
        spec, _, out = spec.partition('>'); name, _, dg = spec.partition(':'); out = out or name.replace('pz3', 'pz4')
        assert out != name, 'the out name must differ from the exam\'s'
        P = os.path.join(V, f'exam_{out}.full.jsonl'); have = set()
        if os.path.exists(P):
            for l in open(P, encoding='utf-8'):
                try: r = json.loads(l); have.add((r['per'], r['ps']))
                except ValueError: pass
        for r in RP.load(name):
            if (r['per'], r['ps']) not in have: jobs.append((r['per'], r['ps'], name, dg, P, r))
    jobs.sort(key=lambda j: j[:4]); t0 = time.time(); done = 0; HAZ = {}; ENC = {}; REF = {}
    def hazzan(b, a, z):   # as app.ref_seg cuts his line
        if b not in HAZ:
            HAZ.clear(); raw = open(os.path.join(cache, 'mp3_' + hashlib.sha1(b.encode()).hexdigest()), 'rb').read()
            HAZ[b] = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], input=raw, capture_output=True, timeout=300).stdout, dtype=np.float32)
        a = max(0.0, a); return HAZ[b][int(a * SR):int(min(z, a + 60) * SR)]
    def take_audio(r, dg):   # as exam_pizmon.py sent it
        jb = r['job']; path = os.path.join(mp3, jb['o']); pcm = EP.clip(path, jb['to'][0] - .25, jb['to'][1] + .25)
        if r.get('skip_t'): pcm = EP.cut_out(pcm, *r['skip_t'])
        if r.get('repl'):
            rp = r['repl']; base = max(0.0, rp['to'][0] - .25); pcm = EP.put_in(pcm, rp['hole'][0], rp['hole'][1], EP.clip(path, base + rp['t'][0], base + rp['t'][1]))
        wav = EP.wav_of(pcm)
        if dg: wav = DGM.degrade(wav, r['per'] * 1000 + r['ps'], DGM.parts(dg))
        # (the server decodes what it is sent: app.decode_audio — 16 kHz mono floats)
        return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], input=wav, capture_output=True, timeout=120).stdout, dtype=np.float32)
    for per, ps, name, dg, P, r in jobs:
        jb = r['job']; out = r['out']; W = whisper_words(he_words(jb['words'])); RW = (out.get('ref') or {}).get('words') or []
        if len(W) != len(out['take']['words']) or len(RW) != len(W): continue
        kt = (jb['o'], tuple(jb['to']), str(r.get('skip_t')), json.dumps(r.get('repl'), sort_keys=True), dg)
        if kt not in ENC:
            if len(ENC) > 6: ENC.clear()
            x = take_audio(r, dg); ENC[kt] = E.encode(x) if 0.3 * SR <= len(x) <= WH.MAX_S * SR else None
        kh = (jb['b'], tuple(jb['tb']), tuple(W))
        if kh not in REF:
            if len(REF) > 6: REF.clear()
            x = hazzan(jb['b'], *jb['tb']); REF[kh] = E.heard(E.encode(x), W) if 0.3 * SR <= len(x) <= WH.MAX_S * SR else None
        if ENC[kt] is not None and REF[kh] is not None:
            p = os.path.join(FD, LL.key_haz(jb) + '.npz')
            if os.path.exists(p):
                with np.load(p) as z: nb = 1.0 - z['post'][:, int(z['blank'])].astype(np.float32); spf = float(z['spf'])
            else: nb = np.ones(REF[kh]['feat'].shape[0], dtype=np.float32); spf = WH.SPF
            out['wh'] = WH.facts(E.heard(ENC[kt], W), REF[kh], nb, spf, RW)
        with open(P, 'a', encoding='utf-8') as fl: fl.write(json.dumps(r, ensure_ascii=False) + '\n')
        done += 1
        if done % 25 == 0: print(f'  {done}/{len(jobs)}  [{int(time.time() - t0)} s]', flush=True)
    print(f'{done} takes with Whisper\'s facts  [{int(time.time() - t0)} s]')

if __name__ == '__main__':
    if len(sys.argv) < 5: print(__doc__)
    else: main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
