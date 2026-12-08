import { clipSets, type ClipSet } from '../config/clipSets';

export function parseClipSet(value: string | null): ClipSet {
  return clipSets.find((set) => set === value) ?? 'false';
}
