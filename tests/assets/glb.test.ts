import { readFile } from 'node:fs/promises';
import { basename } from 'node:path';
import { expect, test } from 'vitest';
import { checkAsset } from '../../src/core/assetCheck';
import { manifest } from '../../src/game/assets/manifest';
import { createGlbIO, summarizeGlb } from './glbSummary';

const glbs = manifest.assets.filter((entry) => entry.type === 'glb');

test.each(glbs)('$key meets the GLB asset contract', async ({ file }) => {
  const path = new URL(`../../public${file}`, import.meta.url);
  const bytes = await readFile(path).catch((error: NodeJS.ErrnoException) => {
    if (error.code === 'ENOENT') {
      throw new Error(
        `Missing GLB: public${file}. Export the source GLB and run npm run assets:3d.`,
      );
    }
    throw error;
  });

  const io = await createGlbIO();
  const document = await io.readBinary(Uint8Array.from(bytes));
  const issues = checkAsset(
    basename(file),
    summarizeGlb(document, bytes.byteLength),
  );
  expect(issues, issues.join('\n')).toEqual([]);
});
