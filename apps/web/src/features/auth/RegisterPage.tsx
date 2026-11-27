import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { useAuth } from '../../lib/auth';
import { ApiError } from '../../lib/problem';
import { AuthLayout, Field, FormError } from './AuthLayout';

/** Create an account with email and a password of at least 8 characters. */
export function RegisterPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await auth.register(email, password, displayName);
      navigate('/library');
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not create the account.');
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthLayout title="Sign up" lede="Your transcripts stay on this account. Audio is not stored.">
      <form onSubmit={handleSubmit}>
        <FormError message={error} />
        <Field
          id="name"
          label="Name (optional)"
          type="text"
          value={displayName}
          autoComplete="name"
          onChange={setDisplayName}
        />
        <Field
          id="email"
          label="Email"
          type="email"
          value={email}
          autoComplete="email"
          onChange={setEmail}
        />
        <Field
          id="password"
          label="Password"
          type="password"
          value={password}
          autoComplete="new-password"
          onChange={setPassword}
        />
        <p className="mb-4 text-sm text-muted">Use at least 8 characters.</p>
        <button
          className="w-full rounded-full bg-teal px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-ink disabled:opacity-60"
          type="submit"
          disabled={pending}
        >
          {pending ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      <p className="mt-6 text-sm text-muted">
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </AuthLayout>
  );
}
