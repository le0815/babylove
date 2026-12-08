import bpy, sys
src, out = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm=[o for o in bpy.context.scene.objects if o.type=='ARMATURE'][0]
if arm.animation_data: arm.animation_data.action=None
for pb in arm.pose.bones: pb.rotation_quaternion=(1,0,0,0); pb.location=(0,0,0); pb.scale=(1,1,1)
bpy.context.view_layer.update()
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
big=max(meshes,key=lambda o:len(o.data.vertices))
for o in meshes:
    if o is not big: bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active=big
for m in list(big.modifiers):
    if m.type=='ARMATURE': bpy.ops.object.modifier_apply(modifier=m.name)
big.parent=None
bpy.data.objects.remove(arm)
for o in list(bpy.context.scene.objects):
    if o is not big: bpy.data.objects.remove(o)
big.vertex_groups.clear()
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
pts=[v.co for v in big.data.vertices]
print('BBOX',[round(min(p[i] for p in pts),3) for i in range(3)],[round(max(p[i] for p in pts),3) for i in range(3)], 'verts', len(pts))
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_animations=False, export_skins=False)
