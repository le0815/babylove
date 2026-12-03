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
  if (basename(file) === 'room_sleep.glb') {
    for (const mesh of document.getRoot().listMeshes()) {
      if (mesh.getName().startsWith('hit_')) continue;
      for (const primitive of mesh.listPrimitives()) {
        const on = primitive.getAttribute('COLOR_0');
        const off = primitive.getAttribute('COLOR_1');
        expect(on, mesh.getName()).toBeTruthy();
        expect(off?.getCount(), mesh.getName()).toBe(on!.getCount());
      }
    }
  }
  const issues = checkAsset(
    basename(file),
    summarizeGlb(document, bytes.byteLength),
  );
  expect(issues, issues.join('\n')).toEqual([]);
});
