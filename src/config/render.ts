// Scene and light colors come from assets/palette.hex.
export const RENDER = {
  clearColor: 0xffe9f0,
  camera: {
    fov: 38,
    near: 0.1,
    far: 30,
    position: [0, 2.5, 5.5],
    target: [0, 0.75, 0],
  },
  exposure: 1,
  tiers: {
    high: { tierMaxDpr: 2, antialias: true },
    medium: { tierMaxDpr: 1.5, antialias: false },
    low: { tierMaxDpr: 1, antialias: false },
  },
  coarsePointerQuery: '(pointer: coarse)',
  lowMemoryGb: 3,
  coreTickIntervalMs: 1000,
  placeholder: {
    floor: { color: 0xf3e3cf, size: 12, rotationX: -Math.PI / 2 },
    shape: {
      name: 'hit_placeholder',
      color: 0xffb3c7,
      radius: 0.76,
      segments: 24,
      rings: 16,
      height: 0.76,
    },
    hemisphere: { skyColor: 0xfff4e0, groundColor: 0xf1b99a, intensity: 1.5 },
    directional: { color: 0xffffff, intensity: 2, position: [3, 5, 4] },
  },
  debug: {
    queryKey: 'debug',
    enabledValue: '1',
    refreshIntervalMs: 1000,
    dprDecimals: 2,
    labels: {
      fps: 'FPS',
      calls: 'Calls',
      triangles: 'Tris',
      size: 'Size',
      dpr: 'DPR',
      gesture: 'Gesture',
      target: 'Target',
      noTarget: '—',
    },
  },
} as const;
