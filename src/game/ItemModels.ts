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
import {
  careGestures,
  trayConfig as cfg,
  type TrayKey,
} from '../config/itemTray';

export function renderItemIcons(renderer: WebGLRenderer, models: Object3D) {
  const icons = new Map<TrayKey, string>();
  const scene = new Scene();
  const camera = new OrthographicCamera(-1, 1, 1, -1, 0.01, 4);
  const view = new Group();
  const light = new DirectionalLight(cfg.sky, cfg.sun);
  light.position.set(...cfg.previewCamera);
  scene.add(light, new HemisphereLight(cfg.sky, cfg.ground, cfg.ambient));
  const size = renderer.getSize(new Vector2());
  const dpr = renderer.getPixelRatio();
  const clearColor = renderer.getClearColor(new Color());
  const clearAlpha = renderer.getClearAlpha();
  try {
    renderer.setClearColor(0x000000, 0);
    renderer.setDrawingBufferSize(cfg.previewSize, cfg.previewSize, 1);
    for (const key of Object.keys(careGestures) as TrayKey[]) {
      const model = models.getObjectByName('item_' + key)!.clone();
      camera.position.fromArray(
        key === 'rattle' || key === 'diaper_s'
          ? cfg.previewCameraAbove
          : cfg.previewCamera,
      );
      camera.lookAt(0, 0, 0);
      // Measure the actual silhouette axes in the camera's orientation.
      view.quaternion.copy(camera.quaternion).invert();
      view.add(model);
      const box = new Box3().setFromObject(view, true);
      const center = box.getCenter(new Vector3());
      const extent = box.getSize(new Vector3());
      const halfSize = (Math.max(extent.x, extent.y) * cfg.previewPadding) / 2;
      camera.left = center.x - halfSize;
      camera.right = center.x + halfSize;
      camera.bottom = center.y - halfSize;
      camera.top = center.y + halfSize;
      camera.updateProjectionMatrix();
      scene.add(model);
      renderer.render(scene, camera);
      icons.set(key, renderer.domElement.toDataURL());
      scene.remove(model);
    }
  } finally {
    renderer.setClearColor(clearColor, clearAlpha);
    renderer.setDrawingBufferSize(size.x, size.y, dpr);
  }
  return icons;
}
