import type { SaveData } from './save';
export type Session = {
  data: SaveData;
  room: 'Bedroom' | 'Kitchen' | 'Bathroom';
};
