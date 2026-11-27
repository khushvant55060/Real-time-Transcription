import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { AppRouter } from './app/router';
import { AuthProvider } from './lib/auth';
import './index.css';

const root = document.getElementById('root');
if (!root) {
  throw new Error('The page root is missing.');
}

createRoot(root).render(
  <StrictMode>
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  </StrictMode>,
);
