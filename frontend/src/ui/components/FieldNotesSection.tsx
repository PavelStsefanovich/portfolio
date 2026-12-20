import { useEffect, useRef } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Bookmark,
  GripVertical,
  Loader2,
  Pencil,
  Pin,
  Play,
  Plus,
  RotateCcw,
  Save,
  Trash2,
} from "lucide-react";
import { canNudgeInGroup, nudgeCardInGroup } from "../../logic/cardOrder";
import type { FieldNote } from "../../logic/notesApi";
import { useCardDragReorder } from "../../logic/useCardDragReorder";

interface FieldNotesSectionProps {
  notes: FieldNote[];
  tags: string[];
  selectedTag: string;
  onSelectTag: (tag: string) => void;
  hasMore: boolean;
  loadingInitial: boolean;
  loadingMore: boolean;
  loadError: string;
  statusMessage?: string;
  onLoadMore: () => void;
  isOwner: boolean;
  isDirtyOrder: boolean;
  savingOrder: boolean;
  onReorderDraft: (nextNotes: FieldNote[]) => void;
  onSaveOrder: () => void;
  onResetOrder: () => void;
  onAddNote: () => void;
  onTogglePinNote: (note: FieldNote) => void;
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
  statusMessage,
  onLoadMore,
  isOwner,
  isDirtyOrder,
  savingOrder,
  onReorderDraft,
  onSaveOrder,
  onResetOrder,
  onAddNote,
  onTogglePinNote,
  onEditNote,
  onDeleteNote,
}: FieldNotesSectionProps) {
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  const reorderEnabled = isOwner && selectedTag === "ALL";
  const { draggingId, dragOverId, getDragProps } = useCardDragReorder({
    items: notes,
    enabled: reorderEnabled,
    onReorder: onReorderDraft,
  });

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

        <div className="section-controls">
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
            <div className="owner-toolbar">
              <button type="button" className="btn btn-primary btn-sm" onClick={onAddNote}>
                <Plus size={14} />
                <span>Add Note</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {isOwner && selectedTag !== "ALL" && (
        <div className="reorder-hint">
          Clear tag filter (&ldquo;All&rdquo;) to drag or reorder Field Notes.
        </div>
      )}

      {isOwner && selectedTag === "ALL" && hasMore && (
        <div className="reorder-hint">
          Showing loaded pages only. Reordering preserves the order of unloaded notes below.
        </div>
      )}

      {isOwner && isDirtyOrder && (
        <div className="reorder-banner" role="status">
          <span>Unsaved Field Notes order changes.</span>
          <div className="owner-actions">
            <button
              type="button"
              className="btn btn-sm"
              onClick={onResetOrder}
              disabled={savingOrder}
            >
              <RotateCcw size={13} />
              <span>Reset</span>
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={onSaveOrder}
              disabled={savingOrder}
            >
              <Save size={13} />
              <span>{savingOrder ? "Saving..." : "Save order"}</span>
            </button>
          </div>
        </div>
      )}

      {statusMessage && (
        <div className="status-banner" role="status">
          {statusMessage}
        </div>
      )}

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
          {filteredNotes.map((item) => {
            const dragProps = getDragProps(item.id);
            const classes = [
              "note-card",
              reorderEnabled ? "card-draggable" : "",
              draggingId === item.id ? "card-dragging" : "",
              dragOverId === item.id ? "card-drag-over" : "",
            ]
              .filter(Boolean)
              .join(" ");

            return (
              <article key={item.id} className={classes} {...dragProps}>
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

                    {item.pinned && (
                      <span className="note-pin-overlay" title="Pinned to top">
                        <Pin size={11} />
                        <span>Pinned</span>
                      </span>
                    )}
                  </a>

                  <div className="note-body">
                    <div>
                      <div className="note-meta">
                        <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                          {reorderEnabled && (
                            <span className="drag-grip" aria-hidden="true" title="Drag to reorder">
                              <GripVertical size={13} />
                            </span>
                          )}
                          <span>{item.domain}</span>
                        </span>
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
                            className={`btn btn-icon btn-sm${item.pinned ? " btn-pin-active" : ""}`}
                            onClick={() => onTogglePinNote(item)}
                            aria-label={`${item.pinned ? "Unpin" : "Pin"} ${item.title}`}
                            title={item.pinned ? "Unpin from top" : "Pin to top"}
                          >
                            <Pin size={13} />
                          </button>
                          {reorderEnabled && (
                            <>
                              <button
                                type="button"
                                className="btn btn-icon btn-sm"
                                onClick={() => onReorderDraft(nudgeCardInGroup(notes, item.id, -1))}
                                disabled={!canNudgeInGroup(notes, item.id, -1)}
                                aria-label={`Move ${item.title} earlier`}
                                title="Move earlier"
                              >
                                <ArrowLeft size={13} />
                              </button>
                              <button
                                type="button"
                                className="btn btn-icon btn-sm"
                                onClick={() => onReorderDraft(nudgeCardInGroup(notes, item.id, 1))}
                                disabled={!canNudgeInGroup(notes, item.id, 1)}
                                aria-label={`Move ${item.title} later`}
                                title="Move later"
                              >
                                <ArrowRight size={13} />
                              </button>
                            </>
                          )}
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
            );
          })}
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
