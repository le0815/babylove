import {
  Object3D,
  Color,
  DirectionalLight,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PointLight,
  Scene,
  SphereGeometry,
  Vector3,
  MathUtils,
} from 'three';
import { CHARACTER } from '../config/character';
import { tripoRig } from '../config/rigTripo';
import { RENDER } from '../config/render';

export function registerColliders(root: Object3D) {
  const colliders = new Map<string, Mesh>();
  root.traverse((node) => {
    if (!(node instanceof Mesh) || !node.name.startsWith('hit_')) return;
    node.visible = false;
    colliders.set(node.name, node);
  });
  return colliders;
}

// Fill in missing proxies in bind space so taps follow the moving rig.
export function addTripoColliders(root: Object3D) {
  let geometry: SphereGeometry | undefined;
  let material: MeshBasicMaterial | undefined;
  const attach = (
    zone: string,
    role: string,
    radius: number,
    offset = new Vector3(),
  ) => {
    if (root.getObjectByName('hit_' + zone)) return;
    const joint = root.getObjectByName(tripoRig[role])!;
    const proxy = new Mesh(
      (geometry ??= new SphereGeometry(1, 8, 6)),
      (material ??= new MeshBasicMaterial()),
    );
    proxy.name = 'hit_' + zone;
    proxy.position.copy(
      joint.worldToLocal(joint.getWorldPosition(new Vector3()).add(offset)),
    );
    proxy.scale.setScalar(radius);
    proxy.visible = false;
    joint.add(proxy);
  };
  const head = root.getObjectByName(tripoRig.head)!;
  for (const [name, offset] of [
    ['mouth', CHARACTER.tripo.mouth],
    ['head_top', CHARACTER.tripo.aboveHead],
  ] as const) {
    if (root.getObjectByName(name)) continue;
    const anchor = new Object3D();
    anchor.name = name;
    anchor.position.copy(
      head.worldToLocal(
        head.getWorldPosition(new Vector3()).add(new Vector3(...offset)),
      ),
    );
    // The bind-space mouth offset and its forward/up axes share the same frame.
    if (name === 'mouth') head.getWorldQuaternion(anchor.quaternion).invert();
    head.add(anchor);
  }
  attach('head', 'head', 0.092, new Vector3(0, 0.1, 0.015));
  attach('belly', 'waist', 0.061, new Vector3(0, 0.015, 0.026));
  attach('chest', 'chest', 0.052, new Vector3(0, 0, 0.022));
  for (const side of ['L', 'R']) {
    attach('hand_' + side, 'finger_middle1_' + side, 0.024);
    attach('foot_' + side, 'foot_' + side, 0.027);
    attach(
      'cheek_' + side,
      'head',
      0.033,
      new Vector3(side === 'L' ? 0.053 : -0.053, 0.061, 0.083),
    );
  }
}

export function applyBakedMaterials(
  room: Object3D,
  shade: Mesh | undefined,
  contrast: { value: number },
) {
  const materials = new Map<MeshStandardMaterial, MeshBasicMaterial>();
  room.traverse((node) => {
    if (!(node instanceof Mesh) || !node.visible) return;
    const convert = (source: MeshStandardMaterial) => {
      let material = materials.get(source);
      if (!material) {
        material = new MeshBasicMaterial({
          name: source.name,
          color: source.color,
          map: source.map,
          side: source.side,
          vertexColors: source.vertexColors,
          transparent: source.transparent,
          opacity: source.opacity,
          alphaTest: source.alphaTest,
          depthWrite: source.depthWrite,
        });
        material.onBeforeCompile = (shader) => {
          shader.uniforms.bakedContrast = contrast;
          shader.uniforms.bakedContrastPivot = {
            value: RENDER.materials.room.bakedContrastPivot,
          };
          shader.fragmentShader =
            `uniform float bakedContrast, bakedContrastPivot;\n${shader.fragmentShader}`.replace(
              '#include <opaque_fragment>',
              `float bakedLuma = dot(outgoingLight, vec3(0.2126, 0.7152, 0.0722));
               outgoingLight *= 1.0 + bakedContrast * (bakedLuma - bakedContrastPivot);
               #include <opaque_fragment>`,
            );
        };
        materials.set(source, material);
      }
      return material;
    };
    if (node.material instanceof MeshStandardMaterial)
      node.material = convert(node.material);
    else if (Array.isArray(node.material))
      node.material = node.material.map((material) =>
        material instanceof MeshStandardMaterial ? convert(material) : material,
      );
  });
  const { roomMultiplier, shadeMultiplier } = RENDER.lighting.night;
  const roomTint = new Color(roomMultiplier);
  const shadeTint = new Color(shadeMultiplier);
  return [...materials.values()].map((material) => ({
    material,
    dayColor: material.color.clone(),
    nightColor: material.color
      .clone()
      .multiply(material === shade?.material ? shadeTint : roomTint),
  }));
}

export function createLighting(
  scene: Scene,
  shade: Object3D | undefined,
  updateMaterials: (daylight: number, lampMix: number) => void,
) {
  const {
    day,
    night,
    keyPosition,
    fillPosition,
    lampColor,
    lampRange,
    transitionMs,
  } = RENDER.lighting;
  const sky = new HemisphereLight();
  const key = new DirectionalLight();
  const fill = new DirectionalLight();
  const point = new PointLight(lampColor, day.lamp, lampRange);
  const lampDayColor = point.color.clone();
  const lampBounceColor = new Color(night.lampBounceColor);
  const daytime = {
    sky: new Color(day.sky),
    ground: new Color(day.ground),
    key: new Color(day.keyColor),
    fill: new Color(day.fillColor),
  };
  const nighttime = {
    sky: new Color(night.characterSky),
    ground: new Color(night.characterGround),
    key: new Color(night.characterKey),
    fill: new Color(night.characterFill),
  };

  key.position.set(...keyPosition);
  fill.position.set(...fillPosition);
  shade?.getWorldPosition(point.position);
  scene.add(sky, key, fill, point);

  let lampOn = true;
  let lampMix = 1;
  let litDaylight = 1;
  function update(deltaMs: number) {
    lampMix = MathUtils.clamp(
      lampMix + ((lampOn ? 1 : -1) * deltaMs) / transitionMs,
      0,
      1,
    );
    const daylight = litDaylight * lampMix;
    sky.color.lerpColors(nighttime.sky, daytime.sky, daylight);
    sky.groundColor.lerpColors(nighttime.ground, daytime.ground, daylight);
    key.color.lerpColors(nighttime.key, daytime.key, daylight);
    fill.color.lerpColors(nighttime.fill, daytime.fill, daylight);
    // The room's baked materials ignore these lights and have their own night tint.
    const brightness = MathUtils.lerp(night.characterBrightness, 1, daylight);
    fill.intensity = day.fill * brightness;
    sky.intensity = day.hemisphere * brightness;
    key.intensity = day.key * brightness;
    point.color.lerpColors(lampBounceColor, lampDayColor, daylight);
    point.intensity = MathUtils.lerp(night.lampBounce, day.lamp, daylight);
    updateMaterials(daylight, lampMix);
  }
  update(0);
  return {
    get lampOn() {
      return lampOn;
    },
    preset(value: number, on: boolean) {
      litDaylight = value;
      lampOn = on;
      lampMix = on ? 1 : 0;
      update(0);
    },
    toggle() {
      lampOn = !lampOn;
    },
    update,
  };
}
