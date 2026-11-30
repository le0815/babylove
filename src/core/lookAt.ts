import { CHARACTER } from '../config/character';
import type { Vec3 } from './spring';

const { yawDegrees, pitchDegrees, smoothingMs } = CHARACTER.look;
const yawLimit = (yawDegrees * Math.PI) / 180;
const pitchLimit = (pitchDegrees * Math.PI) / 180;
const clamp = (value: number, limit: number) =>
  Math.max(-limit, Math.min(limit, value));

export type LookAngles = { yaw: number; pitch: number };

// Anatomical head space: +X right, +Y up, +Z forward. Positive pitch looks up.
export function targetLook([x, y, z]: Vec3): LookAngles {
  return {
    yaw: clamp(Math.atan2(x, z), yawLimit),
    pitch: clamp(Math.atan2(y, Math.hypot(x, z)), pitchLimit),
  };
}

export function smoothLook(
  from: LookAngles,
  target: LookAngles,
  deltaMs: number,
): LookAngles {
  const weight = -Math.expm1(-Math.max(0, deltaMs) / smoothingMs);
  return {
    yaw: from.yaw + (target.yaw - from.yaw) * weight,
    pitch: from.pitch + (target.pitch - from.pitch) * weight,
  };
}
