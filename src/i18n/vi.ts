const strings = {
  comingSoon: 'Sắp có',
  sleeping: 'Bé đang ngủ',
  bathroomPlaceholder: 'bathroom (placeholder)',
  light: 'Đèn',
} as const;
export function t(key: keyof typeof strings): string {
  return strings[key];
}
