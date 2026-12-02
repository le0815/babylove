"""A3.T4 review: high-resolution close-ups of a finished (processed, face -Y) baby GLB and a
full-body render framed like the reference thumb, next to it (full_vs_ref.png).

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_review_closeups.py -- <final.glb> <thumb.png> <out dir>
"""

import bpy,sys,math
import numpy as np
from mathutils import Vector
f=sys.argv[-3]; ref=sys.argv[-2]; out=sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=f)
body=[o for o in bpy.data.objects if o.type=="MESH" and o.modifiers][0]
arm=[o for o in bpy.data.objects if o.type=="ARMATURE"][0]
for o in bpy.data.objects:
    if o.type=="MESH" and o is not body: o.hide_render=True
sc=bpy.context.scene; sc.render.engine="BLENDER_EEVEE"; sc.render.resolution_x=sc.render.resolution_y=1024
sc.view_settings.view_transform="Standard"
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes["Background"]; bg.inputs[0].default_value=(0.93,0.93,0.95,1); bg.inputs[1].default_value=0.9
for name, rot, e in (("key", (math.radians(50), 0, math.radians(30)), 2.6),("fill", (math.radians(60), 0, math.radians(200)), 1.0)):
    ld=bpy.data.lights.new(name,"SUN"); ld.energy=e; ld.use_shadow=False; ob=bpy.data.objects.new(name,ld); ob.rotation_euler=rot; sc.collection.objects.link(ob)
cd=bpy.data.cameras.new("c"); cd.type="ORTHO"; cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
B=arm.data.bones
Wp=lambda n: arm.matrix_world@B[n].head_local
co=np.array([v.co for v in body.data.vertices]); H=float(np.ptp(co[:,2])); top=co[:,2].max()
F=Vector((0,-1,0)); Lf=Vector((1,0,0)); U=Vector((0,0,1))   # face -Y, baby's left = +X
head=Wp("Head")
hc=Vector((0,0,top-0.27*H)); hc.y=float(co[co[:,2]>top-0.45*H][:,1].mean())
shots=[
 ("face_front", hc, F, 0.5*H),
 ("eyes", hc+U*0.02*H+F*0.1*H, F, 0.26*H),
 ("mouth_cheeks", hc-U*0.08*H, F+U*0.1, 0.3*H),
 ("ear_L", hc+Lf*0.27*H-U*0.03*H, Lf*0.6+F, 0.2*H),
 ("ear_R", hc-Lf*0.27*H-U*0.03*H, -Lf*0.6+F, 0.2*H),
 ("ear_L_back", hc+Lf*0.27*H-U*0.03*H, Lf*0.5-F, 0.2*H),
 ("ear_R_back", hc-Lf*0.27*H-U*0.03*H, -Lf*0.5-F, 0.2*H),
 ("curl", Vector((0,float(co[co[:,2]>top-0.05*H][:,1].mean()),top-0.04*H)), F*0.6+U+Lf*0.2, 0.16*H),
 ("head_back", hc, -F+U*0.2, 0.55*H),
 ("hand_L_palm", Wp("L_Hand")+Lf*0.04*H, F+Lf*0.3, 0.17*H),
 ("hand_L_back", Wp("L_Hand")+Lf*0.04*H, -F+Lf*0.3, 0.17*H),
 ("hand_R_palm", Wp("R_Hand")-Lf*0.04*H, F-Lf*0.3, 0.17*H),
 ("hand_R_back", Wp("R_Hand")-Lf*0.04*H, -F-Lf*0.3, 0.17*H),
 ("feet", (Wp("L_Foot")+Wp("R_Foot"))/2, F+U*0.5, 0.4*H),
 ("soles", (Wp("L_Foot")+Wp("R_Foot"))/2-U*0.05*H, F*0.3-U, 0.4*H),
 ("cuffs_legs", (Wp("L_Thigh")+Wp("R_Thigh"))/2-U*0.05*H, F-U*0.3, 0.4*H),
 ("sleeve_L", Wp("L_Upperarm")+Lf*0.05*H, F+Lf*0.6, 0.22*H),
 ("collar", (Wp("Spine02")+Wp("Head"))/2, F+U*0.3, 0.3*H),
 ("collar_back", (Wp("Spine02")+Wp("Head"))/2, -F+U*0.3, 0.3*H),
]
for name,t,d,s in shots:
    d=d.normalized(); cam.location=t+d*3; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); cd.ortho_scale=s
    sc.render.filepath=out+"/close_"+name+".png"; bpy.ops.render.render(write_still=True)
# full body, same framing as the reference thumb (600x778, figure bbox x 85-514, y 78-699)
img=bpy.data.images.load(ref); rw,rh=img.size
sc.render.resolution_x, sc.render.resolution_y = rw, rh
sc.render.film_transparent=True
d=(F+U*0.12).normalized()
fh=699-78; scale=H/ (fh/rh)   # ortho_scale spans the larger side (height)
cmid=Vector((0,float(co[:,1].mean()),top-H*( (rh/2-78)/fh )))
cam.location=cmid+d*3; cam.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); cd.ortho_scale=scale
sc.render.filepath=out+"/full_vs_ref_render.png"; bpy.ops.render.render(write_still=True)
# side by side on white
r=np.array(bpy.data.images.load(out+"/full_vs_ref_render.png").pixels[:]).reshape(rh,rw,4)
a=np.array(img.pixels[:]).reshape(rh,rw,4)
def onwhite(p): return p[...,:3]*p[...,3:4]+(1-p[...,3:4])
sb=np.ones((rh,rw*2,4)); sb[:,:rw,:3]=onwhite(a); sb[:,rw:,:3]=onwhite(r)
im=bpy.data.images.new("sbs",rw*2,rh); im.pixels[:]=sb.ravel(); im.filepath_raw=out+"/full_vs_ref.png"; im.file_format="PNG"; im.save()
print("DONE")
