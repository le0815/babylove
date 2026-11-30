import { NoToneMapping, SRGBColorSpace, WebGLRenderer } from 'three';
import type { PerspectiveCamera } from 'three';
import { RENDER } from '../config/render';
import { clampDpr } from '../core/display';

export function createRenderer(stage: HTMLElement, canvas: HTMLCanvasElement) {
  const { deviceMemory } = navigator as Navigator & { deviceMemory?: number };
  const { high, medium, low } = RENDER.tiers;
  const tier =
    deviceMemory !== undefined && deviceMemory <= RENDER.lowMemoryGb
      ? low
      : matchMedia(RENDER.coarsePointerQuery).matches
        ? medium
        : high;
  const renderer = new WebGLRenderer({
    canvas,
    antialias: tier.antialias,
    alpha: false,
    powerPreference: 'high-performance',
  });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = NoToneMapping;
  renderer.setClearColor(RENDER.clearColor);

  let camera: PerspectiveCamera | undefined;

  function resize() {
    const { width, height } = stage.getBoundingClientRect();
    if (width <= 0 || height <= 0) return;

    renderer.setDrawingBufferSize(width, height, getDpr());
    if (camera) {
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    }
  }

  function getDpr() {
    return clampDpr(window.devicePixelRatio, tier.tierMaxDpr);
  }

  new ResizeObserver(resize).observe(stage);
  resize();

  return {
    renderer,
    setCamera(nextCamera: PerspectiveCamera) {
      camera = nextCamera;
      resize();
    },
    syncDpr() {
      if (renderer.getPixelRatio() !== getDpr()) resize();
    },
  };
}
