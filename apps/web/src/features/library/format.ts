const MINUTE_MS = 60_000;

/** Human label for how the words got into the library. */
export function sourceLabel(source: string): string {
  if (source === 'pasted') return 'Pasted';
  return 'Spoken';
}

/** Clock time for a history row. */
export function formatClock(iso: string): string {
  return new Date(iso).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
}

/** A short length for the account page. */
export function formatSpeechMinutes(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return '0 min';
  if (seconds < 60) return `${Math.max(1, Math.round(seconds))} sec`;
  const minutes = seconds / 60;
  if (minutes < 10) return `${minutes.toFixed(1)} min`;
  return `${Math.round(minutes)} min`;
}

/** Format a stored duration the way the library cards show it. */
export function formatDuration(durationMs: number | null): string {
  if (durationMs == null) return '—';
  if (durationMs < 30_000) return '< 1 min';
  const minutes = Math.round(durationMs / MINUTE_MS);
  return `${minutes} min`;
}

/** Today, Yesterday, or a short date. */
export function formatWhen(iso: string, now = new Date()): string {
  const date = new Date(iso);
  const start = new Date(now);
  start.setHours(0, 0, 0, 0);
  const day = new Date(date);
  day.setHours(0, 0, 0, 0);
  const diff = Math.round((start.getTime() - day.getTime()) / 86_400_000);
  if (diff === 0) return 'Today';
  if (diff === 1) return 'Yesterday';
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

/** Choices shown before a recording. "Both" is stored as hinglish. */
export const SPEAK_CHOICES = [
  { value: 'hi', label: 'Hindi' },
  { value: 'en', label: 'English' },
  { value: 'hinglish', label: 'Both' },
] as const;

/** The language a new recording should start with. */
export function recordingLanguage(mode: unknown): string {
  if (mode === 'hi' || mode === 'en' || mode === 'hinglish') return mode;
  return 'hinglish';
}

/** Library and session label. Auto is a pasted note, not a spoken language. */
export function spokenLabel(mode: string): string {
  if (mode === 'hi') return 'Hindi';
  if (mode === 'en') return 'English';
  if (mode === 'hinglish') return 'Hindi and English';
  if (mode === 'auto') return 'Text';
  return languageLabel(mode);
}

/** Human label for a language mode. */
export function languageLabel(mode: string): string {
  if (mode === 'hi') return 'Hindi';
  if (mode === 'en') return 'English';
  if (mode === 'hinglish') return 'Hinglish';
  if (mode === 'auto') return 'Auto';
  if (mode === 'devanagari') return 'Devanagari';
  if (mode === 'latin') return 'Latin';
  if (mode === 'mixed') return 'Mixed';
  return mode;
}

/** Human label for a session status. */
export function statusLabel(status: string): string {
  if (!status) return status;
  return status.charAt(0).toUpperCase() + status.slice(1);
}
