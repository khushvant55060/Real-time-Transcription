import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import {
  login as loginRequest,
  logout as logoutRequest,
  logoutEverywhere,
  refreshSession,
  register as registerRequest,
} from './api';
import type { User } from './types';

type AuthStatus =
  | { status: 'loading' }
  | { status: 'anonymous'; notice: string | null }
  | { status: 'authenticated'; user: User };

type AuthContextValue = {
  state: AuthStatus;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName: string, turnstileToken?: string) => Promise<void>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  clearUser: () => void;
  replaceUser: (user: User) => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

/** Holds the in-memory access token's user. The refresh cookie is httpOnly. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthStatus>({ status: 'loading' });

  useEffect(() => {
    let active = true;
    refreshSession()
      .then((user) => {
        if (!active) return;
        setState(user ? { status: 'authenticated', user } : { status: 'anonymous', notice: null });
      })
      .catch((error: unknown) => {
        if (!active) return;
        const notice = error instanceof Error ? error.message : 'Cannot reach VaaniFlow.';
        setState({ status: 'anonymous', notice });
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const theme =
      state.status === 'authenticated' && state.user.settings.theme === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = theme;
  }, [state]);

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      async login(email, password) {
        const user = await loginRequest(email, password);
        setState({ status: 'authenticated', user });
      },
      async       register(email, password, displayName, turnstileToken) {
        const user = await registerRequest(email, password, displayName, turnstileToken);
        setState({ status: 'authenticated', user });
      },
      async logout() {
        await logoutRequest();
        setState({ status: 'anonymous', notice: null });
      },
      async logoutAll() {
        await logoutEverywhere();
        setState({ status: 'anonymous', notice: null });
      },
      clearUser() {
        setState({ status: 'anonymous', notice: null });
      },
      replaceUser(user) {
        setState({ status: 'authenticated', user });
      },
    }),
    [state],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Read the signed-in user. Throws when used outside AuthProvider. */
export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error('useAuth must be used inside AuthProvider.');
  }
  return value;
}
