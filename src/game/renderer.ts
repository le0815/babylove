import { NeutralToneMapping, SRGBColorSpace, WebGLRenderer } from 'three';
import type { PerspectiveCamera } from 'three';
import { screens, screenConfig } from '../config/screens';
import { RENDER } from '../config/render';
import { clampDpr } from '../core/display';

export function createRenderer(stage: HTMLElement, canvas: HTMLCanvasElement) {
  const { deviceMemory } = navigator as Navigator & { deviceMemory?: number };
  const { high, medium, low } = RENDER.tiers;
  const tier =
    deviceMemory !== undefined && deviceMemory <= RENDER.lowMemoryGb
      ? low
      : matchMedia(RENDER.coarsePointerQuery).matches &&
          (deviceMemory ?? 0) < RENDER.highMemoryGb
        ? medium
        : high;
  const renderer = new WebGLRenderer({
    canvas,
    antialias: tier.antialias,
    alpha: true,
    powerPreference: 'high-performance',
  });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = NeutralToneMapping;
  renderer.toneMappingExposure = RENDER.exposure;
  renderer.setClearColor(RENDER.clearColor);

  let camera: PerspectiveCamera | undefined;
  let frameShift = 0;

  function resize() {
    const { width, height } = stage.getBoundingClientRect();
    if (width <= 0 || height <= 0) return;

    renderer.setDrawingBufferSize(width, height, getDpr());
    if (camera) {
      if (frameShift)
        camera.setViewOffset(
          width,
          height,
          0,
          height * frameShift,
          width,
          height,
        );
      else if (camera.view?.enabled) camera.clearViewOffset();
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
    maxParticles: tier.maxParticles,
    setCamera(nextCamera: PerspectiveCamera, kitchen = false) {
      camera = nextCamera;
      frameShift = kitchen
        ? screenConfig.kitchenFrameShift
        : camera.name === screens.home.camera
          ? screenConfig.homeFrameShift
          : 0;
      resize();
    },
    syncDpr() {
      if (renderer.getPixelRatio() !== getDpr()) resize();
    },
  };
}
