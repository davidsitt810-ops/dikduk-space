"""The Name's two readings (nikud.read_name, v6.0), without models: it is read "Adonai" — and "Elohim" where it is
pointed so (a hiriq under its vav: אֲדֹנָי יֱהֹוִה). On the site's own Tehillim text: exactly the eight known pesukim
carry the second reading, each parses to the letters and vowels of "Elohim" (after its prefix, if any), and every other
Name in the 150 perakim still parses to "Adonai". (The server listens for the letters the parse gives: app.read_by_nikud.)
And (v7.2) the same file's times: every pasuk has one place in its recording, and none is long enough for another pasuk or a second reading."""
import os, sys, json, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
import nikud as NK
fails = []
def need(ok, *what):
    if not ok: fails.append(what)
    print('  ', 'ok ' if ok else 'BAD', *what)
S = json.load(open(os.path.join(ROOT, 'lyrics_tehillim.json'), encoding='utf-8'))['s']
KNOWN = {(68, 21), (69, 7), (71, 5), (71, 16), (73, 28), (109, 21), (140, 8), (141, 8)}
found = set(); two = []; adonai = bad_adonai = 0
for key, v in S.items():
    n = int(key[1:])
    for i, ln in enumerate(v.get('ln') or []):
        pv = NK.parse_verse(ln); plain = (v.get('l') or [None] * (i + 1))[i]
        for w, letters, units in pv:
            two += [(n, i + 1, letters) for u in units if u.get('also')]
            if not NK.NAME.search(w): continue
            vow = [u['c'] for u in units if u['kind'] == 'vowel']
            if NK.name_elohim(w):
                found.add((n, i + 1))
                need(letters.endswith('אלהימ') and vow[-3:] == ['E', 'O', 'I'], f'{n}:{i + 1} {w} is read Elohim', letters, vow)
            else:
                adonai += 1; bad_adonai += not (letters.endswith('דני') and vow[-2:] == ['O', 'A'])
need(found == KNOWN, 'the Name is pointed for "Elohim" in exactly the eight known pesukim of Tehillim', sorted(found ^ KNOWN))
need(two == [(35, 10, 'כל')], 'one vowel of the site\'s own Tehillim is right two ways (v7.2): "kal" or "kol atsmotai tomarna", not 22:15 and 22:18', two)
need(adonai > 600 and bad_adonai == 0, f'every other Name ({adonai}) is read Adonai', bad_adonai)
for w, want in (('יֱהֹוִה', 'אלהימ'), ('וְלֵיהֹוִה', 'ולאלהימ'), ('יְהֹוָה', 'אדני'), ('לַיהֹוָה', 'לאדני'), ('בַּיהֹוָה', 'באדני')):
    need(NK.parse_word(w)[0] == want, w, '->', NK.parse_word(w)[0])
V = lambda w: ''.join(u['c'] for u in NK.parse_word(w)[1] if u['kind'] == 'vowel')
for w, want in (('לַיהֹוָה', 'AOA'), ('וּבַיהֹוָה', 'UAOA'), ('מֵיְהֹוָה', 'EAOA'), ('וּמֵיְהֹוָה', 'UEAOA'), ('שֶׁיְהֹוָה', 'EAOA')):   # (v7.2) 144:15, 33:8, 37:23, 37:39
    need(V(w) == want, 'its first "a" is said after another vowel (me-adonai), not after la-, ba-', w, V(w))
print('the other words nikud.py read with a vowel too many or too few (v7.2):')
for w, want in (('יְרוּשָׁלַ\u034fִם', 'UAAI'), ('יְרוּשָׁלִַם', 'UAAI'), ('בִּירוּשָׁלָ\u034fִם', 'IUAAI'), ('הַוּוֹת', 'AO'), ('קִוּוּ', 'IU'), ('וַיִּתְאַוּוּ', 'AIAU'), ('רוּחַ', 'UA'), ('יִשְׁתַּחֲווּ', 'IAAU'), ('עָשֹוּ', 'AOU')):
    need(V(w) == want, w, V(w))
for w in ('עָוֹן', 'עֲוֺן', 'מִצְוֹת'): u = NK.parse_word(w)[1]; need([x['c'] for x in u if x['k'] == len(NK.parse_word(w)[0]) - 2] == ['ו', 'O'], w, 'its vav is a letter with an "o"', [x['c'] for x in u])
for w in ('שָׁלוֹם', 'רִאשׁוֹן', 'אוֹר'): u = NK.parse_word(w)[1]; need(not any(x['c'] == 'ו' for x in u) and 'O' in V(w), w, 'and here it is only the "o"', [x['c'] for x in u])
print('the places of the pesukim in the recordings (v7.2): the two of perek 39 below held a minute of other pesukim each, 8 times as slow as their perek')
T = {}
for key, v in S.items():
    for f, ev in v['t'].items():
        E = [tuple(map(int, x.split(','))) for x in ev.split(';') if x]; ks = [k for _, k in E if k >= 0]
        if any(a >= b for (a, _), (b, _) in zip(E, E[1:])) or len(set(ks)) < len(ks) or not all(k < len(v['l']) for k in ks): need(False, key, 'its times do not rise, or a pasuk has two places')
        P = {k: (a / 10, b / 10, (b - a) / len(re.findall('[א-ת]', v['l'][k]))) for (a, k), (b, _) in zip(E, E[1:]) if k >= 0}; m = sorted(x[2] for x in P.values())[len(P) // 2]
        T.update({(key, k + 1): (a, b, x / m) for k, (a, b, x) in P.items()})
slow = sorted(((round(x[2], 2), *k) for k, x in T.items()), reverse=True)
need(len(T) == 2364 and slow[0][0] < 2, 'no pasuk is read twice as slow, letter for letter, as its perek (it would hold a second reading, or another pasuk)', len(T), slow[:3])
for k, want in ((('t39', 3), (15.9, 21.1)), (('t39', 4), (21.1, 28.8)), (('t150', 5), (24.7, 30.9))): need(T[k][:2] == want, k, 'as found by ear in the silences of the recording', T[k][:2])   # 150:5 ran on into the first of the two readings of 150:6
# (v7.2) as a siddur prints it: where one letter stands for the Name the line is not asked what was left out or put in; a letter changed in it is asked as it is said
L = [ln for v in S.values() for ln in v.get('ln') or []]
need(len(L) > 2500 and not any(NK.NAME_CUT.search(x) for x in L), f'none of the {len(L)} pesukim has the Name cut short')
need(not any(NK.name_spelled(w) != w for x in L for w in x.replace('־', ' ').split()), 'and no word of theirs is changed')
for x in ('הוֹדוּ לַה׳ כִּי טוֹב', 'הַלְלוּ עַבְדֵי ה׳', "מִי כַּה' אֱלֹהֵינוּ", 'אֵלֶיךָ יְ הֹוָה נַפְשִׁי', 'וַה׳ פָּקַד', "מֵה' מִצְעֲדֵי גֶבֶר", "שֶׁה' אֱלֹהֵיהֶם", 'אֶת־ה'): need(NK.NAME_CUT.search(x), 'the Name cut short:', x)
for x in ('וְהִנֵּה לָהּ בֵן', 'הֲלֹא הִיא בָּהּ', 'הָאֵל הַגָּדוֹל', 'לֹא יִירָא הָעָם'): need(not NK.NAME_CUT.search(x), 'nothing cut short:', x)
for w, want in (('אֱלֹקִים', 'אֱלֹהִים'), ('אֱלוֹקֵינוּ', 'אֱלוֹהֵינוּ'), ('וֵאלֹקֵי', 'וֵאלֹהֵי'), ('הַקֵּל', 'הַאֵּל'), ('צְבָקוֹת', 'צְבָאוֹת'), ('קַל', 'קַל'), ('חֻקִּים', 'חֻקִּים'), ('אֱלֹהִים', 'אֱלֹהִים')): need(NK.name_spelled(w) == want, w, '->', NK.name_spelled(w))
print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
