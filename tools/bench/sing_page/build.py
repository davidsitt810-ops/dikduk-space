"""build.py <data.json> <out.html>: a private page to LOOK at the times that tools/autosync.py finds: a recording plays and its words light up; a switch shows the site's own line times; a yes / mostly / no is kept in the page's
own store. data.json: [{id, pz, rec, title, src (an mp3 beside the page), len, auto: [{k, c, w: [[word, seconds or null]], e}], taps: [[seconds, line or -1, words]]}]. No recording is kept in this repo."""
import json, os, sys
D = json.load(open(sys.argv[1], encoding='utf-8')); T = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template.html'), encoding='utf-8').read(); assert T.count('/*DATA*/') == 1
open(sys.argv[2], 'w', encoding='utf-8').write(T.replace('/*DATA*/', json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))); print(len(D), 'recordings on the page')
