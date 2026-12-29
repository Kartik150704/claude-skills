#!/usr/bin/env python3
"""Prints book pages for words that old books don't contain (modern words, names, brands).

  python3 typeset_book_pages.py WORD OUT_FOLDER passages.json [--add]

passages.json: a list of 8 or more original passages (30 to 60 words), each containing the word. Makes the same
OUT_FOLDER/pages.json as find_book_pages.py; --add keeps the real pages already there and adds these."""
import json, os, random, re, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
args = [x for x in sys.argv[1:] if x != '--add']
if len(args) != 3: sys.exit(__doc__)
word, out, src = args; passages = json.load(open(src)); os.makedirs(out + '/scans', exist_ok=True); F = '/System/Library/Fonts/'
FONTS = [(p, i) for p, i in ((F + 'Supplemental/Baskerville.ttc', 0), (F + 'Supplemental/Times New Roman.ttf', 0), (F + 'Supplemental/Hoefler Text.ttc', 0), (F + 'Palatino.ttc', 0), (F + 'Supplemental/Cochin.ttc', 0),
    (F + 'Supplemental/BigCaslon.ttf', 0), (F + 'Supplemental/Georgia.ttf', 0), (F + 'Supplemental/Bodoni 72.ttc', 0), (F + 'Supplemental/Charter.ttc', 0)) if os.path.exists(p)]
PAPER = [(236, 222, 190), (242, 234, 214), (222, 198, 152), (232, 226, 210), (214, 188, 140), (238, 226, 206)]
js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'book_highlight.js')).read()
FILL = [m.replace("\\'", "'") for m in re.findall(r"^  '(.+)',?$", js[js.index('var FILLER'):js.index('function main(')], re.M)]
W, H, clean = 2200, 3400, lambda t: re.sub(r"^[^\w]+|[^\w]+$", '', t)
def noise(size, sigma): return Image.effect_noise(size, sigma).resize((W, H), Image.BICUBIC)

def page(n, passage):
    rnd = random.Random(n * 31 + len(word)); side = 'right' if n % 2 else 'left'; path, idx = FONTS[n % len(FONTS)]; size = rnd.randint(74, 86); font = ImageFont.truetype(path, size, index=idx)
    lead = round(size * rnd.uniform(1.32, 1.46)); x0, x1 = (300, W - 250) if side == 'right' else (250, W - 300); y = 330; rows = (H - 330 - 210) // lead
    fill = FILL[:]; rnd.shuffle(fill); ink = Image.new('L', (W, H), 0); d = ImageDraw.Draw(ink); space = font.getlength(' '); hit = None
    def lay(paras):
        lines = []
        for p in paras:
            cur, w = [], size * 1.2
            for t in p.split():
                tw = font.getlength(t)
                if cur and w + tw > x1 - x0: lines.append((cur, w - space, False)); cur, w = [], 0
                cur.append(t); w += tw + space
            lines.append((cur, w - space, True))
        return lines
    for lines_before in range(2, 6):                                     # word near the middle of the page
        lines = lay(fill[:lines_before] + [passage] + fill[lines_before:] + fill); at = [i for i, l in enumerate(lines) if word.lower() in [clean(t).lower() for t in l[0]]]
        if not at: sys.exit('Passage %d does not contain "%s" as its own word' % (n + 1, word))
        if at[0] > rows * 0.36: break
    first = True
    for i, (toks, w, last) in enumerate(lines[:rows]):
        x = x0 + (size * 1.2 if (i == 0 or lines[i - 1][2]) else 0); gap = space + (0 if last or len(toks) < 2 else (x1 - x0 - w) / (len(toks) - 1))
        for t in toks:
            d.text((x, y + i * lead), t, font=font, fill=255, anchor='ls')
            if hit is None and clean(t).lower() == word.lower():
                c = clean(t); a = x + font.getlength(t[:t.index(c)]); hit = [round(a), round(y + i * lead - size * 0.72), round(a + font.getlength(c)), round(y + i * lead + size * 0.22)]
            x += font.getlength(t) + gap
    small = ImageFont.truetype(path, 58, index=idx); num = 40 + n * 14 + (side == 'right'); d.text((W / 2, 210), 'C H A P T E R   %s' % ['I', 'V', 'I I', 'I X', 'I V'][n % 5], font=small, fill=235, anchor='ms')
    d.text((x1 if side == 'right' else x0, 210), str(num), font=small, fill=235, anchor='rs' if side == 'right' else 'ls')
    # Metal type on damp paper: edges spread unevenly and the ink is patchy.
    rough = ImageChops.add(ink.filter(ImageFilter.GaussianBlur(1.5)), noise((W, H), 34), 1, -128).point(lambda v: max(0, min(255, (v - 92) * 5))).filter(ImageFilter.GaussianBlur(0.8))
    rough = ImageChops.multiply(rough, noise((W // 90, H // 90), 30).point(lambda v: min(255, 196 + v // 3)))
    base = PAPER[n % len(PAPER)]; cloud, spots = noise((9, 14), 60), noise((W // 3, H // 3), 26); edge = Image.new('L', (W, H), 255); ImageDraw.Draw(edge).rectangle((90, 90, W - 90, H - 90), fill=0); edge = edge.filter(ImageFilter.GaussianBlur(110))
    tone = ImageChops.add(cloud.point(lambda v: 226 + (v - 128) // 7), spots.point(lambda v: (v - 128) // 6 + 24), 1, 0); tone = ImageChops.subtract(tone, edge.point(lambda v: v // 5))
    pic = Image.merge('RGB', [tone.point(lambda v, c=c, k=k: max(0, min(255, int(c * (v / 250) ** k)))) for c, k in zip(base, (0.8, 1, 1.5))])
    ghost = ink.transpose(Image.FLIP_LEFT_RIGHT).filter(ImageFilter.GaussianBlur(7)).point(lambda v: v // 13); pic.paste((120, 92, 60), mask=ghost); pic.paste((36, 27, 20), mask=rough.point(lambda v: v * 238 // 255))
    name = 'scans/typeset-%02d.jpg' % (n + 1); pic.save(out + '/' + name, quality=94)
    return dict(id='typeset-%02d' % (n + 1), title='Typeset page', author='', year=None, link='', page=n, side=side, box=hit, size=[W, H], file=name, facing=None, text=passage[:240], score=0)

if len(passages) < 3: sys.exit('Give at least three passages')
old = json.load(open(out + '/pages.json'))['pages'] if '--add' in sys.argv and os.path.exists(out + '/pages.json') else []
new = [page(n, p) for n, p in enumerate(passages)]
for n, p in enumerate(new): p['facing'] = new[(n + 1) % len(new)]['file']
json.dump(dict(word=word, pages=[p for p in old if not p['id'].startswith('typeset')] + new), open(out + '/pages.json', 'w'), indent=1, ensure_ascii=False)
print('%d pages in %s' % (len(old) + len(new), out))
