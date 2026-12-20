import { ArrowUpRight, Github, Linkedin, Mail, Pencil } from "lucide-react";
import type { ProfileConfig } from "../../data/siteContent";

interface HeroTileProps {
  profile: ProfileConfig;
  isOwner?: boolean;
  onEditProfile?: () => void;
  onOpenContact: () => void;
}

export function HeroTile({
  profile,
  isOwner = false,
  onEditProfile,
  onOpenContact,
}: HeroTileProps) {
  return (
    <section className="bento-tile span-8 hero-tile" aria-labelledby="hero-heading">
      <div className="hero-meta">
        <span className="hero-badge">Available for impact-driven engineering</span>
        <span className="hero-meta-right">
          <span>{profile.location}</span>
          {isOwner && (
            <button
              type="button"
              className="btn btn-icon btn-sm"
              onClick={onEditProfile}
              aria-label="Edit profile"
              title="Edit profile"
            >
              <Pencil size={13} />
            </button>
          )}
        </span>
      </div>

      <div>
        <h1 id="hero-heading" className="hero-title">
          {profile.name}
        </h1>
        <p className="hero-role">{profile.roleLine}</p>
        <p className="hero-bio">{profile.bio}</p>
      </div>

      <div className="hero-actions">
        <button type="button" className="btn btn-primary" onClick={onOpenContact}>
          <Mail size={16} />
          <span>Send Message</span>
        </button>

        <a
          className="btn"
          href={profile.githubUrl}
          target="_blank"
          rel="noreferrer"
        >
          <Github size={16} />
          <span>GitHub</span>
          <ArrowUpRight size={14} />
        </a>

        <a
          className="btn"
          href={profile.linkedinUrl}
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
