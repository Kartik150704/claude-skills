# Blender side of the "real book" highlight:  Blender -b --factory-startup --python book_scene.py -- job.json
# Builds an open book from two page scans, lights it, and solves the camera so the marked word always lands on the
# same spot of the frame at the same width. real_book_highlight.py writes job.json and runs this.
import bpy, json, math, os, random, sys, time
from mathutils import Matrix, Vector
J = json.load(open(sys.argv[sys.argv.index('--') + 1])); W, H = J['width'], J['height']; ASPECT = W / H
S = bpy.context.scene; C = bpy.data
for o in list(C.objects): C.objects.remove(o)

# ---- Render settings
S.render.engine = 'CYCLES'; S.render.resolution_x, S.render.resolution_y, S.render.fps = W, H, J['fps']
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices()
    for d in pr.devices: d.use = True
    S.cycles.device = 'GPU'
except Exception as e: print('CPU render:', e)
S.cycles.samples = J['samples']; S.cycles.use_denoising = True; S.cycles.denoising_use_gpu = True; S.cycles.max_bounces = 4; S.render.use_persistent_data = True
S.view_settings.view_transform = 'Standard'; S.view_settings.look = 'None'; S.view_settings.exposure = J.get('exposure', 0)
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGB'

def material(name, color=(1, 1, 1), rough=0.8):
    m = C.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = 0.25
    return m, m.node_tree, b
def node(t, kind, **values):
    n = t.nodes.new(kind)
    for k, v in values.items():
        if k in n.inputs: n.inputs[k].default_value = v
        else: setattr(n, k, v)
    return n

# ---- Materials
def page_material(name):
    m, t, b = material(name, rough=0.88); L = t.links.new
    plain, marked = node(t, 'ShaderNodeTexImage', interpolation='Cubic', extension='EXTEND'), node(t, 'ShaderNodeTexImage', interpolation='Cubic', extension='EXTEND')
    uv, sep = node(t, 'ShaderNodeTexCoord'), node(t, 'ShaderNodeSeparateXYZ'); L(uv.outputs['UV'], sep.inputs[0])
    edge = node(t, 'ShaderNodeValue', name='Swipe', label='Swipe'); edge.outputs[0].default_value = 2
    lt = node(t, 'ShaderNodeMath', operation='LESS_THAN'); L(sep.outputs['X'], lt.inputs[0]); L(edge.outputs[0], lt.inputs[1])
    mix = node(t, 'ShaderNodeMix', data_type='RGBA'); L(lt.outputs[0], mix.inputs['Factor']); L(plain.outputs[0], mix.inputs[6]); L(marked.outputs[0], mix.inputs[7])
    # Paper fibres: too fine for the scan, they keep the close-up from looking soft.
    fine = node(t, 'ShaderNodeTexNoise', Scale=420.0, Detail=6.0, Roughness=0.7); wide = node(t, 'ShaderNodeTexNoise', Scale=9.0, Detail=3.0)
    obj = uv.outputs['Object']; L(obj, fine.inputs['Vector']); L(obj, wide.inputs['Vector'])
    tone = node(t, 'ShaderNodeMapRange', **{'From Min': 0.3, 'From Max': 0.7, 'To Min': 0.93, 'To Max': 1.05}); L(fine.outputs[0], tone.inputs['Value'])
    mul = node(t, 'ShaderNodeVectorMath', operation='SCALE'); L(mix.outputs[2], mul.inputs[0]); L(tone.outputs[0], mul.inputs['Scale']); L(mul.outputs[0], b.inputs['Base Color'])
    bw = node(t, 'ShaderNodeRGBToBW'); L(plain.outputs[0], bw.inputs[0])
    press = node(t, 'ShaderNodeBump', Strength=0.16, Distance=0.002); L(bw.outputs[0], press.inputs['Height'])     # type pressed into the paper
    f = node(t, 'ShaderNodeBump', Strength=0.22, Distance=0.0012); L(fine.outputs[0], f.inputs['Height']); L(press.outputs[0], f.inputs['Normal'])
    g = node(t, 'ShaderNodeBump', Strength=0.25, Distance=0.02); L(wide.outputs[0], g.inputs['Height']); L(f.outputs[0], g.inputs['Normal']); L(g.outputs[0], b.inputs['Normal'])
    return m, plain, marked, edge
page_l, page_r = page_material('Left page'), page_material('Right page')

edges, t, b = material('Page edges', rough=0.9); uv = node(t, 'ShaderNodeTexCoord'); mp = node(t, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.2, 1.2, 160)
nz = node(t, 'ShaderNodeTexNoise', Scale=2.0, Detail=5.0); ramp = node(t, 'ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.34; ramp.color_ramp.elements[0].color = (0.13, 0.08, 0.04, 1); ramp.color_ramp.elements[1].position = 0.62; ramp.color_ramp.elements[1].color = (0.56, 0.42, 0.25, 1)
for a_, b_ in ((uv.outputs['Object'], mp.inputs[0]), (mp.outputs[0], nz.inputs['Vector']), (nz.outputs[0], ramp.inputs[0]), (ramp.outputs[0], b.inputs['Base Color'])): t.links.new(a_, b_)

leather, t, b = material('Leather', (0.06, 0.016, 0.009), 0.46); uv = node(t, 'ShaderNodeTexCoord'); vo = node(t, 'ShaderNodeTexVoronoi', Scale=70.0); bp = node(t, 'ShaderNodeBump', Strength=0.35, Distance=0.006)
t.links.new(uv.outputs['Object'], vo.inputs['Vector']); t.links.new(vo.outputs[0], bp.inputs['Height']); t.links.new(bp.outputs[0], b.inputs['Normal'])

wood, t, b = material('Table', rough=0.42); uv = node(t, 'ShaderNodeTexCoord'); mp = node(t, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.5, 7, 1)
nz = node(t, 'ShaderNodeTexNoise', Scale=1.6, Detail=9.0, Roughness=0.62, Distortion=0.9); ramp = node(t, 'ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.3; ramp.color_ramp.elements[0].color = (0.012, 0.005, 0.0025, 1); ramp.color_ramp.elements[1].position = 0.72; ramp.color_ramp.elements[1].color = (0.125, 0.052, 0.02, 1)
bp = node(t, 'ShaderNodeBump', Strength=0.12, Distance=0.01)
for a_, b_ in ((uv.outputs['Object'], mp.inputs[0]), (mp.outputs[0], nz.inputs['Vector']), (nz.outputs[0], ramp.inputs[0]), (ramp.outputs[0], b.inputs['Base Color']), (nz.outputs[0], bp.inputs['Height']), (bp.outputs[0], b.inputs['Normal'])): t.links.new(a_, b_)

# ---- The open book. One unit is the width of a page; the fold runs along y.
N, BASE = 96, -0.13
def profile(bulge):
    z = lambda s: bulge * (1 - math.exp(-s / 0.085)) * (1 - 0.42 * s * s)
    pts, x = [(0.0, z(0))], 0.004
    for i in range(1, N + 1):
        d = z(i / N) - z((i - 1) / N); x += math.sqrt(max(1e-9, (1 / N) ** 2 - d * d)); pts.append((x, z(i / N)))
    return pts
def surface(side, bulge, tall, u, v):                                    # u across the page picture, v up from its foot
    p = profile(bulge); s = (u if side > 0 else 1 - u) * N; i = min(N - 1, int(s)); k = s - i
    return Vector((side * (p[i][0] * (1 - k) + p[i + 1][0] * k), (v - 0.5) * tall, p[i][1] * (1 - k) + p[i + 1][1] * k))
def mesh(name, verts, faces, mat, uvs=None, smooth=True):
    if name in C.objects: old = C.objects[name].data; C.objects.remove(C.objects[name]); C.meshes.remove(old)
    me = C.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if uvs:
        lay = me.uv_layers.new()
        for l in me.loops: lay.data[l.index].uv = uvs[l.vertex_index]
    for p in me.polygons: p.use_smooth = smooth
    o = C.objects.new(name, me); S.collection.objects.link(o); me.materials.append(mat); return o
def box(name, x0, x1, y, z0, z1, mat, bevel):
    v = [(x, yy, z) for z in (z0, z1) for x, yy in ((x0, -y), (x1, -y), (x1, y), (x0, y))]
    o = mesh(name, v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, smooth=False)
    b = o.modifiers.new('Bevel', 'BEVEL'); b.width = bevel; b.segments = 4; return o
def build(bulge, tall):
    for side, mat, name in ((-1, page_l[0], 'Left page'), (1, page_r[0], 'Right page')):
        M = 24; v, uv = [], []
        for i in range(N + 1):
            u = i / N if side > 0 else 1 - i / N
            for j in range(M + 1): v.append(surface(side, bulge, tall, u, j / M)); uv.append((u, j / M))
        f = [(i * (M + 1) + j, (i + 1) * (M + 1) + j, (i + 1) * (M + 1) + j + 1, i * (M + 1) + j + 1) for i in range(N) for j in range(M)]
        mesh(name, v, f if side > 0 else [q[::-1] for q in f], mat, uv)
        p = profile(bulge); n = len(p); v = []                           # block of pages underneath
        for y in (-tall / 2, tall / 2): v += [(side * x, y, z - 0.0015) for x, z in p] + [(side * (x + 0.012 * x), y, BASE) for x, z in p]
        f = []
        for i in range(n - 1): f += [(i, i + 1, n + i + 1, n + i), (2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1)]
        f.append((n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1)); mesh(name + ' block', v, f, edges, smooth=False)
    box('Cover', -1.05, 1.05, tall / 2 + 0.04, BASE - 0.035, BASE - 0.001, leather, 0.012)
box('Table', -9, 9, 9, BASE - 0.3, BASE - 0.036, wood, 0.01)

# ---- Light: one warm lamp low on the left, a weak cool window behind.
def lamp(name, at, to, size, power, color):
    d = C.lights.new(name, 'AREA'); d.size = size; d.energy = power; d.color = color; o = C.objects.new(name, d); S.collection.objects.link(o)
    o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
lamp('Lamp', (-2.9, 1.7, 2.1), (0.1, 0, 0), 0.9, 165, (1.0, 0.89, 0.75)); lamp('Window', (2.6, 2.8, 2.6), (0, 0, 0), 2.4, 34, (0.72, 0.84, 1.0))
S.world = C.worlds.new('World'); S.world.use_nodes = True; S.world.node_tree.nodes['Background'].inputs[0].default_value = (0.9, 0.78, 0.64, 1); S.world.node_tree.nodes['Background'].inputs[1].default_value = 0.2

cam = C.cameras.new('Camera'); cam.lens = 70; cam.sensor_width = 36; cam.sensor_fit = 'HORIZONTAL'; cam.clip_start = 0.01; cam.dof.use_dof = True; cam.dof.aperture_fstop = J['fstop']
if ASPECT < 1: cam.lens = 58
eye = C.objects.new('Camera', cam); S.collection.objects.link(eye); S.camera = eye; eye.rotation_mode = 'QUATERNION'
def aim(point, direction, dist, right, roll):
    """Camera looking at point from direction; right is the text direction, seen at an angle of roll degrees."""
    z = direction.normalized(); x = (right - z * right.dot(z)).normalized(); y = z.cross(x)
    a = math.radians(roll); x, y = x * math.cos(a) - y * math.sin(a), y * math.cos(a) + x * math.sin(a)
    return Matrix(((x.x, y.x, z.x, 0), (x.y, y.y, z.y, 0), (x.z, y.z, z.z, 0), (0, 0, 0, 1))), point + z * dist
def project(m, at, p): q = m.transposed() @ (p - at); f = cam.lens / cam.sensor_width; return Vector((q.x / -q.z * f, q.y / -q.z * f))     # in frame widths
def solve(p):
    """Camera that puts the middle of the word on the centre of the frame at the wanted width."""
    side = 1 if p['side'] == 'right' else -1; (l, t, r, b), (w, h) = p['box'], p['size']; at = lambda x, y: surface(side, p['bulge'], h / w, x / w, 1 - y / h)
    mid, a, c = at((l + r) / 2, (t + b) / 2), at(l, (t + b) / 2), at(r, (t + b) / 2); text = c - a
    normal = text.cross(Vector((0, 1, 0))).normalized(); normal = normal if normal.z > 0 else -normal
    d = (normal * math.cos(math.radians(p['pitch'])) + Vector((0, -1, 0)) * math.sin(math.radians(p['pitch'])) + Vector((1, 0, 0)) * math.sin(math.radians(p['yaw']))).normalized()
    if J.get('top'): d = Vector((math.sin(math.radians(p['yaw'])), -math.sin(math.radians(p['pitch'])), 1)).normalized()      # straight down
    dist = 1.0
    for _ in range(12): m, e = aim(mid, d, dist, text, p['roll']); q = (project(m, e, c) - project(m, e, a)).length; dist *= q / J['wordWidth']
    return mid, d, dist, text
def place(m, e, focus): eye.rotation_quaternion = m.to_quaternion(); eye.location = e; cam.dof.focus_distance = focus
def load(p):
    build(p['bulge'], p['size'][1] / p['size'][0]); me, other = (page_r, page_l) if p['side'] == 'right' else (page_l, page_r)
    for im in list(C.images):
        if im.users == 0 or im.filepath: C.images.remove(im)
    me[1].image, me[2].image = C.images.load(p['plain']), C.images.load(p['marked']); other[1].image = other[2].image = C.images.load(p['facing'])
    me[3].outputs[0].default_value = 2; return me[3]

T0 = time.time()
def shoot(): bpy.ops.render.render(write_still=True); print('SHOT %6.1fs %s' % (time.time() - T0, os.path.basename(S.render.filepath)), flush=True)
for k, p in enumerate(J['pages']):
    if J.get('only') is not None and k not in J['only']: continue
    edge = load(p); mid, d, dist, text = solve(p); m, e = aim(mid, d, dist, text, p['roll']); place(m, e, dist)
    if J.get('stills', True): S.render.use_motion_blur = False; S.render.filepath = p['out']; shoot()
    if k == 0 and J.get('opening'):
        # One move from the whole book to the word. Distance shrinks evenly in scale, not in metres.
        o = J['opening']; n, dive = o['frames'], o['dive']; ease = lambda x: x * x * x * (x * (6 * x - 15) + 10); far = o['far']; w = p['size'][0]
        start = Vector((0.0, 0.02, 0.0)); d0 = Vector((0, -0.0001, 1)).normalized() if J.get('top') else Vector((-0.22, -0.95, 1.15)).normalized(); sw = edge.outputs[0]; pad = (p['box'][2] - p['box'][0]) * 0.3
        for f in range(n):
            x = min(1, f / dive); s = ease(min(1, x * 1.02)); creep = 1 + o['creep'] * (1 - min(1, max(0, (f - dive * 0.8) / (n - 1 - dive * 0.8)))) if f > dive * 0.8 else 1 + o['creep']
            D = math.exp(math.log(far) * (1 - s) + math.log(dist * creep) * s); aimed = ease(min(1, x * 1.25)); q = start.lerp(mid, aimed)
            m, e = aim(q, d0.lerp(d, s).normalized(), D, Vector((1, 0, 0)).lerp(text.normalized(), s), o['roll'] * (1 - s) + p['roll'] * s); place(m, e, D)
            for ob, path in ((eye, 'location'), (eye, 'rotation_quaternion'), (cam.dof, 'focus_distance')): (cam if ob == cam.dof else ob).keyframe_insert('dof.focus_distance' if ob == cam.dof else path, frame=f)
            y = min(1, max(0, (f - o['swipe'][0]) / (o['swipe'][1] - o['swipe'][0]))); y = y * y * (3 - 2 * y)
            sw.default_value = (p['box'][0] - pad + (p['box'][2] - p['box'][0] + 2 * pad) * y) / w; sw.keyframe_insert('default_value', frame=f)
        S.render.use_motion_blur = True; S.render.motion_blur_shutter = 0.45; S.cycles.samples = o['samples']; S.frame_start, S.frame_end = 0, n - 1
        for f in o.get('only') or range(n): S.frame_set(f); S.render.filepath = o['out'] % f; shoot()
        if o.get('blend'): bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=o['blend'])
        eye.animation_data_clear(); cam.animation_data_clear(); edge.id_data.animation_data_clear(); S.cycles.samples = J['samples']; S.frame_set(0)
