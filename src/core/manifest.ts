export interface ManifestEntry {
  key: string;
  file: string;
  type: 'glb' | 'ktx2' | 'texture' | 'audio';
  room?: string;
  preload: boolean;
}

export interface AssetManifest {
  version: 2;
  assets: ManifestEntry[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function isAssetManifest(value: unknown): value is AssetManifest {
  if (!isRecord(value) || value.version !== 2 || !Array.isArray(value.assets))
    return false;

  const keys = new Set<string>();
  for (const entry of value.assets) {
    if (
      !isRecord(entry) ||
      typeof entry.key !== 'string' ||
      !/^[a-z0-9]+(?:_[a-z0-9]+)*$/.test(entry.key) ||
      typeof entry.file !== 'string' ||
      !/^\/assets\/(?:[\w-]+\/)*[\w-]+\.[\w-]+$/.test(entry.file) ||
      (entry.type !== 'glb' &&
        entry.type !== 'ktx2' &&
        entry.type !== 'texture' &&
        entry.type !== 'audio') ||
      (entry.room !== undefined &&
        (typeof entry.room !== 'string' || !entry.room.trim())) ||
      typeof entry.preload !== 'boolean' ||
      keys.has(entry.key)
    )
      return false;

    keys.add(entry.key);
  }

  return true;
}
