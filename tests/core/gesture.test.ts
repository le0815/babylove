import { describe, expect, it } from 'vitest';
import { LAYOUT } from '../../src/config/ui';
import {
  advanceGestureTime,
  classifyGesture,
  createGestureState,
} from '../../src/core/gesture';
import type { PointerSample } from '../../src/core/gesture';

function stream() {
  let state = createGestureState();
  return {
    send(
      type: PointerSample['type'],
      t: number,
      x = 0,
      y = 0,
      id = 1,
      draggable = false,
    ) {
      const update = classifyGesture(state, { id, type, x, y, t }, draggable);
      state = update.state;
      return update.gestures;
    },
    tick(t: number) {
      const update = advanceGestureTime(state, t);
      state = update.state;
      return update.gestures;
    },
  };
}

function release(x: number, t: number) {
  const input = stream();
  input.send('down', 0);
  return input.send('up', t, x).map((gesture) => gesture.type);
}

describe('gesture classification', () => {
  it('requires tap duration and maximum excursion to be strictly below their thresholds', () => {
    expect(release(LAYOUT.tapSlop - 1, LAYOUT.tapMaxMs - 1)).toEqual(['tap']);
    expect(release(LAYOUT.tapSlop, LAYOUT.tapMaxMs - 1)).toEqual([]);
    expect(release(0, LAYOUT.tapMaxMs)).toEqual([]);

    const input = stream();
    input.send('down', 0);
    input.send('move', 10, LAYOUT.tapSlop);
    expect(input.send('up', 20)).toEqual([]);
  });

  it('emits hold once on a tick at the threshold and suppresses release classification', () => {
    const input = stream();
    expect(input.tick(0)).toEqual([]);
    input.send('down', 10);
    expect(input.send('move', 20, LAYOUT.tapSlop - 1)).toEqual([]);
    expect(input.tick(10 + LAYOUT.holdMs - 1)).toEqual([]);
    expect(input.tick(10 + LAYOUT.holdMs)).toEqual([
      {
        type: 'hold',
        start: { x: 0, y: 0, t: 10 },
        x: LAYOUT.tapSlop - 1,
        y: 0,
        t: 10 + LAYOUT.holdMs,
      },
    ]);
    expect(input.tick(11 + LAYOUT.holdMs)).toEqual([]);
    expect(
      input.send('up', 12 + LAYOUT.holdMs, LAYOUT.strokeStartDistance),
    ).toEqual([]);
    expect(release(0, LAYOUT.holdMs)).toEqual(['hold']);
  });

  it('disqualifies hold at exactly the slop, even after returning to the start', () => {
    const input = stream();
    input.send('down', 0);
    input.send('move', 5, 0, LAYOUT.tapSlop);
    input.send('move', 10);
    expect(input.tick(LAYOUT.holdMs)).toEqual([]);
    expect(input.send('up', LAYOUT.holdMs)).toEqual([]);
  });

  it('recognizes swipe at the minimum displacement and strictly below the time limit', () => {
    expect(release(LAYOUT.swipeMinDistance, LAYOUT.swipeMaxMs - 1)).toEqual([
      'swipe',
    ]);
    expect(release(LAYOUT.swipeMinDistance - 1, LAYOUT.swipeMaxMs - 1)).toEqual(
      [],
    );
    expect(release(LAYOUT.swipeMinDistance, LAYOUT.swipeMaxMs)).toEqual([]);
  });

  it.each(['up', 'cancel'] as const)(
    'starts a stroke at the exact accumulated distance and ends it on %s',
    (end) => {
      const input = stream();
      const distance = LAYOUT.strokeStartDistance;
      input.send('down', 0);
      expect(input.send('move', 40, distance / 2)).toEqual([]);
      expect(input.send('move', 80, 1)).toEqual([]);
      expect(input.send('move', 81)).toMatchObject([
        { type: 'stroke-start', x: 0 },
      ]);
      const interval = LAYOUT.strokeMoveIntervalMs;
      expect(input.send('move', 81 + interval - 1, 1)).toEqual([]);
      expect(input.send('move', 81 + interval, 2)).toMatchObject([
        { type: 'stroke-move', x: 2 },
      ]);
      expect(input.tick(LAYOUT.holdMs)).toEqual([]);
      expect(input.send(end, LAYOUT.holdMs + 1, 3)).toMatchObject([
        { type: 'stroke-end', x: end === 'up' ? 3 : 2 },
      ]);
      expect(input.send('up', LAYOUT.holdMs + 2)).toEqual([]);
    },
  );

  it('uses a strict speed limit and never starts a stroke on release', () => {
    const input = stream();
    const distance = LAYOUT.strokeStartDistance;
    const boundary = distance / LAYOUT.strokeMaxSpeed;
    input.send('down', 0);
    expect(input.send('move', boundary, distance)).toEqual([]);
    expect(input.send('move', boundary + 1, distance + 1)).toMatchObject([
      { type: 'stroke-start' },
    ]);
    expect(release(distance, LAYOUT.swipeMaxMs)).toEqual([]);
  });

  it('averages over the recent window and ends at the speed boundary even between move emissions', () => {
    const input = stream();
    const window = LAYOUT.strokeSpeedWindowMs;
    const interval = LAYOUT.strokeMoveIntervalMs;
    input.send('down', 0);
    expect(input.send('move', window, 40)).toMatchObject([
      { type: 'stroke-start' },
    ]);
    // The initial speed spike is below the limit when averaged over the window.
    expect(input.send('move', window + 1, 50)).toEqual([]);
    const distance = LAYOUT.strokeMaxSpeed * window;
    expect(
      input.send('move', window + interval - 1, distance + (interval - 1) / 2),
    ).toMatchObject([{ type: 'stroke-end' }]);
    expect(input.send('move', 2 * window, 130)).toEqual([]);
    expect(input.send('up', 2 * window + 1, 160)).toEqual([]);
  });

  it('starts a drag at the exact threshold only for a draggable press', () => {
    const input = stream();
    const distance = LAYOUT.dragStartDistance;
    input.send('down', 0, 0, 0, 1, true);
    expect(input.send('move', 10, distance - 1)).toEqual([]);
    expect(input.send('move', 20, distance)).toMatchObject([
      { type: 'drag-start' },
    ]);
    expect(input.send('move', 30, distance + 1)).toMatchObject([
      { type: 'drag-move' },
    ]);
    expect(input.tick(LAYOUT.holdMs)).toEqual([]);
    expect(input.send('up', LAYOUT.holdMs, distance + 2)).toMatchObject([
      { type: 'drag-end', canceled: false, x: distance + 2 },
    ]);
    expect(release(distance, 20)).toEqual([]);

    input.send('down', 3000, 0, 0, 1, true);
    expect(input.send('up', 3010, distance)).toMatchObject([
      { type: 'drag-start' },
      { type: 'drag-end', canceled: false },
    ]);
  });

  it('cancels pending gestures and emits canceled drag-end at the last valid point', () => {
    const input = stream();
    input.send('down', 0);
    expect(input.send('cancel', LAYOUT.holdMs)).toEqual([]);
    expect(input.tick(LAYOUT.holdMs + 1)).toEqual([]);
    expect(input.send('up', LAYOUT.holdMs + 2)).toEqual([]);

    input.send('down', 3000, 0, 0, 1, true);
    input.send('move', 3010, LAYOUT.dragStartDistance);
    expect(input.send('cancel', 3020)).toMatchObject([
      { type: 'drag-end', canceled: true, x: LAYOUT.dragStartDistance },
    ]);
    expect(input.send('up', 3030)).toEqual([]);
  });

  it('ignores additional pointers until a fresh down after the primary ends', () => {
    const input = stream();
    input.send('down', 0, 3, 4);
    expect(input.send('down', 1, 90, 90, 2)).toEqual([]);
    expect(input.send('move', 2, 90, 90, 2)).toEqual([]);
    expect(input.send('cancel', 3, 90, 90, 2)).toEqual([]);
    expect(input.send('up', 4, 3, 4)).toMatchObject([
      { type: 'tap', x: 3, y: 4 },
    ]);
    expect(input.send('up', 5, 90, 90, 2)).toEqual([]);
    input.send('down', 6, 90, 90, 2);
    expect(input.send('up', 7, 90, 90, 2)).toMatchObject([{ type: 'tap' }]);
  });

  it.each([
    [LAYOUT.spamMs, ['tap', 'spam']],
    [LAYOUT.spamMs + 1, ['tap']],
  ])(
    'counts more than six completed taps in an inclusive rolling window (%i ms)',
    (last, expected) => {
      const input = stream();
      for (let tap = 0; tap < LAYOUT.spamCount; tap++) {
        input.send('down', tap * 2);
        expect(
          input.send('up', tap * 2 + 1).map((gesture) => gesture.type),
        ).toEqual(['tap']);
      }
      input.send('down', last);
      expect(input.send('up', last + 1).map((gesture) => gesture.type)).toEqual(
        expected,
      );
    },
  );
});
