import type { MouseEvent } from "react";
import { LogOut, Mail, Moon, Sun } from "lucide-react";
import type { ThemeMode } from "../../config/themes";
import { PROFILE } from "../../data/siteContent";
import { resetUrlToRoot } from "../../logic/navigation";

interface BentoHeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenContact: () => void;
  isOwner: boolean;
  onSignOut: () => void;
}

export function BentoHeader({
  theme,
  onToggleTheme,
  onOpenContact,
  isOwner,
  onSignOut,
}: BentoHeaderProps) {
  const handleResetHome = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
      return;
    }
    event.preventDefault();
    resetUrlToRoot();
  };

  return (
    <header className="top-bar">
      <a
        href="/"
        className="brand-status"
        onClick={handleResetHome}
        aria-label={`${PROFILE.domain} — reset view to top`}
      >
        <span className="pulse-dot" aria-hidden="true" />
        <span>{PROFILE.domain}</span>
      </a>

      <div className="top-actions">
        {isOwner && (
          <button
            type="button"
            className="btn btn-icon btn-owner-signout"
            onClick={onSignOut}
            aria-label="Sign out of owner mode"
            title="Sign out"
          >
            <LogOut size={14} />
            <span>Sign out</span>
          </button>
        )}

        <a href="#projects" className="nav-pill-link">
          Projects
        </a>
        <a href="#field-notes" className="nav-pill-link">
          Field Notes
        </a>

        <button
          type="button"
          className="btn btn-icon"
          onClick={onToggleTheme}
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
        >
          {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
          <span>{theme === "dark" ? "Light" : "Dark"}</span>
        </button>

        <button type="button" className="btn btn-primary" onClick={onOpenContact}>
          <Mail size={15} />
          <span>Contact</span>
        </button>
      </div>
    </header>
  );
}
