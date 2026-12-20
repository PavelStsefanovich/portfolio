import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { Upload, X } from "lucide-react";
import type { PortfolioConfigImportPayload } from "../../logic/configApi";
import { parsePortfolioConfigPayload } from "../../logic/jsonTransfer";

interface JsonImportModalProps {
  open: boolean;
  onClose: () => void;
  onImport: (mode: "merge" | "replace", payload: PortfolioConfigImportPayload) => Promise<string>;
}

export function JsonImportModal({ open, onClose, onImport }: JsonImportModalProps) {
  const [rawJson, setRawJson] = useState("");
  const [mode, setMode] = useState<"merge" | "replace">("merge");
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setRawJson("");
    setMode("merge");
    setError("");
  }, [open]);

  if (!open) return null;

  let detectedSummary: string | null = null;
  if (rawJson.trim()) {
    try {
      detectedSummary = parsePortfolioConfigPayload(rawJson).summary;
    } catch {
      detectedSummary = null;
    }
  }

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      setRawJson(text);
      setError("");
    } catch {
      setError("Could not read selected file.");
    } finally {
      event.target.value = "";
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    let parsed;
    try {
      parsed = parsePortfolioConfigPayload(rawJson);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid config JSON.");
      return;
    }

    setImporting(true);
    try {
      await onImport(mode, parsed.payload);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed.");
    } finally {
      setImporting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="import-modal-title">
        <div className="modal-header">
          <div>
            <h2 id="import-modal-title" className="modal-title">
              Import Portfolio Config
            </h2>
            <p className="modal-subtitle">
              Upload or paste <code>portfolio-config.json</code> (profile, craft, repos &amp; notes)
            </p>
          </div>
          <button
            type="button"
            className="btn btn-icon"
            onClick={onClose}
            aria-label="Close import dialog"
          >
            <X size={16} />
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 10,
            }}
          >
            <label className="btn btn-sm" style={{ cursor: "pointer" }}>
              <Upload size={14} />
              <span>Choose .json file</span>
              <input
                type="file"
                accept=".json,application/json"
                onChange={(e) => void handleFileChange(e)}
                style={{ display: "none" }}
              />
            </label>

            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <label className="field-label" htmlFor="import-mode" style={{ margin: 0 }}>
                Mode:
              </label>
              <select
                id="import-mode"
                className="field-input"
                value={mode}
                onChange={(e) => setMode(e.target.value as "merge" | "replace")}
                style={{ width: "auto", padding: "6px 10px", fontSize: "0.8rem" }}
              >
                <option value="merge">Merge (skip duplicate repos/notes)</option>
                <option value="replace">Replace included sections</option>
              </select>
            </div>
          </div>

          <div>
            <label className="field-label" htmlFor="import-json-text">
              JSON payload {detectedSummary ? `(${detectedSummary})` : ""}
            </label>
            <textarea
              id="import-json-text"
              className="field-input"
              rows={9}
              placeholder='{ "profile": {...}, "craft": [...], "repos": [...], "notes": [...] }'
              value={rawJson}
              onChange={(e) => setRawJson(e.target.value)}
              style={{ fontFamily: "var(--font-mono)", fontSize: "0.78rem" }}
            />
          </div>

          {error && (
            <div className="alert-error" role="alert">
              {error}
            </div>
          )}

          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={importing}>
              {importing ? "Importing..." : mode === "replace" ? "Replace & Import" : "Import Config"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
