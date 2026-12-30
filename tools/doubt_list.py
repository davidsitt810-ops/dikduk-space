"""The hazzan's clips that are doubtful, as the pages carry them (v6.62: DOUBT in static/index.html and static/embed.js).

The scan of every timed line (LAB_NOTES §49, tools/sync_findings.json) found 965 pieces of the archive's recordings that
do not sound like the line they are filed as (another line is sung there, or the piece is under 1.5 s). 803 of them are the
FIRST place of a line in a recording, the one the checker plays and holds the singer against. The pages show no ▶ on such a
line and check it on its words alone. An entry names the start and the end it was found at, so a line time mended on the site
(or a line number moved) no longer matches, and the line comes back by itself. The end is needed: three lines start at the same
tenth of a second in two recordings, and only one of the two clips is doubtful.
A clip somebody has listened to and found right: write "ok": true into its finding in sync_findings.json, then --write.

usage: doubt_list.py            do both pages carry the scan's list? (tools/t_static.py runs this)
       doubt_list.py --write    put the scan's list into both pages"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PAGES = [os.path.join(HERE, '..', 'static', f) for f in ('index.html', 'embed.js')]
AT = re.compile(r"(const DOUBT ?= ?new Set\(')([^']*)(')")

def scan():
    """the list as the pages write it: 'pizmon:line@start-end,line@start-end pizmon:…' (lines from 0, times in tenths of a second)"""
    by = {}
    for x in json.load(open(os.path.join(HERE, 'sync_findings.json'), encoding='utf-8'))['findings']:
        if x['first'] and not x.get('ok'): by.setdefault(x['pid'], set()).add((x['k'], round(x['t0'] * 10), round(x['t1'] * 10)))
    return ' '.join(p + ':' + ','.join(f'{k}@{a}-{b}' for k, a, b in sorted(by[p])) for p in sorted(by, key=lambda p: (int(p) if p.isdigit() else 10 ** 9, p)))

def problems():
    """-> what is wrong, in words (nothing: an empty list)"""
    want, out = scan(), []
    for f in PAGES:
        m = AT.findall(open(f, encoding='utf-8').read())
        if len(m) != 1 or m[0][1] != want: out.append(f"static/{os.path.basename(f)}: its list of doubtful hazzan clips is not tools/sync_findings.json's (python tools/doubt_list.py --write)")
    return out

if __name__ == '__main__':
    if '--write' in sys.argv[1:]:
        for f in PAGES:
            s = open(f, encoding='utf-8').read(); assert len(AT.findall(s)) == 1, f
            open(f, 'w', encoding='utf-8').write(AT.sub(lambda m: m.group(1) + scan() + m.group(3), s))
    P = problems(); n = sum(len(x.split(':')[1].split(',')) for x in scan().split(' '))
    print('\n'.join(P) if P else f'both pages carry the scan\'s list: {n} places in {len(scan().split(" "))} pizmonim'); sys.exit(1 if P else 0)
