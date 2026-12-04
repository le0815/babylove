import {
  CanvasTexture,
  DynamicDrawUsage,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearFilter,
  MathUtils,
  Mesh,
  PlaneGeometry,
  ShaderMaterial,
  SRGBColorSpace,
  Vector3,
} from 'three';
import { RENDER } from '../../config/render';
import { particleOpacity, particleScale } from '../../core/renderCurves';

const { kinds, tileSize, tilePadding } = RENDER.particles;
export type ParticleKind = keyof typeof kinds;
const tiles = Object.keys(kinds) as ParticleKind[];

function drawGlyph(ctx: CanvasRenderingContext2D, kind: ParticleKind) {
  ctx.fillStyle = kinds[kind].color;
  ctx.beginPath();
  switch (kind) {
    case 'confetti':
      ctx.rotate(-0.26);
      ctx.fillRect(0.16, 0.36, 0.26, 0.53);
      ctx.fillStyle = kinds.sparkle.color;
      ctx.fillRect(0.56, 0.33, 0.21, 0.34);
      return;
    case 'heart':
      ctx.moveTo(0.5, 0.93);
      ctx.bezierCurveTo(0.33, 0.78, 0.03, 0.58, 0.03, 0.33);
      ctx.bezierCurveTo(0.03, 0.07, 0.36, 0.02, 0.5, 0.25);
      ctx.bezierCurveTo(0.64, 0.02, 0.97, 0.07, 0.97, 0.33);
      ctx.bezierCurveTo(0.97, 0.58, 0.67, 0.78, 0.5, 0.93);
      break;
    case 'sparkle':
      ctx.moveTo(0.5, 0.02);
      ctx.quadraticCurveTo(0.55, 0.45, 0.98, 0.5);
      ctx.quadraticCurveTo(0.55, 0.55, 0.5, 0.98);
      ctx.quadraticCurveTo(0.45, 0.55, 0.02, 0.5);
      ctx.quadraticCurveTo(0.45, 0.45, 0.5, 0.02);
      break;
    case 'bubble':
      ctx.strokeStyle = kinds.bubble.color;
      ctx.lineWidth = 0.077;
      ctx.arc(0.5, 0.5, 0.37, 0, 2 * Math.PI);
      ctx.stroke();
      ctx.beginPath();
      ctx.fillStyle = '#ffffff';
      ctx.ellipse(0.35, 0.32, 0.12, 0.055, -0.7, 0, 2 * Math.PI);
      break;
    case 'water':
      ctx.ellipse(0.5, 0.49, 0.09, 0.41, 0.06, 0, 2 * Math.PI);
      break;
    case 'tear':
      ctx.moveTo(0.5, 0.03);
      ctx.bezierCurveTo(0.38, 0.28, 0.19, 0.44, 0.19, 0.65);
      ctx.bezierCurveTo(0.19, 1.06, 0.81, 1.06, 0.81, 0.65);
      ctx.bezierCurveTo(0.81, 0.44, 0.62, 0.28, 0.5, 0.03);
      break;
    case 'zzz':
      ctx.strokeStyle = kinds.zzz.color;
      ctx.lineWidth = 0.085;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      for (const [x, y, size] of [
        [0.03, 0.62, 0.18],
        [0.31, 0.39, 0.23],
        [0.63, 0.15, 0.31],
      ]) {
        ctx.moveTo(x, y);
        ctx.lineTo(x + size, y);
        ctx.lineTo(x, y + size);
        ctx.lineTo(x + size, y + size);
      }
      ctx.stroke();
      return;
  }
  ctx.closePath();
  ctx.fill();
}

function createAtlas() {
  const canvas = document.createElement('canvas');
  canvas.width = tiles.length * tileSize;
  canvas.height = tileSize;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Particle atlas requires a 2D context');
  const glyphSize = tileSize - 2 * tilePadding;
  tiles.forEach((kind, index) => {
    ctx.setTransform(
      glyphSize,
      0,
      0,
      glyphSize,
      index * tileSize + tilePadding,
      tilePadding,
    );
    drawGlyph(ctx, kind);
  });
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.minFilter = LinearFilter;
  texture.generateMipmaps = false;
  return texture;
}

export interface ParticleStyle {
  radius?: number;
  speed?: number;
  size?: number;
  lifetimeScale?: number;
}

interface Particle {
  kind: ParticleKind;
  tile: number;
  origin: Vector3;
  velocity: Vector3;
  age: number;
  lifetime: number;
  size: number;
}

export class Particles {
  readonly mesh: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly active: Particle[] = [];
  private readonly centers: InstancedBufferAttribute;
  private readonly appearance: InstancedBufferAttribute;

  constructor(private readonly cap: number) {
    const quad = new PlaneGeometry();
    const geometry = new InstancedBufferGeometry();
    geometry.setIndex(quad.index);
    geometry.setAttribute('position', quad.getAttribute('position'));
    geometry.setAttribute('uv', quad.getAttribute('uv'));
    this.centers = new InstancedBufferAttribute(
      new Float32Array(cap * 3),
      3,
    ).setUsage(DynamicDrawUsage);
    this.appearance = new InstancedBufferAttribute(
      new Float32Array(cap * 3),
      3,
    ).setUsage(DynamicDrawUsage);
    geometry.setAttribute('particleCenter', this.centers);
    geometry.setAttribute('particleAppearance', this.appearance);
    geometry.instanceCount = 0;
    this.mesh = new Mesh(
      geometry,
      new ShaderMaterial({
        uniforms: {
          atlas: { value: createAtlas() },
          tiles: { value: tiles.length },
        },
        transparent: true,
        depthWrite: false,
        toneMapped: false,
        vertexShader: `
          attribute vec3 particleCenter;
          attribute vec3 particleAppearance;
          uniform float tiles;
          varying vec2 vAtlasUV;
          varying float vOpacity;
          void main() {
            vec4 center = modelViewMatrix * vec4(particleCenter, 1.0);
            center.xy += position.xy * particleAppearance.x;
            gl_Position = projectionMatrix * center;
            vAtlasUV = vec2((particleAppearance.z + uv.x) / tiles, uv.y);
            vOpacity = particleAppearance.y;
          }
        `,
        fragmentShader: `
          uniform sampler2D atlas;
          varying vec2 vAtlasUV;
          varying float vOpacity;
          void main() {
            gl_FragColor = texture2D(atlas, vAtlasUV);
            gl_FragColor.a *= vOpacity;
            #include <colorspace_fragment>
          }
        `,
      }),
    );
    this.mesh.name = 'baby_particles';
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    this.mesh.renderOrder = 1;
  }

  get count() {
    return this.active.length;
  }

  emit(
    kind: ParticleKind,
    worldPos: Vector3,
    count: number,
    {
      radius = 0,
      speed: speedScale = 1,
      size = 1,
      lifetimeScale = 1,
    }: ParticleStyle = {},
  ) {
    if (!Object.hasOwn(kinds, kind)) return;
    const { speed, spread, lifetime } = kinds[kind];
    const tile = tiles.indexOf(kind);
    const amount = Math.min(this.cap - this.active.length, Math.floor(count));
    for (let index = 0; index < amount; index++) {
      const direction = Math.random() * 2 * Math.PI;
      const lateralSpeed = Math.sqrt(Math.random()) * spread;
      const origin = worldPos.clone();
      if (radius > 0)
        origin.add(
          new Vector3()
            .randomDirection()
            .multiplyScalar(radius * Math.cbrt(Math.random())),
        );
      this.active.push({
        kind,
        tile,
        origin,
        size,
        velocity: new Vector3(
          Math.cos(direction) * lateralSpeed * speedScale,
          MathUtils.randFloat(speed[0], speed[1]) * speedScale,
          Math.sin(direction) * lateralSpeed * speedScale,
        ),
        age: 0,
        lifetime: MathUtils.randFloat(lifetime[0], lifetime[1]) * lifetimeScale,
      });
    }
  }

  clear() {
    this.active.length = 0;
    this.update(0);
  }

  update(deltaMs: number) {
    const delta = deltaMs / 1000;
    let count = 0;
    for (const particle of this.active) {
      particle.age += delta;
      const { age, lifetime, origin, velocity, tile, kind } = particle;
      if (age >= lifetime) continue;
      const config = kinds[kind];
      const progress = age / lifetime;
      this.centers.setXYZ(
        count,
        origin.x + velocity.x * age,
        origin.y + velocity.y * age + 0.5 * config.gravity * age * age,
        origin.z + velocity.z * age,
      );
      this.appearance.setXYZ(
        count,
        particle.size * config.size * particleScale(progress, config),
        particleOpacity(progress, config),
        tile,
      );
      this.active[count++] = particle;
    }
    this.active.length = count;
    this.mesh.geometry.instanceCount = count;
    this.mesh.visible = count > 0;
    if (count > 0) {
      for (const attribute of [this.centers, this.appearance]) {
        attribute.clearUpdateRanges();
        attribute.addUpdateRange(0, count * attribute.itemSize);
        attribute.needsUpdate = true;
      }
    }
  }
}
