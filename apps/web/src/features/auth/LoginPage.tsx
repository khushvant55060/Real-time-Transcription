import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { useAuth } from '../../lib/auth';
import { ApiError } from '../../lib/problem';
import { AuthLayout, Field, FormError } from './AuthLayout';

/** Email and password sign-in. */
export function LoginPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(
    auth.state.status === 'anonymous' ? auth.state.notice : null,
  );
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await auth.login(email, password);
      navigate('/library');
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not sign in.');
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthLayout title="Log in" lede="Use the email and password for your VaaniFlow account.">
      <form onSubmit={handleSubmit}>
        <FormError message={error} />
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
          autoComplete="current-password"
          onChange={setPassword}
        />
        <button
          className="mt-2 w-full rounded-full bg-teal px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-ink disabled:opacity-60"
          type="submit"
          disabled={pending}
        >
          {pending ? 'Signing in…' : 'Log in'}
        </button>
      </form>
      <p className="mt-6 text-sm text-muted">
        New here? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  );
}
