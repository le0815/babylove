import { AnimationMixer, Bone, Mesh, LoopRepeat, Quaternion } from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import {
  nextBlinkAt,
  sampleBlink,
  sampleReaction,
  startReaction,
  type Reaction,
} from '../../core/animState';

export class BabyController {
  private readonly mixer: AnimationMixer;
  private readonly head: Bone;
  private readonly idleHead = new Quaternion();
  private readonly weights: number[];
  private readonly indices: { blink: number; smile: number; cry: number };
  private blinkAt: number;
  private state: ReturnType<typeof startReaction> = null;

  constructor(
    asset: GLTF,
    now: number,
    private readonly rng = Math.random,
  ) {
    const idle = asset.animations.find(({ name }) => name === 'idle');
    const head = asset.scene.getObjectByName('head');
    const face = asset.scene.getObjectByName('char_baby_boy_newborn_body');
    if (
      !idle ||
      !(head instanceof Bone) ||
      !(face instanceof Mesh) ||
      !face.morphTargetInfluences
    )
      throw new Error('Baby requires an idle clip, head bone, and face morphs');
    const { blink, smile, cry } = face.morphTargetDictionary ?? {};
    if (blink === undefined || smile === undefined || cry === undefined)
      throw new Error('Baby requires blink, smile, and cry morphs');

    this.head = head;
    this.idleHead.copy(head.quaternion);
    this.weights = face.morphTargetInfluences;
    this.indices = { blink, smile, cry };
    this.blinkAt = nextBlinkAt(now, rng);
    this.mixer = new AnimationMixer(asset.scene);
    this.mixer.clipAction(idle).setLoop(LoopRepeat, Infinity).play();
  }

  get reaction(): Reaction | null {
    return this.state?.key ?? null;
  }

  react(key: Reaction, now: number): void {
    this.state = startReaction(this.state, key, now);
  }

  update(deltaMs: number, now: number): void {
    this.head.quaternion.copy(this.idleHead);
    this.mixer.update(deltaMs / 1000);
    this.idleHead.copy(this.head.quaternion);
    const { key, pose } = sampleReaction(this.state, now);
    if (!key) this.state = null;
    const blink = sampleBlink(this.blinkAt, now, this.rng);
    this.blinkAt = blink.startedAt;

    this.weights[this.indices.blink] = blink.weight;
    this.weights[this.indices.smile] = pose.smile;
    this.weights[this.indices.cry] = pose.cry;

    this.head.rotateX(pose.angle);
  }
}
