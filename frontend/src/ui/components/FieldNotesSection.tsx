import { useEffect, useRef } from "react";
import { ArrowUpRight, Bookmark, Loader2, Pencil, Play, Plus, Trash2 } from "lucide-react";
import type { FieldNote } from "../../logic/notesApi";

interface FieldNotesSectionProps {
  notes: FieldNote[];
  tags: string[];
  selectedTag: string;
  onSelectTag: (tag: string) => void;
  hasMore: boolean;
  loadingInitial: boolean;
  loadingMore: boolean;
  loadError: string;
  onLoadMore: () => void;
  isOwner: boolean;
  onAddNote: () => void;
  onEditNote: (note: FieldNote) => void;
  onDeleteNote: (note: FieldNote) => void;
}

function formatShortDate(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "";
  return parsed.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function FieldNotesSection({
  notes,
  tags,
  selectedTag,
  onSelectTag,
  hasMore,
  loadingInitial,
  loadingMore,
  loadError,
  onLoadMore,
  isOwner,
  onAddNote,
  onEditNote,
  onDeleteNote,
}: FieldNotesSectionProps) {
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!hasMore || loadingMore || typeof IntersectionObserver === "undefined") {
      return;
    }
    const target = sentinelRef.current;
    if (!target) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          onLoadMore();
        }
      },
      { rootMargin: "240px" }
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [hasMore, loadingMore, onLoadMore]);

  const filteredNotes =
    selectedTag === "ALL"
      ? notes
      : notes.filter((item) =>
          item.tags.some((t) => t.toLowerCase() === selectedTag.toLowerCase())
        );

  return (
    <section id="field-notes" className="notes-section" aria-labelledby="field-notes-heading">
      <div className="notes-controls">
        <div>
          <h2 id="field-notes-heading" className="section-title">
            Field Notes
          </h2>
          <p className="section-subtitle">
            Curated web links, talks, and engineering references worth keeping handy
          </p>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 10 }}>
          {tags.length > 0 && (
            <div className="tag-filter-bar" role="group" aria-label="Filter field notes by tag">
              <button
                type="button"
                className={`filter-chip ${selectedTag === "ALL" ? "active" : ""}`}
                onClick={() => onSelectTag("ALL")}
              >
                All
              </button>
              {tags.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  className={`filter-chip ${selectedTag === tag ? "active" : ""}`}
                  onClick={() => onSelectTag(tag)}
                >
                  {tag}
                </button>
              ))}
            </div>
          )}

          {isOwner && (
            <button type="button" className="btn btn-primary btn-sm" onClick={onAddNote}>
              <Plus size={14} />
              <span>Add Note</span>
            </button>
          )}
        </div>
      </div>

      {loadError && (
        <div className="alert-error" role="alert">
          {loadError}
        </div>
      )}

      {loadingInitial ? (
        <div className="notes-empty">
          <Loader2 size={20} />
          <span>Loading Field Notes...</span>
        </div>
      ) : filteredNotes.length === 0 ? (
        <div className="notes-empty">
          <Bookmark size={22} />
          <span>
            {notes.length === 0
              ? "No Field Notes published yet."
              : `No Field Notes tagged "${selectedTag}" loaded yet.`}
          </span>
          {isOwner && (
            <button type="button" className="btn btn-primary btn-sm" onClick={onAddNote}>
              <Plus size={14} />
              <span>Add your first Field Note</span>
            </button>
          )}
        </div>
      ) : (
        <div className="notes-grid">
          {filteredNotes.map((item) => (
            <article key={item.id} className="note-card">
              <div>
                <a
                  href={item.url}
                  target="_blank"
                  rel="noreferrer"
                  className="note-thumb-wrap"
                  style={{ display: "block" }}
                  aria-label={`Open ${item.title}`}
                >
                  {item.thumbnail_path ? (
                    <img
                      src={item.thumbnail_path}
                      alt={item.title}
                      loading="lazy"
                      className="note-thumb-img"
                    />
                  ) : (
                    <div className="note-thumb-fallback">
                      <Bookmark size={24} />
                      <span className="note-thumb-domain">{item.domain}</span>
                    </div>
                  )}

                  {item.kind === "video" && (
                    <span className="note-play-badge" aria-hidden="true">
                      <span className="note-play-circle">
                        <Play size={18} fill="currentColor" />
                      </span>
                    </span>
                  )}
                </a>

                <div className="note-body">
                  <div>
                    <div className="note-meta">
                      <span>{item.domain}</span>
                      <span>{formatShortDate(item.created_at)}</span>
                    </div>

                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="note-title"
                    >
                      <span>{item.title}</span>
                      <ArrowUpRight size={14} style={{ flexShrink: 0, marginTop: 2 }} />
                    </a>

                    {(item.note || item.summary) && (
                      <p className="note-commentary">{item.note || item.summary}</p>
                    )}
                  </div>

                  <div className="note-footer">
                    <div className="repo-tags">
                      {item.tags.map((tag) => (
                        <span key={tag} className="mini-tag">
                          {tag}
                        </span>
                      ))}
                    </div>

                    {isOwner && (
                      <div className="owner-actions">
                        <button
                          type="button"
                          className="btn btn-icon btn-sm"
                          onClick={() => onEditNote(item)}
                          aria-label={`Edit ${item.title}`}
                          title="Edit"
                        >
                          <Pencil size={13} />
                        </button>
                        <button
                          type="button"
                          className="btn btn-icon btn-sm"
                          onClick={() => onDeleteNote(item)}
                          aria-label={`Delete ${item.title}`}
                          title="Delete"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {(hasMore || loadingMore) && (
        <div ref={sentinelRef} className="feed-sentinel">
          {loadingMore ? (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
              <Loader2 size={15} />
              <span>Loading more Field Notes...</span>
            </span>
          ) : (
            <button type="button" className="btn btn-sm" onClick={onLoadMore}>
              Load more Field Notes
            </button>
          )}
        </div>
      )}
    </section>
  );
}
