import { CHARACTER } from '../config/character';
import type { Vec3 } from './spring';

const look = CHARACTER.look;
const radians = (degrees: number) => (degrees * Math.PI) / 180;
const clamp = (value: number, limit: number) =>
  Math.max(-limit, Math.min(limit, value));

export type LookAngles = { yaw: number; pitch: number };
type LookLimits = { yawDegrees: number; pitchDegrees: number };

// Anatomical head space: +X right, +Y up, +Z forward. Positive pitch looks up.
export function targetLook(
  [x, y, z]: Vec3,
  { yawDegrees, pitchDegrees }: LookLimits = look,
): LookAngles {
  return {
    yaw: clamp(Math.atan2(x, z), radians(yawDegrees)),
    pitch: clamp(Math.atan2(y, Math.hypot(x, z)), radians(pitchDegrees)),
  };
}

export function smoothLook(
  from: LookAngles,
  target: LookAngles,
  deltaMs: number,
  followingFinger = false,
): LookAngles {
  const smoothingMs = followingFinger ? look.followMs : look.returnMs;
  const smooth = (angle: number, goal: number) => {
    const ms =
      followingFinger && angle * goal < 0 ? look.reverseMs : smoothingMs;
    return angle + (goal - angle) * -Math.expm1(-Math.max(0, deltaMs) / ms);
  };
  return {
    yaw: smooth(from.yaw, target.yaw),
    pitch: smooth(from.pitch, target.pitch),
  };
}
