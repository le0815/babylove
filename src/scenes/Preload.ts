import Phaser from 'phaser';
import manifest from '../../assets/manifest.json';
export class Preload extends Phaser.Scene {
  constructor() {
    super('Preload');
  }
  preload(): void {
    for (const asset of manifest) {
      const url = `${import.meta.env.BASE_URL}assets/${asset.file}`;
      if (asset.frames > 1)
        this.load.spritesheet(asset.key, url, {
          frameWidth: asset.frameWidth,
          frameHeight: asset.frameHeight,
        });
      else this.load.image(asset.key, url);
    }
  }
  create(): void {
    this.scene.start('Bedroom');
  }
}
