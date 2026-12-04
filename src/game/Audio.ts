import { audioConfig, type Effect, type Music } from '../config/audio';
import type { Settings } from '../config/settings';

type Clip = Effect | Music;
type Loop = { clip: Clip; source?: AudioBufferSourceNode; cancelled?: boolean };

export class GameAudio {
  private context?: AudioContext;
  private master?: GainNode;
  private effects?: GainNode;
  private music?: GainNode;
  private ready?: Promise<void>;
  private readonly buffers = new Map<Clip, Promise<AudioBuffer | undefined>>();
  private readonly playingEffects = new Set<AudioBufferSourceNode>();
  private musicLoop?: Loop;
  private showerLoop?: Loop;
  private scene: Music | null = null;
  private shower = false;
  private suspended = false;
  private effectGeneration = 0;
  private scrubAt = -Infinity;

  constructor(private settings: Settings) {
    document.addEventListener('pointerdown', this.unlock, true);
    document.addEventListener('pointerup', this.unlock, true);
    document.addEventListener('keydown', this.unlock, true);
    document.addEventListener('click', this.buttonSound, true);
    document.addEventListener('visibilitychange', this.sync);
    window.addEventListener('pagehide', () => {
      this.suspended = true;
      this.sync();
    });
    window.addEventListener('pageshow', () => {
      this.suspended = false;
      this.sync();
    });
  }

  private get audible() {
    return !document.hidden && !this.suspended;
  }

  private unlock = (event: Event) => {
    if (!event.isTrusted || !this.audible || !window.AudioContext) return;
    if (!this.context) {
      try {
        const context = new AudioContext();
        this.master = context.createGain();
        this.effects = context.createGain();
        this.music = context.createGain();
        this.effects.connect(this.master);
        this.music.connect(this.master);
        this.master.connect(context.destination);
        this.context = context;
      } catch {
        return;
      }
    }
    const context = this.context;
    if (context.state === 'running') {
      this.ready ??= Promise.resolve();
      this.sync();
      return;
    }
    this.ready = context.resume().then(this.sync, () => {});
  };

  private buttonSound = (event: MouseEvent) => {
    if (!event.isTrusted) return;
    this.unlock(event);
    if (
      event.target instanceof Element &&
      event.target.closest('button:enabled')
    )
      this.play('ui');
  };

  private buffer(clip: Clip, context: AudioContext) {
    let pending = this.buffers.get(clip);
    if (!pending) {
      pending = (async () => {
        for (const format of audioConfig.formats) {
          try {
            const url =
              import.meta.env.BASE_URL +
              audioConfig.basePath +
              clip +
              '.' +
              format;
            const response = await fetch(url);
            if (response.ok)
              return await context.decodeAudioData(
                await response.arrayBuffer(),
              );
          } catch {
            // Older browsers may only decode the AAC fallback.
          }
        }
        return undefined;
      })();
      this.buffers.set(clip, pending);
    }
    return pending;
  }

  private async source(clip: Clip) {
    const context = this.context!;
    await this.ready;
    if (context.state !== 'running' || !this.audible) return;
    const buffer = await this.buffer(clip, context);
    if (!buffer) return;
    const source = context.createBufferSource();
    source.buffer = buffer;
    return source;
  }

  play(clip: Effect) {
    if (!this.context || !this.audible || !this.settings.effects) return;
    const generation = this.effectGeneration;
    void this.source(clip).then((source) => {
      if (!source || generation !== this.effectGeneration) return;
      this.playingEffects.add(source);
      source.connect(this.effects!);
      source.onended = () => {
        this.playingEffects.delete(source);
        source.disconnect();
      };
      source.start();
    });
  }

  scrub(at: number, sound: 'scrub' | 'wipe') {
    if (at - this.scrubAt < audioConfig.scrubIntervalMs) return;
    this.scrubAt = at;
    this.play(sound);
  }

  setShower(held: boolean) {
    if (this.shower === held) return;
    this.shower = held;
    this.sync();
  }

  setScene(scene: Music | null) {
    if (this.scene === scene) return;
    this.scene = scene;
    this.sync();
  }

  setSettings(settings: Settings) {
    this.settings = settings;
    this.sync();
  }

  private sync = () => {
    if (!this.context) return;
    const audible = this.audible;
    this.master!.gain.value = audible ? 1 : 0;
    this.effects!.gain.value = this.settings.effects
      ? audioConfig.effectsVolume
      : 0;
    this.music!.gain.value = this.settings.music ? audioConfig.musicVolume : 0;
    if (!audible || !this.settings.effects) {
      this.effectGeneration++;
      for (const source of this.playingEffects) source.stop();
      this.playingEffects.clear();
    }
    const unlocked = this.context.state === 'running' && audible;
    this.musicLoop = this.updateLoop(
      this.musicLoop,
      unlocked && this.settings.music ? this.scene : null,
      this.music!,
    );
    this.showerLoop = this.updateLoop(
      this.showerLoop,
      unlocked && this.settings.effects && this.shower ? 'shower' : null,
      this.effects!,
    );
  };

  private updateLoop(
    current: Loop | undefined,
    clip: Clip | null,
    output: GainNode,
  ) {
    if (current?.clip === clip) return current;
    if (current) {
      current.source?.stop();
      current.cancelled = true;
    }
    if (!clip) return;
    const next: Loop = { clip };
    void this.source(clip).then((source) => {
      if (!source || next.cancelled) return;
      next.source = source;
      source.loop = true;
      source.connect(output);
      source.onended = () => source.disconnect();
      source.start();
    });
    return next;
  }
}
