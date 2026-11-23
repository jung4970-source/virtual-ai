import { TtsLipSyncParameterProvider } from './TtsLipSyncParameterProvider';

export const TTS_LIPSYNC_MESSAGE_TYPE = 'VIRTUAL_AI_TTS_LIPSYNC';

export type TtsLipSyncMessage =
  | {
      type: typeof TTS_LIPSYNC_MESSAGE_TYPE;
      action: 'amplitude';
      value: number;
    }
  | {
      type: typeof TTS_LIPSYNC_MESSAGE_TYPE;
      action: 'stop';
    };

export class TtsLipSyncMessageBridge {
  private readonly allowedOrigins = new Set<string>([
    'http://127.0.0.1:5173'
  ]);

  private isAllowedOrigin(origin: string): boolean {
    return (
      origin === window.location.origin ||
      this.allowedOrigins.has(origin)
    );
  }

  private attached = false;

  constructor(
    private readonly getProviders: () => Array<TtsLipSyncParameterProvider>
  ) {}

  private readonly onMessage = (event: MessageEvent): void => {
    if (window.parent === window) {
      return;
    }

    if (event.source !== window.parent) {
      return;
    }

    if (!this.isAllowedOrigin(event.origin)) {
      return;
    }

    const data: unknown = event.data;

    if (
      typeof data !== 'object' ||
      data === null ||
      Array.isArray(data)
    ) {
      return;
    }

    const message = data as Record<string, unknown>;

    if (message.type !== TTS_LIPSYNC_MESSAGE_TYPE) {
      return;
    }

    const providers = this.getProviders();

    if (message.action === 'stop') {
      for (const provider of providers) {
        provider.stop();
      }

      return;
    }

    if (message.action !== 'amplitude') {
      return;
    }

    if (
      typeof message.value !== 'number' ||
      !Number.isFinite(message.value)
    ) {
      return;
    }

    const amplitude = Math.max(0, Math.min(1, message.value));

    for (const provider of providers) {
      provider.setAmplitude(amplitude);
    }
  };

  public attach(): void {
    if (this.attached) {
      return;
    }

    window.addEventListener('message', this.onMessage);
    this.attached = true;
  }

  public detach(): void {
    if (!this.attached) {
      return;
    }

    window.removeEventListener('message', this.onMessage);
    this.attached = false;

    for (const provider of this.getProviders()) {
      provider.stop();
    }
  }
}