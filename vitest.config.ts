import { defineConfig } from 'vitest/config';
export default defineConfig({
  test: {
    include: ['tests/**/*.test.ts'],
    coverage: {
      include: ['src/core/**'],
      reporter: ['text'],
      reportOnFailure: true,
      thresholds: { lines: 90, functions: 90, branches: 90, statements: 90 },
    },
  },
});
