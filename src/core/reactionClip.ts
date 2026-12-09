import { reactionClips, type ReactionPose } from '../config/reactionClips';
import type { Reaction, Zone } from './animState';

export function resolveReactionClip(
  reaction: Reaction,
  pose: ReactionPose,
  available: { has(name: string): boolean },
  withBottle = false,
  zone?: Zone,
): { name: string; loop: boolean } | undefined {
  const key = reactionClips.keys[reaction];
  if (!key || (key === 'bottle' && !withBottle)) return;
  const suffixes =
    key === 'wake'
      ? ['']
      : key === 'kick'
        ? reactionClips.kickSuffixes[pose]
        : reactionClips.suffixes[pose];
  for (const suffix of suffixes) {
    const name = 'react_' + key + suffix;
    if (key === 'kick' && (zone === 'foot_L' || zone === 'foot_R')) {
      const sided = 'react_kick_' + zone.slice(-1) + suffix;
      if (available.has(sided)) return { name: sided, loop: false };
    }
    if (available.has(name)) return { name, loop: reactionClips.held.has(key) };
  }
}
