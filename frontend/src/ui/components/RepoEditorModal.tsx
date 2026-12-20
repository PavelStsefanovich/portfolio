import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import type { FieldNotesManifest } from "../../logic/notesApi";
import {
  createFeaturedRepo,
  updateFeaturedRepo,
  type FeaturedRepo,
  type RepoIcon,
} from "../../logic/reposApi";

interface RepoEditorModalProps {
  open: boolean;
  editingRepo: FeaturedRepo | null;
  onClose: () => void;
  onSaved: (manifest: FieldNotesManifest) => void;
}

const ICON_OPTIONS: { value: RepoIcon; label: string }[] = [
  { value: "zap", label: "Zap (Web / Serverless)" },
  { value: "layers", label: "Layers (Infrastructure)" },
  { value: "shield", label: "Shield (Security / Crypto)" },
  { value: "terminal", label: "Terminal (CLI / Automation)" },
  { value: "code", label: "Code (Library / SDK)" },
  { value: "database", label: "Database (Data / Storage)" },
];

export function RepoEditorModal({
  open,
  editingRepo,
  onClose,
  onSaved,
}: RepoEditorModalProps) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [language, setLanguage] = useState("");
  const [icon, setIcon] = useState<RepoIcon>("layers");
  const [description, setDescription] = useState("");
  const [highlightsRaw, setHighlightsRaw] = useState("");
  const [pinned, setPinned] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (editingRepo) {
      setName(editingRepo.name);
      setUrl(editingRepo.url);
      setLanguage(editingRepo.language);
      setIcon(editingRepo.icon);
      setDescription(editingRepo.description);
      setHighlightsRaw(editingRepo.highlights.join(", "));
      setPinned(editingRepo.pinned);
    } else {
      setName("");
      setUrl("");
      setLanguage("");
      setIcon("layers");
      setDescription("");
      setHighlightsRaw("");
      setPinned(false);
    }
  }, [open, editingRepo]);

  if (!open) return null;

  const parsedHighlights = highlightsRaw
    .split(",")
    .map((h) => h.trim())
    .filter(Boolean);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      const payload = {
        name: name.trim(),
        url: url.trim(),
        language: language.trim(),
        icon,
        description: description.trim(),
        highlights: parsedHighlights,
        pinned,
      };
      const result = editingRepo
        ? await updateFeaturedRepo(editingRepo.id, payload)
        : await createFeaturedRepo(payload);
      onSaved(result.manifest);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save Featured Repository.");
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
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="repo-modal-title">
        <div className="modal-header">
          <div>
            <h2 id="repo-modal-title" className="modal-title">
              {editingRepo ? "Edit Featured Repository" : "Add Featured Repository"}
            </h2>
            <p className="modal-subtitle">
              Stored in content bucket &amp; embedded in manifest (zero git commits)
            </p>
          </div>
          <button
            type="button"
            className="btn btn-icon"
            onClick={onClose}
            aria-label="Close repository editor"
          >
            <X size={16} />
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          <div className="form-row-2">
            <div>
              <label className="field-label" htmlFor="repo-name">
                Repository Name *
              </label>
              <input
                id="repo-name"
                className="field-input"
                type="text"
                required
                placeholder="my-project"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>

            <div>
              <label className="field-label" htmlFor="repo-language">
                Language / Stack *
              </label>
              <input
                id="repo-language"
                className="field-input"
                type="text"
                required
                placeholder="Python / TypeScript"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
              />
            </div>
          </div>

          <div className="form-row-2">
            <div>
              <label className="field-label" htmlFor="repo-url">
                Repository URL *
              </label>
              <input
                id="repo-url"
                className="field-input"
                type="url"
                required
                placeholder="https://github.com/..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
            </div>

            <div>
              <label className="field-label" htmlFor="repo-icon">
                Icon
              </label>
              <select
                id="repo-icon"
                className="field-input"
                value={icon}
                onChange={(e) => setIcon(e.target.value as RepoIcon)}
              >
                {ICON_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="field-label" htmlFor="repo-description">
              Description *
            </label>
            <textarea
              id="repo-description"
              className="field-input"
              rows={3}
              required
              placeholder="Concise summary of architecture and purpose..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="repo-highlights">
              Highlights (comma-separated, up to 6)
            </label>
            <input
              id="repo-highlights"
              className="field-input"
              type="text"
              placeholder="CloudFront OAC, ARM64 Lambda, OpenTofu"
              value={highlightsRaw}
              onChange={(e) => setHighlightsRaw(e.target.value)}
            />
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={pinned}
              onChange={(e) => setPinned(e.target.checked)}
            />
            <span>Pin to top of Featured Repositories</span>
          </label>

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
              {saving ? "Saving..." : editingRepo ? "Save Changes" : "Add Repository"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
