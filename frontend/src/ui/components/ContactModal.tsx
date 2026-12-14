import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Loader2, ShieldCheck, X } from "lucide-react";
import { CONTACT_TOPICS, type ContactTopicId } from "../../data/siteContent";
import {
  fetchContactChallenge,
  submitContactForm,
  topicRequiresCompany,
  validateContactDraft,
  type ContactFormDraft,
} from "../../logic/contactApi";
import { solvePowChallenge, type PowSolutionPayload } from "../../logic/powSolver";

interface ContactModalProps {
  open: boolean;
  onClose: () => void;
}

const INITIAL_DRAFT: ContactFormDraft = {
  name: "",
  email: "",
  topic: "recruiting",
  company: "",
  message: "",
  website_url: "",
};

export function ContactModal({ open, onClose }: ContactModalProps) {
  const [draft, setDraft] = useState<ContactFormDraft>(INITIAL_DRAFT);
  const [powSolution, setPowSolution] = useState<PowSolutionPayload | null>(null);
  const [powStatus, setPowStatus] = useState<"idle" | "solving" | "ready" | "error">("idle");
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [challengeCycle, setChallengeCycle] = useState(0);

  useEffect(() => {
    if (!open) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (!open || successMessage) {
      return;
    }

    const controller = new AbortController();
    setPowSolution(null);
    setPowStatus("solving");

    void (async () => {
      try {
        const challenge = await fetchContactChallenge(controller.signal);
        const solved = await solvePowChallenge(challenge, controller.signal);
        if (!controller.signal.aborted) {
          setPowSolution(solved);
          setPowStatus("ready");
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        if (!controller.signal.aborted) {
          setPowStatus("error");
        }
      }
    })();

    return () => controller.abort();
  }, [open, challengeCycle, successMessage]);

  if (!open) {
    return null;
  }

  const companyRequired = topicRequiresCompany(draft.topic);

  const handleClose = () => {
    setErrorMessage("");
    setSuccessMessage("");
    onClose();
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setErrorMessage("");

    const validationError = validateContactDraft(draft);
    if (validationError) {
      setErrorMessage(validationError);
      return;
    }

    if (!powSolution) {
      setErrorMessage("Verification is still completing. Please wait a moment and retry.");
      if (powStatus === "error") {
        setChallengeCycle((prev) => prev + 1);
      }
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitContactForm({
        ...draft,
        name: draft.name.trim(),
        email: draft.email.trim(),
        company: draft.company.trim(),
        message: draft.message.trim(),
        pow: powSolution,
      });
      setSuccessMessage(result.message);
      setDraft(INITIAL_DRAFT);
      setPowSolution(null);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to send message.");
      // Refresh PoW challenge after a failed submission so expired/used challenges rotate cleanly.
      setChallengeCycle((prev) => prev + 1);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          handleClose();
        }
      }}
    >
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="contact-modal-title"
      >
        <div className="modal-header">
          <div>
            <h2 id="contact-modal-title" className="modal-title">
              Send a Message to Pavel
            </h2>
            <p className="modal-subtitle">
              Delivered via serverless API — zero personal email exposed
            </p>
          </div>
          <button
            type="button"
            className="btn btn-icon"
            onClick={handleClose}
            aria-label="Close contact dialog"
          >
            <X size={16} />
          </button>
        </div>

        {successMessage ? (
          <div className="alert-success">
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
              <CheckCircle2 size={18} />
              <span>Message Delivered</span>
            </div>
            <p>{successMessage}</p>
            <div className="modal-actions">
              <button type="button" className="btn btn-primary" onClick={handleClose}>
                Done
              </button>
            </div>
          </div>
        ) : (
          <form className="modal-form" onSubmit={handleSubmit} noValidate>
            <div className="honeypot-field" aria-hidden="true">
              <label htmlFor="contact-website-url">Website URL</label>
              <input
                id="contact-website-url"
                name="website_url"
                type="text"
                tabIndex={-1}
                autoComplete="off"
                value={draft.website_url}
                onChange={(e) => setDraft({ ...draft, website_url: e.target.value })}
              />
            </div>

            <div className="form-row-2">
              <div>
                <label className="field-label" htmlFor="contact-name">
                  Your Name *
                </label>
                <input
                  id="contact-name"
                  className="field-input"
                  type="text"
                  required
                  placeholder="Alex Rivera"
                  value={draft.name}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                />
              </div>
              <div>
                <label className="field-label" htmlFor="contact-email">
                  Email *
                </label>
                <input
                  id="contact-email"
                  className="field-input"
                  type="email"
                  required
                  placeholder="alex@company.com"
                  value={draft.email}
                  onChange={(e) => setDraft({ ...draft, email: e.target.value })}
                />
              </div>
            </div>

            <div className="form-row-2">
              <div>
                <label className="field-label" htmlFor="contact-topic">
                  Topic / Reason *
                </label>
                <select
                  id="contact-topic"
                  className="field-input"
                  value={draft.topic}
                  onChange={(e) =>
                    setDraft({ ...draft, topic: e.target.value as ContactTopicId })
                  }
                >
                  {CONTACT_TOPICS.map((topic) => (
                    <option key={topic.id} value={topic.id}>
                      {topic.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="field-label" htmlFor="contact-company">
                  Company / Org {companyRequired ? "*" : "(Optional)"}
                </label>
                <input
                  id="contact-company"
                  className="field-input"
                  type="text"
                  required={companyRequired}
                  placeholder="Acme Cloud"
                  value={draft.company}
                  onChange={(e) => setDraft({ ...draft, company: e.target.value })}
                />
              </div>
            </div>

            <div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <label className="field-label" htmlFor="contact-message">
                  Message *
                </label>
                <span className="tile-footnote">{draft.message.trim().length}/3000</span>
              </div>
              <textarea
                id="contact-message"
                className="field-input"
                rows={4}
                required
                placeholder="Share a bit of context (role, architecture topic, or question)..."
                value={draft.message}
                onChange={(e) => setDraft({ ...draft, message: e.target.value })}
              />
            </div>

            <div className={`pow-status ${powStatus === "ready" ? "ready" : ""}`}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                {powStatus === "ready" ? (
                  <ShieldCheck size={15} />
                ) : (
                  <Loader2 size={15} />
                )}
                <span>
                  {powStatus === "ready"
                    ? "Self-hosted SHA-256 Proof-of-Work verified"
                    : powStatus === "error"
                      ? "Verification service unavailable — click Send to retry"
                      : "Running lightweight browser Proof-of-Work..."}
                </span>
              </span>
              <span className="mini-tag">0 3rd-party</span>
            </div>

            {errorMessage && (
              <div className="alert-error" role="alert">
                {errorMessage}
              </div>
            )}

            <div className="modal-actions">
              <button type="button" className="btn" onClick={handleClose}>
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting || powStatus === "solving"}
              >
                {submitting ? "Sending..." : "Send Message"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
