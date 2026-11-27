import { Navigate, Outlet, Route, BrowserRouter as Router, Routes } from 'react-router-dom';

import { LandingPage } from '../features/auth/LandingPage';
import { LoginPage } from '../features/auth/LoginPage';
import { RegisterPage } from '../features/auth/RegisterPage';
import { LibraryPage } from '../features/library/LibraryPage';
import { LivePage } from '../features/recording/LivePage';
import { StudioPage } from '../features/studio/StudioPage';
import { SessionDetailPage } from '../features/library/SessionDetailPage';
import { SettingsPage } from '../features/settings/SettingsPage';
import { useAuth } from '../lib/auth';

function LoadingScreen() {
  return (
    <p className="px-6 py-16 text-center text-muted" role="status">
      Loading VaaniFlow…
    </p>
  );
}

function RequireAuth() {
  const { state } = useAuth();
  if (state.status === 'loading') return <LoadingScreen />;
  if (state.status !== 'authenticated') return <Navigate to="/login" replace />;
  return <Outlet />;
}

function GuestOnly() {
  const { state } = useAuth();
  if (state.status === 'loading') return <LoadingScreen />;
  if (state.status === 'authenticated') return <Navigate to="/library" replace />;
  return <Outlet />;
}

/** Public account screens, then the library once the refresh cookie works. */
export function AppRouter() {
  return (
    <Router>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-10 focus:rounded-full focus:bg-card focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <Routes>
        <Route element={<GuestOnly />}>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>
        <Route element={<RequireAuth />}>
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/library/:sessionId" element={<SessionDetailPage />} />
          <Route path="/record/:sessionId" element={<LivePage />} />
          <Route path="/studio" element={<StudioPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Router>
  );
}
