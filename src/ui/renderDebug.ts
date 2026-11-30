import type { WebGLRenderer } from 'three';
import { RENDER } from '../config/render';
import { averageFps } from '../core/display';

import type { RoutedGesture } from '../game/InputRouter';

export function createRenderDebug(
  ui: HTMLElement,
  renderer: WebGLRenderer,
  getLastGesture: () => RoutedGesture | null,
) {
  const { labels, refreshIntervalMs, dprDecimals } = RENDER.debug;
  const overlay = document.createElement('pre');
  overlay.className = 'render-debug';
  ui.append(overlay);

  const gestureLine = document.createElement('span');
  const metrics = document.createTextNode('');
  overlay.append(metrics, gestureLine);

  let frames = 0;
  let elapsedMs = 0;
  let shownGesture: RoutedGesture | null = null;
  return (deltaMs: number) => {
    if (deltaMs > 0) {
      frames++;
      elapsedMs += deltaMs;
    }
    const last = getLastGesture();
    if (last !== shownGesture) {
      shownGesture = last;
      gestureLine.textContent = last
        ? `\n${labels.gesture} ${last.gesture.type}  ${labels.target} ${last.target ?? labels.noTarget}`
        : '';
    }
    if (metrics.data && elapsedMs < refreshIntervalMs) return;

    const { calls, triangles } = renderer.info.render;
    const { width, height } = renderer.domElement;
    metrics.data = [
      `${labels.fps} ${Math.round(averageFps(frames, elapsedMs))}`,
      `${labels.calls} ${calls}  ${labels.triangles} ${triangles}`,
      `${labels.size} ${width}×${height}  ${labels.dpr} ${renderer.getPixelRatio().toFixed(dprDecimals)}`,
    ].join('\n');
    frames = 0;
    elapsedMs = 0;
  };
}
