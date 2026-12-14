import { useState } from "react";
import { ARCHITECTURE_LAYERS } from "../../data/siteContent";

export function ArchitectureTile() {
  const [selectedId, setSelectedId] = useState<string>(ARCHITECTURE_LAYERS[0].id);
  const active =
    ARCHITECTURE_LAYERS.find((layer) => layer.id === selectedId) ?? ARCHITECTURE_LAYERS[0];

  return (
    <section className="bento-tile span-12 arch-strip" aria-labelledby="arch-heading">
      <div className="arch-left">
        <div id="arch-heading" className="tile-eyebrow">
          How This Site Runs (Click Layer)
        </div>

        <div className="arch-tabs" role="tablist" aria-label="Architecture layers">
          {ARCHITECTURE_LAYERS.map((layer) => {
            const isActive = layer.id === active.id;
            return (
              <button
                key={layer.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={`arch-tab ${isActive ? "active" : ""}`}
                onClick={() => setSelectedId(layer.id)}
              >
                {layer.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="arch-box" role="tabpanel">
        <div className="arch-box-top">
          <div className="arch-route">{active.route}</div>
          <span className="mini-tag">{active.costNote}</span>
        </div>
        <p className="arch-detail">{active.detail}</p>
      </div>
    </section>
  );
}
