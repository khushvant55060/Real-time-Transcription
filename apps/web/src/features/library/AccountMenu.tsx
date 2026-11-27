import { Link } from 'react-router-dom';

import { useAuth } from '../../lib/auth';

/** Account actions on the library. Deletion lives on the settings screen. */
export function AccountMenu() {
  const auth = useAuth();
  const email = auth.state.status === 'authenticated' ? auth.state.user.email : '';

  async function handleLogout() {
    await auth.logout();
  }

  async function handleLogoutAll() {
    if (!window.confirm('Log out of every device?')) return;
    await auth.logoutAll();
  }

  return (
    <details className="relative">
      <summary className="cursor-pointer list-none text-sm font-semibold text-muted">
        {email}
      </summary>
      <div className="absolute right-0 z-10 mt-2 w-56 rounded-xl border border-line bg-card p-2 shadow-lg">
        <Link className="block rounded-lg px-2 py-1.5 text-sm font-semibold" to="/studio">
          Hear text
        </Link>
        <Link className="block rounded-lg px-2 py-1.5 text-sm font-semibold" to="/settings">
          Settings
        </Link>
        <button
          className="block w-full rounded-lg px-2 py-1.5 text-left text-sm"
          type="button"
          onClick={handleLogout}
        >
          Log out
        </button>
        <button
          className="block w-full rounded-lg px-2 py-1.5 text-left text-sm"
          type="button"
          onClick={handleLogoutAll}
        >
          Log out everywhere
        </button>
      </div>
    </details>
  );
}
