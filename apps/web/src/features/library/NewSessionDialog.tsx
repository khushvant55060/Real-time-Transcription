import { useEffect, useId, useRef, useState, type FormEvent } from 'react';

import type { SessionDraft } from '../../lib/types';

/** Save words the user already has. This does not record or translate. */
export function PasteWordsDialog({
  open,
  pending,
  error,
  onClose,
  onCreate,
}: {
  open: boolean;
  pending: boolean;
  error: string | null;
  onClose: () => void;
  onCreate: (draft: SessionDraft) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    onCreate({
      title,
      languageMode: 'auto',
      notes: '',
      body,
      tags: [],
    });
  }

  return (
    <dialog
      ref={ref}
      className="w-[min(32rem,calc(100%-2rem))]"
      aria-labelledby={titleId}
      onClose={onClose}
    >
      <form className="p-5" onSubmit={handleSubmit}>
        <h2 id={titleId} className="font-serif text-2xl font-normal">
          Paste words
        </h2>
        <p className="mt-1 text-sm text-muted">
          For words you already have. They are saved as written. Listen reads them and does not
          translate.
        </p>
        {error ? (
          <p className="mt-3 rounded-xl bg-danger-soft px-3 py-2 text-sm text-danger" role="alert">
            {error}
          </p>
        ) : null}
        <label className="mt-4 block text-sm font-medium" htmlFor="session-title">
          Title
          <input
            id="session-title"
            className="mt-1 w-full rounded-xl border border-line-strong px-3 py-2 font-normal"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <label className="mt-3 block text-sm font-medium" htmlFor="session-body">
          Words
          <textarea
            id="session-body"
            className="mt-1 min-h-28 w-full rounded-xl border border-line-strong px-3 py-2 font-normal"
            value={body}
            required
            onChange={(event) => setBody(event.target.value)}
          />
        </label>
        <div className="mt-5 flex justify-end gap-2">
          <button
            className="rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
            type="button"
            onClick={onClose}
          >
            Cancel
          </button>
          <button
            className="rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            type="submit"
            disabled={pending || body.trim().length === 0}
          >
            {pending ? 'Saving…' : 'Save words'}
          </button>
        </div>
      </form>
    </dialog>
  );
}
