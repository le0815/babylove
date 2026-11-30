export function clampDpr(devicePixelRatio: number, tierMaxDpr: number): number {
  return Math.min(devicePixelRatio, tierMaxDpr);
}

export function averageFps(frameCount: number, elapsedMs: number): number {
  return elapsedMs > 0 ? (frameCount * 1000) / elapsedMs : 0;
}

export function accumulateFixedSteps(
  remainderMs: number,
  deltaMs: number,
  intervalMs: number,
): { steps: number; remainderMs: number } {
  const elapsedMs = remainderMs + deltaMs;
  return {
    steps: Math.floor(elapsedMs / intervalMs),
    remainderMs: elapsedMs % intervalMs,
  };
}
