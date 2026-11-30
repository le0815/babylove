import {
  DataTexture,
  LinearFilter,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  MultiplyBlending,
  PlaneGeometry,
  Vector3,
} from 'three';
import type { Object3D } from 'three';
import { RENDER } from '../../config/render';
import { radialAlpha } from '../../core/renderCurves';

export function createContactShadow(root: Object3D, surface: Object3D) {
  const {
    size,
    dayOpacity,
    nightOpacity,
    color,
    textureSize,
    falloff,
    surfaceOffset,
  } = RENDER.contactShadow;
  const texture = new DataTexture(
    radialAlpha(textureSize, falloff),
    textureSize,
    textureSize,
  );
  texture.minFilter = texture.magFilter = LinearFilter;
  texture.needsUpdate = true;

  const mesh = new Mesh(
    new PlaneGeometry(...size),
    new MeshBasicMaterial({
      color,
      map: texture,
      opacity: dayOpacity,
      transparent: true,
      // Premultiplied multiply blends toward an identity factor at zero alpha.
      blending: MultiplyBlending,
      premultipliedAlpha: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
      toneMapped: false,
    }),
  );
  mesh.name = 'baby_contact_shadow';
  mesh.renderOrder = -1;
  surface.getWorldQuaternion(mesh.quaternion);
  mesh.rotateX(-Math.PI / 2);
  const normal = new Vector3(0, 0, 1).applyQuaternion(mesh.quaternion);
  const pointOnPlane = surface
    .getWorldPosition(new Vector3())
    .addScaledVector(normal, surfaceOffset);
  const hips = root.getObjectByName('hips') ?? root;
  const projected = new Vector3();

  function update() {
    hips.getWorldPosition(mesh.position);
    projected.subVectors(pointOnPlane, mesh.position);
    mesh.position.addScaledVector(normal, projected.dot(normal));
  }

  update();
  return {
    mesh,
    update,
    setDaylight(daylight: number) {
      mesh.material.opacity = MathUtils.lerp(
        nightOpacity,
        dayOpacity,
        daylight,
      );
    },
  };
}
