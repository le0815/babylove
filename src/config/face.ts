import { CHARACTER } from './character';
import type { Reaction, Zone } from '../core/animState';

function expressionAtlases(prefix: string) {
  return {
    eyes_closed: prefix + '_tex_eyes_closed',
    surprise: prefix + '_face_surprise',
    happy: prefix + '_face_happy',
    sleepy: prefix + '_face_sleepy',
    yawn: prefix + '_face_yawn',
    cry: prefix + '_face_cry',
    pout: prefix + '_face_pout',
    suck: prefix + '_face_suck',
  };
}

export const faceTextures = {
  boy: expressionAtlases('boy_v1'),
  girl: expressionAtlases('girl_v1'),
};

export type FaceAtlases = ReturnType<typeof expressionAtlases>;
export type FaceKey = 'neutral' | keyof FaceAtlases;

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
  sleep: { yawnStart: 0.3, yawnEnd: 0.47 },
  wake: { sleepyStart: 0.04, blinkStart: 0.26 },
} as const;
