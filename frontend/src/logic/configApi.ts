import { APP_CONFIG } from "../config/env";
import type { CraftItem, ProfileConfig } from "../data/siteContent";
import { authHeaders } from "./authHeaders";
import type { FieldNotesManifest } from "./notesApi";
import type { FeaturedRepo } from "./reposApi";

export interface PortfolioConfigExport {
  version: number;
  kind: "portfolio-config";
  exported_at: string;
  profile: ProfileConfig;
  craft: CraftItem[];
  repos: FeaturedRepo[];
  notes: Record<string, unknown>[];
}

export interface PortfolioConfigImportPayload {
  profile?: ProfileConfig;
  craft?: CraftItem[];
  repos?: Record<string, unknown>[];
  notes?: Record<string, unknown>[];
}

export interface PortfolioConfigImportResult {
  profile_updated: boolean;
  craft_updated: boolean;
  repos_added: number;
  repos_skipped: number;
  notes_added: number;
  notes_skipped: number;
  manifest: FieldNotesManifest;
}

export async function updateProfile(
  profile: ProfileConfig
): Promise<{ profile: ProfileConfig; manifest: FieldNotesManifest }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/profile`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify(profile),
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to update profile.");
  }
  return data as { profile: ProfileConfig; manifest: FieldNotesManifest };
}

export async function exportPortfolioConfig(): Promise<PortfolioConfigExport> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/config/export`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      ...authHeaders(),
    },
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to export portfolio config.");
  }
  return data as PortfolioConfigExport;
}

export async function importPortfolioConfig(
  mode: "merge" | "replace",
  payload: PortfolioConfigImportPayload
): Promise<PortfolioConfigImportResult> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/config/import`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify({ mode, ...payload }),
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to import portfolio config.");
  }
  return data as PortfolioConfigImportResult;
}
