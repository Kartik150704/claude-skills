#!/usr/bin/env python3
"""One word, highlighted, in one real old book after another. Options: references/real-book-highlight.md

  python3 real_book_highlight.py /full/path/config.json [--test]          --test renders a few small stills to look at

Uses the pages from find_book_pages.py, films them in Blender (book_scene.py) and cuts them in EffectCraft."""
import json, math, os, random, subprocess, sys, tempfile, shutil
from PIL import Image, ImageChops, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); TEST = '--test' in sys.argv
DEFAULT = dict(pages=0, out=0, video=0, overwrite=False, reuse=False, name='Real Book Highlight', width=1920, height=1080, fps=30, order=None, skip=[], shots=40,
    dive=1.7, first=1.0, interval=0.07, last=1.6, zoom=1.07, wordWidth=0, marker='#fff01a', markerStrength=0.95, samples=40, openingSamples=20, fstop=1.6, seed=3, camera='top', saveBlend=True, blender=0, cli=0)
def fail(t): sys.exit('Error: ' + t)
given = json.load(open(sys.argv[1]))
if given.get('camera', 'top') not in ('top', 'angle'): fail('"camera" must be top or angle')
bad = [k for k in given if k not in DEFAULT]
if bad: fail('unknown option ' + ', '.join(bad))
o = dict(DEFAULT, **given); home = os.path.expanduser('~')
if not o['pages'] or not os.path.exists(o['pages'] + '/pages.json'): fail('"pages" must be a folder made by find_book_pages.py')
if not o['out'] or o['out'][0] != '/': fail('"out" must be the full path of the project to create')
for p in (o['out'], o['video']):
    if p and os.path.exists(p) and not o['overwrite'] and not TEST: fail('already exists (set "overwrite": true to replace it): ' + p)
tool = lambda name, given_, places: given_ or next((p for p in places if os.path.exists(p)), None) or fail(name + ' not found')
blender = tool('Blender', o['blender'], ['/Applications/Blender.app/Contents/MacOS/Blender', home + '/Applications/Blender.app/Contents/MacOS/Blender'])
cli = tool('effectcraft-cli', o['cli'], [d + '/EffectCraft.app/Contents/MacOS/effectcraft-cli' for d in (home + '/ArtCraft', home + '/Applications', '/Applications')])
data = json.load(open(o['pages'] + '/pages.json')); found = data['pages']; W, H, fps = o['width'], o['height'], o['fps']
order = [k - 1 for k in (o['order'] or range(1, len(found) + 1)) if k not in o['skip']]
if len(order) < 3: fail('at least three pages are needed')
if not o['order']:                                                       # neighbours should differ: mix light and dark paper
    tone = {k: Image.open(o['pages'] + '/' + found[k]['file']).convert('L').resize((1, 1)).getpixel((0, 0)) for k in order}; s = sorted(order, key=tone.get); half = len(s) // 2
    order = [x for pair in zip(s[:half], s[half:]) for x in pair] + s[2 * half:]; best = min(order[1:])    # the finder lists its clearest page first: end on that kind
    order.remove(best); order.append(best)
word_w = o['wordWidth'] or min(0.5, max(0.15, 0.036 * len(data['word'])) * (1 if W >= H else 1.7))
art = os.path.splitext(o['out'])[0] + ' shots'; os.makedirs(art, exist_ok=True); tmp = tempfile.mkdtemp()

def prepare(k):
    """Even out the paper brightness, then draw the highlighter into a copy of the scan."""
    c = found[k]; rnd = random.Random(k * 7 + o['seed']); im = Image.open(o['pages'] + '/' + c['file']).convert('RGB'); w, h = im.size
    def level(im):
        q = sorted(im.crop([im.width // 6, im.height // 6, im.width * 5 // 6, im.height * 5 // 6]).resize((50, 70)).getdata(), key=sum)[2450]
        g = min(1.7, 206 / max(q[0] * 0.35 + q[1] * 0.5 + q[2] * 0.15, 1)); cool = max(0, 1 - (q[0] - q[2]) / 34)       # grey or bluish scans get a little age
        f = [g * (1 + 0.03 * cool), g, g * (1 - 0.11 * cool)]
        over = max(0, (q[0] - q[2]) * g - 42) * 0.62; f = [f[0], f[1] * (1 + over * 0.0012), f[2] * (1 + over / max(q[2] * g, 1))]   # very yellow paper is calmed, or the marker drowns in it
        return Image.merge('RGB', [b.point(lambda v, f=f: min(250, int(v * f))) for b, f in zip(im.split(), f)])
    im = level(im); l, t, r, b = c['box']; bw, bh = r - l, b - t; Z = 3
    x0, y0, x1, y1 = [int(v) for v in (l - bw * 0.5, t - bh * 0.8, r + bw * 0.5, b + bh * 0.8)]; x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    cw, ch = (x1 - x0) * Z, (y1 - y0) * Z; mask = Image.new('L', (cw, ch), 0); left, right, top, bottom = [(v) * Z for v in (l - x0 - bh * 0.22, r - x0 + bh * 0.22, t - y0 - bh * 0.17, b - y0 + bh * 0.17)]
    tall = bottom - top
    for a, z in ((0, 0.6), (0.44, 1)):                                    # two overlapping strokes of a chisel tip
        lean = rnd.uniform(-0.05, 0.05) * tall; amp = [rnd.uniform(0.006, 0.02) * tall for _ in range(2)]; ph = [rnd.uniform(0, 6) for _ in range(2)]
        e0, e1 = left + rnd.uniform(-.14, .08) * tall, right + rnd.uniform(-.08, .16) * tall; xs = [e0 + (e1 - e0) * i / 60 for i in range(61)]
        edge = lambda at, i: [(x + at * tall * 0.06, top + tall * at + lean * (n / 30 - 1) + amp[i] * (math.sin(x / tall * 2.1 + ph[i]) + 0.4 * math.sin(x / tall * 9 + ph[i]))) for n, x in enumerate(xs)]
        s = Image.new('L', (cw, ch), 0); d = ImageDraw.Draw(s); d.polygon(edge(a, 0) + edge(z, 1)[::-1], fill=212); shape = s.point(lambda v: 255 if v else 0)
        for _ in range(12):                                               # streaks left by the felt
            y = top + tall * (a + (z - a) * rnd.random()); x = rnd.uniform(e0, e1)
            d.line([(x, y), (x + rnd.uniform(.5, 2) * tall, y)], fill=212 - rnd.randint(6, 26), width=max(1, int(tall * rnd.uniform(.008, .03))))
        for x in (e0, e1): d.line([(x, top + tall * a), (x + tall * .05, top + tall * z)], fill=245, width=int(tall * 0.07))    # ink pools where the pen stops
        s = ImageChops.multiply(s, shape); both = ImageChops.multiply(s, mask); mask = ImageChops.add(ImageChops.lighter(mask, s), both.point(lambda v: v // 7))
    mask = mask.filter(ImageFilter.GaussianBlur(tall * 0.012)).resize((x1 - x0, y1 - y0), Image.LANCZOS).point(lambda v: min(255, int(v * o['markerStrength'])))
    piece = im.crop((x0, y0, x1, y1)); col = tuple(int(o['marker'][i:i + 2], 16) for i in (1, 3, 5)); lum = piece.convert('L').point(lambda v: min(255, int(255 * min(1, v / 196) ** 1.15)))
    tint = Image.merge('RGB', [lum.point(lambda v, c=c_: v * c // 255) for c_ in col])           # fluorescent ink: bright on paper, clear over type
    marked = im.copy(); marked.paste(Image.composite(tint, piece, mask), (x0, y0)); base = '%s/%02d' % (tmp, k)
    im.save(base + 'p.png'); marked.save(base + 'm.png'); fac = Image.open(o['pages'] + '/' + (c.get('facing') or c['file'])).convert('RGB'); level(fac).resize((1000, 1000 * h // w)).save(base + 'f.png')
    top = o['camera'] == 'top'; pitch, yaw = (rnd.uniform(-1.5, 1.5), rnd.uniform(-1.5, 1.5)) if top else (rnd.uniform(17, 31), rnd.uniform(-9, 9))
    return dict(plain=base + 'p.png', marked=base + 'm.png', facing=base + 'f.png', side=c['side'], box=c['box'], size=[w, h], bulge=rnd.uniform(0.07, 0.13), pitch=pitch, yaw=yaw,
        roll=rnd.choice((-1, 1)) * rnd.uniform(0.4, 2.6 if top else 4.2))

def even(like, files):
    """Match the paper brightness of every still to the end of the opening, so the cuts don't flicker."""
    def paper(im): q = sorted(im.crop([im.width // 4, im.height // 4, im.width * 3 // 4, im.height * 3 // 4]).convert('L').resize((80, 60)).getdata()); return q[len(q) * 7 // 10]
    goal = paper(Image.open(like))
    for p in files:
        im = Image.open(p); g = max(0.8, min(1.4, goal / paper(im))); lut = [min(255, round(v * g if v * g < 225 else 225 + 30 * (1 - math.exp(-(v * g - 225) / 30)))) for v in range(256)]
        im.point(lut * 3).save(p)

try:
    shots = order[:o['shots']]
    pages = [dict(prepare(k), out='%s/shot-%02d.png' % (tmp if TEST else art, i + 1)) for i, k in enumerate(shots)]
    n = len(pages); f = lambda s_: max(1, round(s_ * fps)); dive, head = f(o['dive']), f(o['dive'] + o['first'])
    job = dict(width=W, height=H, fps=fps, samples=o['samples'], fstop=o['fstop'], wordWidth=word_w, pages=pages, stills=o['reuse'] != 'books', top=o['camera'] == 'top', opening=dict(frames=head, dive=dive, far=(6.1 if o['camera'] == 'top' else 4.9) if W >= H else 3.9, creep=0.05,
        roll=3 if o['camera'] == 'top' else 5, samples=o['openingSamples'], swipe=[round(dive * 0.9), round(dive * 0.9) + f(0.42)], out=art + '/opening/frame-%04d.png', blend=art + '/opening.blend' if o['saveBlend'] else None))
    if TEST:
        job.update(width=W // 3, height=H // 3, samples=16); job['opening'].update(samples=12, only=[0, dive // 3, dive // 2, dive * 2 // 3, round(dive * 0.9) + 6, head - 1], out=tmp + '/frame-%04d.png', blend=None)
    os.makedirs(art + '/opening', exist_ok=True); json.dump(job, open(tmp + '/job.json', 'w'))
    if not (o['reuse'] is True and all(os.path.exists(p['out']) for p in pages)):
        r = subprocess.run([blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', HERE + '/book_scene.py', '--', tmp + '/job.json'], stdout=open(art + '/blender.log', 'w'), stderr=subprocess.STDOUT)
        if r.returncode: fail('Blender: ' + open(art + '/blender.log').read()[-1500:])
        if not TEST and o['reuse'] != 'books': even(job['opening']['out'] % (head - 1), [p['out'] for p in pages[1:]])
    if TEST:
        files = [job['opening']['out'] % k for k in job['opening']['only']] + [p['out'] for p in pages]; w, h = W // 3, H // 3; cols = 4 if W >= H else 6
        sheet = Image.new('RGB', (cols * w, -(-len(files) // cols) * h))
        for i, p in enumerate(files): im = Image.open(p); ImageDraw.Draw(im).text((5, 5), 'opening' if i < 6 else 'page %d' % (shots[i - 6] + 1), fill='red'); sheet.paste(im, (i % cols * w, i // cols * h))
        sheet.save(art + '/test.png'); print(art + '/test.png'); sys.exit()

    # ---- Cut in EffectCraft. The quick pages speed up a little; one slow push-in runs under all of them.
    cuts, t = [head], o['dive'] + o['first']
    for i in range(1, n): t += o['interval'] * (1.2 - 0.4 * (i - 1) / max(1, n - 2)); cuts.append(max(cuts[-1] + math.ceil(fps / 15 - 0.01), round(t * fps)))      # never under 1/15 s: the eye would miss the page
    cuts = [0] + cuts[:n - 1]; end = cuts[-1] + f(o['last']); cuts.append(end); sec = lambda k: round(k / fps, 6); steps = []
    add = lambda c, **p: steps.append(dict(command=c, params=p))
    def ec(steps, *extra):
        json.dump(steps, open(tmp + '/steps.json', 'w')); r = subprocess.run([cli, 'run', '--commands', tmp + '/steps.json', '--json', *extra], capture_output=True, text=True)
        if r.returncode: fail('EffectCraft: ' + (r.stderr + r.stdout)[-1200:])
        r = json.loads(r.stdout); return r if isinstance(r, list) else r['result']
    add('comp.new', name=o['name'], width=W, height=H, frameRate=fps, duration=sec(end), background='#000000')
    add('file.import', paths=[art + '/opening/frame-0000.png'], sequence=True); add('file.import', paths=[p['out'] for p in pages[1:]])
    got = ec(steps, '--empty'); seq, items = got[1]['result']['items'][0], got[2]['result']['items']
    add('layer.addItem', item=seq, time=0); add('layer.rename', name='Opening'); add('layer.timing', layers=['Opening'], **{'in': 0, 'out': sec(cuts[1])})
    push = lambda k: 100 * math.exp(math.log(o['zoom']) * (k - cuts[1]) / (end - cuts[1]))
    for i in range(1, n):
        L = 'Book %02d' % (i + 1); add('layer.addItem', item=items[i - 1], time=0); add('layer.rename', name=L)
        for k in (cuts[i], cuts[i + 1]): add('prop.addKey', layer=L, path='transform/scale', time=sec(k), value=[push(k), push(k), 100])
        add('layer.timing', layers=[L], **{'in': sec(cuts[i]), 'out': sec(cuts[i + 1])})
    ec(steps, '--empty', '--save-as', o['out'])
    if o['video']:
        r = subprocess.run([cli, 'render', '--project', o['out'], '--comp', o['name'], '--format', 'h264', '--out', o['video']], capture_output=True, text=True)
        if r.returncode: fail('Export: ' + r.stderr[-800:])
    used = [dict(shot=i + 1, title=found[k]['title'], author=found[k]['author'], year=found[k]['year'], link=found[k]['link']) for i, k in enumerate(shots)]
    json.dump(used, open(art + '/books used.json', 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(project=o['out'], comp=o['name'], video=o['video'] or None, shots=art, books=n, lasts=sec(end), swipe=[sec(k) for k in job['opening']['swipe']], cutTimes=[sec(k) for k in cuts[1:-1]]), indent=1))
finally: shutil.rmtree(tmp, ignore_errors=True)
