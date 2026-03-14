/**
 * Audio alert system for trading events.
 * Uses the Web Audio API to generate tones — no external audio files needed.
 */

let audioContext: AudioContext | null = null;

function getAudioContext(): AudioContext {
  if (!audioContext) {
    audioContext = new AudioContext();
  }
  return audioContext;
}

/** Play a tone with specified frequency, duration, and type */
function playTone(
  frequency: number,
  durationMs: number,
  type: OscillatorType = "sine",
  volume: number = 0.3,
): void {
  try {
    const ctx = getAudioContext();
    const oscillator = ctx.createOscillator();
    const gainNode = ctx.createGain();

    oscillator.type = type;
    oscillator.frequency.setValueAtTime(frequency, ctx.currentTime);

    gainNode.gain.setValueAtTime(volume, ctx.currentTime);
    gainNode.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + durationMs / 1000);

    oscillator.connect(gainNode);
    gainNode.connect(ctx.destination);

    oscillator.start(ctx.currentTime);
    oscillator.stop(ctx.currentTime + durationMs / 1000);
  } catch {
    // Audio may not be available in all environments
  }
}

/** Play a sequence of tones */
function playSequence(
  notes: Array<{ freq: number; duration: number; delay: number }>,
  type: OscillatorType = "sine",
  volume: number = 0.3,
): void {
  try {
    const ctx = getAudioContext();
    notes.forEach(({ freq, duration, delay }) => {
      const oscillator = ctx.createOscillator();
      const gainNode = ctx.createGain();

      oscillator.type = type;
      oscillator.frequency.setValueAtTime(freq, ctx.currentTime + delay / 1000);

      gainNode.gain.setValueAtTime(0, ctx.currentTime);
      gainNode.gain.linearRampToValueAtTime(volume, ctx.currentTime + delay / 1000 + 0.01);
      gainNode.gain.exponentialRampToValueAtTime(
        0.001,
        ctx.currentTime + delay / 1000 + duration / 1000,
      );

      oscillator.connect(gainNode);
      gainNode.connect(ctx.destination);

      oscillator.start(ctx.currentTime + delay / 1000);
      oscillator.stop(ctx.currentTime + delay / 1000 + duration / 1000);
    });
  } catch {
    // Audio may not be available
  }
}

// ─── Trading Sound Effects ──────────────────────────────────────────────────

/** Order placed successfully — short ascending chime */
export function playOrderPlaced(): void {
  playSequence([
    { freq: 880, duration: 100, delay: 0 },
    { freq: 1100, duration: 100, delay: 100 },
  ], "sine", 0.2);
}

/** Order filled — satisfying double beep */
export function playOrderFilled(): void {
  playSequence([
    { freq: 1047, duration: 120, delay: 0 },
    { freq: 1319, duration: 150, delay: 150 },
  ], "sine", 0.25);
}

/** Order rejected — low warning tone */
export function playOrderRejected(): void {
  playSequence([
    { freq: 330, duration: 200, delay: 0 },
    { freq: 262, duration: 300, delay: 200 },
  ], "square", 0.15);
}

/** Stop loss hit — urgent descending alert */
export function playStopLossHit(): void {
  playSequence([
    { freq: 880, duration: 150, delay: 0 },
    { freq: 660, duration: 150, delay: 150 },
    { freq: 440, duration: 200, delay: 300 },
  ], "sawtooth", 0.2);
}

/** Target hit — pleasant ascending ding */
export function playTargetHit(): void {
  playSequence([
    { freq: 523, duration: 100, delay: 0 },
    { freq: 659, duration: 100, delay: 100 },
    { freq: 784, duration: 150, delay: 200 },
  ], "sine", 0.2);
}

/** Daily loss limit breached — alarm tone */
export function playLossLimitAlert(): void {
  playSequence([
    { freq: 440, duration: 200, delay: 0 },
    { freq: 440, duration: 200, delay: 300 },
    { freq: 440, duration: 200, delay: 600 },
  ], "square", 0.3);
}

/** Trading enabled/disabled toggle — subtle click */
export function playToggle(enabled: boolean): void {
  playTone(enabled ? 1047 : 523, 80, "sine", 0.15);
}

/** Generic notification */
export function playNotification(): void {
  playTone(880, 150, "sine", 0.15);
}

/** Connection established */
export function playConnected(): void {
  playSequence([
    { freq: 440, duration: 100, delay: 0 },
    { freq: 554, duration: 100, delay: 100 },
    { freq: 659, duration: 120, delay: 200 },
  ], "sine", 0.1);
}

/** Connection lost */
export function playDisconnected(): void {
  playSequence([
    { freq: 659, duration: 100, delay: 0 },
    { freq: 554, duration: 100, delay: 100 },
    { freq: 440, duration: 150, delay: 200 },
  ], "sine", 0.15);
}
