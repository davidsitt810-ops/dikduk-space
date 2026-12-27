"""A pizmon line's vowels as the checker reads them (pznikud.py, v6.6), without models and without the site's file:
the Name as the site writes it becomes the Name nikud.py knows (and is read Adonai); the kamats katan is written in
where a rule is sure and nowhere else (each rule's own examples, and the look-alikes it must leave alone); a mended
word is read "o" by nikud.py where it was read "a"; the file is taken gzipped or plain and anything else is no file;
and a line is found by its pizmon and its words only when its letters are the plain line's. (v7.2) And a line somebody
pasted (any_line): where its text does not tell the two kamats apart, both are right."""
import os, sys, ast, gzip, json, re, types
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
for w in ('חַיַּי', 'בְּחַיַּי', 'לִי', 'שַׁדַּי', 'יָם', 'עֵינַי', 'אֵלַי', 'גּוֹיִים', 'וֶהְיִי', 'בִּכְיִי', 'לְוִיַי', 'הֲיִי'):   # (v7.2) the last four: יי with a vowel of its own
    need(PZ.name_word(w) == w, w, 'is not the Name and stays')

print('the kamats katan: written in')
YES = ['כָּל', 'בְּכָל', 'וּלְכָל', 'מִכָּל', 'שֶׁכָּל', 'וְכָל', 'כָל', 'דְכָל', 'וּדְכָל',   # 1 the word kol
       'צָהֳרַיִם', 'פָּעֳלוֹ', 'אָהֳלִי', 'בְּאָהֳלָם', 'מִמָּחֳרַת',                         # 2 before a hataf kamats
       'קָדְשׁוֹ', 'קָדְשְׁךָ', 'בְּקָדְשׁוֹ', 'מָרְדְּכַי', 'חָכְמָה', 'בְּחָכְמָה', 'חָפְשִׁי', 'קָרְבָּן', 'הַקָּרְבָּן', 'עָנְיִי', 'אָזְנְךָ', 'אָרְחוֹת', 'יָפְיָהּ', 'עָרְלָתוֹ', 'מָתְנָיִם', 'שָׁרְשָׁם', 'חָדְשִׁי', 'אָמְנָם', 'יָחְנְךָ',   # 3 the stems
       'גָּדְלוֹ', 'גָּדְלְךָ', 'גָּדְלָךְ', 'וְגָבְהוֹ', 'עָצְמוֹ', 'בְּטָבְעוֹ', 'וְתָקְפָּא',                                 # 3 ... with a noun's ending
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
      'לְמָעְלָה', 'לְשָׁרְתֶךָ', 'לְגָרְשָׁהּ', 'וּלְהָלְאָה', 'לְדָרְיָוֶשׁ', 'וְקָרְבֵנוּ', 'מָתְנוּ', 'וְיָשְׁפֵה', 'דָּיְרֵי', 'בְּהִקָּדְשִׁי',   # (v7.2) wrongly written in until now, by the Tanakh's own signs
      'מִדָּ֣לְיָ֔ו', 'בְּיָ֑הְצָה', 'בְּחָרְפָ֤ם', 'גָּבְהָ֣א', 'לְיָדְעֵ֥י', 'לְאָ֣שְׁפַיָּ֔א',                              # (v7.2) ... and six pesukim more (Num 24:7, Judg 11:20, II Sam 23:9, Ezek 31:5, Dan 2:21, 5:7)
      'חָֽנְנֵנִי', 'לְמָֽעְלָה', 'וְהָאֳנִיָּה', 'הָעֳמָרִים', 'בָּמֳתֵי',                             # (v7.2) ... a meteg says "long"; a letter in front that may hold the article's kamats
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
print('a line somebody pasted (v7.2: any_line)')
import shva as SH, vowels as VW
def both_of(line): return [''.join(u['c'] + ('/' + u['also'] if u.get('also') else '') for u in us if u['kind'] == 'vowel') for _, _, us in NK.parse_verse(PZ.any_line(line))]
for line, want in (('בָּרוּךְ יי יוֹם יוֹם יַעֲמָס לָנוּ', ['AU', 'AOA', 'O', 'O', 'AAA/O', 'AU']), ('תְּהִלָּה לְדָוִד בְּכָל יוֹם', ['IA', 'AI', 'O', 'O']), ('הִשְׁתַּחֲווּ לַייָ בְּהַדְרַת קֹדֶשׁ', ['IAAU', 'AOA', 'AA', 'OE']),
                   ('יַעֲנֵנוּ בְיוֹם קָרְאֵנוּ', ['AAEU', 'O', 'A/OEU']), ('בִּשְׁמֵי קָדָשִׁים', ['IE', 'A/OAI']), ('בְּרָן יַחַד כּוֹכְבֵי בֹקֶר', ['A/O', 'AA', 'OE', 'OE']), ('וַיָּקָם עָזִּי', ['AAA/O', 'A/OI']), ('זֶה בָּעֳנִי שָׁלוֹם', ['E', 'A/OOI', 'AO'])):
    got = both_of(line); need(got == want, line, '->', got)
need(both_of('קׇדְשׁוֹ קָרְאֵנוּ יַעֲמָס')[1:] == ['AEU', 'AAA'], 'a text that writes the kamats katan with its own sign: its plain kamats is "ah" and nothing else', both_of('קׇדְשׁוֹ קָרְאֵנוּ יַעֲמָס'))
need(both_of('כׇּל קָרְאֵנוּ')[1:] == ['A/OEU'], '... but not when that sign is only on the word kol (the page writes that one itself)', both_of('כׇּל קָרְאֵנוּ'))
got = both_of('יַעֲנֵ֥נוּ מָלְאָ֣ה בְיוֹם־קׇרְאֵֽנוּ: אָבִינוּ חָנֵּנוּ וְקָדְשׁוֹ'); need(got[1] == 'AA' and got[3] == 'OEU' and got[5:] == ['A/OEU', 'O/AO'], '... and a siddur\'s line that quotes such a text: it speaks for the pasuk (the words with te\'amim), not for the prayer after it', got)
for w in ('שָֽׁמְרֵנִי', 'נָכְרִי', 'עָזִּי', 'בְּעָזְּךָ', 'חָנֵּנוּ', 'רָנּוּ', 'שָׁמְרָה', 'קָדָשִׁים', 'שָׁרָשָׁיו', 'לִשְׁמָרְךָ', 'יִמְשָׁל', 'זְכָר', 'וּגְדָל', 'לֶאֱכָל', 'אֶעֱרָךְ', 'בְּרָב', 'וַתָּשָׁב', 'חָק', 'טְהָר', 'וְיָקָם', 'אָמָּן', 'לָקֳבֵל', 'בְּקָרְבָתָם', 'חָרְפִּי',
          'יִגְמָר', 'אֶרְחָמְךָ', 'הֲרָס', 'מִקְּרָב', 'כִּצְרָף', 'בִּסְבָךְ'): need(PZ.both(w).count(PZ.Q + QK) == 1 and PZ.both(w).replace(QK, '') == w, w, 'may be a katan: both signs, once')
for w in ('שָׁלוֹם', 'דָּבָר', 'הָאָרֶץ', 'בָּא', 'וְהָיָה', 'לָךְ', 'אָמְרוּ', 'תּוֹרָתְךָ', 'יָדְךָ', 'בָּרְכֵנוּ', 'עָלְמַיָּא', 'חָיְתָה', 'שָׁוְא', 'אָתָּה', 'לָמָּה', 'אָנָּא', 'מִשְׁפָּט', 'מִגְדָּל', 'יִצְחָק', 'נֶאֱמָן', 'וְשָׁם', 'אָמֵן', 'טָהֵר', 'יָדְעָה', 'בְּיָהְצָה', 'תָּם', 'רָב', 'נָתָן'): need(PZ.both(w) == w, w, 'is no katan: "ah" alone')
need(PZ.both('בְאָהָלְךָ').count(PZ.Q + QK) == 2, 'both signs in two places of one word (61:5)', PZ.both('בְאָהָלְךָ'))
line = 'וְכָל מַאֲמִינִים־שֶׁהוּא (כתיב) עוֹנֶה לָחַשׁ, לַייָ קָרְאֵנוּ׃'; a, b = NK.parse_verse(line), NK.parse_verse(PZ.any_line(line))
need(len(a) == len(b) == 7 and [x[1] for x in a if 'יי' not in x[1]] == [x[1] for x in b if 'אדני' not in x[1]], 'the words and their letters stay (the maqaf, the ketiv, the commas as nikud.py has them)', [x[1] for x in b])
need(PZ.any_line('') == '' and PZ.any_line(None) == '', 'an empty line is an empty line')
pv = NK.parse_verse(PZ.any_line('קָרְאֵנוּ')); cx = VW.vowel_context(pv); ex = {0: VW.expected_vowels(pv[0][2], cx['stress'][0])}; say = lambda v: VW.vowel_notes({0: [{'k': k, 'heard': h, 'mass': {x: float(x == h) for x in 'AEIOU'}} for k, h in zip((0, 2, 4), v)]}, None, ex, {0: pv[0][1]}, cx)[1]
need(say('AEU') == {} and say('OEU') == {}, 'heard "ah" or "oh" on such a kamats: no note', say('AEU'), say('OEU'))
need([(d['you'], d['ref']) for d in say('UEU').get(0, [])] == [('U', 'A')], '... another vowel is a note, and names "ah"', say('UEU'))
need([(m['c'], m['rule']) for m in SH.shva_marks(PZ.any_line('קָרְאֵנוּ'))] == [('ר', 'long')] and 'long' not in SH.TRUSTED, '... and the shva after it stays with a rule no note rests on without the hazzan')
need([{'a', 'o'} & set(SH.template(x, {'k', 'a', 'o', 'r'})[0][1]) for x in (PZ.any_line('קָרְאֵנוּ'), 'קָרְאֵנוּ')] == [{'a', 'o'}, {'a'}], '... and is looked for after an "ah" and after an "oh" (shva.template)')
# a katan that a rule writes: a siddur leaves out the metegs (שׇֽׁמְרֵנִי, Tehillim 16:1), so whoever says "shamereni" or "shomereni" is not told that the shva is silent
need([[(m['c'], m['rule']) for m in SH.shva_marks(x)] for x in (PZ.any_line('שָׁמְרֵנִי'), PZ.any_line('שׇׁמְרֵנִי'), PZ.any_line('חָכְמָה'))] == [[('מ', 'long')], [('מ', 'short')], [('כ', 'long')]] and both_of('שָׁמְרֵנִי כָּל') == ['O/AEI', 'O'], 'nor on the shva after a katan of our own rules (after the text\'s own sign it does); the word kol has the one sign')
# app.py cannot be imported here (its models): the two functions concerned are cut out of the files and run
def cut(f, name, **names): fn = next(n for n in ast.walk(ast.parse(open(os.path.join(ROOT, f), encoding='utf-8').read())) if isinstance(n, ast.FunctionDef) and n.name == name); exec(compile(ast.Module([fn], []), f, 'exec'), names); return fn, names[name]
asked = []; line = 'כָּל קָדְשׁוֹ לַייָ קָרְאֵנוּ'
def listen(W, nikud): asked.append(nikud); raise StopIteration   # the first thing run_check does with the line's nikud
check = cut('app.py', 'run_check', PZ=PZ, read_by_nikud=listen, other_lines=lambda pid, W: [])[1]
for k in ({}, {'pid': 't23'}, {'alts': 't23'}, {'ref': 'a.mp3'}):
    try: check(None, line.split(), k.get('ref'), 0, 0, 0, None, line, alts=k.get('alts'), pid=k.get('pid'))
    except StopIteration: pass
need(asked == [PZ.any_line(line), line, line, line] and asked[0] != line, 'the server reads a line with nikud and no pid and no ref so, before it listens; the site\'s own lines as they come', asked)
pron = cut('app.py', 'pron_of', parse_verse=NK.parse_verse)[1]; keep = cut('student.py', 'keep')[0]; ask = next(n.value for n in keep.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'pron')
said = lambda v: [''.join(c for c in w if c in 'AEIOU') for w in eval(compile(ast.Expression(ask), 'student.py', 'eval'), {'self': types.SimpleNamespace(pron_of=pron), 'nikud': PZ.any_line('קָרְאֵנוּ קָדְשׁוֹ'), 'take_words': [{'vow': [{'k': 0, 'heard': h}]} for h in v]})]
need([said(v) for v in ('AO', 'OA', 'UE', '')] == [['AEU', 'OO'], ['OEU', 'AO'], ['AEU', 'OO'], ['AEU', 'OO']], '"Learn my voice" keeps such a kamats as the one of the two that was heard', [said(v) for v in ('AO', 'OA', 'UE', '')])

print('the file')
doc = {'v': 1, 's': {'7': ['כָּל הָעוֹלָם', '', 'יְיָ מֶלֶךְ'], '34.9': ['שִׁיר חָדָשׁ']}}; raw = json.dumps(doc, ensure_ascii=False).encode('utf-8')
for name, data in (('plain JSON', raw), ('gzip', gzip.compress(raw)), ('a str', raw.decode('utf-8')), ('a dict', doc)):
    L = PZ.Lines(data); need(len(L) == 4 and L.line('7', 0).count(QK) == 1 and L.line(7, 2).startswith('יְהֹוָה'), name, 'is read:', len(L), 'lines')
for name, data in (('nothing', b''), ('not JSON', b'<html>no</html>'), ('a broken gzip', b'\x1f\x8b\x00\x01'), ('another shape', b'{"s": [1, 2]}'), ('a list', b'[1]'),
                   ('one that unpacks to 40 MB (v7.2)', gzip.compress(b'{"s":{"7":["' + b'a' * (40 << 20) + b'"]}}', 1))):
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
