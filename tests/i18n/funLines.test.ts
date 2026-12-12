import { expect, it } from 'vitest';
import { funLines } from '../../src/i18n/funLines';

const { greeting, ...other } = funLines;
const groups = { ...other, ...greeting };

it.each(Object.entries(groups))(
  '%s has editable lines with valid text and placeholders',
  (_, lines) => {
    expect(lines.length).toBeGreaterThan(0);
    for (const line of lines) {
      expect(typeof line).toBe('string');
      expect(line.trim()).not.toBe('');
      expect(line.length).toBeLessThanOrEqual(100);
      expect(line.replaceAll('{name}', '')).not.toMatch(/[{}]/);
    }
  },
);
