const variants = (base: string, suffixes: string[]) => [
  base,
  ...suffixes.map((suffix) => base + '_' + suffix),
];
export const idlePools: Readonly<Record<string, readonly string[]>> = {
  stand_idle: variants('stand_idle', ['b', 'c', 'd']),
  highchair_idle: variants('highchair_idle', ['b', 'c', 'd']),
  tub_idle: variants('tub_idle', ['b', 'c']),
  lie_idle: variants('lie_idle', ['b', 'c', 'd']),
  bassinet_idle: variants('bassinet_idle', ['b', 'c']),
  sleep_idle: variants('sleep_idle', ['b', 'c']),
};
export const idleBlend = {
  baseWeight: 3,
  variantWeight: 1,
  maxBaseLoops: 2,
  fadeSeconds: 0.55,
};
