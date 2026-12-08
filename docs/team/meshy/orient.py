import bpy, sys, mathutils
src, out = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
pts=[o.matrix_world@v.co for o in ms for v in o.data.vertices]
mn=[min(p[i] for p in pts) for i in range(3)]; mx=[max(p[i] for p in pts) for i in range(3)]
print('BBOX', [round(x,3) for x in mn], [round(x,3) for x in mx], 'objs', [(o.name, o.type) for o in bpy.context.scene.objects])
# nose direction: centroid of top 30% verts (head) front-most along +/-Y
head=[p for p in pts if p.z > mn[2]+0.7*(mx[2]-mn[2])]
print('HEAD_Y_RANGE', round(min(p.y for p in head),3), round(max(p.y for p in head),3))
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.color_type='TEXTURE'
sc.render.resolution_x=sc.render.resolution_y=500
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.type='ORTHO'
c=mathutils.Vector([(a+b)/2 for a,b in zip(mn,mx)]); cam.data.ortho_scale=max(b-a for a,b in zip(mn,mx))*1.2
for name,d in [('negY',(0,-1,0)),('posY',(0,1,0))]:
    d=mathutils.Vector(d); cam.location=c+d*5; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=out+'_'+name+'.png'; bpy.ops.render.render(write_still=True)
