import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { SessionSummary } from '../../lib/types';
import { InterruptedBanner } from './InterruptedBanner';

const session: SessionSummary = {
  id: '1',
  title: 'Thursday lecture',
  status: 'interrupted',
  languageMode: 'hinglish',
  source: 'recording',
  durationMs: null,
  isPinned: false,
  archivedAt: null,
  tags: [],
  snippet: null,
  version: 1,
  createdAt: '2026-11-27T00:00:00Z',
};

describe('InterruptedBanner', () => {
  it('offers resume and finish for the newest interrupted session', () => {
    const onResume = vi.fn();
    const onFinish = vi.fn();
    render(<InterruptedBanner sessions={[session]} onResume={onResume} onFinish={onFinish} />);
    expect(screen.getByRole('status').textContent).toContain('Recording interrupted');
    fireEvent.click(screen.getByRole('button', { name: 'Resume' }));
    expect(onResume).toHaveBeenCalledWith(session);
    fireEvent.click(screen.getByRole('button', { name: 'Finish' }));
    expect(onFinish).toHaveBeenCalledWith(session);
  });
});
