import { CHARACTER } from './character';
import type { Reaction, Zone } from '../core/animState';

export const faceTextures = {
  eyes_closed: 'boy_v1_tex_eyes_closed',
  surprise: 'boy_v1_face_surprise',
  happy: 'boy_v1_face_happy',
  sleepy: 'boy_v1_face_sleepy',
  yawn: 'boy_v1_face_yawn',
  cry: 'boy_v1_face_cry',
  pout: 'boy_v1_face_pout',
  suck: 'boy_v1_face_suck',
} as const;

export type FaceKey = 'neutral' | keyof typeof faceTextures;

export const reactionFaces = {
  laugh: 'happy',
  giggle: 'happy',
  pet: 'happy',
  grasp: 'happy',
  kick: 'happy',
  tickle: 'happy',
  soothe: 'happy',
  cry: 'cry',
  refuse: 'cry',
  hungry: 'pout',
  sick: 'pout',
  eat: 'suck',
  yawn: 'yawn',
  wake: null,
  sleep: null,
  sleep_stir: null,
  look_around: null,
  wave_arms: null,
  bath: null,
} as const satisfies Record<Reaction | 'tickle', FaceKey | null>;

export const faceConfig = {
  surpriseMs: 250,
  surpriseTapZones: ['head', 'cheek_L', 'cheek_R'] as readonly Zone[],
  graspHappyMs: (CHARACTER.tripo.releaseFrame / CHARACTER.tripo.fps) * 1000,
  // Keep all eight mipmapped expression atlases within the room's GPU budget.
  textureMaxSize: 768,
  sleep: { drowsyMs: 600, yawnMs: 1200, settleMs: 500 },
  wake: { closedMs: 120, drowsyMs: 600 },
} as const;
