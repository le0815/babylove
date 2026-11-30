import { LAYOUT } from '../config/ui';

type Position = { x: number; y: number; t: number };

export type PointerSample = Position & {
  id: number;
  type: 'down' | 'move' | 'up' | 'cancel';
};

export type Gesture =
  | (Position & {
      type:
        | 'tap'
        | 'hold'
        | 'swipe'
        | 'stroke'
        | 'drag-start'
        | 'drag-move'
        | 'spam';
      start: Position;
    })
  | (Position & { type: 'drag-end'; start: Position; canceled: boolean });

type ActivePointer = {
  id: number;
  start: Position;
  last: Position;
  pathDistance: number;
  outsideSlop: boolean;
  draggable: boolean;
  phase: 'tracking' | 'held' | 'dragging';
};

export type GestureState = {
  readonly active?: ActivePointer;
  readonly taps: readonly number[];
};

type Update = { state: GestureState; gestures: Gesture[] };

export function createGestureState(): GestureState {
  return { taps: [] };
}

export function advanceGestureTime(state: GestureState, t: number): Update {
  const active = state.active;
  if (
    !active ||
    active.phase !== 'tracking' ||
    active.outsideSlop ||
    t - active.start.t < LAYOUT.holdMs
  ) {
    return { state, gestures: [] };
  }

  return {
    state: { ...state, active: { ...active, phase: 'held' } },
    gestures: [{ ...active.last, type: 'hold', start: active.start, t }],
  };
}

export function activeStroke(state: GestureState): Gesture | undefined {
  const active = state.active;
  if (
    !active ||
    active.phase !== 'tracking' ||
    active.pathDistance < LAYOUT.strokeMinDistance ||
    active.pathDistance >=
      LAYOUT.strokeMaxSpeed * (active.last.t - active.start.t)
  )
    return undefined;
  return { ...active.last, start: active.start, type: 'stroke' };
}

// The caller marks a down sample as draggable when it starts on an item.
export function classifyGesture(
  state: GestureState,
  sample: PointerSample,
  draggable = false,
): Update {
  const { id, type, x, y, t } = sample;
  const position = { x, y, t };
  const active = state.active;
  if (!active) {
    return {
      state:
        type === 'down'
          ? {
              ...state,
              active: {
                id,
                start: position,
                last: position,
                pathDistance: 0,
                outsideSlop: false,
                draggable,
                phase: 'tracking',
              },
            }
          : state,
      gestures: [],
    };
  }
  if (id !== active.id || type === 'down') return { state, gestures: [] };

  const start = active.start;
  const event = { ...position, start };
  const idle = { taps: state.taps };
  if (type === 'cancel') {
    return {
      state: idle,
      gestures:
        active.phase === 'dragging'
          ? [{ ...active.last, t, start, type: 'drag-end', canceled: true }]
          : [],
    };
  }

  const displacement = Math.hypot(x - start.x, y - start.y);
  const next = {
    ...active,
    last: position,
    outsideSlop: active.outsideSlop || displacement >= LAYOUT.tapSlop,
    pathDistance:
      active.pathDistance + Math.hypot(x - active.last.x, y - active.last.y),
  };
  const gestures: Gesture[] = [];
  if (
    next.phase === 'tracking' &&
    next.draggable &&
    displacement >= LAYOUT.dragStartDistance
  ) {
    next.phase = 'dragging';
    gestures.push({ ...event, type: 'drag-start' });
  }
  if (next.phase === 'dragging') {
    if (type === 'up') {
      gestures.push({ ...event, type: 'drag-end', canceled: false });
      return { state: idle, gestures };
    }
    if (!gestures.length) gestures.push({ ...event, type: 'drag-move' });
    return { state: { ...state, active: next }, gestures };
  }

  const timed = advanceGestureTime({ ...state, active: next }, t);
  if (type === 'move') return timed;
  if (timed.state.active?.phase === 'held') {
    return { state: idle, gestures: timed.gestures };
  }

  const duration = t - start.t;
  if (!next.outsideSlop && duration < LAYOUT.tapMaxMs) {
    const taps = [...state.taps.filter((tap) => t - tap <= LAYOUT.spamMs), t];
    gestures.push({ ...event, type: 'tap' });
    if (taps.length > LAYOUT.spamCount)
      gestures.push({ ...event, type: 'spam' });
    return { state: { taps }, gestures };
  }

  const stroke = activeStroke(timed.state);
  if (stroke) {
    gestures.push(stroke);
  } else if (
    displacement >=
      Math.max(LAYOUT.swipeMinDistance, LAYOUT.swipeMinSpeed * duration) &&
    duration < LAYOUT.swipeMaxMs
  ) {
    gestures.push({ ...event, type: 'swipe' });
  }
  return { state: idle, gestures };
}
