import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { AppHeader } from '../../components/AppHeader';
import {
  createRecordingSession,
  createTextSession,
  finishSession,
  getProduct,
  listSessions,
  resumeSession,
  restoreSession,
  type ProductState,
} from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { ApiError } from '../../lib/problem';
import type { SessionDraft, SessionQuery, SessionSummary } from '../../lib/types';
import { recordingLanguage, formatWhen } from './format';
import { InterruptedBanner } from './InterruptedBanner';
import { PasteWordsDialog } from './NewSessionDialog';
import { SessionCard } from './SessionCard';

const CHIPS = [
  { id: 'all', label: 'All' },
  { id: 'spoken', label: 'Spoken' },
  { id: 'pasted', label: 'Pasted' },
  { id: 'hi', label: 'Hindi' },
  { id: 'en', label: 'English' },
  { id: 'hinglish', label: 'Both' },
  { id: 'interrupted', label: 'Interrupted' },
] as const;

type Chip = (typeof CHIPS)[number]['id'];

function queryFor(chip: Chip, q: string, cursor?: string): SessionQuery {
  const query: SessionQuery = { limit: 20, cursor, archived: 'include' };
  if (q) query.q = q;
  if (chip === 'hi' || chip === 'en' || chip === 'hinglish') query.language = chip;
  if (chip === 'spoken') query.source = 'recording';
  if (chip === 'pasted') query.source = 'pasted';
  if (chip === 'interrupted') query.status = 'interrupted';
  return query;
}

/** Search, filters, session rows, and the interrupted-session banner. */
export function LibraryPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const auth = useAuth();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [chip, setChip] = useState<Chip>('all');
  const [items, setItems] = useState<SessionSummary[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [interrupted, setInterrupted] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [deletedId, setDeletedId] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [product, setProduct] = useState<ProductState | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(search.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    let active = true;
    getProduct()
      .then((value) => {
        if (active) setProduct(value);
      })
      .catch(() => {
        if (active) setProduct(null);
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  useEffect(() => {
    const id = (location.state as { deletedId?: string } | null)?.deletedId;
    if (!id) return;
    setDeletedId(id);
    navigate('/library', { replace: true });
  }, [location.state, navigate]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      listSessions(queryFor(chip, query)),
      listSessions({ status: 'interrupted', limit: 5 }),
    ])
      .then(([page, banner]) => {
        if (!active) return;
        setItems(page.items);
        setCursor(page.nextCursor);
        setInterrupted(banner.items);
      })
      .catch((caught: unknown) => {
        if (!active) return;
        setError(caught instanceof ApiError ? caught.message : 'Could not load the library.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [chip, query, reloadKey]);

  async function handleCreate(draft: SessionDraft) {
    setCreating(true);
    setCreateError(null);
    try {
      const created = await createTextSession(draft);
      setDialogOpen(false);
      navigate(`/library/${created.id}`);
    } catch (caught) {
      setCreateError(caught instanceof ApiError ? caught.message : 'Could not save the session.');
    } finally {
      setCreating(false);
    }
  }

  async function handleRecord() {
    setCreating(true);
    setError(null);
    try {
      const settings = auth.state.status === 'authenticated' ? auth.state.user.settings : {};
      const created = await createRecordingSession(recordingLanguage(settings.language_mode));
      navigate(`/record/${created.id}`);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not start a recording.');
    } finally {
      setCreating(false);
    }
  }

  async function handleResume(session: SessionSummary) {
    try {
      await resumeSession(session.id);
      navigate(`/record/${session.id}`);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not resume the session.');
    }
  }

  async function handleFinish(session: SessionSummary) {
    try {
      await finishSession(session.id);
      setNotice(null);
      setReloadKey((value) => value + 1);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not finish the session.');
    }
  }

  async function handleLoadMore() {
    if (!cursor) return;
    try {
      const page = await listSessions(queryFor(chip, query, cursor));
      setItems((current) => [...current, ...page.items]);
      setCursor(page.nextCursor);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load more sessions.');
    }
  }

  async function handleUndo() {
    if (!deletedId) return;
    try {
      await restoreSession(deletedId);
      setDeletedId(null);
      setReloadKey((value) => value + 1);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not restore the session.');
    }
  }

  const emptyLibrary = !loading && items.length === 0 && !query && chip === 'all';
  const recordingPaused = product != null && !product.transcriptionEnabled;
  const groups = groupHistory(items);

  return (
    <main id="main" className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <AppHeader section="Library">
        <button
          className="rounded-full border border-line-strong bg-card px-4 py-2 text-sm font-semibold"
          type="button"
          onClick={() => {
            setCreateError(null);
            setDialogOpen(true);
          }}
        >
          Paste words
        </button>
        <button
          className="rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-ink disabled:opacity-60"
          type="button"
          disabled={creating || recordingPaused}
          onClick={() => void handleRecord()}
        >
          Record
        </button>
      </AppHeader>
      <p className="mt-3 text-sm text-muted">
        {recordingPaused
          ? 'Recording is paused. You can still read what you saved, and paste words.'
          : 'Paste words saves them as written. They are not translated. Listen reads a saved session.'}
      </p>

      <label className="mt-6 block" htmlFor="library-search">
        <span className="sr-only">Search your words</span>
        <input
          id="library-search"
          className="w-full rounded-xl border border-line-strong bg-card px-3 py-2"
          placeholder="Search your words"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>

      <div className="mt-3 flex flex-wrap gap-2" role="toolbar" aria-label="Filters">
        {CHIPS.map((item) => (
          <button
            key={item.id}
            className={`rounded-full border px-3 py-1 text-sm font-semibold ${
              chip === item.id
                ? 'border-teal bg-teal-soft text-teal-ink'
                : 'border-line-strong bg-card text-ink'
            }`}
            type="button"
            aria-pressed={chip === item.id}
            onClick={() => setChip(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      <InterruptedBanner sessions={interrupted} onResume={handleResume} onFinish={handleFinish} />

      {notice ? (
        <p className="mt-4 rounded-xl bg-teal-soft px-4 py-3 text-sm text-teal-ink" role="status">
          {notice}
        </p>
      ) : null}
      {error ? (
        <p className="mt-4 rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
      {deletedId ? (
        <p
          className="mt-4 flex items-center justify-between rounded-xl bg-paper px-4 py-3 text-sm"
          role="status"
        >
          Session deleted.
          <button className="font-semibold text-teal" type="button" onClick={handleUndo}>
            Undo
          </button>
        </p>
      ) : null}

      {loading ? <p className="mt-8 text-muted">Loading sessions…</p> : null}
      {emptyLibrary ? (
        <div className="mt-10 rounded-2xl border border-dashed border-line-strong bg-paper px-6 py-10 text-center">
          <h2 className="font-serif text-3xl font-normal">Say a sentence.</h2>
          <p className="mt-2 text-muted">The words stay here. You can fix them and hear them again.</p>
          <button
            className="mt-5 rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            type="button"
            disabled={recordingPaused}
            onClick={() => void handleRecord()}
          >
            Record
          </button>
          <button
            className="mt-4 text-sm font-semibold text-teal"
            type="button"
            onClick={() => {
              setCreateError(null);
              setDialogOpen(true);
            }}
          >
            Already have the words? Paste them
          </button>
        </div>
      ) : null}
      {!loading && !emptyLibrary && items.length === 0 ? (
        <p className="mt-8 text-muted">No sessions match this search.</p>
      ) : null}
      <div className="mt-4 grid gap-6">
        {groups.map((group) => (
          <section key={group.label}>
            <h2 className="text-xs font-semibold tracking-wide text-muted uppercase">{group.label}</h2>
            <div className="mt-2 grid gap-3">
              {group.items.map((session) => (
                <SessionCard key={session.id} session={session} />
              ))}
            </div>
          </section>
        ))}
      </div>
      {cursor ? (
        <button
          className="mt-4 rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
          type="button"
          onClick={handleLoadMore}
        >
          Load more
        </button>
      ) : null}

      <PasteWordsDialog
        open={dialogOpen}
        pending={creating}
        error={createError}
        onClose={() => setDialogOpen(false)}
        onCreate={handleCreate}
      />
    </main>
  );
}

function groupHistory(items: SessionSummary[]): { label: string; items: SessionSummary[] }[] {
  const groups: { label: string; items: SessionSummary[] }[] = [];
  for (const item of items) {
    const label = formatWhen(item.createdAt);
    const last = groups[groups.length - 1];
    if (!last || last.label !== label) {
      groups.push({ label, items: [item] });
    } else {
      last.items.push(item);
    }
  }
  return groups;
}
