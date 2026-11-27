import Phaser from 'phaser';
export class Test extends Phaser.Scene {
  constructor() {
    super('Test');
  }
  create(): void {
    this.cameras.main.setBackgroundColor('#fff4e0');
    this.add
      .image(180, 352, 'char_baby_concept_a_boy_160')
      .setInteractive()
      .on('pointerdown', () => console.log('Baby touched'));
  }
}
