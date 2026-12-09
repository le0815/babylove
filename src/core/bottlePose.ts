import { feedConfig } from '../config/itemTray';
import type { Vec3 } from './spring';

const tilt = (feedConfig.heldMilkTiltDeg * Math.PI) / 180;
const limit = (feedConfig.heldMilkTiltLimitDeg * Math.PI) / 180;

// Mouth-local axis from the bottom of the bottle toward the nipple.
export function bottleAxis(bobRad: number): Vec3 {
  const angle = Math.min(limit, Math.max(0, tilt + bobRad));
  return [0, Math.sin(angle), -Math.cos(angle)];
}
