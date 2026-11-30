import './style.css';
import type { WebGLRenderer } from 'three';
import { RENDER } from './config/render';
import { startGameLoop } from './game/GameLoop';
import { createPlaceholderScene } from './game/placeholder';
import { createRenderer } from './game/renderer';
import { createRenderDebug } from './ui/renderDebug';

declare global {
  interface Window {
    __babylove?: {
      readonly rendererInfo: WebGLRenderer['info'];
      readonly frameCount: number;
      readonly coreTickCount: number;
    };
  }
}

const stage = document.querySelector<HTMLElement>('#stage');
const canvas = document.querySelector<HTMLCanvasElement>('#scene');
const ui = document.querySelector<HTMLElement>('#ui');
if (!stage || !canvas || !ui) throw new Error('Stage, canvas, or UI missing');

const { renderer, camera, syncDpr } = createRenderer(stage, canvas);
const scene = createPlaceholderScene();
const { queryKey, enabledValue } = RENDER.debug;
const updateDebug =
  new URLSearchParams(window.location.search).get(queryKey) === enabledValue
    ? createRenderDebug(ui, renderer)
    : undefined;

let frameCount = 0;
let coreTickCount = 0;

if (import.meta.env.DEV) {
  window.__babylove = {
    get rendererInfo() {
      return renderer.info;
    },
    get frameCount() {
      return frameCount;
    },
    get coreTickCount() {
      return coreTickCount;
    },
  };
}

startGameLoop(
  (deltaMs) => {
    syncDpr();
    renderer.render(scene, camera);
    if (import.meta.env.DEV) frameCount++;
    updateDebug?.(deltaMs);
  },
  () => {
    if (import.meta.env.DEV) coreTickCount++;
  },
);
