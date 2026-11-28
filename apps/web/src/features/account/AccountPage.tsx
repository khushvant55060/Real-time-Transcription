import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';

import { AppHeader } from '../../components/AppHeader';
import { deleteAccount, getMonthUsage, speechVoices, updateAccount, type MonthUsage } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { ApiError } from '../../lib/problem';
import type { User } from '../../lib/types';
import { formatSpeechMinutes, recordingLanguage, SPEAK_CHOICES } from '../library/format';

type Draft = {
  displayName: string;
  languageMode: string;
  theme: 'light' | 'dark';
  voice: string;
  speed: number;
};

function readDraft(user: User): Draft {
  const settings = user.settings;
  const speed = typeof settings.speed === 'number' ? settings.speed : 1;
  return {
    displayName: user.displayName ?? '',
    languageMode: recordingLanguage(settings.language_mode),
    theme: settings.theme === 'dark' ? 'dark' : 'light',
    voice: typeof settings.voice === 'string' ? settings.voice : 'marin',
    speed: Math.min(1.5, Math.max(0.75, speed)),
  };
}

/** Name, preferences, this month's speech, and the account actions. */
export function AccountPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const user = auth.state.status === 'authenticated' ? auth.state.user : null;
  const [draft, setDraft] = useState<Draft | null>(user ? readDraft(user) : null);
  const [voices, setVoices] = useState<string[]>(['marin']);
  const [usage, setUsage] = useState<MonthUsage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    speechVoices()
      .then((catalog) => setVoices(catalog.voices))
      .catch(() => setVoices(['marin']));
    getMonthUsage()
      .then(setUsage)
      .catch(() => setUsage(null));
  }, []);

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    if (!draft) return;
    setPending(true);
    setSaved(false);
    setError(null);
    try {
      const updated = await updateAccount(draft);
      auth.replaceUser(updated);
      setSaved(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not save your account.');
    } finally {
      setPending(false);
    }
  }

  async function handleLogoutAll() {
    if (!window.confirm('Log out of every device signed in to this account?')) return;
    await auth.logoutAll();
    navigate('/login', { replace: true });
  }

  async function handleDelete() {
    if (!window.confirm('Delete your account and every transcript? This cannot be undone.')) return;
    try {
      await deleteAccount();
      auth.clearUser();
      navigate('/login', { replace: true });
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not delete the account.');
    }
  }

  if (!draft || !user) return null;

  return (
    <main id="main" className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <AppHeader section="Account" />
      <h1 className="mt-6 font-serif text-4xl font-normal tracking-tight">Your account</h1>
      <p className="mt-2 text-muted">Your library is the history. This page is only about you.</p>

      <section className="mt-6 rounded-2xl border border-line bg-card p-5">
        <h2 className="text-sm font-semibold tracking-wide text-muted uppercase">This month</h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <p>
            <span className="block font-serif text-3xl">
              {usage ? formatSpeechMinutes(usage.transcriptionSeconds) : '—'}
            </span>
            <span className="text-sm text-muted">Transcription</span>
          </p>
          <p>
            <span className="block font-serif text-3xl">
              {usage ? usage.readAloudCharacters.toLocaleString() : '—'}
            </span>
            <span className="text-sm text-muted">Read-aloud characters</span>
          </p>
        </div>
      </section>

      <form className="mt-4 rounded-2xl border border-line bg-card p-5" onSubmit={(event) => void handleSave(event)}>
        <h2 className="text-sm font-semibold tracking-wide text-muted uppercase">Profile</h2>
        <label className="mt-4 block text-sm font-medium" htmlFor="display-name">
          Name
          <input
            id="display-name"
            className="mt-1 w-full rounded-xl border border-line-strong bg-card px-3 py-2 font-normal"
            value={draft.displayName}
            autoComplete="name"
            onChange={(event) => setDraft({ ...draft, displayName: event.target.value })}
          />
        </label>
        <p className="mt-4 text-sm font-medium">
          Email
          <span className="mt-1 block font-normal text-muted">{user.email}</span>
        </p>
        <label className="mt-4 block text-sm font-medium" htmlFor="language-mode">
          What you usually speak
          <select
            id="language-mode"
            className="mt-1 w-full rounded-xl border border-line-strong bg-card px-3 py-2 font-normal"
            value={draft.languageMode}
            onChange={(event) => setDraft({ ...draft, languageMode: event.target.value })}
          >
            {SPEAK_CHOICES.map((mode) => (
              <option key={mode.value} value={mode.value}>
                {mode.label}
              </option>
            ))}
          </select>
        </label>
        <p className="mt-1 text-xs text-muted">Record starts with this. It does not translate.</p>
        <label className="mt-4 block text-sm font-medium" htmlFor="voice">
          Voice
          <select
            id="voice"
            className="mt-1 w-full rounded-xl border border-line-strong bg-card px-3 py-2 font-normal"
            value={draft.voice}
            onChange={(event) => setDraft({ ...draft, voice: event.target.value })}
          >
            {voices.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label className="mt-4 block text-sm font-medium" htmlFor="speed">
          Speaking speed {draft.speed.toFixed(2)}×
          <input
            id="speed"
            className="mt-2 block w-full"
            type="range"
            min={0.75}
            max={1.5}
            step={0.05}
            value={draft.speed}
            onChange={(event) => setDraft({ ...draft, speed: Number(event.target.value) })}
          />
        </label>
        <fieldset className="mt-4">
          <legend className="text-sm font-medium">Theme</legend>
          <div className="mt-2 flex gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="theme"
                checked={draft.theme === 'light'}
                onChange={() => setDraft({ ...draft, theme: 'light' })}
              />
              Light
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="theme"
                checked={draft.theme === 'dark'}
                onChange={() => setDraft({ ...draft, theme: 'dark' })}
              />
              Dark
            </label>
          </div>
        </fieldset>
        {error ? (
          <p className="mt-4 text-sm text-danger" role="alert">
            {error}
          </p>
        ) : null}
        {saved ? (
          <p className="mt-4 text-sm text-muted" role="status">
            Saved
          </p>
        ) : null}
        <button
          className="mt-5 rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          type="submit"
          disabled={pending}
        >
          {pending ? 'Saving…' : 'Save'}
        </button>
      </form>

      <section className="mt-4 rounded-2xl border border-line bg-card p-5">
        <h2 className="text-sm font-semibold tracking-wide text-muted uppercase">Sessions</h2>
        <p className="mt-2 text-sm text-muted">Log out here, or end this account on every device you use.</p>
        <div className="mt-4 flex flex-wrap gap-3">
          <button
            className="rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
            type="button"
            onClick={() => void auth.logout()}
          >
            Log out
          </button>
          <button
            className="rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
            type="button"
            onClick={() => void handleLogoutAll()}
          >
            Log out of your devices
          </button>
        </div>
      </section>

      <section className="mt-4 rounded-2xl border border-danger/30 bg-card p-5">
        <h2 className="text-sm font-semibold text-danger">Delete account</h2>
        <p className="mt-2 text-sm text-muted">This removes your transcripts. It cannot be undone.</p>
        <button
          className="mt-4 rounded-full bg-danger px-4 py-2 text-sm font-semibold text-white"
          type="button"
          onClick={() => void handleDelete()}
        >
          Delete account and all transcripts
        </button>
      </section>
    </main>
  );
}
