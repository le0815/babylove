import {
  MeshStandardMaterial,
  SkinnedMesh,
  type Object3D,
  type Texture,
  type WebGLRenderer,
} from 'three';
import { faceConfig, faceTextures, type FaceKey } from '../../config/face';
import type { AssetLoader } from '../assets/AssetLoader';

export class FaceTextures {
  private readonly maps = new Map<MeshStandardMaterial, Texture>();
  private readonly cache = new Map<string, Texture>();
  private started = false;
  private current: FaceKey = 'neutral';

  constructor(
    baby: Object3D,
    private readonly loader: AssetLoader,
    private readonly renderer: WebGLRenderer,
  ) {
    baby.traverse((node) => {
      if (!(node instanceof SkinnedMesh)) return;
      for (const material of [node.material].flat())
        if (material instanceof MeshStandardMaterial && material.map)
          this.maps.set(material, material.map);
    });
  }

  get face() {
    return this.current;
  }

  set(face: FaceKey) {
    const map =
      face === 'neutral' ? undefined : this.cache.get(faceTextures[face]);
    const current = map ? face : 'neutral';
    if (current === this.current) return;
    for (const [material, base] of this.maps) material.map = map ?? base;
    this.current = current;
  }

  preload() {
    if (this.started) return;
    this.started = true;
    const base = this.maps.values().next().value;
    if (base) void this.load(base);
  }

  private async load(base: Texture) {
    // Fetch together, but prepare and upload at most one atlas per frame.
    const pending = Object.values(faceTextures).map(
      (key) => [key, this.loader.loadTexture(key).catch(() => null)] as const,
    );
    for (const [key, texture] of pending) {
      try {
        const map = await texture;
        if (!map) throw new Error('Missing texture');
        const image = map.image as HTMLImageElement;
        await image.decode();
        await new Promise(requestAnimationFrame);
        const scale = Math.min(
          1,
          faceConfig.textureMaxSize / Math.max(image.width, image.height),
        );
        const atlas = document.createElement('canvas');
        atlas.width = Math.round(image.width * scale);
        atlas.height = Math.round(image.height * scale);
        const context = atlas.getContext('2d');
        if (!context) throw new Error('Missing 2D context');
        context.drawImage(image, 0, 0, atlas.width, atlas.height);

        // Inherit the base map's UV transform, sampling and color space.
        map.image = atlas;
        map.flipY = base.flipY;
        map.colorSpace = base.colorSpace;
        map.wrapS = base.wrapS;
        map.wrapT = base.wrapT;
        map.magFilter = base.magFilter;
        map.minFilter = base.minFilter;
        map.generateMipmaps = base.generateMipmaps;
        map.anisotropy = base.anisotropy;
        map.channel = base.channel;
        map.offset.copy(base.offset);
        map.repeat.copy(base.repeat);
        map.center.copy(base.center);
        map.rotation = base.rotation;
        map.matrixAutoUpdate = base.matrixAutoUpdate;
        map.matrix.copy(base.matrix);
        map.needsUpdate = true;
        this.renderer.initTexture(map);
        this.cache.set(key, map);
      } catch {
        if (import.meta.env.DEV)
          console.warn('Optional face texture unavailable: ' + key);
      }
    }
  }
}
