
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder': MeshoptDecoder});
const res = {};
for (const r of ['room_bedroom','room_kitchen','room_bathroom','room_sleep']) {
  const doc = await io.read('/root/babylove/assets/3d/build/'+r+'.glb');
  res[r] = doc.getRoot().listNodes().filter(n => /^(cam_|anchor_)/.test(n.getName())).map(n => ({ n: n.getName(), t: n.getWorldTranslation().map(v=>+v.toFixed(3)), r: n.getWorldRotation().map(v=>+v.toFixed(3)), cam: !!n.getCamera() , yfov: n.getCamera()?.getYFov()}));
}
console.log(JSON.stringify(res));
