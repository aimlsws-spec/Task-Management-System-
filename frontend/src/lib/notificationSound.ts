/**
 * Polite, warm Web Audio notification chime.
 * Uses soft sine tones through a gentle low-pass filter so alerts stay
 * calm and unobtrusive in quiet work environments.
 */

const STORAGE_KEY = "tms_notification_sound";

let sharedCtx: AudioContext | null = null;
let unlocked = false;
let lastPlayedAt = 0;

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  if (!sharedCtx) {
    sharedCtx = new Ctor();
  }
  return sharedCtx;
}

export function isNotificationSoundEnabled(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) !== "off";
  } catch {
    return true;
  }
}

export function setNotificationSoundEnabled(enabled: boolean): void {
  try {
    localStorage.setItem(STORAGE_KEY, enabled ? "on" : "off");
    window.dispatchEvent(new CustomEvent("tms:sound-pref", { detail: enabled }));
  } catch {
    // ignore storage quota / privacy mode errors
  }
}

/** Unlock AudioContext on first user gesture so background notification chimes work reliably. */
export function registerSoundUnlock(): () => void {
  if (typeof window === "undefined") return () => {};
  const unlock = () => {
    const ctx = getAudioContext();
    if (!ctx) return;
    if (ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }
    unlocked = true;
  };
  window.addEventListener("pointerdown", unlock, { passive: true });
  window.addEventListener("keydown", unlock, { passive: true });
  return () => {
    window.removeEventListener("pointerdown", unlock);
    window.removeEventListener("keydown", unlock);
  };
}

/**
 * Play a soft two-note warm chime (C5 -> G5 with gentle harmonic shimmer).
 * Pass `{ force: true }` when the user clicks "Test sound" explicitly.
 */
export function playNotificationChime(opts?: { force?: boolean }): void {
  const force = Boolean(opts?.force);
  if (!force && !isNotificationSoundEnabled()) return;

  const nowMs = Date.now();
  if (!force && nowMs - lastPlayedAt < 2500) return;

  const ctx = getAudioContext();
  if (!ctx) return;
  if (ctx.state === "suspended") {
    if (!unlocked && !force) return;
    ctx.resume().catch(() => {});
  }

  lastPlayedAt = nowMs;

  try {
    const now = ctx.currentTime + 0.01;

    // Gentle low-pass warmth filter so tones never sound tinny or harsh
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(1900, now);
    filter.Q.setValueAtTime(0.6, now);

    const master = ctx.createGain();
    master.gain.setValueAtTime(0.85, now);
    filter.connect(master);
    master.connect(ctx.destination);

    const scheduleNote = (freq: number, startOffset: number, peakGain: number, duration: number) => {
      const t0 = now + startOffset;
      const osc = ctx.createOscillator();
      const shimmer = ctx.createOscillator();
      const env = ctx.createGain();
      const shimmerEnv = ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, t0);

      // Soft octave harmonic shimmer at ~14% amplitude for glass-chime clarity
      shimmer.type = "sine";
      shimmer.frequency.setValueAtTime(freq * 2, t0);

      env.gain.setValueAtTime(0.0001, t0);
      env.gain.linearRampToValueAtTime(peakGain, t0 + 0.018);
      env.gain.exponentialRampToValueAtTime(0.0001, t0 + duration);

      shimmerEnv.gain.setValueAtTime(0.0001, t0);
      shimmerEnv.gain.linearRampToValueAtTime(peakGain * 0.14, t0 + 0.014);
      shimmerEnv.gain.exponentialRampToValueAtTime(0.0001, t0 + duration * 0.65);

      osc.connect(env);
      shimmer.connect(shimmerEnv);
      env.connect(filter);
      shimmerEnv.connect(filter);

      osc.start(t0);
      shimmer.start(t0);
      osc.stop(t0 + duration + 0.03);
      shimmer.stop(t0 + duration + 0.03);
    };

    // Warm consonant fifth: C5 (523.25 Hz) -> G5 (783.99 Hz)
    scheduleNote(523.25, 0.0, 0.065, 0.36);
    scheduleNote(783.99, 0.11, 0.075, 0.52);
  } catch {
    // Ignore audio errors on restricted devices
  }
}
