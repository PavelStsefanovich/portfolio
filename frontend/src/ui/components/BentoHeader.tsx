import { Mail, Moon, Sun } from "lucide-react";
import type { ThemeMode } from "../../config/themes";
import { PROFILE } from "../../data/siteContent";

interface BentoHeaderProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenContact: () => void;
}

export function BentoHeader({ theme, onToggleTheme, onOpenContact }: BentoHeaderProps) {
  return (
    <header className="top-bar">
      <div className="brand-status">
        <span className="pulse-dot" aria-hidden="true" />
        <span>{PROFILE.domain}</span>
      </div>

      <div className="top-actions">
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
