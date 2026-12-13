import {
  Mesh,
  SkinnedMesh,
  Texture,
  type Material,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import type { FaceAtlases } from '../../config/face';
import type { AssetLoader } from '../assets/AssetLoader';
import { addCareColliders } from '../BabySurface';
import type { createSoftMaterials } from '../materials';
import { addTripoColliders, registerColliders } from '../roomScene';
import { FaceTextures } from './FaceTextures';
import { attachTripoFingers } from './TripoPose';

export function prepareBabyModel(
  asset: GLTF,
  atlases: FaceAtlases | undefined,
  loader: AssetLoader,
  renderer: WebGLRenderer,
  materials: ReturnType<typeof createSoftMaterials>,
) {
  const { scene } = asset;
  const originals = new Set<Material>();
  const textures = new Set<Texture>();
  scene.traverse((node) => {
    if (!(node instanceof Mesh)) return;
    for (const material of [node.material].flat()) {
      originals.add(material);
      for (const value of Object.values(material))
        if (value instanceof Texture) textures.add(value);
    }
  });
  let faces: FaceTextures | undefined;

  function dispose() {
    scene.removeFromParent();
    faces?.dispose();
    const geometries = new Set<Mesh['geometry']>();
    const skeletons = new Set<SkinnedMesh['skeleton']>();
    scene.traverse((node) => {
      if (!(node instanceof Mesh)) return;
      geometries.add(node.geometry);
      for (const material of [node.material].flat()) originals.add(material);
      if (node instanceof SkinnedMesh) skeletons.add(node.skeleton);
    });
    for (const geometry of geometries) geometry.dispose();
    for (const skeleton of skeletons) skeleton.dispose();
    for (const material of originals) material.dispose();
    // The eye environment belongs to the shared material factory.
    const bitmaps = new Set<ImageBitmap>();
    for (const texture of textures) {
      texture.dispose();
      if (
        typeof ImageBitmap !== 'undefined' &&
        texture.image instanceof ImageBitmap
      )
        bitmaps.add(texture.image);
    }
    for (const bitmap of bitmaps) bitmap.close();
  }

  try {
    if (atlases) addTripoColliders(scene);
    const colliders = registerColliders(scene);
    const careColliders = atlases
      ? addCareColliders(scene, colliders)
      : colliders;
    materials.apply(scene, 'character');
    if (atlases) {
      attachTripoFingers(scene, (prop) => materials.apply(prop, 'character'));
      faces = new FaceTextures(scene, loader, renderer, atlases);
    }
    return { asset, colliders, careColliders, faces, dispose };
  } catch (error) {
    dispose();
    throw error;
  }
}
