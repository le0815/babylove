const strings = { comingSoon: 'Sắp có', light: 'Đèn' } as const;
export function t(key: keyof typeof strings): string {
  return strings[key];
}
