import { FileLoader, TextureLoader, SRGBColorSpace, type Texture } from 'three';
import {
  GLTFLoader,
  type GLTF,
} from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { manifest, type AssetManifest, type ManifestEntry } from './manifest';

export class AssetLoader {
  private readonly gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  private readonly entries: Map<string, ManifestEntry>;
  private readonly cache = new Map<string, Promise<GLTF>>();
  private readonly modelBytes = new Map<string, Promise<ArrayBuffer>>();

  constructor(source: AssetManifest = manifest) {
    this.entries = new Map(source.assets.map((entry) => [entry.key, entry]));
  }

  has(key: string) {
    return this.entries.has(key);
  }

  async loadTexture(key: string): Promise<Texture> {
    const entry = this.entries.get(key);
    if (entry?.type !== 'texture') throw new Error('Missing texture: ' + key);
    const texture = await new TextureLoader().loadAsync(entry.file);
    texture.flipY = false;
    texture.colorSpace = SRGBColorSpace;
    return texture;
  }

  async load(
    key: string,
    ownership: 'shared' | 'owned' = 'shared',
  ): Promise<GLTF> {
    const entry = this.entries.get(key);
    if (!entry) throw new Error(`Unknown asset key: ${key}`);
    if (entry.type !== 'glb')
      throw new Error(`Asset "${key}" has unsupported type "${entry.type}".`);

    if (ownership === 'owned') {
      // Keep the download available for reselection without retaining a disposed rig.
      let bytes = this.modelBytes.get(key);
      if (!bytes) {
        bytes = new FileLoader<ArrayBuffer>()
          .setResponseType('arraybuffer')
          .loadAsync(entry.file)
          .catch((error: unknown) => {
            this.modelBytes.delete(key);
            throw error;
          });
        this.modelBytes.set(key, bytes);
      }
      const asset = await bytes;
      return this.gltf.parseAsync(
        asset,
        entry.file.slice(0, entry.file.lastIndexOf('/') + 1),
      );
    }

    const cached = this.cache.get(key);
    if (cached) return cached;

    const pending = this.gltf.loadAsync(entry.file).catch((error: unknown) => {
      this.cache.delete(key);
      throw error;
    });
    this.cache.set(key, pending);
    return pending;
  }

  preload(): Promise<GLTF[]> {
    const entries = [...this.entries.values()].filter(
      (entry) => entry.preload && entry.type === 'glb',
    );
    return Promise.all(entries.map((entry) => this.load(entry.key)));
  }
}
