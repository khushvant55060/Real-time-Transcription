import { Link } from 'react-router-dom';

import type { SessionSummary } from '../../lib/types';
import { formatClock, formatDuration, formatWhen, sourceLabel, spokenLabel, statusLabel } from './format';

/** One history row: when, how long, the language, and whether it was spoken or pasted. */
export function SessionCard({ session }: { session: SessionSummary }) {
  const language = session.languageMode === 'auto' ? null : spokenLabel(session.languageMode);
  return (
    <Link
      to={`/library/${session.id}`}
      className="block rounded-2xl border border-line bg-card px-4 py-3 no-underline hover:border-teal"
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-base font-semibold text-ink">{session.title}</h2>
        <span className="shrink-0 rounded-full bg-paper px-2 py-0.5 text-xs font-semibold text-muted">
          {sourceLabel(session.source)}
        </span>
      </div>
      <p className="mt-1 text-sm text-muted">
        {formatWhen(session.createdAt)} · {formatClock(session.createdAt)} ·{' '}
        {formatDuration(session.durationMs)}
        {language ? ` · ${language}` : ''}
        {session.status !== 'completed' ? ` · ${statusLabel(session.status)}` : ''}
      </p>
      {session.snippet ? <p className="mt-2 line-clamp-2 text-sm text-ink">{session.snippet}</p> : null}
    </Link>
  );
}
