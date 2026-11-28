import Phaser from 'phaser';
import { LAYOUT } from '../config/layout';
import { newGame, validName } from '../core/newGame';
import { hasSave, save } from '../core/save';
import type { Records } from '../core/records';
import { t } from '../i18n/vi';
const style = {
  color: '#392a37',
  backgroundColor: '#f4c6a4',
  padding: { x: 16, y: 14 },
  fontSize: '18px',
};
export class Title extends Phaser.Scene {
  constructor() {
    super('Title');
  }
  create(): void {
    this.cameras.main.setBackgroundColor('#fff4e0');
    if (import.meta.env.DEV)
      (window as Window & { __opening?: string }).__opening = 'Title';
    const l = LAYOUT.title;
    this.add
      .text(l.centerX, l.titleY, t('gameTitle'), {
        color: '#392a37',
        fontSize: '32px',
      })
      .setOrigin(0.5);
    const exists = hasSave(localStorage);
    if (exists)
      this.add
        .text(l.centerX, l.continueY, t('continueGame'), style)
        .setOrigin(0.5)
        .setInteractive()
        .on('pointerdown', () => this.scene.start('Hud'));
    this.add
      .text(l.centerX, l.newY, t('newBaby'), style)
      .setOrigin(0.5)
      .setInteractive()
      .on('pointerdown', () => {
        if (!exists) {
          this.scene.start('CreateBaby');
          return;
        }
        if (import.meta.env.DEV)
          (window as Window & { __confirmNew?: boolean }).__confirmNew = true;
        const shade = this.add
          .rectangle(
            l.dialogX,
            l.dialogY,
            l.dialogWidth,
            l.dialogHeight,
            0xfff4e0,
          )
          .setStrokeStyle(2, 0x6a5149)
          .setInteractive();
        const question = this.add
          .text(l.centerX, l.questionY, t('confirmNew'), {
            color: '#392a37',
            wordWrap: { width: l.questionWidth },
            align: 'center',
          })
          .setOrigin(0.5);
        const yes = this.add
          .text(l.yesX, l.answerY, t('confirm'), style)
          .setOrigin(0.5)
          .setInteractive()
          .on('pointerdown', () => this.scene.start('CreateBaby'));
        const no = this.add
          .text(l.noX, l.answerY, t('cancel'), style)
          .setOrigin(0.5)
          .setInteractive()
          .on('pointerdown', () => {
            if (import.meta.env.DEV)
              (window as Window & { __confirmNew?: boolean }).__confirmNew =
                false;
            shade.destroy();
            question.destroy();
            yes.destroy();
            no.destroy();
          });
      });
  }
}
export class CreateBaby extends Phaser.Scene {
  constructor() {
    super('CreateBaby');
  }
  create(): void {
    this.cameras.main.setBackgroundColor('#fff4e0');
    if (import.meta.env.DEV)
      (window as Window & { __opening?: string }).__opening = 'CreateBaby';
    const l = LAYOUT.create;
    this.add
      .text(l.titleX, l.titleY, t('createTitle'), {
        color: '#392a37',
        fontSize: '28px',
      })
      .setOrigin(0.5);
    let gender: 'boy' | 'girl' | undefined;
    const outlines = [
      this.add
        .rectangle(l.boyX, l.babyY, l.choiceWidth, l.choiceHeight)
        .setStrokeStyle(2, 0x6a5149),
      this.add
        .rectangle(l.girlX, l.babyY, l.choiceWidth, l.choiceHeight)
        .setStrokeStyle(2, 0x6a5149),
    ];
    const start = this.add
      .text(l.startX, l.startY, t('start'), style)
      .setOrigin(0.5)
      .setAlpha(0.4);
    const input = document.createElement('input');
    input.maxLength = 12;
    input.placeholder = t('name');
    input.setAttribute('aria-label', t('name'));
    input.style.width = `${l.inputWidth}px`;
    input.style.fontSize = `${l.inputFont}px`;
    this.add.dom(l.nameX, l.nameY, input);
    const refresh = () =>
      start.setAlpha(gender && validName(input.value) ? 1 : 0.4);
    input.addEventListener('input', refresh);
    (['boy', 'girl'] as const).forEach((g, i) => {
      const x = i ? l.girlX : l.boyX;
      this.add
        .sprite(
          x,
          l.babyY + l.babyOffsetY,
          `char_baby_${g}_newborn_idle_normal`,
        )
        .setScale(0.5)
        .setInteractive()
        .on('pointerdown', () => {
          gender = g;
          outlines.forEach((outline, n) =>
            outline.setStrokeStyle(
              n === i ? 4 : 2,
              n === i ? 0xf18c7e : 0x6a5149,
            ),
          );
          refresh();
        });
      this.add
        .text(x, l.babyY + l.labelOffsetY, t(g), { color: '#392a37' })
        .setOrigin(0.5);
    });
    start.setInteractive().on('pointerdown', () => {
      if (!gender || !validName(input.value)) return;
      if (
        save(localStorage, newGame(gender, input.value, Date.now()), Date.now())
      )
        this.scene.start('Hud');
    });
  }
}
export class GameOver extends Phaser.Scene {
  constructor() {
    super('GameOver');
  }
  create(data: { records: Records }): void {
    const l = LAYOUT.gameOver;
    this.cameras.main.setBackgroundColor('#fff4e0');
    this.add
      .text(l.x, l.titleY, t('gameOverTitle'), {
        color: '#392a37',
        fontSize: '28px',
      })
      .setOrigin(0.5);
    this.add
      .text(l.x, l.textY, t('gameOverText'), {
        color: '#392a37',
        wordWrap: { width: l.textWidth },
        align: 'center',
      })
      .setOrigin(0.5);
    this.add
      .text(
        l.x,
        l.recordsY,
        `${t('bestLevel')}: ${data.records.bestLevel}\n${t('longestDays')}: ${data.records.longestDays}`,
        { color: '#392a37', align: 'center' },
      )
      .setOrigin(0.5);
    this.add
      .text(l.x, l.restartY, t('restart'), style)
      .setOrigin(0.5)
      .setInteractive()
      .on('pointerdown', () => this.scene.start('CreateBaby'));
  }
}
