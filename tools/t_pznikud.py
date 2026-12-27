"""A pizmon line's vowels as the checker reads them (pznikud.py, v6.6), without models and without the site's file:
the Name as the site writes it becomes the Name nikud.py knows (and is read Adonai); the kamats katan is written in
where a rule is sure and nowhere else (each rule's own examples, and the look-alikes it must leave alone); a mended
word is read "o" by nikud.py where it was read "a"; the file is taken gzipped or plain and anything else is no file;
and a line is found by its pizmon and its words only when its letters are the plain line's."""
import os, sys, gzip, json, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
import nikud as NK, pznikud as PZ
fails = []
def need(ok, *what):
    if not ok: fails.append(what)
    print('  ', 'ok ' if ok else 'BAD', *what)
def vowels(w): return [u['c'] for u in NK.parse_word(w)[1] if u['kind'] == 'vowel']
QK = PZ.QK

print('the Name')
for w, want in (('יְיָ', 'יְהֹוָה'), ('לַייָ', 'לַיהֹוָה'), ('לַיְיָ', 'לַיהֹוָה'), ('בַּייָ', 'בַּיהֹוָה'), ('כַּייָ', 'כַּיהֹוָה'), ('מֵיְיָ', 'מֵיְהֹוָה'), ('וַייָ', 'וַיהֹוָה'), ('יְיָ.', 'יְהֹוָה.'), ('וּבַייָ', 'וְבַּיהֹוָה')):
    got = PZ.name_word(w); need(got == want, w, '->', got)
    need(NK.parse_word(got)[0].endswith('אדני'), got, 'is read Adonai:', NK.parse_word(got)[0])
for w in ('חַיַּי', 'בְּחַיַּי', 'לִי', 'שַׁדַּי', 'יָם', 'עֵינַי', 'אֵלַי', 'גּוֹיִים'):
    need(PZ.name_word(w) == w, w, 'is not the Name and stays')

print('the kamats katan: written in')
YES = ['כָּל', 'בְּכָל', 'וּלְכָל', 'מִכָּל', 'שֶׁכָּל', 'וְכָל', 'כָל',                 # 1 the word kol
       'צָהֳרַיִם', 'פָּעֳלוֹ', 'אָהֳלִי', 'בְּאָהֳלָם', 'מִמָּחֳרַת',                         # 2 before a hataf kamats
       'קָדְשׁוֹ', 'קָדְשְׁךָ', 'בְּקָדְשׁוֹ', 'מָרְדְּכַי', 'חָכְמָה', 'בְּחָכְמָה', 'חָפְשִׁי', 'קָרְבָּן', 'הַקָּרְבָּן', 'עָנְיִי', 'אָזְנְךָ', 'אָרְחוֹת', 'יָפְיָהּ', 'עָרְלָתוֹ', 'מָתְנָיִם', 'שָׁרְשָׁם', 'חָדְשִׁי', 'אָמְנָם', 'יָחְנְךָ',   # 3 the stems
       'גָּדְלוֹ', 'גָּדְלְךָ', 'גָּדְלָךְ', 'וְגָבְהוֹ', 'עָצְמוֹ', 'בְּטָבְעוֹ',                                             # 3 ... with a noun's ending
       'שָׁמְרֵנִי', 'זָכְרֵנוּ', 'עָזְרֵם', 'פָּקְדֵהוּ', 'וְשָׁמְרֵהוּ', 'סָמְכֵנִי',                                        # 4 an imperative with its object
       'לְעָבְדוֹ', 'בְּשָׁכְבִי', 'בְּקָרְאִי', 'לְשָׁמְרָהּ', 'וּלְעָבְדוֹ', 'לְעָבְדְךָ']                                   # 5 an infinitive with its object
for w in YES:
    got = PZ.kk_word(w); n = got.count(QK)
    need(n == 1 and got.replace(QK, PZ.Q) == w, w, '->', got, f'({n} written in)')
    a, b = vowels(w), vowels(got)
    need(len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1 and ('A', 'O') in set(zip(a, b)), w, 'is read with one "a" become "o":', a, '->', b)

print('the kamats katan: left alone')
NO = ['מֻשְׂכָּל', 'הֵיכָל', 'מַאֲכָל', 'שֵׂכֶל', 'הַכֹּל', 'יָכֹל',                         # not the word kol
      'כָּאֳנִיָּה',                                                                           # the article before a hataf kamats
      'חָכְמוּ', 'גָּדְלוּ', 'גָּדְלָה', 'עָצְמוּ', 'יְקָרְבוּ',                                  # verbs
      'בָּרְכֵנִי', 'בָּרְכֵנוּ', 'בָּרְכֵם',                                                   # a pi'el's long "a"
      'בְּיָדְךָ', 'יָדְךָ', 'לְעָלְמֵי', 'בְּעָלְמָא', 'לְּלָיְלָה', 'לְבָרְכוֹ', 'מְחָרְפִים',       # not an infinitive with its object
      'שָׁמְרוּ', 'אָמְרוּ', 'לָךְ', 'עַמָּךְ', 'שָׁלוֹם', 'עוֹלָם', 'דָּבָר', 'בָּרוּךְ', 'הָעוֹלָם', 'אֲדֹנָי']   # everyday words with a plain kamats
for w in NO:
    need(PZ.kk_word(w) == w, w, 'stays', '' if PZ.kk_word(w) == w else '-> ' + PZ.kk_word(w))
need(PZ.kk_word('שָׁלוֹם.') == 'שָׁלוֹם.' and PZ.kk_word('כָּל.') == 'כ' + '\u05bc' + QK + 'ל.' or PZ.kk_word('כָּל.').count(QK) == 1, 'a period after the word is kept')

print('a line')
line = 'בְּכָל לֵב אוֹדֶה יְיָ. כִּי קָדְשׁוֹ עַמָּךְ'; got = PZ.mend(line)
need(got.count(QK) == 2 and 'יְהֹוָה.' in got and len(got.split()) == len(line.split()), 'mend:', got)
pv = NK.parse_verse(NK.clean_verse(got)); need(len(pv) == 7 and pv[3][1].endswith('אדני'), 'nikud.py parses it into the line\'s 7 words, the Name read Adonai', [p[1] for p in pv])
need(PZ.mend('') == '' and PZ.mend(None) == '', 'an empty line is an empty line')

print('(v6.8) the same line as somebody sings it who says "Hashem" (hashem):')
q, at = PZ.hashem(got); pq = NK.parse_verse(NK.clean_verse(q)); need(at == [3] and len(pq) == 7 and pq[3][1] == 'השמ' and [p[1] for i, p in enumerate(pq) if i != 3] == [p[1] for i, p in enumerate(pv) if i != 3], 'the Name alone changes, and the line keeps its words', q)
q, at = PZ.hashem(PZ.mend('לַייָ הַמְּלוּכָה וּמֵייָ חַסְדִּי')); need(at == [0, 2] and [p[1] for p in NK.parse_verse(NK.clean_verse(q))][0] == 'להשמ' and [p[1] for p in NK.parse_verse(NK.clean_verse(q))][2] == 'ומהשמ', 'after a prefix, and twice in a line', q)
need(PZ.hashem(PZ.mend('חַיֵּי עוֹלָם')) == (None, []) and PZ.hashem('') == (None, []) and PZ.hashem(None) == (None, []), 'a line without the Name has no second way')

print('the file')
doc = {'v': 1, 's': {'7': ['כָּל הָעוֹלָם', '', 'יְיָ מֶלֶךְ'], '34.9': ['שִׁיר חָדָשׁ']}}; raw = json.dumps(doc, ensure_ascii=False).encode('utf-8')
for name, data in (('plain JSON', raw), ('gzip', gzip.compress(raw)), ('a str', raw.decode('utf-8')), ('a dict', doc)):
    L = PZ.Lines(data); need(len(L) == 4 and L.line('7', 0).count(QK) == 1 and L.line(7, 2).startswith('יְהֹוָה'), name, 'is read:', len(L), 'lines')
for name, data in (('nothing', b''), ('not JSON', b'<html>no</html>'), ('a broken gzip', b'\x1f\x8b\x00\x01'), ('another shape', b'{"s": [1, 2]}'), ('a list', b'[1]')):
    need(len(PZ.Lines(data)) == 0 and PZ.Lines(data).line('7', 0) is None, name, 'is no file')
L = PZ.Lines(doc)
need(L.line('7', 1) is None and L.line('7', 9) is None and L.line('8', 0) is None and L.line('7', -1) is None, 'no line where the file has none (an empty line, past the end, another pizmon)')
he_words = lambda t: [w for w in re.split(r"[\s,.;:!?\"'()\[\]{}|/\\־-]+", str(t or '')) if re.search('[א-ת]', w)]
plain = ['כל העולם', 'שורה שניה', 'יי מלך']
need(L.find('7', ['כל', 'העולם'], plain, he_words) == L.line('7', 0), 'a line is found by its pizmon and its words')
need(L.find('7', ['יי', 'מלך'], plain, he_words) == L.line('7', 2), '... the Name\'s line too (the plain words write it יי)')
need(L.find('7', ['שורה', 'שניה'], plain, he_words) is None, '... not a line the file has empty')
need(L.find('7', ['מלים', 'אחרות'], plain, he_words) is None and L.find('9', ['כל', 'העולם'], plain, he_words) is None and L.find(None, ['כל'], plain, he_words) is None, '... not other words, another pizmon, or no pizmon')
need(PZ.Lines({'v': 1, 's': {'7': ['כָּל הָעֵדָה']}}).find('7', ['כל', 'העולם'], plain, he_words) is None, '... and not when the pointed line\'s letters are not the plain line\'s')
print('\nFAILS:' if fails else '\nALL GOOD', *fails, sep='\n  '); sys.exit(1 if fails else 0)
