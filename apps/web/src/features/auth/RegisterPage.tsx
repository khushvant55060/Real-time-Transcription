import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { getAuthStatus } from '../../lib/api';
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
  const [signupEnabled, setSignupEnabled] = useState(true);
  const [siteKey, setSiteKey] = useState<string | null>(null);

  useEffect(() => {
    getAuthStatus()
      .then((status) => {
        setSignupEnabled(status.signupEnabled);
        setSiteKey(status.turnstileSiteKey);
        if (!status.signupEnabled) {
          setError('Sign-up is paused. If you already have an account, log in.');
        }
      })
      .catch(() => setSignupEnabled(true));
  }, []);

  useEffect(() => {
    if (!siteKey) return;
    const script = document.createElement('script');
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js';
    script.async = true;
    document.body.appendChild(script);
    return () => {
      script.remove();
    };
  }, [siteKey]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!signupEnabled) return;
    setPending(true);
    setError(null);
    const token = document.querySelector<HTMLTextAreaElement>(
      '[name="cf-turnstile-response"]',
    )?.value;
    try {
      await auth.register(email, password, displayName, token || undefined);
      navigate('/library');
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not create the account.');
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthLayout title="Sign up" lede="Your transcripts stay on this account. Audio is not stored.">
      <form onSubmit={(event) => void handleSubmit(event)}>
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
        {siteKey ? <div className="cf-turnstile mb-4" data-sitekey={siteKey} /> : null}
        <button
          className="w-full rounded-full bg-teal px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-ink disabled:opacity-60"
          type="submit"
          disabled={pending || !signupEnabled}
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
