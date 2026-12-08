import { expect, test } from 'vitest';
import { parseClipSet } from '../../src/core/clipSet';

test.each([
  [null, 'false'],
  ['', 'false'],
  ['TRUE', 'false'],
  ['other', 'false'],
  ['false', 'false'],
  ['true', 'true'],
  ['all', 'all'],
])('parses meshy=%s as %s', (value, expected) => {
  expect(parseClipSet(value)).toBe(expected);
});
