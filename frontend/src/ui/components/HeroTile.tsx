import { ArrowUpRight, Github, Linkedin, Mail } from "lucide-react";
import { PROFILE } from "../../data/siteContent";

interface HeroTileProps {
  onOpenContact: () => void;
}

export function HeroTile({ onOpenContact }: HeroTileProps) {
  return (
    <section className="bento-tile span-8 hero-tile" aria-labelledby="hero-heading">
      <div className="hero-meta">
        <span className="hero-badge">Available for impact-driven engineering</span>
        <span>{PROFILE.location}</span>
      </div>

      <div>
        <h1 id="hero-heading" className="hero-title">
          {PROFILE.name}
        </h1>
        <p className="hero-role">{PROFILE.roleLine}</p>
        <p className="hero-bio">{PROFILE.bio}</p>
      </div>

      <div className="hero-actions">
        <button type="button" className="btn btn-primary" onClick={onOpenContact}>
          <Mail size={16} />
          <span>Send Message</span>
        </button>

        <a
          className="btn"
          href={PROFILE.githubUrl}
          target="_blank"
          rel="noreferrer"
        >
          <Github size={16} />
          <span>GitHub</span>
          <ArrowUpRight size={14} />
        </a>

        <a
          className="btn"
          href={PROFILE.linkedinUrl}
          target="_blank"
          rel="noreferrer"
        >
          <Linkedin size={16} />
          <span>LinkedIn</span>
          <ArrowUpRight size={14} />
        </a>
      </div>
    </section>
  );
}
