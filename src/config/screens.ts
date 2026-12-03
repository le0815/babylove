import { CHARACTER } from './character';

export const screenOrder = ['home', 'kitchen', 'bathroom', 'sleep'] as const;
export type ScreenKey = (typeof screenOrder)[number];
export type BathMode = 'tub' | 'changing';
const origin = [0, 0, 0] as const;
const base = {
  camera: 'cam_main',
  anchor: 'anchor_baby',
  offset: origin as readonly [number, number, number],
  rotation: origin as readonly [number, number, number],
  scale: 1,
  lighting: 'day',
} as const;
export const screens = {
  home: {
    ...base,
    room: 'room_home',
    camera: 'cam_stand',
    anchor: 'anchor_stand',
    clip: 'stand_idle',
    stat: 'mood',
    label: 'home',
  },
  kitchen: {
    ...base,
    room: 'room_kitchen',
    clip: 'highchair_idle',
    stat: 'fullness',
    label: 'food',
  },
  bathroom: {
    ...base,
    room: 'room_bathroom',
    clip: 'tub_idle',
    stat: 'hygiene',
    label: 'hygiene',
  },
  sleep: {
    ...base,
    room: 'room_sleep',
    clip: 'sleep_idle',
    lighting: 'night',
    stat: 'energy',
    label: 'sleepRoom',
  },
} as const;
export const changingView = {
  ...screens.bathroom,
  camera: 'cam_changing',
  anchor: 'anchor_changing',
  clip: 'lie_idle',
};
const rig = CHARACTER.tripo;
export const screenConfig = {
  seatShadow: { radiusX: 0.13, radiusZ: 0.17, offsetZ: 0.03, opacity: 0.42 },
  bedShadow: { radiusX: 0.17, radiusZ: 0.27, offsetZ: 0.04, opacity: 0.35 },
  fadeMs: 200,
  sleepDaylight: 0.32,
  closedEyes: 'boy_v1_tex_eyes_closed',
  fallbackRoom: 'room_bedroom',
  fallbackClip: 'idle_bounce',
  bedroomFloorY: 0.014,
  seated: {
    camera: 'cam_main',
    anchor: 'anchor_baby',
    offset: [0, rig.seatOffset, rig.seatDepth],
    rotation: [rig.seatPitch, 0, 0],
    scale: rig.seatScale,
  },
  lying: {
    camera: 'cam_sleep',
    anchor: 'anchor_bassinet',
    offset: [0, rig.sleepLift, rig.sleepCenter],
    rotation: [rig.sleepPitch, 0, 0],
    scale: rig.sleepScale,
  },
} as const;
