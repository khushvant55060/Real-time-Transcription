import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

import { AccountMenu } from '../features/library/AccountMenu';

/** Shared top of the signed-in app: the product, the section, and the account. */
export function AppHeader({
  section,
  children,
}: {
  section: string;
  children?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-baseline gap-3">
        <Link to="/library" className="font-semibold text-teal">
          VaaniFlow
        </Link>
        <span className="text-sm text-muted">{section}</span>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {children}
        <AccountMenu />
      </div>
    </header>
  );
}
