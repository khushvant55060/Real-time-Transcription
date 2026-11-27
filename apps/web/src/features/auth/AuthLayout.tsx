import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

/** Shared frame for the public account screens. */
export function AuthLayout({
  title,
  lede,
  children,
}: {
  title: string;
  lede: string;
  children: ReactNode;
}) {
  return (
    <main
      id="main"
      className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-6 py-16"
    >
      <Link to="/" className="mb-8 text-sm font-semibold tracking-wide text-teal">
        VaaniFlow
      </Link>
      <h1 className="font-serif text-4xl font-normal tracking-tight text-ink">{title}</h1>
      <p className="mt-2 text-muted">{lede}</p>
      <div className="mt-8">{children}</div>
    </main>
  );
}

export function Field({
  id,
  label,
  type,
  value,
  autoComplete,
  error,
  onChange,
}: {
  id: string;
  label: string;
  type: string;
  value: string;
  autoComplete: string;
  error?: string;
  onChange: (value: string) => void;
}) {
  const errorId = `${id}-error`;
  return (
    <label className="mb-4 block text-sm font-medium" htmlFor={id}>
      {label}
      <input
        id={id}
        className="mt-1 w-full rounded-xl border border-line-strong bg-card px-3 py-2 text-base font-normal"
        type={type}
        value={value}
        autoComplete={autoComplete}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        onChange={(event) => onChange(event.target.value)}
        required={type !== 'text'}
      />
      {error ? (
        <span id={errorId} className="mt-1 block font-normal text-danger">
          {error}
        </span>
      ) : null}
    </label>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p className="mb-4 rounded-xl bg-danger-soft px-3 py-2 text-sm text-danger" role="alert">
      {message}
    </p>
  );
}
