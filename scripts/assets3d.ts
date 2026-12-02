import {
  mkdir,
  mkdtemp,
  readdir,
  rename,
  rm,
  stat,
  writeFile,
} from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  NodeIO,
  PropertyType,
  type Document,
  type Transform,
} from '@gltf-transform/core';
import {
  ALL_EXTENSIONS,
  EXTMeshoptCompression,
} from '@gltf-transform/extensions';
import {
  dedup,
  prune,
  reorder,
  resample,
  weld,
} from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const inputDir = fileURLToPath(new URL('../assets/3d/build/', import.meta.url));
const outputDir = fileURLToPath(
  new URL('../public/assets/3d/', import.meta.url),
);

export async function optimizeDocument(
  document: Document,
  textureTransform?: Transform,
) {
  await document.transform(
    // Retain mesh-level morph names, weights, and extras.
    dedup({
      propertyTypes: [
        PropertyType.ACCESSOR,
        PropertyType.TEXTURE,
        PropertyType.MATERIAL,
        PropertyType.SKIN,
      ],
    }),
    prune({
      keepLeaves: true,
      keepAttributes: true,
      keepSolidTextures: true,
    }),
    resample(),
  );
  const hasMorphs = document
    .getRoot()
    .listMeshes()
    .some((mesh) =>
      mesh
        .listPrimitives()
        .some((primitive) => primitive.listTargets().length > 0),
    );
  if (!hasMorphs) await document.transform(weld());
  if (textureTransform) await document.transform(textureTransform);

  if (document.getRoot().listAccessors().length) {
    await document.transform(
      reorder({ encoder: MeshoptEncoder, target: 'size' }),
    );
    document.createExtension(EXTMeshoptCompression).setRequired(true);
  }
}

// Supply a KTX2 transform here once toktx is available.
async function optimizeAssets(textureTransform?: Transform) {
  if (!textureTransform) {
    console.warn(
      'KTX2 conversion disabled (toktx unavailable). Keeping source textures as-is.',
    );
  }

  const entries = await readdir(inputDir, { withFileTypes: true }).catch(
    (error: NodeJS.ErrnoException) => {
      if (error.code === 'ENOENT') return [];
      throw error;
    },
  );
  const files = entries
    .filter((entry) => entry.isFile() && entry.name.endsWith('.glb'))
    .map((entry) => entry.name)
    .sort();
  if (!files.length) {
    console.log('No input files in assets/3d/build/*.glb.');
    return;
  }

  await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
  const io = new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({
      'meshopt.encoder': MeshoptEncoder,
      'meshopt.decoder': MeshoptDecoder,
    });

  await mkdir(outputDir, { recursive: true });
  const stagingDir = await mkdtemp(join(outputDir, '.assets3d-'));
  try {
    const inputs = files.map((file) => ({
      file,
      source: join(inputDir, file),
    }));
    inputs.push({
      file: 'char_baby_boy_newborn_tripo_v1.glb',
      source: join(inputDir, 'tripo/boy-v1-tex.glb'),
    });
    for (const { file, source } of inputs) {
      const before = (await stat(source)).size;
      const document = await io.read(source);
      await optimizeDocument(document, textureTransform);

      const output = await io.writeBinary(document);
      const staged = join(stagingDir, file);
      await writeFile(staged, output);
      await rename(staged, join(outputDir, file));
      console.log(`${file}: ${before} B → ${output.byteLength} B`);
    }
  } finally {
    await rm(stagingDir, { recursive: true, force: true });
  }
}

if (
  process.argv[1] &&
  resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  await optimizeAssets();
}
