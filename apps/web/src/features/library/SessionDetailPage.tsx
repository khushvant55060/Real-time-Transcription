import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import {
  deleteSession,
  downloadExport,
  editSegment,
  getProduct,
  getSession,
  revertSegment,
  updateSession,
  type ExportChoice,
  type ProductState,
} from '../../lib/api';
import { ApiError } from '../../lib/problem';
import type { Segment, SessionDetail } from '../../lib/types';
import { ListenBar } from '../../components/ListenBar';
import { useAuth } from '../../lib/auth';
import { sourceLabel, spokenLabel, statusLabel } from './format';

/** Title, notes, tags, pin, archive, and the saved phrases. */
export function SessionDetailPage() {
  const { sessionId = '' } = useParams();
  const navigate = useNavigate();
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [title, setTitle] = useState('');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, setPending] = useState(false);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [showOriginal, setShowOriginal] = useState(false);
  const [phraseSaved, setPhraseSaved] = useState(false);
  const [exportChoice, setExportChoice] = useState<ExportChoice>({
    format: 'txt',
    version: 'edited',
    timestamps: false,
  });
  const [exporting, setExporting] = useState(false);
  const [product, setProduct] = useState<ProductState | null>(null);
  const auth = useAuth();
  const savedSettings = auth.state.status === 'authenticated' ? auth.state.user.settings : {};
  const defaultVoice = typeof savedSettings.voice === 'string' ? savedSettings.voice : 'marin';
  const defaultSpeed = typeof savedSettings.speed === 'number' ? savedSettings.speed : 1;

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
  }, []);

  useEffect(() => {
    let active = true;
    getSession(sessionId)
      .then((loaded) => {
        if (!active) return;
        apply(loaded);
      })
      .catch((caught: unknown) => {
        if (!active) return;
        setError(caught instanceof ApiError ? caught.message : 'Could not open this session.');
      });
    return () => {
      active = false;
    };
  }, [sessionId]);

  function apply(loaded: SessionDetail) {
    setSession(loaded);
    setTitle(loaded.title);
    setNotes(loaded.notes ?? '');
    setSegments(loaded.segments);
  }

  async function downloadTranscript() {
    if (!session) return;
    setExporting(true);
    setError(null);
    try {
      await downloadExport(session.id, exportChoice);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not download this transcript.');
    } finally {
      setExporting(false);
    }
  }

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    if (!session) return;
    setPending(true);
    setSaved(false);
    setError(null);
    try {
      const updated = await updateSession(session.id, {
        version: session.version,
        title: title.trim() || 'Untitled',
        notes,
        languageMode: session.languageMode,
        tags: session.tags,
        isPinned: session.isPinned,
        archived: session.archivedAt !== null,
      });
      apply(updated);
      setSaved(true);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) {
        const latest = await getSession(session.id);
        apply(latest);
        setError('This session changed somewhere else. Reloaded the latest version.');
      } else {
        setError(caught instanceof ApiError ? caught.message : 'Could not save.');
      }
    } finally {
      setPending(false);
    }
  }

  async function handleDelete() {
    if (!session) return;
    if (!window.confirm('Delete this session? You can undo it from the library.')) return;
    try {
      await deleteSession(session.id, session.version);
      navigate('/library', { state: { deletedId: session.id } });
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not delete the session.');
    }
  }

  async function savePhrase(segment: Segment) {
    setError(null);
    setPhraseSaved(false);
    try {
      const updated = await editSegment(
        segment.id,
        segment.version,
        segment.editedText ?? segment.originalText,
      );
      setSegments((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setPhraseSaved(true);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) {
        const latest = await getSession(sessionId);
        apply(latest);
        setError('This phrase changed somewhere else. Reloaded the latest version.');
      } else {
        setError(caught instanceof ApiError ? caught.message : 'Could not save the phrase.');
      }
    }
  }

  async function undoPhrase(segment: Segment) {
    setError(null);
    try {
      const updated = await revertSegment(segment.id, segment.version);
      setSegments((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setPhraseSaved(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not revert the phrase.');
    }
  }

  if (!session && !error) {
    return <p className="px-6 py-16 text-muted">Loading session…</p>;
  }

  const needsAttention = session != null && session.status !== 'completed';

  return (
    <main id="main" className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <Link to="/library" className="text-sm font-semibold text-teal">
        Library
      </Link>
      {error ? (
        <p className="mt-4 rounded-xl bg-danger-soft px-4 py-3 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
      {session ? (
        <>
          <form className="mt-4" onSubmit={handleSave}>
            <label className="sr-only" htmlFor="title">
              Title
            </label>
            <input
              id="title"
              className="w-full bg-transparent font-serif text-4xl font-normal tracking-tight outline-none"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-muted">
                {sourceLabel(session.source)}
                {session.languageMode !== 'auto' ? ` · ${spokenLabel(session.languageMode)}` : ''}
                {needsAttention ? ` · ${statusLabel(session.status)}` : ''}
                {saved ? ' · Saved' : ''}
              </p>
              <button
                className="rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                type="submit"
                disabled={pending}
              >
                {pending ? 'Saving…' : 'Save'}
              </button>
            </div>
            <p className="mt-1 text-xs text-muted">Save keeps the title and the note in Details.</p>
          </form>
          <section className="mt-8" aria-label="Words">
            {segments.length > 0 ? (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showOriginal}
                  onChange={(event) => setShowOriginal(event.target.checked)}
                />
                Show the first wording
              </label>
            ) : null}
            {phraseSaved ? (
              <p className="mt-2 text-sm text-muted" role="status">
                Saved
              </p>
            ) : null}
            {segments.length === 0 ? (
              <p className="text-muted">No words yet.</p>
            ) : (
              segments.map((segment) => (
                <article key={segment.id} className="mt-4">
                  {showOriginal ? (
                    <p className="mt-1 text-lg leading-relaxed text-muted">{segment.originalText}</p>
                  ) : (
                    <textarea
                      className="mt-1 w-full resize-none bg-transparent text-lg leading-relaxed outline-none"
                      rows={Math.max(2, Math.ceil((segment.editedText ?? segment.originalText).length / 48))}
                      value={segment.editedText ?? segment.originalText}
                      onChange={(event) =>
                        setSegments((current) =>
                          current.map((item) =>
                            item.id === segment.id
                              ? { ...item, editedText: event.target.value }
                              : item,
                          ),
                        )
                      }
                    />
                  )}
                  {showOriginal ? null : (
                    <div className="flex gap-3 text-sm">
                      <button
                        className="font-semibold text-teal"
                        type="button"
                        onClick={() => void savePhrase(segment)}
                      >
                        Save words
                      </button>
                      <button
                        className="font-semibold text-muted"
                        type="button"
                        onClick={() => void undoPhrase(segment)}
                      >
                        Use original
                      </button>
                    </div>
                  )}
                </article>
              ))
            )}
          </section>
          <details className="mt-10 rounded-2xl border border-line bg-card px-4 py-3">
            <summary className="cursor-pointer text-sm font-semibold">Details</summary>
            <label className="mt-4 block text-sm font-medium" htmlFor="notes">
              Note
              <textarea
                id="notes"
                className="mt-1 min-h-24 w-full rounded-xl border border-line-strong bg-paper px-3 py-2 font-normal"
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
              />
            </label>
            <p className="mt-1 text-xs text-muted">
              A private comment. Listen does not read it. Use Save at the top.
            </p>
            <section className="mt-6" aria-label="Download">
              <h2 className="text-sm font-semibold">Download</h2>
              <p className="mt-1 text-xs text-muted">A text or PDF file of these words.</p>
              <div className="mt-2 flex flex-wrap items-center gap-3 text-sm">
                <label>
                  Format
                  <select
                    className="ml-2 rounded-lg border border-line-strong bg-card px-2 py-1"
                    value={exportChoice.format}
                    onChange={(event) =>
                      setExportChoice({
                        ...exportChoice,
                        format: event.target.value === 'pdf' ? 'pdf' : 'txt',
                      })
                    }
                  >
                    <option value="txt">TXT</option>
                    <option value="pdf">PDF</option>
                  </select>
                </label>
                <label>
                  Wording
                  <select
                    className="ml-2 rounded-lg border border-line-strong bg-card px-2 py-1"
                    value={exportChoice.version}
                    onChange={(event) =>
                      setExportChoice({
                        ...exportChoice,
                        version: event.target.value === 'original' ? 'original' : 'edited',
                      })
                    }
                  >
                    <option value="edited">Edited</option>
                    <option value="original">Original</option>
                  </select>
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={exportChoice.timestamps}
                    onChange={(event) =>
                      setExportChoice({ ...exportChoice, timestamps: event.target.checked })
                    }
                  />
                  Timestamps
                </label>
                <button
                  className="rounded-full border border-line-strong px-4 py-2 font-semibold disabled:opacity-60"
                  type="button"
                  disabled={exporting}
                  onClick={() => void downloadTranscript()}
                >
                  {exporting ? 'Preparing…' : 'Download'}
                </button>
              </div>
            </section>
            <div className="mt-6 border-t border-line pt-4">
              <button
                className="rounded-full bg-danger px-4 py-2 text-sm font-semibold text-white"
                type="button"
                onClick={handleDelete}
              >
                Delete
              </button>
              <p className="mt-2 text-xs text-muted">
                Removes this session. You can undo it from the library.
              </p>
            </div>
          </details>
          <div className="sticky bottom-0 z-10 -mx-4 mt-8 border-t border-line bg-bg px-4 py-3 sm:-mx-6 sm:px-6">
            <ListenBar
              sessionId={session.id}
              defaultVoice={defaultVoice}
              defaultSpeed={defaultSpeed}
              attached
              pausedMessage={
                product && !product.readAloudEnabled
                  ? 'Read-aloud is paused. Saved text stays.'
                  : null
              }
            />
          </div>
        </>
      ) : null}
    </main>
  );
}
