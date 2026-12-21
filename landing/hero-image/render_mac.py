import bpy, sys, math, json
from mathutils import Vector
args = json.loads(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.usd_import(filepath=args["model"])
sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type in ("CAMERA", "LIGHT"): bpy.data.objects.remove(o)
scr = bpy.data.objects["lidqkpaVJriYQHN"]
img = bpy.data.images.load(args["screen"])
m = bpy.data.materials.new("ScreenUI"); m.use_nodes = True
nt = m.node_tree; nt.nodes.clear()
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img; tex.interpolation = "Cubic"
em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = args.get("glow", 1.0)
# a little glass reflection on top of the picture
gl = nt.nodes.new("ShaderNodeBsdfPrincipled"); gl.inputs["Roughness"].default_value = 0.12; gl.inputs["Specular IOR Level"].default_value = 0.25; gl.inputs["Base Color"].default_value = (0,0,0,1)
mix = nt.nodes.new("ShaderNodeAddShader"); out = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(tex.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs[0], mix.inputs[0]); nt.links.new(gl.outputs[0], mix.inputs[1]); nt.links.new(mix.outputs[0], out.inputs[0])
scr.data.materials.clear(); scr.data.materials.append(m)
# camera
cam = bpy.data.cameras.new("cam"); cam.lens = args.get("lens", 50)
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
co.location = Vector(args["cam"]); tgt = Vector(args["target"])
co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
if args.get("roll"): co.rotation_euler.rotate_axis("Z", math.radians(args["roll"]))
# light: soft sky + key + rim
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.62, 0.70, 0.68, 1); bg.inputs[1].default_value = args.get("world", 0.6)
def area(name, loc, size, power, color=(1,1,1)):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = power; l.color = color
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc)
    o.rotation_euler = (Vector((0,0.05,0.05)) - o.location).to_track_quat("-Z","Y").to_euler()
area("key", (-0.6, -0.5, 0.8), 0.8, 60)
area("fill", (0.7, -0.4, 0.3), 0.8, 20, (0.9,1,0.97))
area("rim", (0.2, 0.7, 0.6), 0.6, 40)
sc.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences; prefs.compute_device_type = "CUDA"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    sc.cycles.device = "GPU"
except Exception as e: print("GPU off", e)
sc.cycles.samples = args.get("samples", 64); sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.resolution_x, sc.render.resolution_y = args["res"]; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.render.filepath = args["out"]
bpy.ops.render.render(write_still=True)
# where the screen's corners land in the picture (for the HTML overlay)
from bpy_extras.object_utils import world_to_camera_view
me = scr.data; mw = scr.matrix_world
uvl = me.uv_layers.active.data
corners = {}
for poly in me.polygons:
    for li in poly.loop_indices:
        uv = tuple(uvl[li].uv); v = mw @ me.vertices[me.loops[li].vertex_index].co
        p = world_to_camera_view(sc, co, v)
        corners[(round(uv[0],3), round(uv[1],3))] = (round(p.x*args["res"][0],1), round((1-p.y)*args["res"][1],1))
pts = sorted(corners.items())
best = lambda f: min(pts, key=f)
print("UVCORNERS", json.dumps({"tl": best(lambda t: (t[0][0]) - t[0][1])[1], "tr": best(lambda t: -t[0][0] - t[0][1])[1],
  "bl": best(lambda t: t[0][0] + t[0][1])[1], "br": best(lambda t: -t[0][0] + t[0][1])[1],
  "uvrange": [min(u for (u,v),_ in pts), max(u for (u,v),_ in pts), min(v for (u,v),_ in pts), max(v for (u,v),_ in pts)]}))

# project screen points given as (u, v) - v up - onto the picture
cw = {}
for poly in me.polygons:
    for li in poly.loop_indices:
        uv = uvl[li].uv; cw[(round(uv[0],3), round(uv[1],3))] = mw @ me.vertices[me.loops[li].vertex_index].co
k = list(cw.keys())
def near(t): return cw[min(k, key=lambda q: (q[0]-t[0])**2 + (q[1]-t[1])**2)]
c00, c10, c01, c11 = near((0,0)), near((1,0)), near((0,1)), near((1,1))
outp = {}
for name, (u, v) in args.get("points", {}).items():
    P = c00*(1-u)*(1-v) + c10*u*(1-v) + c01*(1-u)*v + c11*u*v
    q = world_to_camera_view(sc, co, P)
    outp[name] = [round(q.x*args["res"][0],1), round((1-q.y)*args["res"][1],1)]
print("POINTS", json.dumps(outp))
