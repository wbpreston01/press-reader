"""Shared helpers for the George audiobook builder (GitHub Actions).
A book is split into ITEMS: pieces of one chapter, each about 90 minutes of speech or less.
Items are numbered 0..N-1 in reading order; the planner, renderer and assembler all use the same split."""
import re, html, json, gzip, urllib.request, os

LIB = 'https://archive.org/download/press-reader-library-wbpreston/'
REPO = os.environ.get('GITHUB_REPOSITORY', 'wbpreston01/press-reader')
PARTS_TAG, AUDIO_TAG = 'george-parts', 'george-audio'
CPS = 15.0            # characters of text per second of speech (estimate)
ITEM_MAX = 5400       # seconds of speech per item
UNIT_MAX = 4 * 3600   # seconds of speech per render job

ROM = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}
def roman(r):
    n = 0
    for i, ch in enumerate(r):
        a = ROM[ch]; b = ROM.get(r[i + 1], 0) if i + 1 < len(r) else 0
        n += -a if a < b else a
    return n

def speakable(t):
    t = re.sub(r'\[\d+\]|\[[a-z]\]', ' ', t)
    t = re.sub(r'[_*†‡§¶|^~]', ' ', t)
    t = re.sub(r'\b(Chapter|Book|Part|Act|Scene|Canto|Section|Letter|Volume|Article|Lecture|Essay)\s+([IVXLCDM]+)\b\.?',
               lambda m: f'{m.group(1)} {roman(m.group(2).upper())}.', t, flags=re.I)
    t = re.sub(r"\b[A-Z][A-Z'’\-]{3,}\b", lambda m: m.group(0).capitalize() if not re.fullmatch(r'[IVXLCDM]+', m.group(0)) else m.group(0), t)
    return re.sub(r'\s+', ' ', t).strip()

def paras(x):
    x = re.sub(r'(?is)<table\b.*?</table>', ' (A table is omitted in the audio edition.) ', x)
    x = re.sub(r'(?i)</?pre\b[^>]*>', '</p>', x)
    for p in re.split(r'(?i)</(?:p|h\d|li|blockquote|dd|div)>|<br\s*/?>', x):
        t = speakable(html.unescape(re.sub(r'<[^>]+>', ' ', p)))
        if len(t) <= 1: continue
        while len(t) > 900:
            k = max(t.rfind('. ', 300, 900), t.rfind('? ', 300, 900), t.rfind('! ', 300, 900), t.rfind('; ', 300, 900))
            if k < 0: k = t.rfind(' ', 300, 900)
            yield t[:k + 1]; t = t[k + 1:].strip()
        if t: yield t

def chapters_with_text(book):
    for ci, c in enumerate(book['c']):
        if re.fullmatch(r'\s*illustrations?\s*', c['h'], re.I): continue
        texts = list(paras(c['x']))
        if texts: yield ci, texts

def items(book, meta):
    """[(ci, part, [paragraphs])] in reading order."""
    out, first = [], True
    for ci, texts in chapters_with_text(book):
        if first:
            who = meta.get('say') or f"{re.sub(r'[()]', '', meta['t'])}, by {meta['a']}"  # 'say': opening words for books with no single author
            texts = [f"{who}. A Press Reader audio edition, read by George."] + texts
            first = False
        cur, n, k = [], 0, 0
        for t in texts:
            if cur and n + len(t) / CPS > ITEM_MAX:
                out.append((ci, k, cur)); cur, n, k = [], 0, k + 1
            cur.append(t); n += len(t) / CPS
        if cur: out.append((ci, k, cur))
    return out

def est(item): return sum(len(t) for t in item[2]) / CPS

_cat = None
LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib')  # books kept in this repo
def catalog():
    global _cat
    if _cat is None:
        _cat = {b['id']: b for b in json.load(urllib.request.urlopen(LIB + 'catalog.json', timeout=60))}
        p = os.path.join(LOCAL, 'catalog.json')
        if os.path.exists(p): _cat.update({b['id']: b for b in json.load(open(p, encoding='utf-8'))})
    return _cat

def load_book(bid):
    p = os.path.join(LOCAL, bid + '.json.gz')
    raw = open(p, 'rb').read() if os.path.exists(p) else urllib.request.urlopen(LIB + bid + '.json.gz', timeout=120).read()
    return json.loads(gzip.decompress(raw).decode('utf-8'))

def nice_name(meta):
    title = re.sub(r'\s*\([^)]*\)\s*$', '', meta['t'])
    return re.sub(r'[/:?*"<>|]', '', f"{meta['a']} - {title}")[:120], title

def parse_part(name):
    """'<bid>__<a>-<b>.tar' -> (bid, a, b)"""
    m = re.fullmatch(r'(.+)__(\d+)-(\d+)\.tar', name)
    return (m.group(1), int(m.group(2)), int(m.group(3))) if m else None
