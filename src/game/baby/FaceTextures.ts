import {
  MeshStandardMaterial,
  SkinnedMesh,
  type Object3D,
  type Texture,
  type WebGLRenderer,
} from 'three';
import { faceConfig, type FaceAtlases, type FaceKey } from '../../config/face';
import type { AssetLoader } from '../assets/AssetLoader';

export class FaceTextures {
  private readonly maps = new Map<MeshStandardMaterial, Texture>();
  private readonly cache = new Map<string, Texture>();
  private started = false;
  private disposed = false;
  private current: FaceKey = 'neutral';

  constructor(
    baby: Object3D,
    private readonly loader: AssetLoader,
    private readonly renderer: WebGLRenderer,
    private readonly atlases: FaceAtlases,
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
      face === 'neutral' ? undefined : this.cache.get(this.atlases[face]);
    const current = map ? face : 'neutral';
    if (current === this.current) return;
    for (const [material, base] of this.maps) material.map = map ?? base;
    this.current = current;
  }

  preload() {
    if (this.started || this.disposed) return;
    this.started = true;
    const base = this.maps.values().next().value;
    if (base) void this.load(base);
  }

  dispose() {
    this.disposed = true;
    this.set('neutral');
    for (const map of this.cache.values()) map.dispose();
    this.cache.clear();
    this.maps.clear();
  }

  private async load(base: Texture) {
    // Fetch together, but prepare and upload at most one atlas per frame.
    const pending = Object.values(this.atlases).map(
      (key) => [key, this.loader.loadTexture(key).catch(() => null)] as const,
    );
    for (const [key, texture] of pending) {
      const map = await texture;
      try {
        if (this.disposed) continue;
        if (!map) throw new Error('Missing texture');
        const image = map.image as HTMLImageElement;
        await image.decode();
        if (this.disposed) continue;
        await new Promise(requestAnimationFrame);
        if (this.disposed) continue;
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
        if (import.meta.env.DEV && !this.disposed)
          console.warn('Optional face texture unavailable: ' + key);
      } finally {
        if (!this.cache.has(key)) map?.dispose();
      }
    }
  }
}
