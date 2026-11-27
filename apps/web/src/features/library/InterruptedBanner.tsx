import type { SessionSummary } from '../../lib/types';

/** Banner for sessions whose recording stopped before they were finished. */
export function InterruptedBanner({
  sessions,
  onResume,
  onFinish,
}: {
  sessions: SessionSummary[];
  onResume: (session: SessionSummary) => void;
  onFinish: (session: SessionSummary) => void;
}) {
  if (sessions.length === 0) return null;
  const newest = sessions[0];
  const count =
    sessions.length === 1 ? 'Recording interrupted' : `${sessions.length} recordings interrupted`;
  return (
    <div
      className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-amber-soft px-4 py-3 text-amber"
      role="status"
    >
      <span>
        <strong className="font-semibold">{count}</strong>
        <span className="ml-2 font-normal">{newest.title}</span>
      </span>
      <span className="flex gap-2">
        <button
          className="rounded-full bg-card px-3 py-1.5 text-sm font-semibold text-ink"
          type="button"
          onClick={() => onResume(newest)}
        >
          Resume
        </button>
        <button
          className="rounded-full bg-card px-3 py-1.5 text-sm font-semibold text-ink"
          type="button"
          onClick={() => onFinish(newest)}
        >
          Finish
        </button>
      </span>
    </div>
  );
}
