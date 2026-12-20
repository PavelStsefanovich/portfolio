import { APP_CONFIG } from "../config/env";
import type { CraftItem } from "../data/siteContent";
import { authHeaders } from "./authHeaders";
import type { FieldNotesManifest } from "./notesApi";

export async function updateCurrentCraft(
  items: CraftItem[]
): Promise<{ craft: CraftItem[]; manifest: FieldNotesManifest }> {
  const resp = await fetch(`${APP_CONFIG.apiBaseUrl}/admin/craft`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify({ items }),
  });
  const data = (await resp.json().catch(() => ({}))) as { detail?: string };
  if (!resp.ok) {
    throw new Error(data.detail || "Unable to update Current Craft.");
  }
  return data as { craft: CraftItem[]; manifest: FieldNotesManifest };
}
