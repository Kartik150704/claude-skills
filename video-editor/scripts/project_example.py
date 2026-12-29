#!/usr/bin/env python3
"""Start from a finished example project instead of building a new one.
  project_example.py list
  project_example.py get NAME OUT_FOLDER [--zip FILE] [--interval S] [--last S] [--books N] [--text "WORDS"] [--video]
Copies the example with its pictures into OUT_FOLDER (must be new or empty) and applies the edits.
The pictures come from --zip, else ~/.claude/video-editor-examples/NAME.zip, else the url in index.json."""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, urllib.request, zipfile
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.expanduser('~/.claude/video-editor-examples')
SEC = 254016000000  # EffectCraft time units in one second

def die(m): sys.exit('project_example: ' + m)
def cli():
    for d in ('/Applications', os.path.expanduser('~/Applications')):
        p = d + '/EffectCraft.app/Contents/MacOS/effectcraft-cli'
        if os.path.exists(p): return p
    die('EffectCraft is not installed')
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def find_zip(e, given):
    p = given or f"{STORE}/{e['name']}.zip"
    if not os.path.exists(p):
        if given: die('no such file: ' + given)
        if not e['url']: die(f"the pictures for {e['name']} are not on this computer and have no download link yet. Ask the user for the zip and pass it with --zip, or build the effect new.")
        os.makedirs(STORE, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=STORE); os.close(fd)
        try:
            with urllib.request.urlopen(e['url'], timeout=60) as r, open(tmp, 'wb') as f: shutil.copyfileobj(r, f)
            if sha(tmp) != e['sha256']: die('the download is damaged or was changed; nothing was used')
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp): os.remove(tmp)
    if sha(p) != e['sha256']: die('this zip is not the one listed in index.json: ' + p)
    return p

def edit(path, a):
    d = json.load(open(path)); c = _comp(d) or die('no layers found in the project')
    ls = c['layers']; ls.sort(key=lambda l: l['in_point'])
    first, mid, last = ls[0], ls[1:-1], ls[-1]
    if a.books:
        if a.books < 3 or a.books > len(ls): die(f'--books must be 3 to {len(ls)}')
        n = a.books - 2; mid = [mid[i * len(mid) // n] for i in range(n)]
    fps = 30; t = first['out_point']; at = t / SEC
    for i, l in enumerate(mid):
        s = a.interval if a.interval else (l['out_point'] - l['in_point']) / SEC
        l['in_point'] = round(at * fps) * SEC // fps; at += s; l['out_point'] = round(at * fps) * SEC // fps
    hold = a.last if a.last else (last['out_point'] - last['in_point']) / SEC
    last['in_point'] = round(at * fps) * SEC // fps; end = round((at + hold) * fps); last['out_point'] = end * SEC // fps
    c['layers'] = [last] + mid[::-1] + [first]
    json.dump(d, open(path, 'w'))
    return end / fps, last['in_point'] / SEC
def _comp(o):
    """The composition: the first object whose layers have in points."""
    if isinstance(o, dict):
        l = o.get('layers')
        if isinstance(l, list) and l and isinstance(l[0], dict) and 'in_point' in l[0]: return o
    for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else []):
        r = _comp(v)
        if r: return r

def main():
    p = argparse.ArgumentParser(); p.add_argument('do', choices=['list', 'get']); p.add_argument('name', nargs='?'); p.add_argument('out', nargs='?')
    p.add_argument('--zip'); p.add_argument('--interval', type=float); p.add_argument('--last', type=float); p.add_argument('--books', type=int); p.add_argument('--text'); p.add_argument('--video', action='store_true')
    a = p.parse_args(); idx = json.load(open(SKILL + '/examples/projects/index.json'))
    if a.do == 'list':
        for e in idx:
            have = 'on this computer' if os.path.exists(f"{STORE}/{e['name']}.zip") else 'download' if e['url'] else 'needs the zip'
            print(f"{e['name']}: \"{e['word']}\", {e['size'][0]}x{e['size'][1]}, {e['books']} books, {e['seconds']} s, {e['mb']} MB ({have})")
        return
    if not a.name or not a.out: die('get needs NAME and OUT_FOLDER')
    for v in (a.interval, a.last):
        if v is not None and not 0.034 <= v <= 30: die('--interval and --last must be 0.034 to 30 seconds')
    e = next((x for x in idx if x['name'] == a.name), None) or die('unknown example; run list')
    out = os.path.abspath(os.path.expanduser(a.out))
    if os.path.isdir(out) and os.listdir(out): die('the folder is not empty: ' + out)
    z = find_zip(e, a.zip); ec = cli(); os.makedirs(out, exist_ok=True); pre = e['name'] + '/'
    with zipfile.ZipFile(z) as f:
        for i in f.infolist():
            if i.is_dir() or not i.filename.startswith(pre): continue
            t = os.path.normpath(os.path.join(out, i.filename[len(pre):]))
            if not t.startswith(out + os.sep): die('unsafe path in zip')
            os.makedirs(os.path.dirname(t), exist_ok=True)
            with f.open(i) as s, open(t, 'wb') as o: shutil.copyfileobj(s, o)
    proj = f"{out}/{e['name']}.ecproj"; cmds = []; name = 'Real Book Highlight'
    if a.interval or a.last or a.books:
        dur, _ = edit(proj, a); cmds.append(('comp.settings', {'duration': dur}))
    if a.text:
        w, h = e['size']; size = round(w * (.075 if h > w else .05)); y = h * .84
        cmds.append(('layer.newSolid', {'name': 'Title band', 'color': '#14100c', 'width': w, 'height': round(size * 2)}))
        cmds.append(('layer.setTransform', {'prop': 'position', 'value': [w / 2, y]}))
        cmds.append(('layer.newText', {'text': a.text, 'name': 'Title', 'position': [w / 2, y + size * .35], 'size': size, 'fill': '#ffffff', 'justify': 'center'}))
    if cmds:
        r = subprocess.run([ec, 'run', '--commands', '-', '--project', proj, '--save-as', proj], input='\n'.join(json.dumps({'command': c, 'params': q}) for c, q in cmds), capture_output=True, text=True)
        if r.returncode: die(r.stderr.strip()[-400:])
    items = json.loads(subprocess.run([ec, 'info', '--project', proj, '--json'], capture_output=True, text=True, check=True).stdout)['project']['items']
    miss = [i['name'] for i in items if i.get('missing')]
    if miss: die(f'{len(miss)} pictures are missing')
    print(proj); print('length', round(next(i['duration'] for i in items if i['name'] == name), 2), 's; no pictures missing')
    if a.video:
        v = proj[:-7] + '.mp4'; r = subprocess.run([ec, 'render', '--project', proj, '--comp', name, '--format', 'h264', '--out', v], capture_output=True, text=True)
        if r.returncode: die(r.stderr.strip()[-400:])
        print(v)
main()
