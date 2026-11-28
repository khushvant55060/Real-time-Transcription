import { Link } from 'react-router-dom';

import { useAuth } from '../../lib/auth';

/** The signed-in person. Account details live on their own page. */
export function AccountMenu() {
  const auth = useAuth();
  const user = auth.state.status === 'authenticated' ? auth.state.user : null;
  const label = user?.displayName?.trim() || user?.email || 'Account';

  async function handleLogout() {
    await auth.logout();
  }

  return (
    <details className="relative">
      <summary className="cursor-pointer list-none rounded-full border border-line bg-card px-3 py-1.5 text-sm font-semibold">
        {label}
      </summary>
      <div className="absolute right-0 z-10 mt-2 w-52 rounded-xl border border-line bg-card p-2 shadow-lg">
        <Link className="block rounded-lg px-2 py-1.5 text-sm font-semibold" to="/account">
          Account
        </Link>
        {user?.isOwner ? (
          <Link className="block rounded-lg px-2 py-1.5 text-sm font-semibold" to="/owner">
            Owner
          </Link>
        ) : null}
        <button
          className="block w-full rounded-lg px-2 py-1.5 text-left text-sm"
          type="button"
          onClick={() => void handleLogout()}
        >
          Log out
        </button>
      </div>
    </details>
  );
}
