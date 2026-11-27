import { describe, expect, it } from 'vitest';
import { integerScale } from '../src/core/integerScale';
describe('integerScale', () => {
  it('uses the largest fitting integer and clamps to one', () => {
    expect(integerScale(360, 640)).toBe(1);
    expect(integerScale(390, 844)).toBe(1);
    expect(integerScale(1920, 1080)).toBe(1);
    expect(integerScale(1080, 1920)).toBe(3);
    expect(integerScale(200, 300)).toBe(1);
  });
});
