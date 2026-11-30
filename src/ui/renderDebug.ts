import type { WebGLRenderer } from 'three';
import { RENDER } from '../config/render';
import { averageFps } from '../core/display';

export function createRenderDebug(ui: HTMLElement, renderer: WebGLRenderer) {
  const { labels, refreshIntervalMs, dprDecimals } = RENDER.debug;
  const overlay = document.createElement('pre');
  overlay.className = 'render-debug';
  ui.append(overlay);

  let frames = 0;
  let elapsedMs = 0;
  return (deltaMs: number) => {
    if (deltaMs > 0) {
      frames++;
      elapsedMs += deltaMs;
    }
    if (overlay.textContent && elapsedMs < refreshIntervalMs) return;

    const { calls, triangles } = renderer.info.render;
    const { width, height } = renderer.domElement;
    overlay.textContent = [
      `${labels.fps} ${Math.round(averageFps(frames, elapsedMs))}`,
      `${labels.calls} ${calls}  ${labels.triangles} ${triangles}`,
      `${labels.size} ${width}×${height}  ${labels.dpr} ${renderer.getPixelRatio().toFixed(dprDecimals)}`,
    ].join('\n');
    frames = 0;
    elapsedMs = 0;
  };
}
