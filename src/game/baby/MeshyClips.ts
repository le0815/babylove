import type { AnimationClip } from 'three';
import { tripoAnimationContract as contract } from '../../config/assets';
import {
  bassinetClips,
  meshyBassinetClips,
  meshyIdlePools,
  meshyReactions,
  type ClipSet,
} from '../../config/clipSets';
import type { ReactionPose } from '../../config/reactionClips';
import type { Reaction } from '../../core/animState';
import type { AssetLoader } from '../assets/AssetLoader';
import { sanitizeAnimationClip } from './TripoClips';

export class MeshyClips {
  private all?: Map<string, AnimationClip>;
  private sleep?: Map<string, AnimationClip>;
  private loadingAll?: Promise<void>;
  private loadingSleep?: Promise<void>;

  constructor(
    private readonly requested: ClipSet,
    private readonly loader: AssetLoader,
  ) {}

  get clipSet(): ClipSet {
    return this.all?.size ? 'all' : this.sleep ? 'true' : 'false';
  }

  async prepare(forSleep: boolean) {
    if (this.requested === 'all')
      this.loadingAll ??= this.load(contract.allKey).then((clips) => {
        this.all = clips;
      });
    if (forSleep && this.requested !== 'false')
      this.loadingSleep ??= this.load(contract.sleepKey).then((clips) => {
        if (contract.sleepClips.every((name) => clips?.has(name)))
          this.sleep = clips;
      });
    await Promise.all([
      this.loadingAll,
      forSleep ? this.loadingSleep : undefined,
    ]);
  }

  get(name: string) {
    if (contract.sleepClips.some((clip) => clip === name))
      return this.sleepChain()?.get(name);
    return this.all?.get(name);
  }

  bassinet(role: keyof typeof bassinetClips) {
    return this.sleepChain()?.get(meshyBassinetClips[role]);
  }

  private sleepChain() {
    // The transitions and loops share endpoints, so select a complete chain.
    if (contract.sleepClips.every((clip) => this.all?.has(clip)))
      return this.all;
    return this.sleep;
  }

  idlePool(name: string) {
    if (name === bassinetClips.awake || name === bassinetClips.asleep) {
      const clip = this.bassinet(
        name === bassinetClips.awake ? 'awake' : 'asleep',
      );
      return clip && [clip.name];
    }
    const pool = meshyIdlePools[name]?.filter((clip) => this.all?.has(clip));
    return pool?.length ? pool : undefined;
  }

  reaction(key: Reaction, pose: ReactionPose, withBottle: boolean) {
    if (key === 'eat' && !withBottle) return;
    const name = meshyReactions[pose][key];
    if (name && this.all?.has(name))
      return { name, loop: false, fullBody: true };
  }

  private async load(key: string) {
    if (!this.loader.has(key)) return;
    try {
      // GLTFLoader names each track for its target node, so the existing
      // mixer binds these tracks to the corresponding nodes on the game rig.
      const { animations } = await this.loader.load(key);
      return new Map(
        animations
          .filter(
            ({ name, duration, tracks }) =>
              name.startsWith(contract.prefix) &&
              duration > 0 &&
              tracks.length > 0,
          )
          .map((clip) => [clip.name, sanitizeAnimationClip(clip)]),
      );
    } catch (error) {
      if (import.meta.env.DEV)
        console.warn('Optional animation asset unavailable: ' + key, error);
    }
  }
}
