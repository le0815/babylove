import {
  BufferGeometry,
  CanvasTexture,
  Float32BufferAttribute,
  Group,
  Mesh,
  MeshBasicMaterial,
  Object3D,
  Raycaster,
  Sprite,
  SpriteMaterial,
  Vector3,
} from 'three';

function makeTexture(draw: (context: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('Bedroom effects require a 2D canvas');
  draw(context);
  return new CanvasTexture(canvas);
}

export function createContactShadow(
  anchor: Object3D,
  surface: Object3D | undefined,
  radiusX: number,
  radiusZ: number,
  offsetZ: number,
  opacity: number,
) {
  const texture = makeTexture((ctx) => {
    const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
    gradient.addColorStop(0, '#000');
    gradient.addColorStop(0.55, '#0007');
    gradient.addColorStop(1, '#0000');
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 64, 64);
  });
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
  return new Mesh(
    geometry,
    new MeshBasicMaterial({
      map: texture,
      transparent: true,
      opacity,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
    }),
  );
}

export function createSleepParticles() {
  const map = makeTexture((ctx) => {
    ctx.fillStyle = '#fff';
    ctx.font = 'bold 48px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('z', 32, 32);
  });
  const group = new Group();
  const sprites = Array.from({ length: 3 }, () => {
    const sprite = new Sprite(
      new SpriteMaterial({
        map,
        color: 0xe2e5ff,
        transparent: true,
        depthWrite: false,
      }),
    );
    group.add(sprite);
    return sprite;
  });
  let elapsed = 0;
  return {
    group,
    reset() {
      elapsed = 0;
    },
    update(deltaMs: number) {
      elapsed += deltaMs;
      for (const [index, sprite] of sprites.entries()) {
        const phase = ((elapsed + 900 * index) % 2700) / 2700;
        sprite.position.set(0.04 + 0.15 * phase, 0.12 + 0.19 * phase, 0);
        sprite.scale.setScalar(0.045 + 0.035 * phase);
        sprite.material.opacity = Math.sin(Math.PI * phase) * 0.9;
      }
    },
  };
}
