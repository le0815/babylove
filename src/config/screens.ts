import { CHARACTER } from './character';
import { bassinetClips } from './clipSets';

export const screenOrder = ['home', 'kitchen', 'bathroom', 'sleep'] as const;
export type ScreenKey = (typeof screenOrder)[number];
export type BathMode = 'tub' | 'changing';
const origin = [0, 0, 0] as const;
const base = {
  camera: 'cam_main',
  anchor: 'anchor_baby',
  offset: origin as readonly [number, number, number],
  rotation: origin as readonly [number, number, number],
  scale: CHARACTER.tripo.seatScale,
  lighting: 'day',
} as const;
export const screens = {
  home: {
    ...base,
    room: 'room_bedroom',
    camera: 'cam_stand',
    anchor: 'anchor_stand',
    clip: 'stand_idle',
    reactionPose: 'stand',
    stat: 'mood',
    label: 'home',
  },
  kitchen: {
    ...base,
    room: 'room_kitchen',
    clip: 'highchair_idle',
    reactionPose: 'seat',
    stat: 'fullness',
    label: 'food',
  },
  bathroom: {
    ...base,
    room: 'room_bathroom',
    clip: 'tub_idle',
    reactionPose: 'tub',
    stat: 'hygiene',
    label: 'hygiene',
  },
  sleep: {
    ...base,
    room: 'room_sleep',
    anchor: 'anchor_bed',
    clip: bassinetClips.awake,
    reactionPose: 'sleep',
    asleepClip: bassinetClips.asleep,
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
  reactionPose: 'lie',
} as const;
const rig = CHARACTER.tripo;
export const screenConfig = {
  seatShadow: { radiusX: 0.13, radiusZ: 0.17, offsetZ: 0.03, opacity: 0.42 },
  bedShadow: { radiusX: 0.17, radiusZ: 0.27, offsetZ: 0.04, opacity: 0.35 },
  homeFrameShift: 0.08,
  kitchenFrameShift: -0.095,
  fadeMs: 200,
  sleepDaylight: 0.32,
  fallbackRoom: 'room_bedroom',
  fallbackClip: 'idle_bounce',
  water: { color: 0xb8e0ff, opacity: 0.55 },
  // Anchor-local transforms for idle_bounce only. ART's pose clips use the anchor origin.
  fallbackPose: {
    stand_idle: { offset: origin, rotation: origin },
    highchair_idle: { offset: [0, -0.032, -0.025], rotation: [-5, 0, 0] },
    tub_idle: { offset: [0, -0.032, -0.035], rotation: [-8, 0, 0] },
    lie_idle: { offset: [0, 0.127, 0.215], rotation: [-90, 0, 0] },
    bassinet_idle: { offset: [0, 0.127, 0.215], rotation: [-90, 0, 0] },
  },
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
