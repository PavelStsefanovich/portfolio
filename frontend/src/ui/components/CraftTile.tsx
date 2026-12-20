import { Pencil } from "lucide-react";
import type { CraftItem } from "../../data/siteContent";

interface CraftTileProps {
  items: readonly CraftItem[];
  experienceTagline: string;
  isOwner?: boolean;
  onEdit?: () => void;
}

export function CraftTile({
  items,
  experienceTagline,
  isOwner = false,
  onEdit,
}: CraftTileProps) {
  return (
    <aside className="bento-tile span-4 craft-tile" aria-labelledby="craft-heading">
      <div>
        <div className="craft-head">
          <div id="craft-heading" className="tile-eyebrow">
            Current Craft
          </div>
          {isOwner && (
            <button
              type="button"
              className="btn btn-icon btn-sm"
              onClick={onEdit}
              aria-label="Edit Current Craft"
              title="Edit Current Craft"
            >
              <Pencil size={13} />
            </button>
          )}
        </div>

        <div className="craft-list" style={{ marginTop: 14 }}>
          {items.map((item, idx) => (
            <div key={`${idx}-${item.tag}`} className="craft-row">
              <span className={`craft-pill tone-${item.tone}`}>{item.tag}</span>
              <span>{item.summary}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="tile-footnote">{experienceTagline}</div>
    </aside>
  );
}
