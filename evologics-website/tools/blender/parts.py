"""Procedural demonstration renders of 3D-printed engineering parts for the Evologics site.
Units: metres. Parts are modelled upright so object Z is the print (layer) direction."""
import bpy, bmesh, math, sys, os, time
from mathutils import Vector, Matrix
import numpy as np

OUT = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '/home/claude/render/out'
ONLY = sys.argv[sys.argv.index('--') + 2:] if '--' in sys.argv else []
os.makedirs(OUT, exist_ok=True)
FAST = os.environ.get('FAST') == '1'


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1,)


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 24 if FAST else 48
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Base Contrast'
    s.render.film_transparent = False
    s.view_settings.exposure = float(os.environ.get('EXPO','-3.4'))
    w = bpy.data.worlds.new('w'); s.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = srgb('#d9d6cf')
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.35
    return s


def mat_plastic(name, hexc, rough=0.5, layer=0.00022, bump=0.18, sheen=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    p = N['Principled BSDF']
    p.inputs['Base Color'].default_value = srgb(hexc)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = 0.45
    if layer:
        tc = N.new('ShaderNodeTexCoord')
        wv = N.new('ShaderNodeTexWave')
        wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'; wv.wave_profile = 'SIN'
        wv.inputs['Scale'].default_value = 2 * math.pi / (20 * layer)
        wv.inputs['Distortion'].default_value = 0.0
        b = N.new('ShaderNodeBump'); b.inputs['Strength'].default_value = bump
        b.inputs['Distance'].default_value = 0.0004
        L.new(tc.outputs['Object'], wv.inputs['Vector'])
        L.new(wv.outputs['Fac'], b.inputs['Height'])
        L.new(b.outputs['Normal'], p.inputs['Normal'])
    return m


def mat_clay(hexc='#e4e2dc'):
    m = bpy.data.materials.new('clay'); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = srgb(hexc)
    p.inputs['Roughness'].default_value = 0.8
    return m


def mat_flat(hexc, rough=0.9):
    m = bpy.data.materials.new('flat'); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = srgb(hexc)
    p.inputs['Roughness'].default_value = rough
    return m


def mat_plate():
    """Textured steel build plate: fine noise roughness."""
    m = bpy.data.materials.new('plate'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    p = N['Principled BSDF']
    p.inputs['Base Color'].default_value = srgb('#4a5058')
    p.inputs['Metallic'].default_value = 0.15
    p.inputs['Roughness'].default_value = 0.7
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1800
    b = N.new('ShaderNodeBump'); b.inputs['Strength'].default_value = 0.3; b.inputs['Distance'].default_value = 0.0002
    L.new(n.outputs['Fac'], b.inputs['Height']); L.new(b.outputs['Normal'], p.inputs['Normal'])
    return m


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return link(bpy.data.objects.new(name, me))


def assign(ob, m):
    ob.data.materials.clear(); ob.data.materials.append(m)
    return ob


def smooth(ob, angle=35):
    for poly in ob.data.polygons:
        poly.use_smooth = True
    try:
        ob.modifiers.new('ws', 'WEIGHTED_NORMAL')
    except Exception:
        pass
    ob.data.set_sharp_from_angle(angle=math.radians(angle)) if hasattr(ob.data, 'set_sharp_from_angle') else None


def bevel(ob, w=0.0006, seg=2):
    md = ob.modifiers.new('bv', 'BEVEL'); md.width = w; md.segments = seg
    md.limit_method = 'ANGLE'; md.angle_limit = math.radians(40)
    md.harden_normals = False
    return md


def apply_all(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    for md in list(ob.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=md.name)
        except Exception as e:
            print('apply fail', md.name, e)


def cyl(r, h, z0=0.0, verts=64, loc=(0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=h)
    bmesh.ops.translate(bm, vec=Vector((loc[0], loc[1], z0 + h / 2)), verts=bm.verts)
    return mesh_obj('cyl', bm)


def box(sx, sy, sz, loc=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts)
    return mesh_obj('box', bm)


def boolean(target, cutters, op='DIFFERENCE'):
    for c in cutters:
        md = target.modifiers.new('b', 'BOOLEAN'); md.operation = op; md.object = c
        md.solver = 'EXACT'
    apply_all(target)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    return target


def remove(ob):
    bpy.data.objects.remove(ob, do_unlink=True)


# ---------------------------------------------------------------- parts
def gear(teeth=24, module=0.0025, h=0.010, bore=0.004, hub=True, spokes=5):
    r_p = teeth * module / 2
    r_a = r_p + module
    r_f = r_p - 1.25 * module
    pts = []
    per = 2 * math.pi / teeth
    for i in range(teeth):
        a = i * per
        # involute-ish trapezoid tooth with rounded tips: sample
        for t, r in ((-0.50, r_f), (-0.30, r_f), (-0.20, r_p), (-0.12, r_a), (0.12, r_a), (0.20, r_p), (0.30, r_f)):
            aa = a + t * per
            pts.append((r * math.cos(aa), r * math.sin(aa)))
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0)) for x, y in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, h)), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    g = mesh_obj('gear', bm)
    cut = [cyl(bore, h * 3, -h, 48)]
    if spokes and r_f > 0.014:
        rr = (r_f * 0.55 + 0.006 * 0.9)
        for k in range(spokes):
            a = k * 2 * math.pi / spokes
            cut.append(cyl((r_f - 0.009) * 0.38, h * 3, -h, 48, (math.cos(a) * rr, math.sin(a) * rr)))
        # recessed web
        ring = cyl(r_f - 0.0025, h * 0.35, h * 0.72, 96)
        cut.append(ring)
    boolean(g, cut)
    if hub:
        hb = cyl(bore + 0.0045, h * 1.25, 0, 64)
        boolean(g, [hb], 'UNION')
        boolean(g, [cyl(bore, h * 3, -h, 48)])
    bevel(g, 0.00035, 2); apply_all(g); smooth(g, 30)
    return g


def bracket():
    t = 0.005
    base = box(0.06, 0.04, t, (0, 0, t / 2))
    wall = box(0.06, t, 0.045, (0, -0.02 + t / 2, 0.045 / 2))
    boolean(base, [wall], 'UNION')
    # gussets
    for x in (-0.024, 0.024):
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((x - 0.002, -0.0175, t), (x - 0.002, 0.012, t), (x - 0.002, -0.0175, 0.04))]
        w = [bm.verts.new(p) for p in ((x + 0.002, -0.0175, t), (x + 0.002, 0.012, t), (x + 0.002, -0.0175, 0.04))]
        bm.faces.new(v[::-1]); bm.faces.new(w)
        for i in range(3):
            j = (i + 1) % 3
            bm.faces.new((v[i], v[j], w[j], w[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        gs = mesh_obj('g', bm)
        boolean(base, [gs], 'UNION')
    holes = [cyl(0.0028, 0.03, -0.01, 40, (x, 0.008)) for x in (-0.012, 0.012)]
    slot = box(0.018, 0.03, 0.0056, (0, -0.02, 0.026))
    slot.rotation_euler = (0, 0, 0)
    for x in (-0.009, 0.009):
        holes.append(None)
    holes = [h for h in holes if h]
    # slotted holes in wall (rotated cylinders + box)
    cutters = holes
    for dx in (-0.009, 0.009):
        c = cyl(0.0028, 0.03, -0.015, 40, (0, 0))
        c.rotation_euler = (math.pi / 2, 0, 0); c.location = (dx, -0.005, 0.028)
        cutters.append(c)
    s2 = box(0.018, 0.03, 0.0056, (0, -0.02, 0.028)); cutters.append(s2)
    remove(slot)
    boolean(base, cutters)
    bevel(base, 0.0007, 2); apply_all(base); smooth(base, 30)
    return base


def impeller(r=0.034, blades=7, h=0.016):
    disc = cyl(r, 0.0025, 0, 128)
    hub = cyl(0.0085, h, 0, 64)
    boolean(disc, [hub], 'UNION')
    bl = []
    for k in range(blades):
        bm = bmesh.new()
        # curved blade: sweep a thin rectangle along a spiral arc, height tapering
        seg = 18; th = 0.0012
        rows = []
        for i in range(seg + 1):
            u = i / seg
            rr = 0.008 + u * (r - 0.0095)
            a = k * 2 * math.pi / blades + u * 1.15
            hh = 0.0025 + (h * 0.78 - 0.0025) * (1 - u) ** 0.9 + 0.0035 * u
            n = Vector((-math.sin(a + 0.6), math.cos(a + 0.6), 0)) * th
            c = Vector((rr * math.cos(a), rr * math.sin(a), 0))
            rows.append([bm.verts.new(c - n + Vector((0, 0, 0.001))), bm.verts.new(c + n + Vector((0, 0, 0.001))),
                         bm.verts.new(c + n + Vector((0, 0, hh))), bm.verts.new(c - n + Vector((0, 0, hh)))])
        for i in range(seg):
            a_, b_ = rows[i], rows[i + 1]
            for j in range(4):
                jj = (j + 1) % 4
                bm.faces.new((a_[j], a_[jj], b_[jj], b_[j]))
        bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bl.append(mesh_obj('bl', bm))
    boolean(disc, bl, 'UNION')
    boolean(disc, [cyl(0.0032, 0.05, -0.02, 40)])
    # D-flat key
    boolean(disc, [box(0.004, 0.012, 0.05, (0, 0.0042, 0))], 'UNION') if False else None
    bevel(disc, 0.0003, 2); apply_all(disc); smooth(disc, 35)
    return disc


def gyroid(size=0.04, cells=2.0, thick=0.32, res=110):
    from skimage import measure
    n = res
    lin = np.linspace(-0.05, 1.05, n)
    X, Y, Z = np.meshgrid(lin, lin, lin, indexing='ij')
    k = 2 * math.pi * cells
    f = np.sin(k * X) * np.cos(k * Y) + np.sin(k * Y) * np.cos(k * Z) + np.sin(k * Z) * np.cos(k * X)
    vol = np.abs(f) - thick
    # clip to unit cube with solid shell faces
    box_d = np.maximum.reduce([-X, X - 1, -Y, Y - 1, -Z, Z - 1])
    vol = np.maximum(vol, box_d * 6)
    v, faces, _, _ = measure.marching_cubes(vol, 0.0, spacing=(1.1 / (n - 1),) * 3)
    v = (v - 0.05) * size
    v[:, 0] -= size / 2; v[:, 1] -= size / 2
    me = bpy.data.meshes.new('gy')
    me.from_pydata(v.tolist(), [], faces.tolist())
    ob = link(bpy.data.objects.new('gyroid', me))
    for p in me.polygons:
        p.use_smooth = True
    ob.modifiers.new('ws', 'WEIGHTED_NORMAL') if False else None
    return ob


def enclosure(stage=3, w=0.07, d=0.045, h=0.028, lid=True):
    """stage 1: rough block, 2: hollow with walls, 3: refined with vents & bosses"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, 0, h / 2)), verts=bm.verts)
    ob = mesh_obj('enc', bm)
    md = ob.modifiers.new('bv', 'BEVEL'); md.width = 0.006 if stage > 1 else 0.0015; md.segments = 8 if stage > 1 else 2
    md.limit_method = 'NONE'
    apply_all(ob)
    if stage >= 2:
        inner = box(w - 0.005, d - 0.005, h, (0, 0, h / 2 + 0.0025))
        mi = inner.modifiers.new('bv', 'BEVEL'); mi.width = 0.004; mi.segments = 6; apply_all(inner)
        boolean(ob, [inner])
    if stage >= 3:
        cuts = []
        for i in range(7):
            cuts.append(box(0.0018, 0.012, 0.03, (-0.012 + i * 0.004, -d / 2, h * 0.55)))
            cuts[-1].rotation_euler = (math.pi / 2, 0, 0)
            cuts[-1].scale = (1, 1, 1)
        # proper vent slots on front face
        for c in cuts:
            remove(c)
        cuts = [box(0.0018, 0.012, 0.012, (-0.012 + i * 0.004, -d / 2, h * 0.55)) for i in range(7)]
        cuts.append(cyl(0.0045, 0.012, 0, 48, (0, 0)))
        cuts[-1].rotation_euler = (0, math.pi / 2, 0); cuts[-1].location = (w / 2 - 0.006, 0.0, h * 0.5)
        boolean(ob, cuts)
        bosses = [cyl(0.0032, h - 0.006, 0.0025, 32, (x, y)) for x in (-w / 2 + 0.0085, w / 2 - 0.0085) for y in (-d / 2 + 0.0085, d / 2 - 0.0085)]
        boolean(ob, bosses, 'UNION')
        boolean(ob, [cyl(0.0012, h, 0.004, 24, (x, y)) for x in (-w / 2 + 0.0085, w / 2 - 0.0085) for y in (-d / 2 + 0.0085, d / 2 - 0.0085)])
    bv = bevel(ob, 0.0004, 2); apply_all(ob); smooth(ob, 30)
    return ob


def infill_block(w=0.05, d=0.035, h=0.02, cell=0.006, wall=0.0006, shell=0.0012):
    """Block with top skin removed to expose hexagonal infill."""
    outer = box(w, d, h, (0, 0, h / 2))
    inner = box(w - 2 * shell, d - 2 * shell, h, (0, 0, h / 2 + shell))
    boolean(outer, [inner])
    # hex prisms: build walls as union of hex rings (bmesh)
    bm = bmesh.new()
    r = cell / math.sqrt(3)
    dx = cell; dy = 1.5 * r
    rows = int(d / dy) + 2; cols = int(w / dx) + 2
    for j in range(-rows, rows):
        for i in range(-cols, cols):
            cx = i * dx + (j % 2) * dx / 2; cy = j * dy
            if abs(cx) > w / 2 + cell or abs(cy) > d / 2 + cell:
                continue
            for k in range(6):
                a1_ = math.pi / 6 + k * math.pi / 3
                ex, ey = cx + r * math.cos(a1_), cy + r * math.sin(a1_)
                ex2, ey2 = cx + r * math.cos(a1_ + math.pi / 3), cy + r * math.sin(a1_ + math.pi / 3)
                lim_x, lim_y = w / 2 - shell - wall, d / 2 - shell - wall
                if max(abs(ex), abs(ex2)) > lim_x or max(abs(ey), abs(ey2)) > lim_y:
                    continue
                a1 = math.pi / 6 + k * math.pi / 3; a2 = a1 + math.pi / 3
                p1 = Vector((cx + r * math.cos(a1), cy + r * math.sin(a1), shell))
                p2 = Vector((cx + r * math.cos(a2), cy + r * math.sin(a2), shell))
                t = (p2 - p1).normalized(); n = Vector((-t.y, t.x, 0)) * wall / 2
                q = [p1 - n, p2 - n, p2 + n, p1 + n]
                top_z = h * 0.93
                vb = [bm.verts.new(x) for x in q]
                vt = [bm.verts.new(x + Vector((0, 0, top_z - shell))) for x in q]
                bm.faces.new(vb[::-1]); bm.faces.new(vt)
                for m in range(4):
                    mm = (m + 1) % 4
                    bm.faces.new((vb[m], vb[mm], vt[mm], vt[m]))
    hexes = mesh_obj('hex', bm)
    bevel(outer, 0.0004, 2); apply_all(outer); smooth(outer, 30)
    return outer, hexes


# ---------------------------------------------------------------- staging
def sweep(color='#efede8', size=2.0, mat=None, z=0.0):
    bm = bmesh.new()
    prof = []
    R = 0.25
    for i in range(0, 25):
        a = i / 24 * math.pi / 2
        prof.append((-0.35 + 0, -R * math.sin(a) + R - R, 0))  # placeholder
    # simple L sweep: floor from y=-1 to y=0.4, curve radius R up to z=1
    pts = [(y, 0.0) for y in np.linspace(-1.2, 0.35, 6)]
    for i in range(1, 25):
        a = i / 24 * math.pi / 2
        pts.append((0.35 + R * math.sin(a), R - R * math.cos(a)))
    pts.append((0.35 + R, 1.2))
    vs0 = [bm.verts.new((-1.5, y, z)) for y, z in pts]
    vs1 = [bm.verts.new((1.5, y, z)) for y, z in pts]
    for i in range(len(pts) - 1):
        bm.faces.new((vs0[i], vs1[i], vs1[i + 1], vs0[i + 1]))
    ob = mesh_obj('sweep', bm)
    for p in ob.data.polygons:
        p.use_smooth = True
    assign(ob, mat or mat_flat(color, 0.85))
    ob.location.z = z
    return ob


def area(name, loc, target, size, power, color=(1, 1, 1), shape='RECTANGLE', sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = power; l.size = size; l.color = color
    l.shape = shape
    if sy: l.size_y = sy
    ob = link(bpy.data.objects.new(name, l)); ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob


def camera(loc, target, lens=85, fstop=None, focus=None):
    c = bpy.data.cameras.new('cam'); c.lens = lens
    c.clip_start = 0.005
    ob = link(bpy.data.objects.new('cam', c)); ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if fstop:
        c.dof.use_dof = True; c.dof.aperture_fstop = fstop
        c.dof.focus_distance = focus or d.length
    bpy.context.scene.camera = ob
    return ob


def studio(key=260, fill=60, rim=180, warm=True):
    k = (1.0, 0.97, 0.92) if warm else (1, 1, 1)
    area('key', (-0.35, -0.45, 0.55), (0, 0, 0.01), 0.55, key, k)
    area('fill', (0.55, -0.35, 0.2), (0, 0, 0.01), 0.8, fill, (0.92, 0.95, 1.0))
    area('rim', (0.2, 0.55, 0.35), (0, 0, 0.02), 0.4, rim)


def render(name, w=1400, h=934, samples=None):
    s = bpy.context.scene
    s.render.resolution_x = w; s.render.resolution_y = h
    s.render.resolution_percentage = 50 if FAST else 100
    if samples and not FAST:
        s.cycles.samples = samples
    s.render.image_settings.file_format = 'PNG'
    s.render.filepath = os.path.join(OUT, name + '.png')
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print('RENDERED', name, round(time.time() - t, 1), 's', flush=True)


def freestyle_on(thick=1.4, color='#171a1f'):
    s = bpy.context.scene
    s.render.use_freestyle = True
    s.render.line_thickness_mode = 'ABSOLUTE'; s.render.line_thickness = thick
    vl = bpy.context.view_layer
    vl.use_freestyle = True
    ls = vl.freestyle_settings.linesets[0] if vl.freestyle_settings.linesets else vl.freestyle_settings.linesets.new('ls')
    ls.select_by_visibility = True; ls.visibility = 'VISIBLE'
    ls.select_silhouette = True; ls.select_border = True; ls.select_crease = True
    vl.freestyle_settings.crease_angle = math.radians(140)
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new('lst')
    ls.linestyle.color = srgb(color)[:3]
    ls.linestyle.thickness = thick


# ---------------------------------------------------------------- shots
GRAPHITE = '#121418'
TITAN = '#a3a9b0'
WARM = '#e8e8e4'
BLUE = '#93492a'   # burnt copper (renders slightly lighter under AgX)
BG = '#eeeeeb'


def shot_hero(cad):
    reset()
    sweep(BG if not cad else '#f0f0ed')
    imp = impeller()
    imp.rotation_euler = (0, 0, math.radians(8))
    if cad:
        assign(imp, mat_clay('#dedcd6'))
        freestyle_on(1.6)
        studio(150, 70, 40, warm=False)
    else:
        assign(imp, mat_plastic('pla', GRAPHITE, 0.45, 0.00016, 0.1))
        studio(300, 50, 260)
    camera((0.0, -0.135, 0.105), (0, 0.003, 0.004), 70, None if cad else 7)
    render('hero-' + ('cad' if cad else 'print'), 1600, 1200)


def shot_gears():
    reset(); sweep(BG)
    g1 = gear(30, 0.0022, 0.009); assign(g1, mat_plastic('a', WARM, 0.55))
    g2 = gear(16, 0.0022, 0.009, 0.003, True, 0); assign(g2, mat_plastic('b', BLUE, 0.5))
    r1 = 30 * 0.0022 / 2; r2 = 16 * 0.0022 / 2
    g2.location = (r1 + r2 + 0.0002, 0, 0); g2.rotation_euler = (0, 0, math.pi / 16 + 0.06)
    g3 = gear(22, 0.0022, 0.012, 0.0035); assign(g3, mat_plastic('c', GRAPHITE, 0.5))
    g3.location = (-0.03, 0.055, 0); g3.rotation_euler = (0, 0, 0.3)
    studio(260, 50, 220)
    camera((0.06, -0.19, 0.15), (0.008, 0.012, 0.0), 75, 4.5)
    render('work-gears')


def shot_bracket(cad=False, batch=False):
    reset()
    if batch:
        sweep(BG, mat=None, z=-0.006)
        plate = box(0.36, 0.26, 0.004, (0, 0.02, -0.002)); assign(plate, mat_plate())
        base = bracket(); assign(base, mat_plastic('t', TITAN, 0.5)); base.rotation_euler = (0, 0, math.pi)
        objs = [base]
        for i in range(3):
            for j in range(3):
                if i == 0 and j == 0:
                    base.location = (-0.075, -0.04, 0); continue
                c = base.copy(); c.data = base.data; link(c)
                c.location = (-0.075 + i * 0.075, -0.04 + j * 0.06, 0)
        studio(280, 60, 220)
        camera((0.12, -0.30, 0.25), (0.0, 0.015, 0.0), 60, 6.3)
        render('svc-manufacturing')
        return
    sweep(BG if not cad else '#f0f0ed')
    b = bracket(); b.rotation_euler = (0, 0, math.radians(180 - 30))
    if cad:
        assign(b, mat_clay('#dedcd6')); freestyle_on(1.6); studio(150, 70, 40, warm=False)
        render_name = 'svc-design'
    else:
        assign(b, mat_plastic('t', TITAN, 0.5)); studio(280, 50, 240)
        render_name = 'work-bracket'
    camera((0.09, -0.17, 0.12), (0, 0.0, 0.016), 70, None if cad else 5.0)
    render(render_name)


def shot_gyroid():
    reset(); sweep('#dadad6')
    gy = gyroid(); assign(gy, mat_plastic('w', WARM, 0.55, 0.0002, 0.15))
    gy.rotation_euler = (0, 0, math.radians(30))
    studio(240, 40, 300)
    camera((0.1, -0.19, 0.12), (0, 0, 0.019), 70, 8)
    render('work-gyroid')


def shot_enclosures():
    reset(); sweep(BG)
    mats = [mat_plastic('e1', '#cdcdc8', 0.6), mat_plastic('e2', TITAN, 0.55), mat_plastic('e3', GRAPHITE, 0.5)]
    for i, st in enumerate((1, 2, 3)):
        e = enclosure(st); assign(e, mats[i])
        e.location = (-0.085 + i * 0.085, i * 0.01, 0)
        e.rotation_euler = (0, 0, math.radians(-12))
    studio(300, 60, 220)
    camera((0.02, -0.36, 0.2), (0.0, 0.012, 0.008), 50, 9)
    render('svc-prototyping')


def shot_enclosure_concept():
    reset(); sweep('#e4e4e0')
    e = enclosure(3); assign(e, mat_plastic('e', WARM, 0.55))
    e.rotation_euler = (0, 0, math.radians(28))
    lid = box(0.07, 0.045, 0.0025, (0, 0, 0))
    m = lid.modifiers.new('bv', 'BEVEL'); m.width = 0.006; m.segments = 8; m.limit_method = 'NONE'; apply_all(lid)
    bevel(lid, 0.0004, 2); apply_all(lid); smooth(lid)
    assign(lid, mat_plastic('l', BLUE, 0.5))
    lid.location = (-0.03, 0.06, 0.0); lid.rotation_euler = (0, 0, math.radians(14))
    studio(280, 55, 240)
    camera((0.05, -0.18, 0.15), (-0.01, 0.02, 0.008), 65, 6)
    render('work-enclosure')


def shot_infill():
    reset(); sweep('#dadad6')
    o, hx = infill_block()
    m = mat_plastic('i', BLUE, 0.5, 0.0002, 0.15)
    assign(o, m); assign(hx, m)
    for ob in (o, hx):
        ob.rotation_euler = (0, 0, math.radians(18))
    studio(260, 50, 260)
    camera((0.03, -0.1, 0.105), (0, 0.002, 0.008), 75, 6.3)
    render('work-infill')


def shot_macro():
    reset(); sweep('#cfcfcb')
    b = cyl(0.02, 0.03, 0, 160)
    bevel(b, 0.0008, 3); apply_all(b); smooth(b, 30)
    assign(b, mat_plastic('m', BLUE, 0.38, 0.0003, 0.7))
    area('key', (-0.14, -0.02, 0.03), (0, 0, 0.015), 0.05, 40, (1, .96, .9))
    area('rim', (0.1, 0.06, 0.05), (0, 0, 0.015), 0.06, 26)
    area('fill', (0.08, -0.12, 0.02), (0, 0, 0.015), 0.2, 6)
    camera((0.0, -0.07, 0.026), (0.0, 0, 0.017), 100, 9, 0.05)
    render('work-surface')


def shot_printing():
    """Gear mid-print on a textured plate, with the purge line."""
    reset()
    w = bpy.context.scene.world.node_tree.nodes['Background']; w.inputs[0].default_value = srgb('#8a8f96'); w.inputs[1].default_value = 0.6
    sweep('#2a2e34', z=-0.006)
    plate = box(0.3, 0.22, 0.004, (0, 0.03, -0.002)); assign(plate, mat_plate())
    g = gear(28, 0.0022, 0.0055); assign(g, mat_plastic('p', '#d9d5cc', 0.5, 0.0002, 0.2))
    line = box(0.14, 0.0008, 0.0003, (0, -0.055, 0.00015)); assign(line, mat_plastic('l', '#d9d5cc', 0.5, 0))
    g.location = (-0.03, 0.0, 0)
    im = impeller(0.026, 6, 0.013); assign(im, mat_plastic('p2', BLUE, 0.5, 0.0002, 0.2)); im.location = (0.045, 0.02, 0)
    area('key', (-0.3, -0.3, 0.4), (0, 0, 0), 0.5, 180, (1, .96, .9))
    area('rim', (0.25, 0.4, 0.25), (0, 0, 0), 0.4, 200)
    area('fill', (0.4, -0.2, 0.1), (0, 0, 0), 0.6, 25, (.9, .95, 1))
    camera((0.0, -0.22, 0.13), (0.008, 0.008, 0.004), 55, 6.3)
    render('svc-printing')


SHOTS = {
    'hero-cad': lambda: shot_hero(True),
    'hero-print': lambda: shot_hero(False),
    'svc-printing': shot_printing,
    'svc-design': lambda: shot_bracket(cad=True),
    'svc-prototyping': shot_enclosures,
    'svc-manufacturing': lambda: shot_bracket(batch=True),
    'work-gears': shot_gears,
    'work-bracket': lambda: shot_bracket(),
    'work-gyroid': shot_gyroid,
    'work-enclosure': shot_enclosure_concept,
    'work-infill': shot_infill,
    'work-surface': shot_macro,
}

for k, fn in SHOTS.items():
    if ONLY and k not in ONLY:
        continue
    try:
        fn()
    except Exception as e:
        import traceback; traceback.print_exc()
        print('FAILED', k, e, flush=True)
