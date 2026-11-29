// Node types are not included in the browser-focused TypeScript configuration.
// @ts-expect-error Node built-ins are available in Vitest's Node runtime.
import { existsSync, statSync } from 'node:fs';
// @ts-expect-error Node built-ins are available in Vitest's Node runtime.
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import manifest from '../assets/manifest.json';

describe('runtime assets', () => {
  it('contains every manifest file', () => {
    const missing = manifest
      .map(({ file }) => file)
      .filter((file) => {
        const path = resolve('public/assets', file);
        return !existsSync(path) || !statSync(path).isFile();
      });
    expect(missing).toEqual([]);
  });
});
