/**
 * One HTTP client for VaaniFlow. The access token stays in memory.
 * The refresh token stays in the httpOnly cookie.
 */

import { API_BASE } from './config';
import { ApiError, readProblem } from './problem';
import type {
  Segment,
  SessionChanges,
  SessionDetail,
  SessionDraft,
  SessionPage,
  SessionQuery,
  SessionSummary,
  User,
} from './types';

type UserJson = {
  id: string;
  email: string;
  display_name: string | null;
  settings: Record<string, unknown>;
};

type AuthJson = {
  access_token: string;
  expires_in: number;
  user: UserJson;
};

type SegmentJson = {
  id: string;
  seq: number;
  start_ms: number;
  end_ms: number;
  original_text: string;
  edited_text: string | null;
  language: string;
  version: number;
};

type SessionJson = {
  id: string;
  title: string;
  status: string;
  language_mode: string;
  duration_ms: number | null;
  notes?: string | null;
  is_pinned: boolean;
  archived_at: string | null;
  tags: string[];
  snippet?: string | null;
  segments?: SegmentJson[];
  version: number;
  created_at: string;
};

let accessToken: string | null = null;
let refreshInFlight: Promise<User | null> | null = null;

const WAKE_ATTEMPTS = 12;
const WAKE_DELAY_MS = 5_000;

function toUser(body: UserJson): User {
  return {
    id: body.id,
    email: body.email,
    displayName: body.display_name,
    settings: body.settings ?? {},
  };
}

function toSummary(body: SessionJson): SessionSummary {
  return {
    id: body.id,
    title: body.title,
    status: body.status,
    languageMode: body.language_mode,
    durationMs: body.duration_ms,
    isPinned: body.is_pinned,
    archivedAt: body.archived_at,
    tags: body.tags,
    snippet: body.snippet ?? null,
    version: body.version,
    createdAt: body.created_at,
  };
}

function toDetail(body: SessionJson): SessionDetail {
  return {
    ...toSummary(body),
    notes: body.notes ?? null,
    segments: (body.segments ?? []).map((segment) => ({
      id: segment.id,
      seq: segment.seq,
      startMs: segment.start_ms,
      endMs: segment.end_ms,
      originalText: segment.original_text,
      editedText: segment.edited_text,
      language: segment.language,
      version: segment.version,
    })),
  };
}

async function send(path: string, init: RequestInit, retry: boolean): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }
  let response: Response | null = null;
  for (let attempt = 0; attempt < WAKE_ATTEMPTS; attempt += 1) {
    try {
      response = await fetch(`${API_BASE}${path}`, {
        ...init,
        headers,
        credentials: 'include',
      });
      break;
    } catch {
      if (attempt === WAKE_ATTEMPTS - 1) break;
      await new Promise((resolve) => window.setTimeout(resolve, WAKE_DELAY_MS));
    }
  }
  if (!response) {
    throw new ApiError({
      type: 'about:blank',
      title: 'NETWORK',
      status: 0,
      detail: 'The server is waking up. Wait a few seconds, then reload this page.',
      code: 'NETWORK',
    });
  }
  if (response.status === 401 && retry && !path.startsWith('/api/v1/auth/')) {
    const user = await refreshSession();
    if (user) {
      return send(path, init, false);
    }
  }
  return response;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const response = await send(path, init, retry);
  if (response.status === 204) {
    return undefined as T;
  }
  if (!response.ok) {
    throw new ApiError(await readProblem(response));
  }
  return (await response.json()) as T;
}

/** Rotate the refresh cookie and return the signed-in user, or null. */
export function refreshSession(): Promise<User | null> {
  if (!refreshInFlight) {
    refreshInFlight = refreshOnce().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

async function refreshOnce(): Promise<User | null> {
  const response = await send('/api/v1/auth/refresh', { method: 'POST' }, false);
  if (response.status === 401) {
    accessToken = null;
    return null;
  }
  if (!response.ok) {
    accessToken = null;
    throw new ApiError(await readProblem(response));
  }
  const body = (await response.json()) as AuthJson;
  accessToken = body.access_token;
  return toUser(body.user);
}

async function signIn(path: string, body: Record<string, string>): Promise<User> {
  const response = await send(path, { method: 'POST', body: JSON.stringify(body) }, false);
  if (!response.ok) {
    throw new ApiError(await readProblem(response));
  }
  const payload = (await response.json()) as AuthJson;
  accessToken = payload.access_token;
  return toUser(payload.user);
}

/** Create an account and keep the access token in memory. */
export function register(email: string, password: string, displayName: string): Promise<User> {
  const body: Record<string, string> = { email, password };
  if (displayName.trim()) {
    body.display_name = displayName.trim();
  }
  return signIn('/api/v1/auth/register', body);
}

/** Sign in with email and password. */
export function login(email: string, password: string): Promise<User> {
  return signIn('/api/v1/auth/login', { email, password });
}

/** Revoke the current refresh cookie. */
export async function logout(): Promise<void> {
  try {
    await request('/api/v1/auth/logout', { method: 'POST' }, false);
  } finally {
    accessToken = null;
  }
}

/** Revoke every refresh cookie for this account. */
export async function logoutEverywhere(): Promise<void> {
  try {
    await request('/api/v1/auth/logout-all', { method: 'POST' });
  } finally {
    accessToken = null;
  }
}

export type SettingsChange = {
  languageMode: string;
  theme: 'light' | 'dark';
  voice: string;
  speed: number;
};

/** Save language, theme, voice, and speed on the signed-in account. */
export async function updateProfile(settings: SettingsChange): Promise<User> {
  const body = await request<UserJson>('/api/v1/me', {
    method: 'PATCH',
    body: JSON.stringify({
      settings: {
        language_mode: settings.languageMode,
        theme: settings.theme,
        voice: settings.voice,
        speed: settings.speed,
      },
    }),
  });
  return toUser(body);
}

/** Delete the account and every transcript. */
export async function deleteAccount(): Promise<void> {
  try {
    await request('/api/v1/me', { method: 'DELETE' });
  } finally {
    accessToken = null;
  }
}

/** One page of the signed-in user's library. */
export async function listSessions(query: SessionQuery): Promise<SessionPage> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') {
      params.set(key, String(value));
    }
  }
  const suffix = params.size > 0 ? `?${params.toString()}` : '';
  const body = await request<{ items: SessionJson[]; next_cursor: string | null }>(
    `/api/v1/sessions${suffix}`,
  );
  return {
    items: body.items.map(toSummary),
    nextCursor: body.next_cursor,
  };
}

/** Session detail, including saved phrases. */
export async function getSession(id: string): Promise<SessionDetail> {
  return toDetail(await request<SessionJson>(`/api/v1/sessions/${id}`));
}

/** Save a text-only session. Live recording is a later step. */
export async function createTextSession(draft: SessionDraft): Promise<SessionDetail> {
  const body = await request<SessionJson>('/api/v1/sessions', {
    method: 'POST',
    body: JSON.stringify({
      title: draft.title.trim() || 'Untitled',
      language_mode: draft.languageMode,
      notes: draft.notes.trim() || null,
      tags: draft.tags,
      text_only: true,
      body: draft.body.trim() || null,
    }),
  });
  return toDetail(body);
}

/** Update title, notes, tags, pin, or archive. */
export async function updateSession(id: string, changes: SessionChanges): Promise<SessionDetail> {
  const body = await request<SessionJson>(`/api/v1/sessions/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({
      version: changes.version,
      title: changes.title,
      notes: changes.notes.trim() || null,
      language_mode: changes.languageMode,
      tags: changes.tags,
      is_pinned: changes.isPinned,
      archived: changes.archived,
    }),
  });
  return toDetail(body);
}

/** Soft-delete a session. Restore brings it back. */
export function deleteSession(id: string, version: number): Promise<void> {
  return request(`/api/v1/sessions/${id}?version=${version}`, { method: 'DELETE' });
}

/** Undo a soft-delete. */
export async function restoreSession(id: string): Promise<SessionDetail> {
  return toDetail(await request<SessionJson>(`/api/v1/sessions/${id}/restore`, { method: 'POST' }));
}

/** Continue an interrupted session. The microphone step is not connected yet. */
export async function resumeSession(id: string): Promise<SessionDetail> {
  return toDetail(await request<SessionJson>(`/api/v1/sessions/${id}/resume`, { method: 'POST' }));
}

/** Create a live recording session and open the microphone screen. */
export async function createRecordingSession(languageMode: string): Promise<SessionDetail> {
  const body = await request<SessionJson>('/api/v1/sessions', {
    method: 'POST',
    body: JSON.stringify({
      title: 'Untitled recording',
      language_mode: languageMode,
      text_only: false,
    }),
  });
  return toDetail(body);
}

export type ExportChoice = {
  format: 'txt' | 'pdf';
  version: 'edited' | 'original';
  timestamps: boolean;
};

/** Download a transcript. The file is built for this request and is not stored. */
export async function downloadExport(id: string, choice: ExportChoice): Promise<void> {
  const params = new URLSearchParams({
    format: choice.format,
    version: choice.version,
    timestamps: String(choice.timestamps),
  });
  const response = await send(`/api/v1/sessions/${id}/export?${params}`, { method: 'GET' }, true);
  if (!response.ok) throw new ApiError(await readProblem(response));
  const blob = await response.blob();
  const header = response.headers.get('Content-Disposition') ?? '';
  const match = /filename="([^"]+)"/.exec(header);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = match?.[1] ?? `transcript.${choice.format}`;
  link.click();
  URL.revokeObjectURL(url);
}

/** One-time ticket for the transcription socket. */
export async function issueTicket(sessionId: string): Promise<string> {
  const body = await request<{ ticket: string }>(`/api/v1/sessions/${sessionId}/ws-ticket`, {
    method: 'POST',
  });
  return body.ticket;
}

/** Save an edited phrase. A stale version comes back as a conflict. */
export async function editSegment(id: string, version: number, text: string): Promise<Segment> {
  const body = await request<SegmentJson>(`/api/v1/segments/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ version, text }),
  });
  return toSegment(body);
}

/** Clear an edit and show the original phrase. */
export async function revertSegment(id: string, version: number): Promise<Segment> {
  const body = await request<SegmentJson>(`/api/v1/segments/${id}/revert`, {
    method: 'POST',
    body: JSON.stringify({ version }),
  });
  return toSegment(body);
}

export type SpeechRequestBody = {
  text?: string;
  sessionId?: string;
  voice: string;
  speed: number;
  version: 'edited' | 'original';
};

/** Stream read-aloud frames. The caller plays the PCM and does not store it. */
export async function streamSpeech(body: SpeechRequestBody): Promise<Response> {
  const response = await send(
    '/api/v1/tts/stream',
    {
      method: 'POST',
      body: JSON.stringify({
        text: body.text,
        session_id: body.sessionId,
        voice: body.voice,
        speed: body.speed,
        version: body.version,
      }),
    },
    true,
  );
  if (!response.ok) throw new ApiError(await readProblem(response));
  return response;
}

/** Download one short WAV. */
export async function synthesizeSpeech(body: SpeechRequestBody): Promise<Blob> {
  const response = await send(
    '/api/v1/tts/synthesize',
    {
      method: 'POST',
      body: JSON.stringify({
        text: body.text,
        session_id: body.sessionId,
        voice: body.voice,
        speed: body.speed,
        version: body.version,
      }),
    },
    true,
  );
  if (!response.ok) throw new ApiError(await readProblem(response));
  return response.blob();
}

/** Voices the product exposes, and the disclosure the screen must show. */
export async function speechVoices(): Promise<{ voices: string[]; disclosure: string }> {
  return request('/api/v1/tts/voices');
}

function toSegment(body: SegmentJson): Segment {
  return {
    id: body.id,
    seq: body.seq,
    startMs: body.start_ms,
    endMs: body.end_ms,
    originalText: body.original_text,
    editedText: body.edited_text,
    language: body.language,
    version: body.version,
  };
}

/** Mark an interrupted session completed. */
export async function finishSession(id: string): Promise<SessionDetail> {
  return toDetail(await request<SessionJson>(`/api/v1/sessions/${id}/finish`, { method: 'POST' }));
}
