import { APP_CONFIG } from "../config/env";
import { authHeaders } from "./authHeaders";
import type { FieldNotesManifest } from "./notesApi";

export type RepoIcon = "layers" | "shield" | "terminal" | "zap" | "code" | "database";

export interface FeaturedRepo {
  id: string;
  name: string;
  language: string;
  description: string;
  url: string;
  icon: RepoIcon;
  highlights: string[];
  pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreateFeaturedRepoInput {
  name: string;
  language: string;
  description: string;
  url: string;
  icon: RepoIcon;
  highlights: string[];
  pinned?: boolean;
}

export interface UpdateFeaturedRepoInput {
  name?: string;
  language?: string;
  description?: string;
  url?: string;
  icon?: RepoIcon;
  highlights?: string[];
  pinned?: boolean;
}

export async function createFeaturedRepo(
  input: CreateFeaturedRepoInput
): Promise<{ repo: FeaturedRepo; manifest: FieldNotesManifest }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/repos`, {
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
    throw new Error(data.detail || "Unable to publish Featured Repository.");
  }
  return data as { repo: FeaturedRepo; manifest: FieldNotesManifest };
}

export async function updateFeaturedRepo(
  repoId: string,
  input: UpdateFeaturedRepoInput
): Promise<{ repo: FeaturedRepo; manifest: FieldNotesManifest }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/repos/${encodeURIComponent(repoId)}`, {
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
    throw new Error(data.detail || "Unable to update Featured Repository.");
  }
  return data as { repo: FeaturedRepo; manifest: FieldNotesManifest };
}

export async function deleteFeaturedRepo(repoId: string): Promise<FieldNotesManifest> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/repos/${encodeURIComponent(repoId)}`, {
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
    throw new Error(data.detail || "Unable to delete Featured Repository.");
  }
  return data.manifest;
}

export async function reorderFeaturedRepos(orderedIds: string[]): Promise<FieldNotesManifest> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/repos/reorder`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify({ ordered_ids: orderedIds }),
  });
  const data = (await resp.json().catch(() => ({}))) as {
    detail?: string;
    manifest?: FieldNotesManifest;
  };
  if (!resp.ok || !data.manifest) {
    throw new Error(data.detail || "Unable to reorder Featured Repositories.");
  }
  return data.manifest;
}
