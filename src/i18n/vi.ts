const strings = {} as const;
export function t(key: keyof typeof strings): string {
  return strings[key];
}
