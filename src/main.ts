import Phaser from 'phaser';
import { DISPLAY } from './config';
import { integerScale } from './core/integerScale';
import { Boot } from './scenes/Boot';
import { Preload } from './scenes/Preload';
import { Bedroom } from './scenes/Bedroom';
import './style.css';
const game = new Phaser.Game({
  type: Phaser.AUTO,
  parent: 'game',
  width: DISPLAY.width,
  height: DISPLAY.height,
  pixelArt: true,
  roundPixels: true,
  antialias: false,
  scene: [Boot, Preload, Bedroom],
});
function resize(): void {
  const scale = integerScale(window.innerWidth, window.innerHeight);
  game.canvas.style.width = `${DISPLAY.width * scale}px`;
  game.canvas.style.height = `${DISPLAY.height * scale}px`;
}
window.addEventListener('resize', resize);
resize();
