import bpy, sys, mathutils
src, out = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm=[o for o in bpy.context.scene.objects if o.type=='ARMATURE'][0]
acts=[a.name for a in bpy.data.actions]; print('ACTIONS', acts, 'BONES', len(arm.data.bones), [b.name for b in arm.data.bones][:40])
act=arm.animation_data.action if arm.animation_data else bpy.data.actions[0]
f0,f1=[int(x) for x in act.frame_range]; print('RANGE', f0, f1)
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.color_type='TEXTURE'
sc.render.resolution_x=sc.render.resolution_y=360
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'
big=max([o for o in sc.objects if o.type=='MESH'], key=lambda o: len(o.data.vertices))
def bbox():
    dg=bpy.context.evaluated_depsgraph_get(); e=big.evaluated_get(dg); m=e.to_mesh()
    pts=[e.matrix_world@v.co for v in list(m.vertices)[::15]]; e.to_mesh_clear()
    return [min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]
for k in range(6):
    f=f0+int((f1-f0)*k/5); sc.frame_set(f); mn,mx=bbox()
    print('F',f,'minZ',round(mn[2],3),'maxZ',round(mx[2],3))
    c=mathutils.Vector([(a+b)/2 for a,b in zip(mn,mx)]); cam.data.ortho_scale=max(b-a for a,b in zip(mn,mx))*1.15
    for name,d in [('front',(0,-1,0)),('side',(1,0,0)),('top',(0,0,1))]:
        d=mathutils.Vector(d); cam.location=c+d*5; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
        sc.render.filepath=f'{out}_{name}_{k}.png'; bpy.ops.render.render(write_still=True)
