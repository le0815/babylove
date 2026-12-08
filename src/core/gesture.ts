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
        | 'stroke-start'
        | 'stroke-move'
        | 'stroke-end'
        | 'drag-start'
        | 'drag-move'
        | 'spam';
      start: Position;
    })
  | (Position & { type: 'drag-end'; start: Position; canceled: boolean });

type Motion = { from: number; to: number; distance: number };

type ActivePointer = {
  id: number;
  start: Position;
  last: Position;
  pathDistance: number;
  motion: Motion[];
  strokeEmittedAt: number;
  outsideSlop: boolean;
  draggable: boolean;
  phase: 'tracking' | 'held' | 'dragging' | 'stroking' | 'stroke-ended';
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

function trackStroke(active: ActivePointer, next: ActivePointer): Gesture[] {
  const { last, start } = next;
  const cutoff = Math.max(start.t, last.t - LAYOUT.strokeSpeedWindowMs);
  next.motion = active.motion.filter(({ to }) => to >= cutoff);
  next.motion.push({
    from: active.last.t,
    to: last.t,
    distance: next.pathDistance - active.pathDistance,
  });
  // Prorate the segment that crosses the edge of the speed window.
  const recentDistance = next.motion.reduce(
    (sum, { from, to, distance }) =>
      sum + distance * (from < cutoff ? (to - cutoff) / (to - from) : 1),
    0,
  );
  const slow = recentDistance < LAYOUT.strokeMaxSpeed * (last.t - cutoff);
  const event = { ...last, start };

  if (next.phase === 'stroking') {
    if (!slow) {
      next.phase = 'stroke-ended';
      return [{ ...event, type: 'stroke-end' }];
    }
    if (last.t - next.strokeEmittedAt < LAYOUT.strokeMoveIntervalMs) return [];
    next.strokeEmittedAt = last.t;
    return [{ ...event, type: 'stroke-move' }];
  }
  if (!slow || next.pathDistance < LAYOUT.strokeStartDistance) return [];
  next.phase = 'stroking';
  next.strokeEmittedAt = last.t;
  return [{ ...event, type: 'stroke-start' }];
}

// The caller marks a down sample as draggable when it starts on an item.
export function classifyGesture(
  state: GestureState,
  sample: PointerSample,
  draggable = false,
  strokeEnabled = true,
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
                motion: [],
                strokeEmittedAt: t,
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
  if (type !== 'move' && active.phase === 'stroking') {
    return {
      state: idle,
      gestures: [
        {
          ...(type === 'cancel' ? active.last : position),
          t,
          start,
          type: 'stroke-end',
        },
      ],
    };
  }
  if (active.phase === 'stroke-ended') {
    return {
      state:
        type === 'move'
          ? { ...state, active: { ...active, last: position } }
          : idle,
      gestures: [],
    };
  }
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

  if (
    type === 'move' &&
    strokeEnabled &&
    !next.draggable &&
    (next.phase === 'tracking' || next.phase === 'stroking')
  ) {
    gestures.push(...trackStroke(active, next));
    if (next.phase !== 'tracking')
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

  if (
    displacement >=
      Math.max(LAYOUT.swipeMinDistance, LAYOUT.swipeMinSpeed * duration) &&
    duration < LAYOUT.swipeMaxMs
  ) {
    gestures.push({ ...event, type: 'swipe' });
  }
  return { state: idle, gestures };
}
