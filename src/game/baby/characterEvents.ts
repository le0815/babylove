import type { Reaction, Zone } from '../../core/animState';
import type { Vec3 } from '../../core/spring';

export type ReactionPath = 'clip' | 'procedural' | 'particles';
export type CharacterEvents = {
  reactionStarted: {
    key: Reaction;
    path: ReactionPath;
    zone: Zone | null;
    point: Vec3 | null;
    time: number;
  };
};

// Subscribers receive a snapshot in world coordinates and can unsubscribe
// during dispatch without disturbing other listeners.
export function createCharacterEvents() {
  const listeners = new Set<
    (event: CharacterEvents['reactionStarted']) => void
  >();
  return {
    on(
      type: 'reactionStarted',
      listener: (event: CharacterEvents[typeof type]) => void,
    ) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    emit(type: 'reactionStarted', event: CharacterEvents[typeof type]) {
      for (const listener of [...listeners]) listener(event);
    },
  };
}
