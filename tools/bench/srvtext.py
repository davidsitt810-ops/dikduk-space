"""The server's own text-to-sounds lines (app.py: ALT, he_letters, he_read, he_words, skeleton ...) WITHOUT loading the server.

app.py loads its models as it is imported; a bench tool that only scores a line's text on log-probabilities it made
itself (sync_scan.py's second opinion) needs the few lines that turn a Hebrew word into the sounds asked of the phone
ear. They are read from app.py's source and run here, so they cannot drift from what the server does."""
import os, re, json, glob

def load(hf_home=None, repo=None):
    """-> a namespace with app.py's ALT, CONSONANTS, he_letters, he_read, he_words, skeleton and the phone model's VOCAB"""
    repo = repo or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    hf_home = hf_home or os.environ.get('HF_HOME') or os.path.expanduser('~/.cache/huggingface')
    src = open(os.path.join(repo, 'app.py'), encoding='utf-8').read()
    a = src.index("ALT = {'ב'"); b = src.index('# ---------------------------------------------------------------- audio in')
    v = sorted(glob.glob(os.path.join(hf_home, 'hub', 'models--facebook--wav2vec2-xlsr-53-espeak-cv-ft', 'snapshots', '*', 'vocab.json')))
    if not v: raise FileNotFoundError('the phone model is not in ' + hf_home)
    ns = {'re': re, 'VOCAB': json.load(open(v[-1], encoding='utf-8')), 'parse_verse': None}
    exec(compile(src[a:b], 'app.py[text]', 'exec'), ns)
    return ns
