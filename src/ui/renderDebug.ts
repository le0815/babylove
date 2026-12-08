import type { WebGLRenderer } from 'three';
import { t } from '../i18n/vi';
import { RENDER } from '../config/render';
import type { Reaction } from '../core/animState';
import type { ClipSet } from '../config/clipSets';
import { averageFps } from '../core/display';

import type { RoutedGesture } from '../game/InputRouter';

export function createRenderDebug(
  ui: HTMLElement,
  renderer: WebGLRenderer,
  getLastGesture: () => RoutedGesture | null,
  getReaction: () => Reaction | null,
  getLampOn: () => boolean,
  getClipSet: () => ClipSet,
  getBones: () => number,
  getBabyTriangles: () => number,
  getBath: () => { coverage: number; foam: number } | undefined,
) {
  const { labels, refreshIntervalMs, dprDecimals } = RENDER.debug;
  const overlay = document.createElement('pre');
  overlay.className = 'render-debug';
  ui.append(overlay);

  const gestureLine = document.createElement('span');
  const metrics = document.createTextNode('');
  const stateLine = document.createElement('span');
  overlay.append(metrics, gestureLine, stateLine);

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
    const state = `\n${labels.reaction} ${getReaction() ?? labels.noTarget}  ${labels.lamp} ${getLampOn() ? labels.lampOn : labels.lampOff}\n${t('debugClipSet')} ${getClipSet()}`;
    if (stateLine.textContent !== state) stateLine.textContent = state;
    if (metrics.data && elapsedMs < refreshIntervalMs) return;

    const { calls, triangles } = renderer.info.render;
    const { width, height } = renderer.domElement;
    const bath = getBath();
    metrics.data = [
      `${labels.fps} ${Math.round(averageFps(frames, elapsedMs))}`,
      `${t('debugBones')} ${getBones()}  ${t('debugBabyTriangles')} ${getBabyTriangles()}  ${(elapsedMs / Math.max(1, frames)).toFixed(1)} ms`,
      `${labels.calls} ${calls}  ${labels.triangles} ${triangles}`,
      `${labels.size} ${width}×${height}  ${labels.dpr} ${renderer.getPixelRatio().toFixed(dprDecimals)}`,
      ...(bath?.foam
        ? [
            t('debugFoam') +
              ' ' +
              bath.foam +
              ' · ' +
              Math.round(bath.coverage * 100) +
              '%',
          ]
        : []),
    ].join('\n');
    frames = 0;
    elapsedMs = 0;
  };
}
