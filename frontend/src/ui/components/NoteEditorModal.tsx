import { useEffect, useState, type FormEvent } from "react";
import { Loader2, Sparkles, X } from "lucide-react";
import {
  createFieldNote,
  previewNoteLink,
  updateFieldNote,
  type FieldNote,
  type FieldNotesManifest,
} from "../../logic/notesApi";

interface NoteEditorModalProps {
  open: boolean;
  editingNote: FieldNote | null;
  onClose: () => void;
  onSaved: (manifest: FieldNotesManifest) => void;
}

export function NoteEditorModal({
  open,
  editingNote,
  onClose,
  onSaved,
}: NoteEditorModalProps) {
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [noteText, setNoteText] = useState("");
  const [tagsRaw, setTagsRaw] = useState("");
  const [pinned, setPinned] = useState(false);
  const [previewThumb, setPreviewThumb] = useState<string | null>(null);
  const [fetchingPreview, setFetchingPreview] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (editingNote) {
      setUrl(editingNote.url);
      setTitle(editingNote.title);
      setSummary(editingNote.summary);
      setNoteText(editingNote.note);
      setTagsRaw(editingNote.tags.join(", "));
      setPinned(Boolean(editingNote.pinned));
      setPreviewThumb(editingNote.thumbnail_path);
    } else {
      setUrl("");
      setTitle("");
      setSummary("");
      setNoteText("");
      setTagsRaw("");
      setPinned(false);
      setPreviewThumb(null);
    }
  }, [open, editingNote]);

  if (!open) {
    return null;
  }

  const parsedTags = tagsRaw
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);

  const handleFetchPreview = async () => {
    if (!url.trim()) {
      setError("Paste a URL first to fetch its preview.");
      return;
    }
    setError("");
    setFetchingPreview(true);
    try {
      const preview = await previewNoteLink(url.trim());
      setUrl(preview.url);
      if (!title.trim()) setTitle(preview.title);
      if (!summary.trim()) setSummary(preview.summary);
      setPreviewThumb(preview.thumbnail_preview_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch link preview.");
    } finally {
      setFetchingPreview(false);
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      const result = editingNote
        ? await updateFieldNote(editingNote.id, {
            title: title.trim() || editingNote.title,
            summary: summary.trim(),
            note: noteText.trim(),
            tags: parsedTags,
            pinned,
          })
        : await createFieldNote({
            url: url.trim(),
            title: title.trim(),
            summary: summary.trim(),
            note: noteText.trim(),
            tags: parsedTags,
            pinned,
          });
      onSaved(result.manifest);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save Field Note.");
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
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="note-modal-title">
        <div className="modal-header">
          <div>
            <h2 id="note-modal-title" className="modal-title">
              {editingNote ? "Edit Field Note" : "Publish Field Note"}
            </h2>
            <p className="modal-subtitle">
              Stored in content bucket &amp; served via edge cache (zero git commits)
            </p>
          </div>
          <button
            type="button"
            className="btn btn-icon"
            onClick={onClose}
            aria-label="Close editor"
          >
            <X size={16} />
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          <div>
            <label className="field-label" htmlFor="note-url">
              Resource URL *
            </label>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                id="note-url"
                className="field-input"
                type="url"
                required
                disabled={Boolean(editingNote)}
                placeholder="https://youtu.be/..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
              {!editingNote && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void handleFetchPreview()}
                  disabled={fetchingPreview}
                  style={{ flexShrink: 0 }}
                >
                  {fetchingPreview ? <Loader2 size={14} /> : <Sparkles size={14} />}
                  <span>Fetch</span>
                </button>
              )}
            </div>
          </div>

          {previewThumb && (
            <div className="note-thumb-wrap" style={{ borderRadius: 12, border: "1px solid var(--border)" }}>
              <img src={previewThumb} alt="Link preview thumbnail" className="note-thumb-img" />
            </div>
          )}

          <div>
            <label className="field-label" htmlFor="note-title">
              Title {editingNote ? "*" : "(auto-fetched if blank)"}
            </label>
            <input
              id="note-title"
              className="field-input"
              type="text"
              required={Boolean(editingNote)}
              placeholder="Video or article title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="note-commentary">
              Your Commentary / Why It’s Worth Saving
            </label>
            <textarea
              id="note-commentary"
              className="field-input"
              rows={3}
              placeholder="Short personal takeaway or context..."
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="note-tags">
              Tags (comma-separated, up to 6)
            </label>
            <input
              id="note-tags"
              className="field-input"
              type="text"
              placeholder="AI, AWS, Security"
              value={tagsRaw}
              onChange={(e) => setTagsRaw(e.target.value)}
            />
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={pinned}
              onChange={(e) => setPinned(e.target.checked)}
            />
            <span>Pin to top of Field Notes</span>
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
              {saving ? "Publishing..." : editingNote ? "Save Changes" : "Publish Note"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
