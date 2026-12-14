import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { APP_CONFIG } from "../config/env";
import type { ThemeMode } from "../config/themes";
import { PROFILE, REPO_SHOWCASE } from "../data/siteContent";
import {
  deleteFieldNote,
  fetchFeedManifest,
  fetchFeedPage,
  verifyOwnerSession,
  type FieldNote,
} from "../logic/notesApi";
import {
  clearStoredSession,
  getStoredIdToken,
  handleAuthCallback,
  isDevOwnerEnabled,
  isOidcConfigured,
  setDevOwnerEnabled,
  signOutOwner,
  startOwnerLogin,
} from "../logic/oidcAuth";
import { applyTheme, getInitialTheme, nextTheme } from "../logic/theme";
import { ArchitectureTile } from "./components/ArchitectureTile";
import { BentoHeader } from "./components/BentoHeader";
import { ContactModal } from "./components/ContactModal";
import { CraftTile } from "./components/CraftTile";
import { FieldNotesSection } from "./components/FieldNotesSection";
import { HeroTile } from "./components/HeroTile";
import { NoteEditorModal } from "./components/NoteEditorModal";
import { RepoCardTile } from "./components/RepoCardTile";

export function App() {
  const [theme, setTheme] = useState<ThemeMode>(() => getInitialTheme());
  const [contactOpen, setContactOpen] = useState(false);

  // Field Notes state (read directly from S3/CloudFront /feed/* static chunks)
  const [notes, setNotes] = useState<FieldNote[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [selectedTag, setSelectedTag] = useState<string>("ALL");
  const [currentPage, setCurrentPage] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [feedError, setFeedError] = useState("");

  // Discrete Owner Auth state (Cognito OIDC PKCE in prod, X-Dev-Owner toggle in local dev)
  const [isOwner, setIsOwner] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingNote, setEditingNote] = useState<FieldNote | null>(null);

  const oidcEnabled = isOidcConfigured(APP_CONFIG);

  const loadInitialFeed = useCallback(async () => {
    setLoadingInitial(true);
    setFeedError("");
    try {
      const manifest = await fetchFeedManifest();
      if (!manifest || manifest.total === 0) {
        setNotes([]);
        setTags([]);
        setCurrentPage(0);
        setHasMore(false);
        return;
      }
      setTags(manifest.tags);
      const page1 = await fetchFeedPage(1);
      setNotes(page1?.items ?? []);
      setCurrentPage(1);
      setHasMore(Boolean(page1?.has_more));
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Failed to load Field Notes.");
    } finally {
      setLoadingInitial(false);
    }
  }, []);

  const handleLoadMore = useCallback(async () => {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    try {
      const nextPageNum = currentPage + 1;
      const nextPage = await fetchFeedPage(nextPageNum);
      if (nextPage) {
        setNotes((prev) => {
          const existingIds = new Set(prev.map((n) => n.id));
          return [...prev, ...nextPage.items.filter((item) => !existingIds.has(item.id))];
        });
        setCurrentPage(nextPageNum);
        setHasMore(nextPage.has_more);
      } else {
        setHasMore(false);
      }
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Unable to load more Field Notes.");
    } finally {
      setLoadingMore(false);
    }
  }, [currentPage, hasMore, loadingMore]);

  useEffect(() => {
    void loadInitialFeed();
  }, [loadInitialFeed]);

  // Handle OIDC /callback and restore existing owner session if present
  useEffect(() => {
    const initAuth = async () => {
      if (
        oidcEnabled &&
        typeof window !== "undefined" &&
        window.location.pathname === "/callback"
      ) {
        try {
          await handleAuthCallback(window.location.search, APP_CONFIG);
          window.history.replaceState({}, "", "/");
        } catch (err) {
          clearStoredSession();
          window.history.replaceState({}, "", "/");
          setFeedError(err instanceof Error ? err.message : "Sign-in failed.");
          return;
        }
      }

      if (getStoredIdToken() || isDevOwnerEnabled()) {
        try {
          await verifyOwnerSession();
          setIsOwner(true);
        } catch {
          clearStoredSession();
          setIsOwner(false);
        }
      }
    };

    void initAuth();
  }, [oidcEnabled]);

  const handleToggleTheme = () => {
    const updated = nextTheme(theme);
    setTheme(updated);
    applyTheme(updated);
  };

  const handleOwnerAction = async () => {
    if (isOwner) {
      setIsOwner(false);
      if (oidcEnabled) {
        signOutOwner(APP_CONFIG);
      } else {
        setDevOwnerEnabled(false);
      }
      return;
    }

    if (oidcEnabled) {
      await startOwnerLogin(APP_CONFIG);
      return;
    }

    if (import.meta.env.DEV) {
      try {
        setDevOwnerEnabled(true);
        await verifyOwnerSession();
        setIsOwner(true);
      } catch {
        setDevOwnerEnabled(false);
        setFeedError("Local Dev Owner sign-in requires backend dev server.");
      }
    }
  };

  const handleDeleteNote = async (item: FieldNote) => {
    if (!window.confirm(`Delete Field Note "${item.title}"?`)) {
      return;
    }
    try {
      await deleteFieldNote(item.id);
      await loadInitialFeed();
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Unable to delete Field Note.");
    }
  };

  return (
    <div className="page-shell">
      <BentoHeader
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onOpenContact={() => setContactOpen(true)}
      />

      <main className="bento-grid">
        {/* Row 1: Hero + Current Craft */}
        <HeroTile onOpenContact={() => setContactOpen(true)} />
        <CraftTile />

        {/* Row 2: Full-width Interactive Architecture Strip */}
        <ArchitectureTile />

        {/* Row 3-4: Featured Repositories */}
        <div id="projects" className="section-header">
          <h2 className="section-title">Featured Repositories</h2>
          <a
            className="section-link"
            href={PROFILE.githubUrl}
            target="_blank"
            rel="noreferrer"
            style={{ display: "inline-flex", alignItems: "center", gap: 4 }}
          >
            <span>All repositories on GitHub</span>
            <ArrowUpRight size={14} />
          </a>
        </div>

        {REPO_SHOWCASE.map((repo) => (
          <RepoCardTile key={repo.id} repo={repo} />
        ))}
      </main>

      {/* Row 5+: Pure Option A Full-Width Field Notes Feed */}
      <FieldNotesSection
        notes={notes}
        tags={tags}
        selectedTag={selectedTag}
        onSelectTag={setSelectedTag}
        hasMore={hasMore}
        loadingInitial={loadingInitial}
        loadingMore={loadingMore}
        loadError={feedError}
        onLoadMore={() => void handleLoadMore()}
        isOwner={isOwner}
        onAddNote={() => {
          setEditingNote(null);
          setEditorOpen(true);
        }}
        onEditNote={(note) => {
          setEditingNote(note);
          setEditorOpen(true);
        }}
        onDeleteNote={(note) => void handleDeleteNote(note)}
      />

      <footer className="site-footer">
        <span>
          {PROFILE.name} · {PROFILE.location}
        </span>
        <div className="footer-right">
          <span>Built with React, Vite &amp; Pulumi Python on AWS</span>
          {(oidcEnabled || import.meta.env.DEV) && (
            <button
              type="button"
              className="footer-owner-btn"
              onClick={() => void handleOwnerAction()}
            >
              {isOwner ? "Owner · Sign out" : "Sign in"}
            </button>
          )}
        </div>
      </footer>

      <ContactModal open={contactOpen} onClose={() => setContactOpen(false)} />

      <NoteEditorModal
        open={editorOpen}
        editingNote={editingNote}
        onClose={() => setEditorOpen(false)}
        onSaved={() => void loadInitialFeed()}
      />
    </div>
  );
}
