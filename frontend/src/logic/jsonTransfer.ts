import type { PortfolioConfigImportPayload } from "./configApi";

export function downloadJsonFile(filename: string, data: unknown): void {
  const blob = new Blob([`${JSON.stringify(data, null, 2)}\n`], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export interface ParsedPortfolioConfig {
  payload: PortfolioConfigImportPayload;
  summary: string;
}

export function parsePortfolioConfigPayload(rawText: string): ParsedPortfolioConfig {
  const trimmed = rawText.trim();
  if (!trimmed) {
    throw new Error("Paste JSON or choose a .json file to import.");
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(trimmed);
  } catch {
    throw new Error("Invalid JSON syntax.");
  }

  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error(
      "Config JSON must be an object containing one or more of: profile, craft, repos, notes."
    );
  }

  const obj = parsed as Record<string, unknown>;
  const payload: PortfolioConfigImportPayload = {};
  const parts: string[] = [];

  if (obj.profile !== undefined && obj.profile !== null) {
    if (typeof obj.profile !== "object" || Array.isArray(obj.profile)) {
      throw new Error('"profile" must be a JSON object.');
    }
    payload.profile = obj.profile as PortfolioConfigImportPayload["profile"];
    parts.push("profile");
  }

  if (obj.craft !== undefined && obj.craft !== null) {
    if (!Array.isArray(obj.craft) || obj.craft.length !== 4) {
      throw new Error('"craft" must be an array of exactly 4 items.');
    }
    payload.craft = obj.craft as PortfolioConfigImportPayload["craft"];
    parts.push("4 craft items");
  }

  if (obj.repos !== undefined && obj.repos !== null) {
    if (!Array.isArray(obj.repos)) {
      throw new Error('"repos" must be an array.');
    }
    payload.repos = obj.repos as Record<string, unknown>[];
    parts.push(`${obj.repos.length} repo${obj.repos.length === 1 ? "" : "s"}`);
  }

  if (obj.notes !== undefined && obj.notes !== null) {
    if (!Array.isArray(obj.notes)) {
      throw new Error('"notes" must be an array.');
    }
    payload.notes = obj.notes as Record<string, unknown>[];
    parts.push(`${obj.notes.length} note${obj.notes.length === 1 ? "" : "s"}`);
  }

  if (parts.length === 0) {
    throw new Error(
      "Config JSON must include at least one section: profile, craft, repos, or notes."
    );
  }

  return { payload, summary: parts.join(", ") };
}
