import { Link } from 'react-router-dom';

/** Public pitch, then sign up or log in. */
export function LandingPage() {
  return (
    <main
      id="main"
      className="mx-auto flex min-h-screen max-w-lg flex-col justify-center px-6 py-16"
    >
      <p className="text-sm font-semibold tracking-[0.14em] text-teal uppercase">VaaniFlow</p>
      <h1 className="mt-4 font-serif text-5xl leading-none font-normal tracking-tight sm:text-6xl">
        Speak once.
        <br />
        The words stay.
      </h1>
      <p className="mt-5 max-w-md text-lg text-muted">
        Hindi, English, or both. Fix the words, hear them again, and download them.
      </p>
      <div className="mt-8 rounded-2xl border border-line bg-card px-5 py-4">
        <p className="text-xs font-semibold tracking-wide text-muted uppercase">A saved session</p>
        <p className="mt-3 font-serif text-2xl leading-snug">कल की meeting तीन बजे है।</p>
        <p className="mt-2 text-muted">The train leaves from platform four.</p>
      </div>
      <div className="mt-8 flex flex-wrap items-center gap-4">
        <Link
          to="/register"
          className="rounded-full bg-teal px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-ink"
        >
          Start
        </Link>
        <Link to="/login" className="text-sm font-semibold text-teal">
          Log in
        </Link>
      </div>
    </main>
  );
}
