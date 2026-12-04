import {
  CanvasTexture,
  DynamicDrawUsage,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearFilter,
  Mesh,
  PlaneGeometry,
  ShaderMaterial,
  SRGBColorSpace,
  type Vector3,
} from 'three';

const tileSize = 64;
export const bathMark = { foam: 0, dirt: 1 } as const;
const tiles = Object.keys(bathMark).length;

function atlas() {
  const canvas = document.createElement('canvas');
  canvas.width = tileSize * tiles;
  canvas.height = tileSize;
  const ctx = canvas.getContext('2d')!;
  ctx.scale(tileSize, tileSize);
  const puffs = [
    [0.46, 0.54, 0.32],
    [0.67, 0.54, 0.23],
    [0.43, 0.37, 0.25],
    [0.22, 0.51, 0.15],
    [0.55, 0.72, 0.2],
    [0.79, 0.35, 0.1],
  ];
  for (const [x, y, r] of puffs) {
    const gradient = ctx.createRadialGradient(x - r / 3, y - r / 2, 0, x, y, r);
    gradient.addColorStop(0, '#ffffff');
    gradient.addColorStop(0.64, '#f7ffff');
    gradient.addColorStop(0.92, '#cceaf3');
    gradient.addColorStop(1, '#b3d7ef00');
    ctx.fillStyle = gradient;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }

  ctx.translate(1, 0);
  const specks = [
    [0.4, 0.55, 0.22],
    [0.58, 0.44, 0.19],
    [0.61, 0.65, 0.13],
    [0.31, 0.38, 0.09],
    [0.73, 0.28, 0.064],
    [0.25, 0.68, 0.046],
    [0.82, 0.61, 0.061],
    [0.48, 0.25, 0.04],
    [0.4, 0.84, 0.046],
  ];
  for (const [x, y, r] of specks) {
    const gradient = ctx.createRadialGradient(x, y, r * 0.14, x, y, r);
    gradient.addColorStop(0, '#96664c');
    gradient.addColorStop(0.58, '#a67556b0');
    gradient.addColorStop(1, '#af805a00');
    ctx.fillStyle = gradient;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.minFilter = LinearFilter;
  texture.generateMipmaps = false;
  return texture;
}

export class BathMarks {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly centers: InstancedBufferAttribute;
  private readonly looks: InstancedBufferAttribute;
  private count = 0;

  constructor(capacity: number) {
    const quad = new PlaneGeometry();
    const geometry = new InstancedBufferGeometry();
    geometry.setIndex(quad.index);
    geometry.setAttribute('position', quad.getAttribute('position'));
    geometry.setAttribute('uv', quad.getAttribute('uv'));
    this.centers = new InstancedBufferAttribute(
      new Float32Array(capacity * 3),
      3,
    ).setUsage(DynamicDrawUsage);
    this.looks = new InstancedBufferAttribute(
      new Float32Array(capacity * 3),
      3,
    ).setUsage(DynamicDrawUsage);
    geometry.setAttribute('center', this.centers);
    geometry.setAttribute('look', this.looks);
    this.mesh = new Mesh(
      geometry,
      new ShaderMaterial({
        uniforms: { atlas: { value: atlas() }, tiles: { value: tiles } },
        transparent: true,
        depthWrite: false,
        toneMapped: false,
        vertexShader: `
        attribute vec3 center;
        attribute vec3 look;
        varying vec2 tileUV;
        varying float opacity;
        uniform float tiles;
        void main() {
          vec4 view = modelViewMatrix * vec4(center, 1.);
          view.xy += position.xy * look.x;
          gl_Position = projectionMatrix * view;
          tileUV = vec2((look.z + uv.x) / tiles, uv.y);
          opacity = look.y;
        }
      `,
        fragmentShader: `
        uniform sampler2D atlas;
        varying vec2 tileUV;
        varying float opacity;
        void main() {
          gl_FragColor = texture2D(atlas, tileUV);
          gl_FragColor.a *= opacity;
          #include <colorspace_fragment>
        }
      `,
      }),
    );
    this.mesh.name = 'bath_marks';
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
  }

  add(point: Vector3, size: number, opacity: number, tile: number) {
    this.centers.setXYZ(this.count, point.x, point.y, point.z);
    this.looks.setXYZ(this.count++, size, opacity, tile);
  }

  commit() {
    this.mesh.geometry.instanceCount = this.count;
    this.mesh.visible = this.count > 0;
    if (this.count) {
      for (const attribute of [this.centers, this.looks]) {
        attribute.clearUpdateRanges();
        attribute.addUpdateRange(0, this.count * attribute.itemSize);
        attribute.needsUpdate = true;
      }
    }
    this.count = 0;
  }
}
