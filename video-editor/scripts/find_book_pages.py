#!/usr/bin/env python3
"""Finds real scanned pages of old books that contain a word, with the word's exact position on the page.

  python3 find_book_pages.py WORD OUT_FOLDER [--count 24] [--phrases "her aura" "aura of"] [--years 1840 1928]

Searches the Internet Archive's full text, keeps one page per book, and saves for each: the page scan, the page
facing it, and the box around the word. OUT_FOLDER/pages.json lists them with title, author, year and link.
Every answer is cached in OUT_FOLDER/cache, so running again only fetches what is missing. Needs curl and Pillow."""
import argparse, hashlib, io, json, os, re, subprocess, sys, time, urllib.parse as U
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image

A = argparse.ArgumentParser()
A.add_argument('word'); A.add_argument('out'); A.add_argument('--count', type=int, default=24)
A.add_argument('--phrases', nargs='*'); A.add_argument('--years', type=int, nargs=2, default=[1840, 1928])
A.add_argument('--add', action='store_true', help='keep the pages already found and look for --count more')
A.add_argument('--budget', type=int, default=240, help='seconds to spend at most')
a = A.parse_args()
if re.search(r'\s', a.word): sys.exit('Give one word')
if a.years[1] > 1929: sys.exit('Books after 1929 may still be in copyright; keep --years at 1929 or earlier')
W = a.word.lower(); T0 = time.time(); os.makedirs(a.out + '/cache', exist_ok=True); os.makedirs(a.out + '/scans', exist_ok=True)
left = lambda: a.budget - (time.time() - T0)

def get(url, ok, t=30, tries=2):
    p = a.out + '/cache/' + hashlib.md5(url.encode()).hexdigest()
    if os.path.exists(p): return open(p, 'rb').read()
    for _ in range(tries):
        if left() < 3: return b''
        b = subprocess.run(['curl', '-sL', '-m', str(int(min(t, left()))), '-A', 'Mozilla/5.0', url], capture_output=True).stdout
        if ok(b): open(p, 'wb').write(b); return b
        time.sleep(1)
    return b''

def search(job):
    q, y = job
    b = get('https://archive.org/services/search/beta/page_production/?' + U.urlencode(dict(service_backend='fts', user_query=q,
        hits_per_page=40, page=1, filter_map=json.dumps({'year': {str(y): 'inc'}}))), lambda b: b'"hits"' in b and b'"total"' in b, 40)
    if not b: return []
    return [x['fields'] for x in ((json.loads(b)['response'].get('body') or {}).get('hits') or {}).get('hits') or []]

SKIP = re.compile(r'^(jstor|sim_|paper-doi|per_|.*nlm\.nih)|newspaper|gazette|index|catalog|dictionar(y|ies) of music', re.I)
def look(f):
    """One good page of this book, or None."""
    i = f['identifier']
    try:
        m = json.loads(get('https://archive.org/metadata/' + U.quote(i), lambda b: b'"dir"' in b, 20)); md = m['metadata']
        lang = str(md.get('language', '')).lower()
        if md.get('access-restricted-item') or (lang and not lang.startswith('en') and 'eng' not in lang): return None
        r = json.loads(get('https://%s/fulltext/inside.php?' % m['server'] + U.urlencode(dict(item_id=i, doc=i, path=m['dir'], q=W)), lambda b: b'"matches"' in b, 20, 1))
    except Exception: return None
    best = None
    for x in r['matches']:
        words = re.findall(r'<IA_FTS_MATCH>(.*?)</IA_FTS_MATCH>', x['text'])
        p = x['par'][0]; pw, ph = p.get('page_width'), p.get('page_height')
        if not pw or not words or len(p['boxes']) != len(words) or len(x['text']) < 120: continue
        for w, b in zip(words, p['boxes']):
            if w.lower() != W: continue
            if re.search(r'[\w][-\u2010-\u2015]\s?<IA_FTS_MATCH>' + re.escape(w) + r'<|<IA_FTS_MATCH>' + re.escape(w) + r'</IA_FTS_MATCH>[-\u2010-\u2015]', x['text']): continue      # part of a joined word
            bw, bh = b['r'] - b['l'], b['b'] - b['t']; cx, cy = (b['l'] + b['r']) / 2 / pw, (b['t'] + b['b']) / 2 / ph
            per = bw / len(W)
            if per < 24 or not 0.4 < bw / bh / len(W) < 1.0 or not (0.2 < cx < 0.8 and 0.2 < cy < 0.8) or b['page'] < 6: continue
            s = min(per, 60) - 30 * abs(cy - 0.5)
            if not best or s > best['score']: best = dict(score=s, page=b['page'], box=[b['l'], b['t'], b['r'], b['b']], size=[pw, ph], near=re.findall(r'(\S*)<IA_FTS_MATCH>.*?</IA_FTS_MATCH>\s?([^\w\s]*)', x['text'])[words.index(w)], text=re.sub(r'\s+|</?IA_FTS_MATCH>', ' ', x['text'])[:240], printed=w)
    if not best: return None
    one = lambda v: (v[0] if isinstance(v, list) else v) or ''
    best.update(id=i, title=one(md.get('title')), author=one(md.get('creator')), year=f.get('year'), link='https://archive.org/details/%s/page/n%d' % (i, best['page']))
    return best

def trim(im, box, near):
    """Shrink a box to its ink, leaving out punctuation. near: the marks printed before and after the word."""
    g = im.crop(box).convert('L'); w, h = g.size; px = g.load()
    v = sorted(g.getdata()); lo, hi = v[len(v) // 50], v[len(v) * 7 // 10]; cut = lo + (hi - lo) * 0.45
    cols = [sum(px[x, y] < cut for y in range(h)) for x in range(w)]; runs = []
    for x, n in enumerate(cols):
        if n > 0:
            if runs and x - runs[-1][1] <= 1: runs[-1][1] = x
            else: runs.append([x, x])
    runs = [q for q in runs if q[1] - q[0] >= max(1, w * 0.012)]
    def ink(q): ys = [y for y in range(h) for x in range(q[0], q[1] + 1) if px[x, y] < cut]; return min(ys) / h, max(ys) / h
    one = w / len(W)
    for end, marks in ((-1, near[1]), (0, near[0])):                     # low or high small marks, then a bracket if one is printed
        bracket = any(m in marks for m in ')(][')
        while len(runs) > 1 and marks:
            q = runs[end]; top, low = ink(q)
            if q[1] - q[0] < one * 0.55 and (top > 0.45 or low < 0.5 or low - top < 0.14): runs.pop(end)
            elif bracket and q[1] - q[0] < one * 0.6: runs.pop(end); bracket = False
            else: break
    return [box[0] + runs[0][0], box[1], box[0] + runs[-1][1] + 1, box[3]] if runs else box

def fetch(c):
    """Download the page and its neighbour. Search results count leaves; some books only answer to page numbers."""
    jpg = lambda b: b[:2] == b'\xff\xd8'; root = 'https://archive.org/download/%s/page/' % U.quote(c['id'])
    name = 'scans/' + re.sub(r'\W+', '-', c['id'])
    for form in ('leaf%d', 'n%d'):
        try: im = Image.open(io.BytesIO(get(root + form % c['page'] + '.jpg', jpg, 45))).convert('RGB')
        except Exception: continue
        k = im.width / c['size'][0]; box = [round(v * k) for v in c['box']]
        if abs(im.height / c['size'][1] - k) > 0.03 * k or (box[2] - box[0]) / len(W) < 24: continue
        box = trim(im, box, c['near']); w, h = box[2] - box[0], box[3] - box[1]; crop = '%s/cache/crop-%s-%s.png' % (a.out, name[6:], form[0])
        im.crop([box[0] - w // 3, box[1] - h // 4, box[2] + w // 3, box[3] + h // 4]).save(crop)
        small = im.crop([im.width // 5, im.height // 5, im.width * 4 // 5, im.height * 4 // 5]).resize((60, 80)); q = sorted(small.getdata(), key=sum)[3600]
        if min(q) > 238 or max(q) - min(q) < 5: return None                # black and white copy: no paper to see
        im.save('%s/%s.jpg' % (a.out, name), quality=94)
        # The scan record says which side of the open book each leaf is. Without it: the first scan is a right-hand cover.
        rec = get('https://archive.org/download/%s/%s_scandata.xml' % ((U.quote(c['id']),) * 2), lambda b: b'<page' in b, 20, 1).decode('utf8', 'ignore')
        hand = re.search(r'<page leafNum="%d".*?</page>' % c['page'], rec, re.S); hand = hand and re.search(r'<handSide>(\w+)', hand.group(0))
        side = hand.group(1).lower() if hand else 'left' if c['page'] % 2 else 'right'; other = c['page'] + (1 if side == 'left' else -1); facing = None
        try: Image.open(io.BytesIO(get(root + form % other + '_w1000.jpg', jpg, 25))).convert('RGB').save('%s/%s-facing.jpg' % (a.out, name), quality=90); facing = name + '-facing.jpg'
        except Exception: pass
        return dict(c, box=box, size=list(im.size), side=side, file=name + '.jpg', facing=facing, crop=crop, link='https://archive.org/details/%s/page/%s' % (c['id'], form % c['page']))
    return None

def confirm(pages):
    """Keep pages where macOS text recognition also reads the word inside the box."""
    if not pages: return []
    out = subprocess.run(['swift', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'read_words.swift')] + [c['crop'] for c in pages], capture_output=True, text=True).stdout.split('\n')
    return [c for c, t in zip(pages, out) if W in re.sub(r'[^\w ]', ' ', t.lower()).split()]

art = 'an' if W[0] in 'aeiou' else 'a'
phrases = a.phrases or ['the %s of', '%s %%s of' % art, 'of %s and', 'his %s', 'the %s is', 'her %s', '%s and the', 'this %s', '%s which', '%s that', '%s was', '%s %%s' % art, 'with %s', '%s from', '%s in the', 'great %s']
phrases = ['"%s"' % (p % W if '%s' in p else p) for p in phrases]
span = a.years[1] - a.years[0] + 1
jobs = [(phrases[k % len(phrases)], a.years[0] + (k * 37 + 60) % span) for k in range(30)]      # spread over the years
old = json.load(open(a.out + '/pages.json'))['pages'] if a.add and os.path.exists(a.out + '/pages.json') else []
if old: jobs = [(phrases[(k * 5 + len(old)) % len(phrases)], a.years[0] + (k * 29 + len(old) * 7) % span) for k in range(34)]      # other years this time
found, seen, good = [], {c['id'] for c in old}, []
with ThreadPoolExecutor(6) as S, ThreadPoolExecutor(8) as L:
    fs = [S.submit(search, j) for j in jobs]; ls = []
    for s in as_completed(fs):
        n = 0
        for f in s.result():
            if n < 10 and f['identifier'] not in seen and f.get('mediatype', 'texts') == 'texts' and not SKIP.search(f['identifier'] + ' ' + str(f.get('title'))):
                seen.add(f['identifier']); ls.append(L.submit(look, f)); n += 1
        found = [x.result() for x in ls if x.done() and x.result()]
        if len(found) >= a.count * 1.6 or left() < a.budget * 0.45:      # keep time for the downloads
            for x in fs: x.cancel()
            break
    for x in ls:
        if left() < a.budget * 0.42: x.cancel()
        if x.cancelled(): continue
        if left() > a.budget * 0.4 or x.done():
            r = x.result()
            if r and r not in found: found.append(r)
key = lambda c: (re.sub(r'\W+', '', c['title'].lower())[:22], re.sub(r'\W+', '', c['text'])[:50])
titles, texts = {key(c)[0] for c in old}, {key(c)[1] for c in old}; uniq = []
for c in sorted(found, key=lambda c: -c['score']):
    t = re.sub(r'\W+', '', c['title'].lower())[:22]
    x = re.sub(r'\W+', '', c['text'])[:50]
    if t not in titles and x not in texts: titles.add(t); texts.add(x); uniq.append(c)
with ThreadPoolExecutor(8) as L: good = confirm([c for c in L.map(fetch, uniq[:int(a.count * 1.4)]) if c])[:a.count]
for c in good: c.pop('crop')
good = old + good
if good:                                                                 # one picture to check them all
    from PIL import ImageDraw
    sheet = Image.new('RGB', (1900, (len(good) + 4) // 5 * 300))
    for k, c in enumerate(good):
        l, t, r_, b = c['box']; w = (r_ - l) * 4; x, y = (l + r_) / 2 - w / 2, (t + b) / 2 - w * 0.39
        q = Image.open(a.out + '/' + c['file']).crop([int(x), int(y), int(x + w), int(y + w * 0.78)]).resize((376, 296)); d = ImageDraw.Draw(q); z = 376 / w
        d.rectangle([(l - x) * z - 2, (t - y) * z - 2, (r_ - x) * z + 2, (b - y) * z + 2], outline='red', width=2); d.text((4, 4), str(k + 1), fill='red'); sheet.paste(q, (k % 5 * 380, k // 5 * 300))
    sheet.save(a.out + '/check.png')
json.dump(dict(word=a.word, pages=good), open(a.out + '/pages.json', 'w'), indent=1, ensure_ascii=False)
print('%d books checked, %d with a clear "%s", %d pages saved, %d s' % (len(seen), len(uniq), W, len(good), time.time() - T0))
for k, c in enumerate(good): print('%2d  %s, %s (%s)  %d px  ...%s...' % (k + 1, c['title'][:44], str(c['author'])[:22], c['year'], c['box'][2] - c['box'][0], c['text'][:60]))
if len(good) < 8 and len(uniq) >= 8: print('Ran out of time or the site is slow: run it again, it carries on from the cache')
elif len(good) < 8: print('Few pages: the word may be too modern or rare for old books. Try --phrases, or make pages with typeset_book_pages.py')
