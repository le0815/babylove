import {
  Color,
  Mesh,
  MeshStandardMaterial,
  PMREMGenerator,
  ShaderChunk,
  Vector3,
} from 'three';
import type {
  Material,
  Object3D,
  WebGLRenderer,
  WebGLRenderTarget,
} from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RENDER } from '../config/render';

const { character, room, eye } = RENDER.materials;
const { skinScatter } = character;
type Profile =
  keyof Pick<typeof RENDER.materials, 'character' | 'room'> | 'eye';

export function createSoftMaterials(
  renderer: WebGLRenderer,
  characterColor = { saturation: 1, brightness: 1 },
) {
  const accents = { value: RENDER.lighting.day.accents as number };
  const saturation = { value: characterColor.saturation };
  const eyes = new Set<MeshStandardMaterial>();
  let eyeEnvironment: WebGLRenderTarget | undefined;

  function getEyeEnvironment() {
    if (!eyeEnvironment) {
      const studio = new RoomEnvironment();
      const pmrem = new PMREMGenerator(renderer);
      try {
        eyeEnvironment = pmrem.fromScene(studio, 0, undefined, undefined, {
          size: eye.environmentSize,
        });
      } finally {
        studio.dispose();
        pmrem.dispose();
      }
    }
    return eyeEnvironment.texture;
  }

  function convert(
    source: MeshStandardMaterial,
    profile: Profile,
    hasAO: boolean,
    lampMix?: { value: number },
  ) {
    const isEye = profile === 'eye';
    const isCharacter = profile !== 'room';
    const hasSkinScatter =
      profile === 'character' && source.name.toLowerCase() === 'baby_skin';
    const style = profile === 'room' ? room : character;
    const hasRim = !isEye && style.rimStrength > 0;
    const hasCatchlight = isEye && eye.catchlightStrength > 0;
    const material = source.clone();
    material.metalness = 0;
    material.metalnessMap = null;
    material.roughness = isEye ? eye.roughness : style.roughness;
    material.roughnessMap = null;
    material.vertexColors = profile === 'room' && source.vertexColors;
    if (isEye) {
      material.envMap = getEyeEnvironment();
      material.envMapIntensity = eye.dayReflection;
      eyes.add(material);
      material.addEventListener('dispose', () => eyes.delete(material));
    }

    material.customProgramCacheKey = () =>
      `soft:${profile}:${hasAO}:${hasSkinScatter}:${Boolean(lampMix)}`;
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, {
        softWrap: { value: style.wrap },
        softShadowTint: { value: new Color(style.shadowTint) },
        softShadowStrength: { value: style.shadowStrength },
        softAO: { value: style.aoStrength },
        softRimColor: { value: new Color(style.rimColor) },
        softRimPower: { value: style.rimPower },
        softRimStrength: { value: style.rimStrength },
        softAccents: accents,
        softSaturation: saturation,
        softBrightness: { value: characterColor.brightness },
        catchlightColor: { value: new Color(eye.catchlightColor) },
        catchlightDirection: {
          value: new Vector3(...eye.catchlightDirection).normalize(),
        },
        catchlightPower: { value: eye.catchlightPower },
        catchlightStrength: { value: eye.catchlightStrength },
      });
      if (lampMix) {
        shader.uniforms.lampMix = lampMix;
        shader.vertexShader =
          `attribute vec3 color_1; uniform float lampMix;\n${shader.vertexShader}`.replace(
            '#include <color_vertex>',
            '#include <color_vertex>\nvColor.rgb = mix(color_1, color.rgb, lampMix);',
          );
        // Both light states already contain diffuse lighting and occlusion.
        shader.fragmentShader = shader.fragmentShader.replace(
          '#include <opaque_fragment>',
          'outgoingLight = diffuseColor.rgb + totalEmissiveRadiance;\n#include <opaque_fragment>',
        );
      }
      if (hasSkinScatter) {
        Object.assign(shader.uniforms, {
          skinScatterColor: { value: new Color(skinScatter.color) },
          skinScatterStrength: { value: skinScatter.strength },
          skinScatterWidth: { value: skinScatter.bandWidth },
          skinScatterShadow: { value: skinScatter.shadowStrength },
        });
      }

      // Keep Three's normal, skinning, morphing, and specular paths. Wrap only
      // direct diffuse so the eye reflections and GGX highlights stay crisp.
      const lighting = ShaderChunk.lights_physical_pars_fragment.replace(
        'reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );',
        `float facing = dot(geometryNormal, directLight.direction);
         float wrapped = saturate((facing + softWrap) / (1.0 + softWrap));
         vec3 tint = mix(vec3(1.0), softShadowTint, softShadowStrength * (1.0 - dotNL));
         vec3 diffuseWeight = wrapped * tint;
         ${
           hasSkinScatter
             ? `
           float terminator = 1.0 - smoothstep(0.0, skinScatterWidth, abs(facing));
           float scatter = terminator * wrapped + skinScatterShadow * (1.0 - dotNL);
           diffuseWeight += scatter * skinScatterStrength * skinScatterColor;
         `
             : ''
         }
         reflectedLight.directDiffuse += directLight.color * diffuseWeight * diffuseBRDF * (1.0 - F);`,
      );
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <lights_physical_pars_fragment>',
        `uniform float softWrap;
         uniform vec3 softShadowTint;
         uniform float softShadowStrength;
         uniform float softAccents;
         ${hasSkinScatter ? 'uniform vec3 skinScatterColor; uniform float skinScatterStrength, skinScatterWidth, skinScatterShadow;' : ''}
         ${hasRim ? 'uniform vec3 softRimColor; uniform float softRimPower, softRimStrength;' : ''}
         ${hasCatchlight ? 'uniform vec3 catchlightColor, catchlightDirection; uniform float catchlightPower, catchlightStrength;' : ''}
         ${lighting}`,
      );
      if (isCharacter) {
        shader.fragmentShader =
          `uniform float softSaturation, softBrightness;\n${shader.fragmentShader}`.replace(
            '#include <color_fragment>',
            `#include <color_fragment>
             float surfaceLuma = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
             diffuseColor.rgb = mix(vec3(surfaceLuma), diffuseColor.rgb, softSaturation) * softBrightness;`,
          );
      }

      if (hasAO) {
        shader.vertexShader =
          `attribute vec3 vertexAO; varying float vVertexAO;\n${shader.vertexShader}`.replace(
            '#include <color_vertex>',
            '#include <color_vertex>\nvVertexAO = vertexAO.r;',
          );
        shader.fragmentShader =
          `varying float vVertexAO; uniform float softAO;\n${shader.fragmentShader}`.replace(
            '#include <aomap_fragment>',
            `#include <aomap_fragment>
             float bakedAO = mix(1.0, saturate(vVertexAO), softAO);
             reflectedLight.directDiffuse *= bakedAO;
             reflectedLight.indirectDiffuse *= bakedAO;
             reflectedLight.indirectSpecular *= bakedAO;`,
          );
      }
      // Colors and lighting are linear here. Three handles tone mapping and sRGB output.
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <opaque_fragment>',
        `${
          hasRim
            ? `
          float rim = pow(1.0 - saturate(dot(normal, geometryViewDir)), softRimPower);
          outgoingLight += rim * softRimStrength * softAccents * softRimColor *
            sqrt(diffuseColor.rgb) ${hasAO ? '* bakedAO' : ''};
        `
            : ''
        }
        ${
          hasCatchlight
            ? `
          float catchlight = pow(saturate(dot(normal, catchlightDirection)), catchlightPower);
          outgoingLight += catchlight * catchlightStrength * softAccents * catchlightColor;
        `
            : ''
        }
        #include <opaque_fragment>`,
      );
    };
    return material;
  }

  const cache = new WeakMap<
    MeshStandardMaterial,
    Map<string, MeshStandardMaterial>
  >();

  return {
    apply(
      root: Object3D,
      role: 'character' | 'room',
      lampMix?: { value: number },
    ) {
      root.traverseVisible((node) => {
        if (!(node instanceof Mesh)) return;
        const { geometry } = node;
        // GLTFLoader lowercases custom semantics and maps COLOR_0 to color.
        const ao =
          geometry.getAttribute('_ao') ??
          geometry.getAttribute('_AO') ??
          geometry.getAttribute('AO') ??
          (role === 'character' ? geometry.getAttribute('color') : undefined);
        if (ao) geometry.setAttribute('vertexAO', ao);
        const eyeMesh =
          /eye/i.test(node.name) && !/eyebrow|eyelid|eyelash/i.test(node.name);
        const replace = (source: Material) => {
          if (!(source instanceof MeshStandardMaterial)) return source;
          const profile =
            source.name.toLowerCase() === 'baby_eye' ||
            (role === 'character' && eyeMesh)
              ? 'eye'
              : role;
          const key = `${profile}:${Boolean(ao)}`;
          let variants = cache.get(source);
          if (!variants) {
            variants = new Map();
            cache.set(source, variants);
          }
          let material = variants.get(key);
          if (!material) {
            material = convert(source, profile, Boolean(ao), lampMix);
            variants.set(key, material);
          }
          return material;
        };
        node.material = Array.isArray(node.material)
          ? node.material.map(replace)
          : replace(node.material);
      });
    },
    update(daylight: number) {
      saturation.value =
        characterColor.saturation *
        (RENDER.lighting.night.characterSaturation +
          (1 - RENDER.lighting.night.characterSaturation) * daylight);
      accents.value =
        RENDER.lighting.night.accents +
        (RENDER.lighting.day.accents - RENDER.lighting.night.accents) *
          daylight;
      for (const material of eyes) {
        material.envMapIntensity =
          eye.nightReflection +
          (eye.dayReflection - eye.nightReflection) * daylight;
      }
    },
  };
}
