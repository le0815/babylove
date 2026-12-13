import {
  BufferGeometry,
  DataTexture,
  Float32BufferAttribute,
  LinearFilter,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  MultiplyBlending,
  PlaneGeometry,
  Raycaster,
  Vector3,
} from 'three';
import type { Object3D } from 'three';
import { RENDER } from '../../config/render';
import { radialAlpha } from '../../core/renderCurves';

type Furniture = {
  mesh: Object3D | undefined;
  radiusX: number;
  radiusZ: number;
  offsetZ: number;
  opacity: number;
};

function furnitureGeometry(anchor: Object3D, furniture: Furniture) {
  const { mesh: surface, radiusX, radiusZ, offsetZ } = furniture;
  const center = anchor.getWorldPosition(new Vector3());
  const ray = new Raycaster(new Vector3(), new Vector3(0, -1, 0));
  surface?.updateWorldMatrix(true, true);
  const segments = 16;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  const supported: boolean[] = [];
  for (let row = 0; row <= segments; row++) {
    for (let col = 0; col <= segments; col++) {
      const u = col / segments;
      const v = row / segments;
      const x = center.x + (2 * u - 1) * radiusX;
      const z = center.z - offsetZ + (2 * v - 1) * radiusZ;
      ray.ray.origin.set(x, center.y + 0.55, z);
      const hit = surface && ray.intersectObject(surface)[0];
      const y = hit ? hit.point.y : center.y;
      supported.push(!surface || (!!hit && y > center.y - 0.08));
      positions.push(x, y + 0.003, z);
      uvs.push(u, v);
      if (!row || !col) continue;
      const corner = row * (segments + 1) + col;
      const left = corner - 1;
      const above = corner - segments - 1;
      if (supported[corner] && supported[left] && supported[above])
        indices.push(corner, above, left);
      if (supported[left] && supported[above] && supported[above - 1])
        indices.push(left, above, above - 1);
    }
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  return geometry;
}

export function createContactShadow(
  root: Object3D,
  surface: Object3D,
  furniture?: Furniture,
) {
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
    furniture
      ? furnitureGeometry(surface, furniture)
      : new PlaneGeometry(...size),
    new MeshBasicMaterial({
      color,
      map: texture,
      opacity: furniture?.opacity ?? dayOpacity,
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
  if (!furniture) {
    surface.getWorldQuaternion(mesh.quaternion);
    mesh.rotateX(-Math.PI / 2);
  }
  const normal = new Vector3(0, 0, 1).applyQuaternion(mesh.quaternion);
  const pointOnPlane = surface
    .getWorldPosition(new Vector3())
    .addScaledVector(normal, surfaceOffset);
  const projected = new Vector3();

  function update(target: Object3D) {
    if (furniture) return;
    const hips = target.getObjectByName('hips') ?? target;
    hips.getWorldPosition(mesh.position);
    projected.subVectors(pointOnPlane, mesh.position);
    mesh.position.addScaledVector(normal, projected.dot(normal));
  }

  update(root);
  return {
    mesh,
    update,
    setDaylight(daylight: number) {
      mesh.material.opacity = MathUtils.lerp(
        furniture
          ? (furniture.opacity * nightOpacity) / dayOpacity
          : nightOpacity,
        furniture?.opacity ?? dayOpacity,
        daylight,
      );
    },
  };
}
