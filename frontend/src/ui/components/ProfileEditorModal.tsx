import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import type { ProfileConfig } from "../../data/siteContent";
import { updateProfile } from "../../logic/configApi";
import type { FieldNotesManifest } from "../../logic/notesApi";

interface ProfileEditorModalProps {
  open: boolean;
  profile: ProfileConfig;
  onClose: () => void;
  onSaved: (profile: ProfileConfig, manifest: FieldNotesManifest) => void;
}

export function ProfileEditorModal({ open, profile, onClose, onSaved }: ProfileEditorModalProps) {
  const [draft, setDraft] = useState<ProfileConfig>(() => ({ ...profile }));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setDraft({ ...profile });
  }, [open, profile]);

  if (!open) return null;

  const setField = <K extends keyof ProfileConfig>(key: K, value: ProfileConfig[K]) => {
    setDraft((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      const result = await updateProfile({
        name: draft.name.trim(),
        domain: draft.domain.trim(),
        city: draft.city.trim(),
        location: draft.location.trim(),
        roleLine: draft.roleLine.trim(),
        bio: draft.bio.trim(),
        experienceTagline: draft.experienceTagline.trim(),
        githubUrl: draft.githubUrl.trim(),
        linkedinUrl: draft.linkedinUrl.trim(),
      });
      onSaved(result.profile, result.manifest);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update profile.");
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
        aria-labelledby="profile-modal-title"
        style={{ maxWidth: 580 }}
      >
        <div className="modal-header">
          <div>
            <h2 id="profile-modal-title" className="modal-title">
              Edit Profile
            </h2>
            <p className="modal-subtitle">
              Updates Header, Hero, Craft footnote, Projects link &amp; Footer via manifest
            </p>
          </div>
          <button
            type="button"
            className="btn btn-icon"
            onClick={onClose}
            aria-label="Close profile editor"
          >
            <X size={16} />
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          <div className="form-row-2">
            <div>
              <label className="field-label" htmlFor="profile-name">
                Name *
              </label>
              <input
                id="profile-name"
                className="field-input"
                type="text"
                required
                value={draft.name}
                onChange={(e) => setField("name", e.target.value)}
              />
            </div>
            <div>
              <label className="field-label" htmlFor="profile-domain">
                Domain *
              </label>
              <input
                id="profile-domain"
                className="field-input"
                type="text"
                required
                value={draft.domain}
                onChange={(e) => setField("domain", e.target.value)}
              />
            </div>
          </div>

          <div className="form-row-2">
            <div>
              <label className="field-label" htmlFor="profile-city">
                City *
              </label>
              <input
                id="profile-city"
                className="field-input"
                type="text"
                required
                value={draft.city}
                onChange={(e) => setField("city", e.target.value)}
              />
            </div>
            <div>
              <label className="field-label" htmlFor="profile-location">
                Location Line *
              </label>
              <input
                id="profile-location"
                className="field-input"
                type="text"
                required
                value={draft.location}
                onChange={(e) => setField("location", e.target.value)}
              />
            </div>
          </div>

          <div className="form-row-2">
            <div>
              <label className="field-label" htmlFor="profile-role">
                Role Line *
              </label>
              <input
                id="profile-role"
                className="field-input"
                type="text"
                required
                value={draft.roleLine}
                onChange={(e) => setField("roleLine", e.target.value)}
              />
            </div>
            <div>
              <label className="field-label" htmlFor="profile-tagline">
                Experience Tagline *
              </label>
              <input
                id="profile-tagline"
                className="field-input"
                type="text"
                required
                value={draft.experienceTagline}
                onChange={(e) => setField("experienceTagline", e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="field-label" htmlFor="profile-bio">
              Bio *
            </label>
            <textarea
              id="profile-bio"
              className="field-input"
              rows={3}
              required
              value={draft.bio}
              onChange={(e) => setField("bio", e.target.value)}
            />
          </div>

          <div className="form-row-2">
            <div>
              <label className="field-label" htmlFor="profile-github">
                GitHub URL *
              </label>
              <input
                id="profile-github"
                className="field-input"
                type="url"
                required
                value={draft.githubUrl}
                onChange={(e) => setField("githubUrl", e.target.value)}
              />
            </div>
            <div>
              <label className="field-label" htmlFor="profile-linkedin">
                LinkedIn URL *
              </label>
              <input
                id="profile-linkedin"
                className="field-input"
                type="url"
                required
                value={draft.linkedinUrl}
                onChange={(e) => setField("linkedinUrl", e.target.value)}
              />
            </div>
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
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Saving..." : "Save Profile"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
