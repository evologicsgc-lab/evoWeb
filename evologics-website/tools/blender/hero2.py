import sys, os, math
sys.argv = ['x', '--', '/home/claude/render/out2', 'none']
exec(open('/home/claude/render/parts.py').read().split("SHOTS = {")[0])
import numpy as np
from mathutils import Vector

def printed_gyroid(size=0.05, h=0.026, cells=3.0, thick=0.13, wall=0.012, res=150):
    from skimage import measure
    lin = np.linspace(-0.03, 1.03, res)
    zl = np.linspace(-0.03, h/size + 0.03, int(res*(h/size)+8))
    X, Y, Z = np.meshgrid(lin, lin, zl, indexing='ij')
    k = 2*math.pi*cells
    f = np.sin(k*X)*np.cos(k*Y)+np.sin(k*Y)*np.cos(k*Z)+np.sin(k*Z)*np.cos(k*X)
    g = np.abs(f) - thick
    bx = np.maximum.reduce([-X, X-1, -Y, Y-1])
    shell = np.abs(bx + wall/2) - wall/2
    solid = np.minimum(g, shell)
    lim = np.maximum.reduce([bx, -Z, Z-h/size])
    vol = np.maximum(solid, lim)
    sp = (lin[1]-lin[0], lin[1]-lin[0], zl[1]-zl[0])
    v, faces, _, _ = measure.marching_cubes(vol, 0.0, spacing=sp)
    v[:, 0] += lin[0]; v[:, 1] += lin[0]; v[:, 2] += zl[0]
    v *= size; v[:, 0] -= size/2; v[:, 1] -= size/2
    me = bpy.data.meshes.new('pg'); me.from_pydata(v.tolist(), [], faces.tolist())
    ob = link(bpy.data.objects.new('pg', me))
    for p in me.polygons: p.use_smooth = True
    return ob

def metal(hexc, rough=0.3, metallic=1.0):
    m = mat_flat(hexc, rough); m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = metallic
    return m

def hotend(x, y, ztip):
    parts = []
    # nozzle: hex + cone
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=0.0005, radius2=0.0028, depth=0.004)
    bmesh.ops.translate(bm, vec=Vector((x, y, ztip+0.002)), verts=bm.verts); n1 = mesh_obj('nz', bm)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0042, radius2=0.0042, depth=0.003)
    bmesh.ops.translate(bm, vec=Vector((x, y, ztip+0.0055)), verts=bm.verts); n2 = mesh_obj('nh', bm)
    brass = metal('#c9a45c', 0.28)
    for o in (n1, n2): assign(o, brass); smooth(o, 40)
    # heater block
    hb = box(0.023, 0.016, 0.0115, (x+0.004, y, ztip+0.007+0.00575)); bevel(hb, 0.0006, 2); apply_all(hb)
    assign(hb, metal('#b9bec4', 0.38))
    # silicone sock over the heater block
    sk = box(0.0255, 0.0185, 0.0125, (x+0.004, y, ztip+0.0068+0.00625)); m_ = sk.modifiers.new('bv','BEVEL'); m_.width=0.0025; m_.segments=6; m_.limit_method='NONE'; apply_all(sk); smooth(sk)
    sock = mat_flat('#1c1f23', 0.75); assign(sk, sock)
    hole = cyl(0.0034, 0.004, ztip+0.0055, 32, (x, y)); boolean(sk, [hole]); smooth(sk)
    # heat break
    br = cyl(0.0016, 0.006, ztip+0.0185, 32, (x, y)); assign(br, metal('#d2d6da', 0.2))
    # heatsink fins
    zs = ztip + 0.0245
    core = cyl(0.0045, 0.03, zs, 48, (x, y)); assign(core, metal('#3a3f46', 0.4))
    finm = metal('#30353c', 0.42)
    for i in range(11):
        f = cyl(0.0115, 0.0011, zs + i*0.0027, 96, (x, y)); bevel(f, 0.0002, 1); apply_all(f); smooth(f); assign(f, finm)
    # carriage plate behind
    cp = box(0.07, 0.006, 0.065, (x+0.01, y+0.018, zs+0.022)); bevel(cp, 0.001, 3); apply_all(cp)
    assign(cp, metal('#1b1e22', 0.5, 0.6))
    for sx in (-0.018, 0.038):
        for sz in (0.0, 0.042):
            sc = cyl(0.0022, 0.002, 0, 32, (0, 0)); sc.rotation_euler = (math.pi/2, 0, 0); sc.location = (x+sx, y+0.0145, zs+sz)
            assign(sc, metal('#8d939a', 0.3))
    # fan duct (dark plastic) on the side
    fd = box(0.03, 0.012, 0.026, (x+0.03, y+0.01, ztip+0.026)); bevel(fd, 0.002, 3); apply_all(fd)
    assign(fd, mat_plastic('duct', '#22262b', 0.6, 0.0002, 0.1))
    # rail above
    rail = box(0.6, 0.02, 0.02, (0, y+0.03, zs+0.075)); bevel(rail, 0.0012, 2); apply_all(rail)
    assign(rail, metal('#2b2f35', 0.35, 0.8))

reset()
s = bpy.context.scene
w = s.world.node_tree.nodes['Background']; w.inputs[0].default_value = srgb('#15171b'); w.inputs[1].default_value = 0.25
s.view_settings.exposure = -3.6
sweep('#16181c', z=-0.004)
plate = box(0.4, 0.3, 0.004, (0, 0.04, -0.002)); pm = mat_plate(); pm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = srgb('#0c0d0f'); pm.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0.0; pm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.6; assign(plate, pm)
pg = printed_gyroid(); assign(pg, mat_plastic('pla', '#e9e6df', 0.5, 0.0002, 0.18))
pg.rotation_euler = (0, 0, math.radians(14))
ztop = 0.026
hotend(0.006, -0.004, ztop + 0.0003)
imp = impeller(0.03, 7, 0.015); assign(imp, mat_plastic('b', BLUE, 0.48, 0.0002, 0.15)); imp.location = (0.1, 0.13, 0)
# lights: cool rim from back right, warm key from front left, top strip
area('key', (-0.18, -0.12, 0.2), (0.01, 0, 0.02), 0.12, 26, (1, .95, .88))
area('rim', (0.22, 0.25, 0.12), (0, 0, 0.03), 0.18, 120, (.85, .92, 1))
area('rim2', (-0.2, 0.25, 0.1), (0, 0, 0.03), 0.12, 60, (1, 1, 1))
area('top', (0.02, 0.02, 0.3), (0.01, 0, 0), 0.12, 10, (1, 1, 1), sy=0.04)
camera((-0.07, -0.15, 0.115), (-0.018, -0.004, 0.03), 50, 6.3, None)
bpy.context.scene.camera.data.dof.focus_object = None
bpy.context.scene.camera.data.dof.focus_distance = (Vector((-0.07,-0.15,0.115))-Vector((0.006,-0.004,0.026))).length
W = int(os.environ.get('W', '1800')); H = int(os.environ.get('H', '1500'))
s.cycles.samples = int(os.environ.get('SAMP', '64'))
s.render.resolution_x = W; s.render.resolution_y = H; s.render.resolution_percentage = 100
s.render.filepath = os.environ.get('OUTF', '/home/claude/render/out/hero-dark.png')
import time; t=time.time(); bpy.ops.render.render(write_still=True); print('RENDERED', time.time()-t)
