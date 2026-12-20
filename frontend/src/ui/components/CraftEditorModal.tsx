import { useEffect, useState, type FormEvent } from "react";
import { ArrowDown, ArrowUp, X } from "lucide-react";
import type { CraftItem } from "../../data/siteContent";
import { updateCurrentCraft } from "../../logic/craftApi";
import type { FieldNotesManifest } from "../../logic/notesApi";

interface CraftEditorModalProps {
  open: boolean;
  items: readonly CraftItem[];
  onClose: () => void;
  onSaved: (craft: CraftItem[], manifest: FieldNotesManifest) => void;
}

const TONE_OPTIONS: { value: CraftItem["tone"]; label: string }[] = [
  { value: "sky", label: "Sky" },
  { value: "indigo", label: "Indigo" },
  { value: "emerald", label: "Emerald" },
  { value: "amber", label: "Amber" },
];

export function CraftEditorModal({ open, items, onClose, onSaved }: CraftEditorModalProps) {
  const [draft, setDraft] = useState<CraftItem[]>(() => items.map((item) => ({ ...item })));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setDraft(items.map((item) => ({ ...item })));
  }, [open, items]);

  if (!open) return null;

  const updateRow = (index: number, patch: Partial<CraftItem>) => {
    setDraft((prev) => prev.map((row, idx) => (idx === index ? { ...row, ...patch } : row)));
  };

  const moveRow = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    if (target < 0 || target >= draft.length) return;
    setDraft((prev) => {
      const next = [...prev];
      const [moved] = next.splice(index, 1);
      next.splice(target, 0, moved);
      return next;
    });
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    const cleaned = draft.map((row) => ({
      tag: row.tag.trim(),
      tone: row.tone,
      summary: row.summary.trim(),
    }));
    if (cleaned.some((row) => !row.tag || !row.summary)) {
      setError("All 4 rows require both a short tag and a summary.");
      return;
    }

    setSaving(true);
    try {
      const result = await updateCurrentCraft(cleaned);
      onSaved(result.craft, result.manifest);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save Current Craft.");
    } finally {
      setSaving(false);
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
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="craft-modal-title"
        style={{ maxWidth: 580 }}
      >
        <div className="modal-header">
          <div>
            <h2 id="craft-modal-title" className="modal-title">
              Edit Current Craft
            </h2>
            <p className="modal-subtitle">
              Fixed 4-item snapshot embedded in manifest (zero git commits)
            </p>
          </div>
          <button
            type="button"
            className="btn btn-icon"
            onClick={onClose}
            aria-label="Close Current Craft editor"
          >
            <X size={16} />
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          {draft.map((row, idx) => (
            <div key={idx} className="craft-editor-row">
              <div className="craft-editor-top">
                <span className={`craft-pill tone-${row.tone}`}>{row.tag.trim() || "Tag"}</span>
                <div className="owner-actions">
                  <button
                    type="button"
                    className="btn btn-icon btn-sm"
                    onClick={() => moveRow(idx, -1)}
                    disabled={idx === 0}
                    aria-label={`Move row ${idx + 1} up`}
                    title="Move up"
                  >
                    <ArrowUp size={13} />
                  </button>
                  <button
                    type="button"
                    className="btn btn-icon btn-sm"
                    onClick={() => moveRow(idx, 1)}
                    disabled={idx === draft.length - 1}
                    aria-label={`Move row ${idx + 1} down`}
                    title="Move down"
                  >
                    <ArrowDown size={13} />
                  </button>
                </div>
              </div>

              <div className="form-row-2">
                <div>
                  <label className="field-label" htmlFor={`craft-tag-${idx}`}>
                    Tag {idx + 1} *
                  </label>
                  <input
                    id={`craft-tag-${idx}`}
                    className="field-input"
                    type="text"
                    required
                    maxLength={12}
                    value={row.tag}
                    onChange={(e) => updateRow(idx, { tag: e.target.value })}
                  />
                </div>
                <div>
                  <label className="field-label" htmlFor={`craft-tone-${idx}`}>
                    Color Tone
                  </label>
                  <select
                    id={`craft-tone-${idx}`}
                    className="field-input"
                    value={row.tone}
                    onChange={(e) =>
                      updateRow(idx, { tone: e.target.value as CraftItem["tone"] })
                    }
                  >
                    {TONE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="field-label" htmlFor={`craft-summary-${idx}`}>
                  Summary *
                </label>
                <input
                  id={`craft-summary-${idx}`}
                  className="field-input"
                  type="text"
                  required
                  maxLength={160}
                  value={row.summary}
                  onChange={(e) => updateRow(idx, { summary: e.target.value })}
                />
              </div>
            </div>
          ))}

          {error && (
            <div className="alert-error" role="alert">
              {error}
            </div>
          )}

          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Saving..." : "Save Current Craft"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
