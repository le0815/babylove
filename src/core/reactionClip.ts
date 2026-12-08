import { reactionClips, type ReactionPose } from '../config/reactionClips';
import type { Reaction } from './animState';

export function resolveReactionClip(
  reaction: Reaction,
  pose: ReactionPose,
  available: { has(name: string): boolean },
  withBottle = false,
): { name: string; loop: boolean } | undefined {
  const key = reactionClips.keys[reaction];
  if (!key || (key === 'bottle' && !withBottle)) return;
  const suffixes =
    key === 'kick' ? reactionClips.kickSuffixes : reactionClips.suffixes;
  for (const suffix of suffixes[pose]) {
    const name = 'react_' + key + suffix;
    if (available.has(name)) return { name, loop: reactionClips.held.has(key) };
  }
}
