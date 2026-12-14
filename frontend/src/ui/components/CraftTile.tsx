import { CRAFT_ITEMS, PROFILE } from "../../data/siteContent";

export function CraftTile() {
  return (
    <aside className="bento-tile span-4 craft-tile" aria-labelledby="craft-heading">
      <div>
        <div id="craft-heading" className="tile-eyebrow">
          Current Craft
        </div>

        <div className="craft-list" style={{ marginTop: 14 }}>
          {CRAFT_ITEMS.map((item) => (
            <div key={item.tag} className="craft-row">
              <span className={`craft-pill tone-${item.tone}`}>{item.tag}</span>
              <span>{item.summary}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="tile-footnote">{PROFILE.experienceTagline}</div>
    </aside>
  );
}
