import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Code2,
  Database,
  GripVertical,
  Layers,
  Pencil,
  Pin,
  ShieldCheck,
  Terminal,
  Trash2,
  Zap,
} from "lucide-react";
import type { FeaturedRepo, RepoIcon } from "../../logic/reposApi";
import type { DragItemProps } from "../../logic/useCardDragReorder";

interface RepoCardTileProps {
  repo: FeaturedRepo;
  isOwner?: boolean;
  canMoveLeft?: boolean;
  canMoveRight?: boolean;
  isDragging?: boolean;
  isDragOver?: boolean;
  dragProps?: DragItemProps;
  onTogglePin?: (repo: FeaturedRepo) => void;
  onMoveLeft?: (repo: FeaturedRepo) => void;
  onMoveRight?: (repo: FeaturedRepo) => void;
  onEdit?: (repo: FeaturedRepo) => void;
  onDelete?: (repo: FeaturedRepo) => void;
}

function renderRepoIcon(icon: RepoIcon) {
  switch (icon) {
    case "layers":
      return <Layers size={16} />;
    case "shield":
      return <ShieldCheck size={16} />;
    case "terminal":
      return <Terminal size={16} />;
    case "zap":
      return <Zap size={16} />;
    case "code":
      return <Code2 size={16} />;
    case "database":
      return <Database size={16} />;
  }
}

export function RepoCardTile({
  repo,
  isOwner = false,
  canMoveLeft = false,
  canMoveRight = false,
  isDragging = false,
  isDragOver = false,
  dragProps,
  onTogglePin,
  onMoveLeft,
  onMoveRight,
  onEdit,
  onDelete,
}: RepoCardTileProps) {
  const classes = [
    "bento-tile",
    "span-6",
    "repo-tile",
    isOwner && dragProps ? "card-draggable" : "",
    isDragging ? "card-dragging" : "",
    isDragOver ? "card-drag-over" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <article className={classes} {...dragProps}>
      <div>
        <div className="repo-head">
          <div className="repo-name-wrap">
            {isOwner && dragProps && (
              <span className="drag-grip" aria-hidden="true" title="Drag to reorder">
                <GripVertical size={15} />
              </span>
            )}
            <span className="repo-icon-box" aria-hidden="true">
              {renderRepoIcon(repo.icon)}
            </span>
            <a
              href={repo.url}
              target="_blank"
              rel="noreferrer"
              className="repo-name repo-name-link"
            >
              {repo.name}
            </a>
            {repo.pinned && (
              <span className="pin-badge" title="Pinned to top">
                <Pin size={11} />
                <span>Pinned</span>
              </span>
            )}
          </div>
          <span className="repo-lang">{repo.language}</span>
        </div>

        <p className="repo-desc" style={{ marginTop: 12 }}>
          {repo.description}
        </p>
      </div>

      <div className="repo-footer">
        <div className="repo-tags">
          {repo.highlights.map((tag) => (
            <span key={tag} className="mini-tag">
              {tag}
            </span>
          ))}
        </div>

        {isOwner ? (
          <div className="owner-actions">
            <button
              type="button"
              className={`btn btn-icon btn-sm${repo.pinned ? " btn-pin-active" : ""}`}
              onClick={() => onTogglePin?.(repo)}
              aria-label={`${repo.pinned ? "Unpin" : "Pin"} ${repo.name}`}
              title={repo.pinned ? "Unpin from top" : "Pin to top"}
            >
              <Pin size={13} />
            </button>
            <button
              type="button"
              className="btn btn-icon btn-sm"
              onClick={() => onMoveLeft?.(repo)}
              disabled={!canMoveLeft}
              aria-label={`Move ${repo.name} left`}
              title="Move earlier"
            >
              <ArrowLeft size={13} />
            </button>
            <button
              type="button"
              className="btn btn-icon btn-sm"
              onClick={() => onMoveRight?.(repo)}
              disabled={!canMoveRight}
              aria-label={`Move ${repo.name} right`}
              title="Move later"
            >
              <ArrowRight size={13} />
            </button>
            <button
              type="button"
              className="btn btn-icon btn-sm"
              onClick={() => onEdit?.(repo)}
              aria-label={`Edit ${repo.name}`}
              title="Edit"
            >
              <Pencil size={13} />
            </button>
            <button
              type="button"
              className="btn btn-icon btn-sm"
              onClick={() => onDelete?.(repo)}
              aria-label={`Delete ${repo.name}`}
              title="Delete"
            >
              <Trash2 size={13} />
            </button>
            <a
              className="repo-cta"
              href={repo.url}
              target="_blank"
              rel="noreferrer"
              aria-label={`View ${repo.name} on GitHub`}
              title="Open repository"
              style={{ marginLeft: 4 }}
            >
              <ArrowUpRight size={14} />
            </a>
          </div>
        ) : (
          <a className="repo-cta" href={repo.url} target="_blank" rel="noreferrer">
            <span>View Repo</span>
            <ArrowUpRight size={14} />
          </a>
        )}
      </div>
    </article>
  );
}
