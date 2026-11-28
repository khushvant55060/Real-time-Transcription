/** Account and library shapes used by the screens. */

export type User = {
  id: string;
  email: string;
  displayName: string | null;
  isOwner: boolean;
  settings: Record<string, unknown>;
};

export type Segment = {
  id: string;
  seq: number;
  startMs: number;
  endMs: number;
  originalText: string;
  editedText: string | null;
  language: string;
  version: number;
};

export type SessionSummary = {
  id: string;
  title: string;
  status: string;
  languageMode: string;
  source: string;
  durationMs: number | null;
  isPinned: boolean;
  archivedAt: string | null;
  tags: string[];
  snippet: string | null;
  version: number;
  createdAt: string;
};

export type SessionDetail = SessionSummary & {
  notes: string | null;
  segments: Segment[];
};

export type SessionPage = {
  items: SessionSummary[];
  nextCursor: string | null;
};

export type SessionQuery = {
  q?: string;
  status?: string;
  language?: string;
  source?: string;
  tag?: string;
  from?: string;
  to?: string;
  archived?: 'exclude' | 'include' | 'only';
  sort?: 'newest' | 'oldest' | 'title' | 'duration';
  cursor?: string;
  limit?: number;
};

export type SessionDraft = {
  title: string;
  languageMode: string;
  notes: string;
  body: string;
  tags: string[];
};

export type SessionChanges = {
  version: number;
  title: string;
  notes: string;
  languageMode: string;
  tags: string[];
  isPinned: boolean;
  archived: boolean;
};
