import { Document } from '@gltf-transform/core';
import { optimizeDocument } from '../../scripts/assets3d';
import { MeshoptEncoder } from 'meshoptimizer';
import { expect, test } from 'vitest';
import {
  assetNodes,
  babyBones,
  babyClips,
  babyMorphs,
} from '../../src/config/assets';
import { checkAsset } from '../../src/core/assetCheck';
import { createGlbIO, summarizeGlb } from './glbSummary';

function makeBaby(
  morphNames: readonly string[],
  clipNames: readonly string[],
): Document {
  const document = new Document();
  const buffer = document.createBuffer();
  const scene = document.createScene();
  const skeleton = document.createNode('root');
  const skin = document.createSkin().setSkeleton(skeleton).addJoint(skeleton);
  scene.addChild(skeleton);

  for (const name of babyBones.slice(1)) {
    const joint = document.createNode(name);
    skeleton.addChild(joint);
    skin.addJoint(joint);
  }

  for (const name of assetNodes.baby.required)
    skeleton.addChild(document.createNode(name));

  const times = document
    .createAccessor()
    .setType('SCALAR')
    .setArray(new Float32Array([0, 1]))
    .setBuffer(buffer);
  const translations = document
    .createAccessor()
    .setType('VEC3')
    .setArray(new Float32Array([0, 0, 0, 0, 0.1, 0]))
    .setBuffer(buffer);
  for (const name of clipNames) {
    const sampler = document
      .createAnimationSampler()
      .setInput(times)
      .setOutput(translations);
    const channel = document
      .createAnimationChannel()
      .setSampler(sampler)
      .setTargetNode(skeleton)
      .setTargetPath('translation');
    document.createAnimation(name).addSampler(sampler).addChannel(channel);
  }

  const positions = document
    .createAccessor()
    .setType('VEC3')
    .setArray(new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]))
    .setBuffer(buffer);
  const joints = document
    .createAccessor()
    .setType('VEC4')
    .setArray(new Uint8Array(12))
    .setBuffer(buffer);
  const weights = document
    .createAccessor()
    .setType('VEC4')
    .setArray(new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]))
    .setBuffer(buffer);
  const indices = document
    .createAccessor()
    .setType('SCALAR')
    .setArray(new Uint16Array([0, 1, 2]))
    .setBuffer(buffer);
  const primitive = document
    .createPrimitive()
    .setIndices(indices)
    .setAttribute('POSITION', positions)
    .setAttribute('JOINTS_0', joints)
    .setAttribute('WEIGHTS_0', weights);

  for (const name of morphNames) {
    const delta = document
      .createAccessor()
      .setType('VEC3')
      .setArray(new Float32Array([0, 0, 0, 0, 0, 0, 0, 0, 0.1]))
      .setBuffer(buffer);
    primitive.addTarget(
      document.createPrimitiveTarget(name).setAttribute('POSITION', delta),
    );
  }

  const mesh = document.createMesh().addPrimitive(primitive);
  scene.addChild(document.createNode('body').setMesh(mesh).setSkin(skin));
  return document;
}

test.each([
  {
    label: 'accepts a complete',
    morphs: babyMorphs.required,
    clips: babyClips.required,
    issues: [],
  },
  {
    label: 'rejects an incomplete',
    morphs: babyMorphs.required.filter((name) => name !== 'cry'),
    clips: babyClips.required.filter((name) => name !== 'grasp'),
    issues: ['Missing morphs: cry', 'Missing clips: grasp'],
  },
])(
  '$label meshopt-compressed newborn Document',
  async ({ morphs, clips, issues }) => {
    const io = (await createGlbIO()).registerDependencies({
      'meshopt.encoder': MeshoptEncoder,
    });
    await MeshoptEncoder.ready;
    const source = makeBaby(morphs, clips);
    await optimizeDocument(source);
    const bytes = await io.writeBinary(source);
    const document = await io.readBinary(bytes);
    expect(
      document
        .getRoot()
        .listExtensionsRequired()
        .map((extension) => extension.extensionName),
    ).toContain('EXT_meshopt_compression');
    const summary = summarizeGlb(document, bytes.byteLength);

    expect(summary.meshes).toEqual([
      { name: 'body', triangles: 1, vertices: 3 },
    ]);
    expect(checkAsset('char_baby_boy_newborn.glb', summary)).toEqual(issues);
  },
);
