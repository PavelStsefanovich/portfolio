import { APP_CONFIG } from "../config/env";
import { getStoredIdToken, isDevOwnerEnabled } from "./oidcAuth";

export interface FieldNote {
  id: string;
  url: string;
  title: string;
  summary: string;
  note: string;
  domain: string;
  tags: string[];
  kind: "video" | "article";
  thumbnail_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface FieldNotesManifest {
  total: number;
  page_size: number;
  total_pages: number;
  tags: string[];
  updated_at: string;
}

export interface FieldNotesPage {
  page: number;
  total_pages: number;
  total: number;
  has_more: boolean;
  items: FieldNote[];
}

export interface LinkPreviewResponse {
  url: string;
  title: string;
  summary: string;
  domain: string;
  kind: "video" | "article";
  thumbnail_preview_url: string | null;
}

export interface CreateFieldNoteInput {
  url: string;
  title: string;
  summary: string;
  note: string;
  tags: string[];
}

export interface UpdateFieldNoteInput {
  title?: string;
  summary?: string;
  note?: string;
  tags?: string[];
}

function authHeaders(): Record<string, string> {
  const token = getStoredIdToken();
  if (token) {
    return { Authorization: `Bearer ${token}` };
  }
  if (isDevOwnerEnabled()) {
    return { "X-Dev-Owner": "true" };
  }
  return {};
}

export async function fetchFeedManifest(signal?: AbortSignal): Promise<FieldNotesManifest | null> {
  const resp = await fetch("/feed/manifest.json", {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-cache",
    signal,
  });
  if (resp.status === 404) {
    return null;
  }
  if (!resp.ok) {
    throw new Error("Unable to load Field Notes manifest.");
  }
  return (await resp.json()) as FieldNotesManifest;
}

export async function fetchFeedPage(
  page: number,
  signal?: AbortSignal
): Promise<FieldNotesPage | null> {
  const resp = await fetch(`/feed/page-${page}.json`, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-cache",
    signal,
  });
  if (resp.status === 404) {
    return null;
  }
  if (!resp.ok) {
    throw new Error(`Unable to load Field Notes page ${page}.`);
  }
  return (await resp.json()) as FieldNotesPage;
}

export async function verifyOwnerSession(): Promise<{ email: string; mode: string }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/auth/me`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      ...authHeaders(),
    },
  });
  if (!resp.ok) {
    throw new Error("Owner authentication failed.");
  }
  return (await resp.json()) as { email: string; mode: string };
}

export async function previewNoteLink(url: string): Promise<LinkPreviewResponse> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/notes/preview`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify({ url }),
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to fetch preview for this URL.");
  }
  return data as LinkPreviewResponse;
}

export async function createFieldNote(
  input: CreateFieldNoteInput
): Promise<{ note: FieldNote; manifest: FieldNotesManifest }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/notes`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify(input),
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to publish Field Note.");
  }
  return data as { note: FieldNote; manifest: FieldNotesManifest };
}

export async function updateFieldNote(
  noteId: string,
  input: UpdateFieldNoteInput
): Promise<{ note: FieldNote; manifest: FieldNotesManifest }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/notes/${encodeURIComponent(noteId)}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify(input),
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to update Field Note.");
  }
  return data as { note: FieldNote; manifest: FieldNotesManifest };
}

export async function deleteFieldNote(noteId: string): Promise<FieldNotesManifest> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/notes/${encodeURIComponent(noteId)}`, {
    method: "DELETE",
    headers: {
      Accept: "application/json",
      ...authHeaders(),
    },
  });
  const data = (await resp.json().catch(() => ({}))) as {
    detail?: string;
    manifest?: FieldNotesManifest;
  };
  if (!resp.ok || !data.manifest) {
    throw new Error(data.detail || "Unable to delete Field Note.");
  }
  return data.manifest;
}
