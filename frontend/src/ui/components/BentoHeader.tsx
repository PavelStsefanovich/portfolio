import type { MouseEvent } from "react";
import { Download, LogOut, Mail, Moon, Sun, Upload } from "lucide-react";
import type { ThemeMode } from "../../config/themes";
import { resetUrlToRoot } from "../../logic/navigation";

interface BentoHeaderProps {
  domain: string;
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenContact: () => void;
  isOwner: boolean;
  onExportConfig: () => void;
  onOpenImportConfig: () => void;
  onSignOut: () => void;
}

export function BentoHeader({
  domain,
  theme,
  onToggleTheme,
  onOpenContact,
  isOwner,
  onExportConfig,
  onOpenImportConfig,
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
        aria-label={`${domain} — reset view to top`}
      >
        <span className="pulse-dot" aria-hidden="true" />
        <span>{domain}</span>
      </a>

      <div className="top-actions">
        {isOwner && (
          <>
            <button
              type="button"
              className="btn btn-icon"
              onClick={onExportConfig}
              aria-label="Export portfolio config JSON"
              title="Export aggregated portfolio config"
            >
              <Download size={14} />
              <span>Export</span>
            </button>
            <button
              type="button"
              className="btn btn-icon"
              onClick={onOpenImportConfig}
              aria-label="Import portfolio config JSON"
              title="Import aggregated portfolio config"
            >
              <Upload size={14} />
              <span>Import</span>
            </button>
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
          </>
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
