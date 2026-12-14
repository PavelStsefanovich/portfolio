import { ArrowUpRight, Layers, ShieldCheck, Terminal, Zap } from "lucide-react";
import type { RepoShowcaseItem } from "../../data/siteContent";

interface RepoCardTileProps {
  repo: RepoShowcaseItem;
}

function renderRepoIcon(icon: RepoShowcaseItem["icon"]) {
  switch (icon) {
    case "layers":
      return <Layers size={16} />;
    case "shield":
      return <ShieldCheck size={16} />;
    case "terminal":
      return <Terminal size={16} />;
    case "zap":
      return <Zap size={16} />;
  }
}

export function RepoCardTile({ repo }: RepoCardTileProps) {
  return (
    <a
      className="bento-tile span-6 repo-tile"
      href={repo.url}
      target="_blank"
      rel="noreferrer"
    >
      <div>
        <div className="repo-head">
          <div className="repo-name-wrap">
            <span className="repo-icon-box" aria-hidden="true">
              {renderRepoIcon(repo.icon)}
            </span>
            <span className="repo-name">{repo.name}</span>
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

        <span className="repo-cta">
          <span>View Repo</span>
          <ArrowUpRight size={14} />
        </span>
      </div>
    </a>
  );
}
