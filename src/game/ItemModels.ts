import {
  Box3,
  Color,
  DirectionalLight,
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
  scene.background = new Color(cfg.background);
  const camera = new OrthographicCamera();
  const light = new DirectionalLight(cfg.sky, cfg.sun);
  light.position.set(...cfg.previewCamera);
  scene.add(light, new HemisphereLight(cfg.sky, cfg.ground, cfg.ambient));
  const size = renderer.getSize(new Vector2());
  const dpr = renderer.getPixelRatio();
  try {
    renderer.setDrawingBufferSize(cfg.previewSize, cfg.previewSize, 1);
    for (const key of Object.keys(careGestures) as TrayKey[]) {
      const model = models.getObjectByName('item_' + key)!.clone();
      scene.add(model);
      const box = new Box3().setFromObject(model);
      const center = box.getCenter(new Vector3());
      const radius =
        (box.getSize(new Vector3()).length() / 2) * cfg.previewPadding;
      camera.left = camera.bottom = -radius;
      camera.right = camera.top = radius;
      camera.position.set(...cfg.previewCamera).add(center);
      camera.lookAt(center);
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
      icons.set(key, renderer.domElement.toDataURL());
      scene.remove(model);
    }
  } finally {
    renderer.setDrawingBufferSize(size.x, size.y, dpr);
  }
  return icons;
}
