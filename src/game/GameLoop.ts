import { RENDER } from '../config/render';
import { accumulateFixedSteps } from '../core/display';

export function startGameLoop(
  onFrame: (deltaMs: number, timestamp: number) => void,
  onCoreTick: () => void,
): void {
  let requestId: number | undefined;
  let lastTimestamp: number | undefined;
  let remainderMs = 0;

  function frame(timestamp: number) {
    const deltaMs = timestamp - (lastTimestamp ?? timestamp);
    lastTimestamp = timestamp;

    const accumulated = accumulateFixedSteps(
      remainderMs,
      deltaMs,
      RENDER.coreTickIntervalMs,
    );
    remainderMs = accumulated.remainderMs;
    for (let step = 0; step < accumulated.steps; step++) {
      onCoreTick();
    }
    onFrame(deltaMs, timestamp);
    requestId = requestAnimationFrame(frame);
  }

  function syncVisibility() {
    if (document.hidden) {
      if (requestId !== undefined) cancelAnimationFrame(requestId);
      requestId = undefined;
      lastTimestamp = undefined;
    } else if (requestId === undefined) {
      requestId = requestAnimationFrame(frame);
    }
  }

  document.addEventListener('visibilitychange', syncVisibility);
  syncVisibility();
}
