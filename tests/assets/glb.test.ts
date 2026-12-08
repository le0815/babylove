import { newbornItems, tripoAnimationContract } from '../../src/config/assets';
import { readFile } from 'node:fs/promises';
import { basename } from 'node:path';
import { expect, test } from 'vitest';
import { checkAsset } from '../../src/core/assetCheck';
import { manifest } from '../../src/game/assets/manifest';
import { createGlbIO, summarizeGlb } from './glbSummary';

const glbs = manifest.assets.filter((entry) => entry.type === 'glb');

test('ships the newborn items through the manifest', () => {
  expect(glbs.find((entry) => entry.key === newbornItems.key)?.file).toBe(
    '/assets/3d/items_newborn.glb',
  );
});

test.each(glbs)('$key meets the GLB asset contract', async ({ key, file }) => {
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
  if (basename(file) === newbornItems.key + '.glb') {
    const nodes = document.getRoot().listNodes();
    expect(nodes.map((n) => n.getName())).toEqual(
      expect.arrayContaining(newbornItems.nodes),
    );
    for (const [name, children] of Object.entries(newbornItems.children)) {
      expect(
        nodes
          .find((n) => n.getName() === name)
          ?.listChildren()
          .map((n) => n.getName()),
      ).toEqual(expect.arrayContaining(children));
    }
  }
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
  const summary = summarizeGlb(document, bytes.byteLength);
  if (
    key === tripoAnimationContract.sleepKey ||
    key === tripoAnimationContract.allKey
  ) {
    // A skeleton-only export has no skin object to identify its joint nodes.
    summary.bones = document
      .getRoot()
      .listNodes()
      .map((node) => node.getName())
      .filter((name) => name !== tripoAnimationContract.rigRoot);
  }
  const issues = checkAsset(basename(file), summary);
  expect(issues, issues.join('\n')).toEqual([]);
});
