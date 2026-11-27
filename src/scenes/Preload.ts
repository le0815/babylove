import Phaser from 'phaser';
import manifest from '../../assets/manifest.json';
export class Preload extends Phaser.Scene {
  constructor() {
    super('Preload');
  }
  preload(): void {
    for (const asset of manifest)
      this.load.image(
        asset.key,
        `${import.meta.env.BASE_URL}assets/${asset.file}`,
      );
  }
  create(): void {
    this.scene.start('Test');
  }
}
