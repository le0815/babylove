export function radialAlpha(size: number, falloff: number): Uint8Array {
  const rgba = new Uint8Array(size * size * 4).fill(255);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const radius = Math.hypot(
        (2 * (x + 0.5)) / size - 1,
        (2 * (y + 0.5)) / size - 1,
      );
      rgba[(y * size + x) * 4 + 3] = Math.round(
        255 * Math.max(0, 1 - radius * radius) ** falloff,
      );
    }
  }
  return rgba;
}

interface ParticleCurve {
  scale: readonly [number, number, number];
  peakAt: number;
  fadeIn: number;
  fadeOut: number;
}

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export function smoothstep(value: number): number {
  const t = clamp01(value);
  return t * t * (3 - 2 * t);
}

export function particleOpacity(
  progress: number,
  curve: ParticleCurve,
): number {
  return (
    smoothstep(progress / curve.fadeIn) *
    smoothstep((1 - progress) / (1 - curve.fadeOut))
  );
}

export function particleScale(progress: number, curve: ParticleCurve): number {
  const [start, peak, end] = curve.scale;
  if (progress < curve.peakAt) {
    return start + (peak - start) * smoothstep(progress / curve.peakAt);
  }
  return (
    peak +
    (end - peak) * smoothstep((progress - curve.peakAt) / (1 - curve.peakAt))
  );
}
