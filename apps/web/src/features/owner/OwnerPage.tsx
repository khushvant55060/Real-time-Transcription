import { useEffect, useState } from 'react';
import { Navigate } from 'react-router-dom';

import { AppHeader } from '../../components/AppHeader';
import {
  deletePerson,
  getControls,
  grantOwner,
  listPeople,
  ownerActivity,
  ownerUsage,
  personSessions,
  revokeOwner,
  saveControls,
  signOutOthers,
  suspendPerson,
  unsuspendPerson,
  type ActivityItem,
  type OwnerPerson,
  type OwnerSession,
  type ProductControls,
  type UsageReport,
} from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { ApiError } from '../../lib/problem';
import {
  formatClock,
  formatDuration,
  formatSpeechMinutes,
  formatWhen,
  sourceLabel,
  spokenLabel,
} from '../library/format';

const TABS = [
  { id: 'people', label: 'People' },
  { id: 'usage', label: 'Usage' },
  { id: 'activity', label: 'Activity' },
  { id: 'controls', label: 'Controls' },
] as const;

type Tab = (typeof TABS)[number]['id'];

const ACTIONS: Record<string, string> = {
  signup: 'Signed up',
  login: 'Logged in',
  login_failed: 'Failed login',
  logout: 'Logged out',
  logout_all: 'Logged out of their devices',
  session_created: 'Created a session',
  session_deleted: 'Deleted a session',
  download: 'Downloaded a transcript',
  suspend: 'Suspended an account',
  unsuspend: 'Restored an account',
  account_deleted: 'Deleted an account',
  switch_changed: 'Changed a switch',
  sign_out_others: 'Signed everyone else out',
  owner_granted: 'Made someone an owner',
  owner_revoked: 'Removed an owner',
};

/** People, speech, the activity log, and the switches. Members are sent home. */
export function OwnerPage() {
  const auth = useAuth();
  const user = auth.state.status === 'authenticated' ? auth.state.user : null;
  const [tab, setTab] = useState<Tab>('people');
  const [people, setPeople] = useState<OwnerPerson[]>([]);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [usage, setUsage] = useState<UsageReport | null>(null);
  const [range, setRange] = useState<'today' | '7d' | '30d'>('7d');
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [controls, setControls] = useState<ProductControls | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [sessions, setSessions] = useState<OwnerSession[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [loading, setLoading] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(search.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    if (!user?.isOwner) return;
    let active = true;
    setLoading(true);
    setError(null);
    const load =
      tab === 'people'
        ? listPeople(query.trim()).then((rows) => {
            if (active) setPeople(rows);
          })
        : tab === 'usage'
          ? ownerUsage(range).then((report) => {
              if (active) setUsage(report);
            })
          : tab === 'activity'
            ? ownerActivity().then((rows) => {
                if (active) setActivity(rows);
              })
            : getControls().then((row) => {
                if (active) setControls(row);
              });
    load.catch((caught: unknown) => {
      if (!active) return;
      setError(caught instanceof ApiError ? caught.message : 'Could not load this page.');
    });
    void load.finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [tab, query, range, user?.isOwner, reloadKey]);

  if (auth.state.status === 'loading') return null;
  if (!user?.isOwner) return <Navigate to="/library" replace />;

  async function run(action: () => Promise<unknown>, done: string) {
    setPending(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(done);
      setReloadKey((value) => value + 1);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'That did not work.');
    } finally {
      setPending(false);
    }
  }

  async function showSessions(person: OwnerPerson) {
    setOpenId(person.id);
    setSessions([]);
    try {
      setSessions(await personSessions(person.id));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load sessions.');
    }
  }

  return (
    <main id="main" className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <AppHeader section="Owner" />
      <h1 className="mt-6 font-serif text-4xl font-normal tracking-tight">Owner</h1>
      <p className="mt-2 max-w-2xl text-muted">
        People, how much speech the app has used, and the switches that stop a bill or a junk
        sign-up. Transcripts stay closed.
      </p>
      <div className="mt-5 flex flex-wrap gap-2" role="tablist" aria-label="Owner sections">
        {TABS.map((item) => (
          <button
            key={item.id}
            className={`rounded-full px-3 py-1.5 text-sm font-semibold ${
              tab === item.id ? 'bg-teal text-white' : 'border border-line-strong bg-card'
            }`}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>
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

      {tab === 'people' ? (
        <section className="mt-6">
          <label className="block text-sm font-medium" htmlFor="people-search">
            Find a person
            <input
              id="people-search"
              className="mt-1 w-full max-w-md rounded-xl border border-line-strong bg-card px-3 py-2 font-normal"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <div className="mt-4 overflow-x-auto rounded-2xl border border-line bg-card">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="text-xs tracking-wide text-muted uppercase">
                <tr>
                  <th className="px-4 py-3 font-semibold">Person</th>
                  <th className="px-4 py-3 font-semibold">Joined</th>
                  <th className="px-4 py-3 font-semibold">Last seen</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Sessions</th>
                  <th className="px-4 py-3 font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody>
                {loading && people.length === 0 ? (
                  <tr>
                    <td className="px-4 py-6 text-muted" colSpan={6}>
                      Loading people…
                    </td>
                  </tr>
                ) : null}
                {!loading && people.length === 0 ? (
                  <tr>
                    <td className="px-4 py-6 text-muted" colSpan={6}>
                      {search.trim() ? 'No one matches that search.' : 'No accounts yet.'}
                    </td>
                  </tr>
                ) : null}
                {people.map((person) => (
                  <tr key={person.id} className="border-t border-line align-top">
                    <td className="px-4 py-3">
                      <p className="font-semibold">{person.displayName || person.email}</p>
                      <p className="text-muted">{person.email}</p>
                      {person.isOwner ? <p className="text-xs font-semibold text-teal">Owner</p> : null}
                    </td>
                    <td className="px-4 py-3 text-muted">{formatWhen(person.createdAt)}</td>
                    <td className="px-4 py-3 text-muted">
                      {person.lastSeenAt ? formatWhen(person.lastSeenAt) : '—'}
                    </td>
                    <td className="px-4 py-3">
                      {person.status === 'suspended' ? 'Suspended' : 'Active'}
                    </td>
                    <td className="px-4 py-3">
                      <button className="font-semibold text-teal" type="button" onClick={() => void showSessions(person)}>
                        {person.sessionCount}
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      {person.id === user.id ? (
                        <span className="text-muted">You</span>
                      ) : (
                        <div className="flex flex-col items-start gap-1">
                          {person.status === 'suspended' ? (
                            <button
                              className="font-semibold text-teal"
                              type="button"
                              onClick={() => void run(() => unsuspendPerson(person.id), 'Account restored.')}
                            >
                              Restore
                            </button>
                          ) : (
                            <button
                              className="font-semibold text-teal"
                              type="button"
                              onClick={() => void run(() => suspendPerson(person.id), 'Account suspended.')}
                            >
                              Suspend
                            </button>
                          )}
                          {person.isOwner ? (
                            <button
                              className="text-muted"
                              type="button"
                              onClick={() => void run(() => revokeOwner(person.id), 'Owner access removed.')}
                            >
                              Remove owner
                            </button>
                          ) : (
                            <button
                              className="text-muted"
                              type="button"
                              onClick={() => void run(() => grantOwner(person.id), 'They can open the Owner page.')}
                            >
                              Make owner
                            </button>
                          )}
                          <DeleteAccount
                            email={person.email}
                            onDelete={() => run(() => deletePerson(person.id), 'Account deleted.')}
                          />
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {openId ? (
            <div className="mt-4 rounded-2xl border border-line bg-card p-4">
              <h2 className="text-sm font-semibold">Sessions</h2>
              <p className="mt-1 text-sm text-muted">Title, time, and length. The words stay closed.</p>
              {sessions.length === 0 ? <p className="mt-3 text-sm text-muted">No sessions.</p> : null}
              <ul className="mt-3 grid gap-2">
                {sessions.map((session) => (
                  <li key={session.id} className="text-sm">
                    <span className="font-semibold">{session.title}</span>
                    <span className="text-muted">
                      {' '}
                      · {sourceLabel(session.source)} · {formatDuration(session.durationMs)} ·{' '}
                      {formatWhen(session.createdAt)} {formatClock(session.createdAt)}
                      {session.languageMode !== 'auto' ? ` · ${spokenLabel(session.languageMode)}` : ''}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </section>
      ) : null}

      {tab === 'usage' ? (
        <section className="mt-6">
          <div className="flex gap-2" role="group" aria-label="Usage window">
            {(
              [
                ['today', 'Today'],
                ['7d', '7 days'],
                ['30d', '30 days'],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                className={`rounded-full px-3 py-1 text-sm font-semibold ${
                  range === id ? 'bg-teal-soft text-teal-ink' : 'border border-line-strong bg-card'
                }`}
                type="button"
                aria-pressed={range === id}
                onClick={() => setRange(id)}
              >
                {label}
              </button>
            ))}
          </div>
          {loading && !usage ? <p className="mt-6 text-muted">Loading usage…</p> : null}
          {usage ? (
            <>
              <div className="mt-4 grid gap-3 sm:grid-cols-4">
                <Stat label="Transcription" value={formatSpeechMinutes(usage.totals.transcriptionSeconds)} />
                <Stat label="Read-aloud" value={usage.totals.readAloudCharacters.toLocaleString()} />
                <Stat
                  label="Tokens"
                  value={(usage.totals.inputTokens + usage.totals.outputTokens).toLocaleString()}
                />
                <Stat label="Estimated" value={money(usage.totals.estimatedUsd)} />
              </div>
              <div className="mt-4 overflow-x-auto rounded-2xl border border-line bg-card">
                <table className="w-full min-w-[36rem] text-left text-sm">
                  <thead className="text-xs tracking-wide text-muted uppercase">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Person</th>
                      <th className="px-4 py-3 font-semibold">Transcription</th>
                      <th className="px-4 py-3 font-semibold">Read-aloud</th>
                      <th className="px-4 py-3 font-semibold">Tokens</th>
                      <th className="px-4 py-3 font-semibold">Estimated</th>
                      <th className="px-4 py-3 font-semibold">Last speech</th>
                    </tr>
                  </thead>
                  <tbody>
                    {usage.people.map((person) => (
                      <tr key={person.userId ?? 'unknown'} className="border-t border-line">
                        <td className="px-4 py-3">{person.email ?? 'Deleted account'}</td>
                        <td className="px-4 py-3">{formatSpeechMinutes(person.usage.transcriptionSeconds)}</td>
                        <td className="px-4 py-3">{person.usage.readAloudCharacters.toLocaleString()}</td>
                        <td className="px-4 py-3">
                          {(person.usage.inputTokens + person.usage.outputTokens).toLocaleString()}
                        </td>
                        <td className="px-4 py-3">{money(person.usage.estimatedUsd)}</td>
                        <td className="px-4 py-3 text-muted">
                          {person.usage.lastSpeechAt ? formatWhen(person.usage.lastSpeechAt) : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </section>
      ) : null}

      {tab === 'activity' ? (
        <section className="mt-6 grid gap-2">
          {activity.length === 0 ? <p className="text-muted">No activity yet.</p> : null}
          {activity.map((item) => (
            <article key={item.id} className="rounded-2xl border border-line bg-card px-4 py-3">
              <p className="text-sm font-semibold">{ACTIONS[item.action] ?? item.action}</p>
              <p className="mt-1 text-sm text-muted">
                {item.actorEmail ?? 'Unknown'} · {formatWhen(item.createdAt)} {formatClock(item.createdAt)}
                {item.ip ? ` · ${item.ip}` : ''}
              </p>
            </article>
          ))}
        </section>
      ) : null}

      {tab === 'controls' && controls ? (
        <ControlsPanel
          controls={controls}
          busy={pending}
          onChange={setControls}
          onSave={() => void run(() => saveControls(controls).then(setControls), 'Switches saved.')}
          onSignOut={() => {
            if (!window.confirm('Sign everyone else out? You stay signed in on this browser.')) return;
            void run(signOutOthers, 'Everyone else has been signed out.');
          }}
          onLock={() => {
            const next = !controls.emergencyLock;
            if (next && !window.confirm('Sign everyone else out and block member login? You can still log in.')) {
              return;
            }
            const updated = { ...controls, emergencyLock: next };
            setControls(updated);
            void run(() => saveControls(updated).then(setControls), next ? 'Emergency lock is on.' : 'Emergency lock is off.');
          }}
        />
      ) : null}
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-line bg-card px-4 py-3">
      <p className="font-serif text-2xl">{value}</p>
      <p className="text-xs font-semibold tracking-wide text-muted uppercase">{label}</p>
    </div>
  );
}

function money(value: string): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return value;
  return amount.toLocaleString(undefined, { style: 'currency', currency: 'USD' });
}

function DeleteAccount({ email, onDelete }: { email: string; onDelete: () => void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  if (!open) {
    return (
      <button className="text-danger" type="button" onClick={() => setOpen(true)}>
        Delete
      </button>
    );
  }
  return (
    <form
      className="mt-1 grid gap-1"
      onSubmit={(event) => {
        event.preventDefault();
        if (text.trim().toLowerCase() !== 'delete') return;
        onDelete();
        setOpen(false);
      }}
    >
      <label className="text-xs text-muted" htmlFor={`delete-${email}`}>
        Type delete to remove {email}
        <input
          id={`delete-${email}`}
          className="mt-1 w-full rounded-lg border border-line-strong px-2 py-1"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <button className="text-left text-sm font-semibold text-danger" type="submit">
        Delete account
      </button>
    </form>
  );
}

function ControlsPanel({
  controls,
  busy,
  onChange,
  onSave,
  onSignOut,
  onLock,
}: {
  controls: ProductControls;
  busy: boolean;
  onChange: (next: ProductControls) => void;
  onSave: () => void;
  onSignOut: () => void;
  onLock: () => void;
}) {
  return (
    <section className="mt-6 grid gap-4">
      <div className="rounded-2xl border border-line bg-card p-5">
        <h2 className="text-sm font-semibold tracking-wide text-muted uppercase">Switches</h2>
        <Toggle
          label="Sign-up"
          hint="Existing people can still log in."
          checked={controls.signupEnabled}
          onChange={(signupEnabled) => onChange({ ...controls, signupEnabled })}
        />
        <Toggle
          label="Transcription"
          hint="People can still read what they saved. New recording stops."
          checked={controls.transcriptionEnabled}
          onChange={(transcriptionEnabled) => onChange({ ...controls, transcriptionEnabled })}
        />
        <Toggle
          label="Read-aloud"
          hint="Listen stops. Saved text stays."
          checked={controls.readAloudEnabled}
          onChange={(readAloudEnabled) => onChange({ ...controls, readAloudEnabled })}
        />
        <Toggle
          label="Bot check on sign-up"
          hint="Leave this off until junk accounts appear. It also needs the Turnstile keys on Render."
          checked={controls.turnstileEnabled}
          onChange={(turnstileEnabled) => onChange({ ...controls, turnstileEnabled })}
        />
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <NumberField
            id="cap-cost"
            label="Daily estimated dollars"
            value={controls.dailyCostUsd}
            onChange={(dailyCostUsd) => onChange({ ...controls, dailyCostUsd })}
          />
          <NumberField
            id="cap-seconds"
            label="Daily transcription seconds"
            value={String(controls.dailySttSeconds)}
            onChange={(value) => onChange({ ...controls, dailySttSeconds: Number(value) })}
          />
          <NumberField
            id="cap-chars"
            label="Daily read-aloud characters"
            value={String(controls.dailyTtsChars)}
            onChange={(value) => onChange({ ...controls, dailyTtsChars: Number(value) })}
          />
        </div>
        <button
          className="mt-5 rounded-full bg-teal px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          type="button"
          disabled={busy}
          onClick={onSave}
        >
          Save switches
        </button>
      </div>
      <div className="rounded-2xl border border-line bg-card p-5">
        <h2 className="text-sm font-semibold tracking-wide text-muted uppercase">Whole product</h2>
        <p className="mt-2 text-sm text-muted">
          Suspend one person from the People tab for everyday problems. These two stop everyone else.
        </p>
        <div className="mt-4 flex flex-wrap gap-3">
          <button
            className="rounded-full border border-line-strong px-4 py-2 text-sm font-semibold"
            type="button"
            onClick={onSignOut}
          >
            Sign everyone else out
          </button>
          <button
            className={`rounded-full px-4 py-2 text-sm font-semibold text-white ${
              controls.emergencyLock ? 'bg-danger' : 'bg-ink'
            }`}
            type="button"
            onClick={onLock}
          >
            {controls.emergencyLock ? 'Turn off emergency lock' : 'Emergency lock'}
          </button>
        </div>
      </div>
    </section>
  );
}

function Toggle({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <label className="mt-4 flex items-start justify-between gap-4">
      <span>
        <span className="block text-sm font-semibold">{label}</span>
        <span className="block text-sm text-muted">{hint}</span>
      </span>
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
    </label>
  );
}

function NumberField({
  id,
  label,
  value,
  onChange,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block text-sm font-medium" htmlFor={id}>
      {label}
      <input
        id={id}
        className="mt-1 w-full rounded-xl border border-line-strong px-3 py-2 font-normal"
        inputMode="decimal"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}
