import data from '../../../assets/manifest.json';
import { isAssetManifest } from '../../core/manifest';

export { isAssetManifest };
export type { AssetManifest, ManifestEntry } from '../../core/manifest';

if (!isAssetManifest(data))
  throw new Error('Invalid assets/manifest.json (expected schema v2).');

export const manifest = data;
