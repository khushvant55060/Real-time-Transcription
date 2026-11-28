import { describe, expect, it } from 'vitest';

import { formatDuration, formatWhen, languageLabel, recordingLanguage, sourceLabel, spokenLabel, statusLabel } from './format';

describe('library formatting', () => {
  it('shows short durations as under a minute', () => {
    expect(formatDuration(null)).toBe('—');
    expect(formatDuration(0)).toBe('< 1 min');
    expect(formatDuration(18 * 60_000)).toBe('18 min');
  });

  it('labels today and yesterday from the clock we pass in', () => {
    const now = new Date(2026, 10, 27, 15, 0, 0);
    expect(formatWhen(new Date(2026, 10, 27, 9, 0, 0).toISOString(), now)).toBe('Today');
    expect(formatWhen(new Date(2026, 10, 26, 9, 0, 0).toISOString(), now)).toBe('Yesterday');
  });

  it('names the language modes and statuses', () => {
    expect(languageLabel('hinglish')).toBe('Hinglish');
    expect(spokenLabel('auto')).toBe('Text');
    expect(spokenLabel('hinglish')).toBe('Hindi and English');
    expect(recordingLanguage('auto')).toBe('hinglish');
    expect(recordingLanguage('en')).toBe('en');
    expect(statusLabel('interrupted')).toBe('Interrupted');
    expect(sourceLabel('pasted')).toBe('Pasted');
    expect(sourceLabel('recording')).toBe('Spoken');
  });
});
