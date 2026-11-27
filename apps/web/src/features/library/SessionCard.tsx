import { Link } from 'react-router-dom';

import type { SessionSummary } from '../../lib/types';
import { formatDuration, formatWhen, spokenLabel, statusLabel } from './format';

/** One library row: title, status, duration, language, and a snippet. */
export function SessionCard({ session }: { session: SessionSummary }) {
  return (
    <Link
      to={`/library/${session.id}`}
      className="block rounded-2xl border border-line bg-card px-4 py-3 no-underline hover:border-teal"
    >
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-base font-semibold text-ink">{session.title}</h2>
        {session.status !== 'completed' ? (
          <span className="text-sm text-muted">{statusLabel(session.status)}</span>
        ) : null}
      </div>
      <p className="mt-1 text-sm text-muted">
        {spokenLabel(session.languageMode)}
        {session.durationMs != null ? ` · ${formatDuration(session.durationMs)}` : ''} ·{' '}
        {formatWhen(session.createdAt)}
      </p>
      {session.snippet ? <p className="mt-2 text-sm text-ink">{session.snippet}</p> : null}
    </Link>
  );
}
