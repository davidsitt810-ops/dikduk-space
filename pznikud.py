"""The vowels of a PIZMON line (v6.6) — for the one vowel hint a sung line can get (sunghint.py).

A pizmon line reaches the checker as plain letters: the archive's words have no nikud. The site keeps a pointed copy
of every line beside them (app/nikud.json next to app/lyrics.json: {"v":1,"s":{"<pizmon>":[line, ...]}}, line for
line with lyrics.json; all 445 pizmonim, 9,492 lines). Its vowels are a MACHINE's (Dicta's Nakdan), and measured
against 292 lines pointed by hand they are the same on 93 words in 100 (LAB_NOTES §57). The checker reads the file
through two mendings, and never shows it — it is the ear's target, not a text for anybody to read:

  the Name     the file writes it יְיָ (לַייָ, בַּייָ ...: 234 words). nikud.py knows the Name by its four letters, so
               it is rewritten יְהֹוָה (after a prefix: לַיהֹוָה), which nikud.py reads "Adonai" as a reader does.
  kamats katan the Nakdan leaves every kamats a plain one and nikud.py reads a plain kamats "ah": כָּל alone is 526
               of the file's 40,642 words read "kal". Rules that are SURE write U+05C7 where "o" is said (866 words;
               against the hand: 95.4 words in 100 the same, the "o read as a" 30 -> 1; §58). Where no rule is sure the
               kamats stays "ah": the hint's own rule then keeps silent there (the hazzan is not heard to sing the page).
    1 the word כל with a kamats, and its prefixes (בְּכָל, וּלְכָל, מִכָּל, שֶׁכָּל; not מֻשְׂכָּל, הֵיכָל, מַאֲכָל)
    2 a kamats before a hataf kamats (צָהֳרַיִם, פָּעֳלוֹ, אָהֳלִי; not the article's: כָּאֳנִיָּה)
    3 stems that are "o" with a kamats and a sheva: קָדְשׁוֹ, מָרְדְּכַי, חָכְמָה, חָפְשִׁי, קָרְבָּן, עָנְיִי, אָזְנוֹ,
      אָרְחוֹת, יָפְיוֹ, עָרְלָה, מָתְנַיִם, שָׁרְשׁוֹ, חָדְשׁוֹ, אָמְנָם, יָחְנְךָ; and גָּדְלוֹ, גָּבְהוֹ, תָּקְפּוֹ, אָרְכּוֹ,
      עָצְמוֹ, טָבְעוֹ when the ending is a noun's (not גָּדְלוּ, גָּדְלָה)
    4 an imperative with its object (שָׁמְרֵנִי, זָכְרֵנוּ, עָזְרֵם, פָּקְדֵהוּ; not בָּרְכֵנִי: a pi'el's long "a")
    5 an infinitive with its object after בְּ לְ כְּ מִ (לְעָבְדוֹ, בְּשָׁכְבִי, בְּקָרְאִי; not בְּיָדְךָ, לְעָלְמֵי,
      לְלָיְלָה, לְבָרְכוֹ, nor a participle's מְ: מְחָרְפִים)

No models and no network here: app.py fetches the file (DK_NIKUD; by default beside DK_LYRICS) and hands the bytes
to Lines. Checked by tools/t_pznikud.py."""
import gzip, json, re, unicodedata

Q = '\u05b8'; QK = '\u05c7'; SH = '\u05b0'; HQ = '\u05b3'; TS = '\u05b5'; HI = '\u05b4'; DG = '\u05bc'; HOL = '\u05b9'; SIN = '\u05c2'
VOW = set('\u05b0\u05b1\u05b2\u05b3\u05b4\u05b5\u05b6\u05b7\u05b8\u05b9\u05ba\u05bb\u05c7')
FIN = {'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ'}
bare = lambda w: ''.join(c for c in unicodedata.normalize('NFD', w) if 'א' <= c <= 'ת')

# ---------------------------------------------------------------- the Name
NAME_PRE = {'ל': 'לַ', 'ב': 'בַּ', 'ו': 'וַ', 'כ': 'כַּ', 'מ': 'מֵ', 'ש': 'שֶׁ', 'ה': 'הַ'}
def name_word(w):
    """a pointed word whose letters are the Name as the site writes it (יי, with a prefix letter or two) -> as nikud.py
       knows it (יְהֹוָה: said Adonai); any other word as it is"""
    b = bare(w)
    if not b.endswith('יי') or len(b) > 4 or any(c not in NAME_PRE for c in b[:-2]): return w
    tail = ''.join(ch for ch in w if not ('א' <= ch <= 'ת' or '\u0591' <= ch <= '\u05c7'))   # punctuation kept (a period after the word)
    if len(b) == 2: return 'יְהֹוָה' + tail
    pre = b[:-2]
    return ''.join('וְ' if (c == 'ו' and n < len(pre) - 1) else NAME_PRE[c] for n, c in enumerate(pre)) + ('יְהֹוָה' if pre[-1] == 'מ' else 'יהֹוָה') + tail

HASHEM = 'הַשֵּׁם'
def hashem(nik):
    """(v6.8) a mended line as somebody sings it who is only practicing, and says "Hashem" for the Name (after a prefix: לְהַשֵּׁם)
       -> (that line, which of its words are the Name); (None, []) for a line without it. Never shown: another target for the ear"""
    W = (nik or '').split(); at = [i for i, w in enumerate(W) if bare(w).endswith('יהוה') and len(bare(w)) <= 6 and all(c in NAME_PRE for c in bare(w)[:-4])]
    for i in at: W[i] = ''.join(c + ('ֵ' if c == 'מ' else 'ֶ' if c == 'ש' else SH) for c in bare(W[i])[:-4] if c != 'ה') + HASHEM
    return (' '.join(W), at) if at else (None, [])

# ---------------------------------------------------------------- the kamats katan
KOL_PRE = {'', 'ו', 'ב', 'ל', 'מ', 'כ', 'ש', 'וב', 'ול', 'ומ', 'וכ', 'וש', 'שב', 'של', 'שמ', 'ושב', 'ושל'}
STEMS = ('קדש', 'מרדכ', 'חכמ', 'חפש', 'קרבנ', 'עני', 'אזנ', 'ארח', 'יפי', 'ערל', 'מתנ', 'שרש', 'חדש', 'אמנ', 'יחנ')
NOUN_STEMS = ('גדל', 'גבה', 'תקפ', 'ארכ', 'עצמ', 'טבע')
NOT_INF = {'עלמ', 'ליל', 'ברכ'}
def groups(w):
    """a pointed word -> (what stands before its first letter, [[letter, its marks], ...])"""
    pre = ''; g = []
    for ch in w:
        if 'א' <= ch <= 'ת': g.append([ch, ''])
        elif g: g[-1][1] += ch
        else: pre += ch
    return pre, g
def kk_word(w):
    """a pointed word with the kamats katan written in where one of the five rules is sure of it"""
    pre, g = groups(w); n = len(g)
    if n < 2 or Q not in w: return w
    L = ''.join(FIN.get(a, a) for a, _ in g); hit = set()
    # 1 the word kol
    if L.endswith('כל') and L[:-2] in KOL_PRE and Q in g[-2][1] and not (VOW & set(g[-1][1])) and SIN not in w: hit.add(n - 2)
    # 2 before a hataf kamats
    for i in range(n - 1):
        if Q in g[i][1] and HQ in g[i + 1][1] and not (i == 0 and g[0][0] in 'בכל' and g[1][0] == 'א'): hit.add(i)
    for i in range(n - 2):
        if Q not in g[i][1] or SH not in g[i + 1][1]: continue
        st = L[i:i + 3]; tail = g[i + 3:] if i + 3 <= n else []
        # 3 the stems
        if any(L.startswith(s, i) for s in STEMS):
            if st == 'חכמ' and i + 3 == n - 1 and g[i + 3][0] == 'ו' and DG in g[i + 3][1]: continue      # חָכְמוּ: they grew wise
            hit.add(i); continue
        if st in NOUN_STEMS:
            c3 = g[i + 2]; nxt = g[i + 3] if i + 3 < n else None
            verb = (nxt is not None and nxt[0] == 'ו' and DG in nxt[1] and HOL not in nxt[1] and i + 3 == n - 1) or (Q in c3[1] and nxt is not None and nxt[0] == 'ה' and DG not in nxt[1] and i + 3 == n - 1) or nxt is None
            if not verb: hit.add(i)
            continue
        if g[i + 2][0] == 'ך' or st in NOT_INF: continue
        head = L[:i]; hm = [x[1] for x in g[:i]]
        # 4 an imperative with its object: the stem opens the word (or after ו), the third letter has a tsere, then ני נו ם הו ה
        if head in ('', 'ו') and g[i + 1][0] not in 'אהחער' and TS in g[i + 2][1] and ''.join(a for a, _ in tail) in ('ני', 'נו', 'ם', 'הו', 'ה'):
            hit.add(i); continue
        # 5 an infinitive with its object: after one of ב ל כ מ (and a ו before it), three letters and an ending — מ with a hirik (מְ is a participle's)
        if head in ('ב', 'ל', 'כ', 'מ', 'וב', 'ול', 'וכ', 'ומ') and ((HI in hm[-1]) if head[-1] == 'מ' else (SH in hm[-1])) and i + 3 <= n and (i + 3 < n or (VOW & set(g[i + 2][1]))): hit.add(i)
    if not hit: return w
    for i in hit: g[i][1] = g[i][1].replace(Q, QK)
    return pre + ''.join(a + b for a, b in g)

def mend(line):
    """a line of the site's file as the checker reads it: the Name rewritten, the kamats katan written in"""
    return ' '.join(kk_word(name_word(w)) for w in (line or '').split())

# ---------------------------------------------------------------- the file
def parse(data):
    """the file's bytes (gzip or plain JSON; a str or a dict is taken too) -> {pizmon id: [pointed line, ...]}; {} for
       anything that is not that"""
    try:
        if isinstance(data, (bytes, bytearray)):
            data = bytes(data)
            if data[:2] == b'\x1f\x8b': data = gzip.decompress(data)
            data = data.decode('utf-8')
        if isinstance(data, str): data = json.loads(data)
        s = data.get('s') if isinstance(data, dict) else None
        if not isinstance(s, dict): return {}
        return {str(k): [x if isinstance(x, str) else '' for x in v] for k, v in s.items() if isinstance(v, list)}
    except Exception:
        return {}

class Lines:
    """the site's pointed lines, asked for by a pizmon's id and the line's own words"""
    def __init__(self, data=None):
        self.s = parse(data) if data is not None else {}
        self._mended = {}
    def __len__(self): return sum(len(v) for v in self.s.values())
    def line(self, pid, k):
        """line k of pizmon pid, mended; None when the file has none"""
        ls = self.s.get(str(pid))
        if not ls or not (0 <= k < len(ls)) or not ls[k].strip(): return None
        key = (str(pid), k)
        if key not in self._mended:
            if len(self._mended) > 20000: self._mended.clear()
            self._mended[key] = mend(ls[k])
        return self._mended[key]
    def find(self, pid, words, plain_lines, he_words):
        """the pointed line for the words that were sung: `plain_lines` are the pizmon's lines in lyrics.json, `he_words`
           the server's own splitter; the first line whose words are these, and only when the pointed line's LETTERS are
           the plain line's (the file is line for line with lyrics.json — a line that is not is not trusted) -> the
           mended line, or None"""
        if not pid or not plain_lines: return None
        want = [bare(w) for w in words]
        for k, l in enumerate(plain_lines):
            if [bare(w) for w in he_words(l)] != want: continue
            nik = self.line(pid, k)
            if nik is None: continue
            raw = self.s[str(pid)][k]   # the letters as the file has them (the Name still as it writes it)
            if [bare(w) for w in he_words(raw)] != [bare(w) for w in he_words(l)]: continue
            return nik
        return None
