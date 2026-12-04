import {
  Box3,
  Color,
  DirectionalLight,
  Group,
  HemisphereLight,
  OrthographicCamera,
  Scene,
  Vector2,
  Vector3,
  type Object3D,
  type WebGLRenderer,
} from 'three';
import { trayConfig as cfg } from '../config/itemTray';
import { ITEMS, type ItemKey } from '../config/items';
import { shopConfig } from '../config/ui';

export function renderItemIcons(renderer: WebGLRenderer, models: Object3D) {
  const icons = new Map<ItemKey, string>();
  const previews = new Map<ItemKey | 'wipe_sheet', Object3D>();
  for (const key of Object.keys(ITEMS) as ItemKey[]) {
    const source = models.getObjectByName('item_' + key);
    if (!source) continue;
    // Room props can be reparented, animated or hidden after startup.
    const preview = source.clone();
    preview.position.set(0, 0, 0);
    preview.visible = true;
    previews.set(key, preview);
  }
  const wipe = models
    .getObjectByName('item_wet_wipe')
    ?.getObjectByName('wipe')
    ?.clone();
  if (wipe) previews.set('wipe_sheet', wipe);
  let wipeIcon: string | undefined;
  const scene = new Scene();
  const camera = new OrthographicCamera(-1, 1, 1, -1, 0.01, 4);
  const view = new Group();
  const light = new DirectionalLight(cfg.sky, cfg.sun);
  light.position.set(...cfg.previewCamera);
  scene.add(light, new HemisphereLight(cfg.sky, cfg.ground, cfg.ambient));
  function withPreviewBuffer(draw: () => void) {
    const size = renderer.getSize(new Vector2());
    const dpr = renderer.getPixelRatio();
    const clearColor = renderer.getClearColor(new Color());
    const clearAlpha = renderer.getClearAlpha();
    try {
      renderer.setClearColor(0x000000, 0);
      renderer.setDrawingBufferSize(cfg.previewSize, cfg.previewSize, 1);
      draw();
    } finally {
      renderer.setClearColor(clearColor, clearAlpha);
      renderer.setDrawingBufferSize(size.x, size.y, dpr);
    }
  }
  function renderFrames(
    key: ItemKey | 'wipe_sheet',
    frames: number,
    capture: (frame: number) => void,
  ) {
    const model = previews.get(key);
    if (!model) return;
    const turntable = new Group();
    turntable.add(model);
    camera.position.fromArray(
      key === 'rattle' || key === 'diaper_s'
        ? cfg.previewCameraAbove
        : cfg.previewCamera,
    );
    camera.lookAt(0, 0, 0);
    view.quaternion.copy(camera.quaternion).invert();
    view.add(turntable);
    const box = new Box3();
    const bounds = new Box3();
    const angle = (2 * Math.PI) / frames;
    // Fit every angle before rendering so the thumbnail keeps a fixed scale.
    for (let frame = 0; frame < frames; frame++) {
      turntable.rotation.y = frame * angle;
      box.union(bounds.setFromObject(view, true));
    }
    scene.add(turntable);
    try {
      const center = box.getCenter(new Vector3());
      const extent = box.getSize(new Vector3());
      const halfSize = (Math.max(extent.x, extent.y) * cfg.previewPadding) / 2;
      camera.left = center.x - halfSize;
      camera.right = center.x + halfSize;
      camera.bottom = center.y - halfSize;
      camera.top = center.y + halfSize;
      camera.updateProjectionMatrix();
      for (let frame = 0; frame < frames; frame++) {
        turntable.rotation.y = frame * angle;
        renderer.render(scene, camera);
        capture(frame);
      }
    } finally {
      scene.remove(turntable);
    }
  }
  withPreviewBuffer(() => {
    for (const key of Object.keys(ITEMS) as ItemKey[])
      renderFrames(key, 1, () =>
        icons.set(key, renderer.domElement.toDataURL()),
      );
    renderFrames(
      'wipe_sheet',
      1,
      () => (wipeIcon = renderer.domElement.toDataURL()),
    );
  });

  const strips = new Map<ItemKey, string>();
  return {
    icons,
    wipeIcon,
    turntable(key: ItemKey) {
      const existing = strips.get(key);
      if (existing || !icons.has(key)) return existing;
      const strip = document.createElement('canvas');
      strip.width = cfg.previewSize * shopConfig.previewFrames;
      strip.height = cfg.previewSize;
      const ctx = strip.getContext('2d');
      if (!ctx) return;
      withPreviewBuffer(() => {
        renderFrames(key, shopConfig.previewFrames, (frame) => {
          ctx.drawImage(renderer.domElement, frame * cfg.previewSize, 0);
        });
      });
      const url = strip.toDataURL();
      strips.set(key, url);
      return url;
    },
  };
}
