import type { IParameterProvider } from '@framework/motion/iparameterprovider';

/**
 * Receives normalized TTS amplitude from the parent application.
 *
 * Message transport and origin validation are handled separately.
 */
export class TtsLipSyncParameterProvider implements IParameterProvider {
  private amplitude = 0;
  private lastUpdateAt = 0;
  private active = false;

  private readonly timeoutMs = 250;

  public setAmplitude(value: number): void {
    if (!Number.isFinite(value)) {
      return;
    }

    this.amplitude = Math.max(0, Math.min(1, value));
    this.lastUpdateAt = performance.now();
    this.active = true;
  }

  public stop(): void {
    this.amplitude = 0;
    this.active = false;
    this.lastUpdateAt = 0;
  }

  public update(_deltaTimeSeconds: number): boolean {
    if (!this.active) {
      return false;
    }

    if (performance.now() - this.lastUpdateAt > this.timeoutMs) {
      this.stop();
      return false;
    }

    return true;
  }

  public getParameter(): number {
    return this.amplitude;
  }

  public isActive(): boolean {
    return this.active;
  }
}