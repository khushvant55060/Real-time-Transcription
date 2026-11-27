/** The API origin. Local development uses this machine. Vercel sets VITE_API_URL. */

const configured = import.meta.env.VITE_API_URL?.trim();

export const API_BASE = (configured || 'http://127.0.0.1:8000').replace(/\/$/, '');

/** Live transcription socket for the same API. */
export function transcriptionSocketUrl(): string {
  const url = new URL(API_BASE);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  url.pathname = '/ws/transcribe';
  url.search = '';
  url.hash = '';
  return url.toString();
}
