import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Lock, Plus, RotateCcw, Save, X } from "lucide-react";
import { APP_CONFIG } from "../config/env";
import type { ThemeMode } from "../config/themes";
import {
  CRAFT_ITEMS,
  PROFILE,
  REPO_SHOWCASE,
  type CraftItem,
  type ProfileConfig,
} from "../data/siteContent";
import { canNudgeInGroup, haveSameOrder, nudgeCardInGroup } from "../logic/cardOrder";
import {
  exportPortfolioConfig,
  importPortfolioConfig,
  type PortfolioConfigImportPayload,
} from "../logic/configApi";
import { downloadJsonFile } from "../logic/jsonTransfer";
import {
  deleteFieldNote,
  fetchFeedManifest,
  fetchFeedPage,
  reorderFieldNotes,
  updateFieldNote,
  verifyOwnerSession,
  type FieldNote,
} from "../logic/notesApi";
import {
  clearStoredSession,
  getStoredIdToken,
  handleAuthCallback,
  isDevOwnerEnabled,
  isOidcConfigured,
  isOwnerRoutePath,
  setDevOwnerEnabled,
  signOutOwner,
  startOwnerLogin,
} from "../logic/oidcAuth";
import {
  deleteFeaturedRepo,
  reorderFeaturedRepos,
  updateFeaturedRepo,
  type FeaturedRepo,
} from "../logic/reposApi";
import { applyTheme, getInitialTheme, nextTheme } from "../logic/theme";
import { useCardDragReorder } from "../logic/useCardDragReorder";
import { ArchitectureTile } from "./components/ArchitectureTile";
import { BackToTopButton } from "./components/BackToTopButton";
import { BentoHeader } from "./components/BentoHeader";
import { ContactModal } from "./components/ContactModal";
import { CraftEditorModal } from "./components/CraftEditorModal";
import { CraftTile } from "./components/CraftTile";
import { FieldNotesSection } from "./components/FieldNotesSection";
import { HeroTile } from "./components/HeroTile";
import { JsonImportModal } from "./components/JsonImportModal";
import { NoteEditorModal } from "./components/NoteEditorModal";
import { ProfileEditorModal } from "./components/ProfileEditorModal";
import { RepoCardTile } from "./components/RepoCardTile";
import { RepoEditorModal } from "./components/RepoEditorModal";

function defaultRepoItems(): FeaturedRepo[] {
  return REPO_SHOWCASE.map((item, idx) => {
    const ts = new Date(Date.UTC(2026, 3, 4 - idx)).toISOString();
    return {
      ...item,
      pinned: false,
      created_at: ts,
      updated_at: ts,
    };
  });
}

export function App() {
  const [theme, setTheme] = useState<ThemeMode>(() => getInitialTheme());
  const [contactOpen, setContactOpen] = useState(false);

  // Unified config feedback & import modal state
  const [configStatus, setConfigStatus] = useState("");
  const [configError, setConfigError] = useState("");
  const [configImportOpen, setConfigImportOpen] = useState(false);

  // Profile state (loaded from /feed/manifest.json profile, falling back to siteContent.ts)
  const [profile, setProfile] = useState<ProfileConfig>(() => ({ ...PROFILE }));
  const [profileEditorOpen, setProfileEditorOpen] = useState(false);

  // Current Craft state (loaded from /feed/manifest.json craft, falling back to static items)
  const [craftItems, setCraftItems] = useState<CraftItem[]>(() =>
    CRAFT_ITEMS.map((item) => ({ ...item }))
  );
  const [craftEditorOpen, setCraftEditorOpen] = useState(false);

  // Featured Repositories state (loaded from /feed/manifest.json repos, falling back to static showcase)
  const [repos, setRepos] = useState<FeaturedRepo[]>(() => defaultRepoItems());
  const [repoDraft, setRepoDraft] = useState<FeaturedRepo[]>(() => defaultRepoItems());
  const [savingRepoOrder, setSavingRepoOrder] = useState(false);
  const [repoError, setRepoError] = useState("");
  const [repoStatus, setRepoStatus] = useState("");
  const [repoEditorOpen, setRepoEditorOpen] = useState(false);
  const [editingRepo, setEditingRepo] = useState<FeaturedRepo | null>(null);

  // Field Notes state (read directly from S3/CloudFront /feed/* static chunks)
  const [notes, setNotes] = useState<FieldNote[]>([]);
  const [notesDraft, setNotesDraft] = useState<FieldNote[]>([]);
  const [savingNotesOrder, setSavingNotesOrder] = useState(false);
  const [tags, setTags] = useState<string[]>([]);
  const [selectedTag, setSelectedTag] = useState<string>("ALL");
  const [currentPage, setCurrentPage] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [feedError, setFeedError] = useState("");
  const [notesStatus, setNotesStatus] = useState("");

  // Protected /owner (/admin) Auth state (Cognito OIDC PKCE in prod, dev gate in local dev)
  const [isOwner, setIsOwner] = useState(false);
  const [devAuthPromptOpen, setDevAuthPromptOpen] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingNote, setEditingNote] = useState<FieldNote | null>(null);

  const oidcEnabled = isOidcConfigured(APP_CONFIG);
  const isDirtyRepoOrder = !haveSameOrder(repos, repoDraft);
  const isDirtyNotesOrder = !haveSameOrder(notes, notesDraft);

  const {
    draggingId: repoDraggingId,
    dragOverId: repoDragOverId,
    getDragProps: getRepoDragProps,
  } = useCardDragReorder({
    items: repoDraft,
    enabled: isOwner,
    onReorder: setRepoDraft,
  });

  const applyManifestRepos = useCallback((manifestRepos?: FeaturedRepo[] | null) => {
    if (Array.isArray(manifestRepos)) {
      setRepos(manifestRepos);
      setRepoDraft(manifestRepos);
    }
  }, []);

  const loadInitialFeed = useCallback(async () => {
    setLoadingInitial(true);
    setFeedError("");
    try {
      const manifest = await fetchFeedManifest();
      if (manifest?.profile) {
        setProfile(manifest.profile);
      }
      if (manifest && Array.isArray(manifest.repos)) {
        applyManifestRepos(manifest.repos);
      }
      if (manifest && Array.isArray(manifest.craft) && manifest.craft.length === 4) {
        setCraftItems(manifest.craft);
      }
      if (!manifest || manifest.total === 0) {
        setNotes([]);
        setNotesDraft([]);
        setTags([]);
        setCurrentPage(0);
        setHasMore(false);
        return;
      }
      setTags(manifest.tags);
      const page1 = await fetchFeedPage(1);
      const loaded = page1?.items ?? [];
      setNotes(loaded);
      setNotesDraft(loaded);
      setCurrentPage(1);
      setHasMore(Boolean(page1?.has_more));
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Failed to load Field Notes.");
    } finally {
      setLoadingInitial(false);
    }
  }, [applyManifestRepos]);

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
        setNotesDraft((prev) => {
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

  // Handle OIDC /callback, /owner (/admin) route entry, and restore existing owner session
  useEffect(() => {
    const initAuth = async () => {
      if (typeof window === "undefined") return;
      const pathname = window.location.pathname;

      if (oidcEnabled && pathname === "/callback") {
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

      let authenticated = false;
      if (getStoredIdToken() || isDevOwnerEnabled()) {
        try {
          await verifyOwnerSession();
          authenticated = true;
          setIsOwner(true);
        } catch {
          clearStoredSession();
          setIsOwner(false);
        }
      }

      if (isOwnerRoutePath(pathname)) {
        if (authenticated) {
          window.history.replaceState({}, "", "/");
          document.getElementById("field-notes")?.scrollIntoView({ behavior: "smooth" });
        } else if (oidcEnabled) {
          await startOwnerLogin(APP_CONFIG);
        } else if (import.meta.env.DEV) {
          setDevAuthPromptOpen(true);
        } else {
          window.history.replaceState({}, "", "/");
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

  const handleConfirmDevSignIn = async () => {
    try {
      setDevOwnerEnabled(true);
      await verifyOwnerSession();
      setIsOwner(true);
      setDevAuthPromptOpen(false);
      if (typeof window !== "undefined") {
        window.history.replaceState({}, "", "/");
      }
      document.getElementById("field-notes")?.scrollIntoView({ behavior: "smooth" });
    } catch {
      setDevOwnerEnabled(false);
      setDevAuthPromptOpen(false);
      setFeedError("Local Dev Owner sign-in requires the FastAPI dev backend.");
    }
  };

  const handleCancelDevSignIn = () => {
    setDevAuthPromptOpen(false);
    if (typeof window !== "undefined" && isOwnerRoutePath(window.location.pathname)) {
      window.history.replaceState({}, "", "/");
    }
  };

  const handleSignOut = () => {
    setIsOwner(false);
    setRepoDraft(repos);
    setNotesDraft(notes);
    setConfigStatus("");
    setConfigError("");
    setRepoStatus("");
    setNotesStatus("");
    if (oidcEnabled) {
      signOutOwner(APP_CONFIG);
    } else {
      setDevOwnerEnabled(false);
    }
  };

  // --- Unified Aggregated Config Export / Import ---

  const handleExportConfig = async () => {
    setConfigError("");
    setConfigStatus("");
    try {
      const bundle = await exportPortfolioConfig();
      downloadJsonFile("portfolio-config.json", bundle);
      setConfigStatus(
        `Exported portfolio-config.json (profile, ${bundle.craft.length} craft, ${bundle.repos.length} repos, ${bundle.notes.length} notes).`
      );
    } catch (err) {
      setConfigError(err instanceof Error ? err.message : "Unable to export portfolio config.");
    }
  };

  const handleImportConfig = async (
    mode: "merge" | "replace",
    payload: PortfolioConfigImportPayload
  ) => {
    const result = await importPortfolioConfig(mode, payload);
    await loadInitialFeed();
    const parts: string[] = [];
    if (result.profile_updated) parts.push("profile updated");
    if (result.craft_updated) parts.push("craft updated");
    if (payload.repos !== undefined) {
      parts.push(`repos +${result.repos_added}/${result.repos_skipped} skipped`);
    }
    if (payload.notes !== undefined) {
      parts.push(`notes +${result.notes_added}/${result.notes_skipped} skipped`);
    }
    const msg = `Imported portfolio config (${mode}): ${parts.join(", ")}.`;
    setConfigStatus(msg);
    setConfigError("");
    return msg;
  };

  // --- Featured Repositories Owner Handlers ---

  const handleTogglePinRepo = async (repo: FeaturedRepo) => {
    setRepoError("");
    setRepoStatus("");
    try {
      const { manifest } = await updateFeaturedRepo(repo.id, { pinned: !repo.pinned });
      applyManifestRepos(manifest.repos);
      setRepoStatus(repo.pinned ? `Unpinned "${repo.name}".` : `Pinned "${repo.name}" to top.`);
    } catch (err) {
      setRepoError(err instanceof Error ? err.message : "Unable to update pin state.");
    }
  };

  const handleDeleteRepo = async (repo: FeaturedRepo) => {
    if (!window.confirm(`Delete Featured Repository "${repo.name}"?`)) {
      return;
    }
    setRepoError("");
    setRepoStatus("");
    try {
      const manifest = await deleteFeaturedRepo(repo.id);
      applyManifestRepos(manifest.repos);
      setRepoStatus(`Deleted "${repo.name}".`);
    } catch (err) {
      setRepoError(err instanceof Error ? err.message : "Unable to delete Featured Repository.");
    }
  };

  const handleSaveRepoOrder = async () => {
    setSavingRepoOrder(true);
    setRepoError("");
    setRepoStatus("");
    try {
      const manifest = await reorderFeaturedRepos(repoDraft.map((item) => item.id));
      applyManifestRepos(manifest.repos);
      setRepoStatus("Saved Featured Repositories order.");
    } catch (err) {
      setRepoError(err instanceof Error ? err.message : "Unable to save repository order.");
    } finally {
      setSavingRepoOrder(false);
    }
  };

  // --- Field Notes Owner Handlers ---

  const handleTogglePinNote = async (item: FieldNote) => {
    setFeedError("");
    setNotesStatus("");
    try {
      await updateFieldNote(item.id, { pinned: !item.pinned });
      await loadInitialFeed();
      setNotesStatus(item.pinned ? `Unpinned "${item.title}".` : `Pinned "${item.title}" to top.`);
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Unable to update pin state.");
    }
  };

  const handleDeleteNote = async (item: FieldNote) => {
    if (!window.confirm(`Delete Field Note "${item.title}"?`)) {
      return;
    }
    setFeedError("");
    setNotesStatus("");
    try {
      await deleteFieldNote(item.id);
      await loadInitialFeed();
      setNotesStatus(`Deleted "${item.title}".`);
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Unable to delete Field Note.");
    }
  };

  const handleSaveNotesOrder = async () => {
    setSavingNotesOrder(true);
    setFeedError("");
    setNotesStatus("");
    try {
      await reorderFieldNotes(notesDraft.map((item) => item.id));
      setNotes(notesDraft);
      setNotesStatus("Saved Field Notes order.");
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : "Unable to save Field Notes order.");
    } finally {
      setSavingNotesOrder(false);
    }
  };

  return (
    <div className={`page-shell${isOwner ? " owner-mode" : ""}`}>
      <BentoHeader
        domain={profile.domain}
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onOpenContact={() => setContactOpen(true)}
        isOwner={isOwner}
        onExportConfig={() => void handleExportConfig()}
        onOpenImportConfig={() => setConfigImportOpen(true)}
        onSignOut={handleSignOut}
      />

      {configStatus && (
        <div className="status-banner" role="status" style={{ marginBottom: 14 }}>
          {configStatus}
        </div>
      )}

      {configError && (
        <div className="alert-error" role="alert" style={{ marginBottom: 14 }}>
          {configError}
        </div>
      )}

      <main className="bento-grid">
        {/* Row 1: Hero + Current Craft */}
        <HeroTile
          profile={profile}
          isOwner={isOwner}
          onEditProfile={() => setProfileEditorOpen(true)}
          onOpenContact={() => setContactOpen(true)}
        />
        <CraftTile
          items={craftItems}
          experienceTagline={profile.experienceTagline}
          isOwner={isOwner}
          onEdit={() => setCraftEditorOpen(true)}
        />

        {/* Row 2: Full-width Interactive Architecture Strip */}
        <ArchitectureTile />

        {/* Row 3-4: Featured Repositories */}
        <div id="projects" className="section-header">
          <h2 className="section-title">Featured Repositories</h2>

          <div className="section-controls">
            {isOwner && (
              <div className="owner-toolbar">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => {
                    setEditingRepo(null);
                    setRepoEditorOpen(true);
                  }}
                >
                  <Plus size={14} />
                  <span>Add Repo</span>
                </button>
              </div>
            )}

            <a
              className="section-link"
              href={profile.githubUrl}
              target="_blank"
              rel="noreferrer"
              style={{ display: "inline-flex", alignItems: "center", gap: 4 }}
            >
              <span>All repositories on GitHub</span>
              <ArrowUpRight size={14} />
            </a>
          </div>
        </div>

        {isOwner && isDirtyRepoOrder && (
          <div className="span-12 reorder-banner" role="status">
            <span>Unsaved Featured Repositories order changes.</span>
            <div className="owner-actions">
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setRepoDraft(repos)}
                disabled={savingRepoOrder}
              >
                <RotateCcw size={13} />
                <span>Reset</span>
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void handleSaveRepoOrder()}
                disabled={savingRepoOrder}
              >
                <Save size={13} />
                <span>{savingRepoOrder ? "Saving..." : "Save order"}</span>
              </button>
            </div>
          </div>
        )}

        {repoStatus && (
          <div className="span-12 status-banner" role="status">
            {repoStatus}
          </div>
        )}

        {repoError && (
          <div className="span-12 alert-error" role="alert">
            {repoError}
          </div>
        )}

        {repoDraft.map((repo) => (
          <RepoCardTile
            key={repo.id}
            repo={repo}
            isOwner={isOwner}
            canMoveLeft={canNudgeInGroup(repoDraft, repo.id, -1)}
            canMoveRight={canNudgeInGroup(repoDraft, repo.id, 1)}
            isDragging={repoDraggingId === repo.id}
            isDragOver={repoDragOverId === repo.id}
            dragProps={getRepoDragProps(repo.id)}
            onTogglePin={(item) => void handleTogglePinRepo(item)}
            onMoveLeft={(item) => setRepoDraft(nudgeCardInGroup(repoDraft, item.id, -1))}
            onMoveRight={(item) => setRepoDraft(nudgeCardInGroup(repoDraft, item.id, 1))}
            onEdit={(item) => {
              setEditingRepo(item);
              setRepoEditorOpen(true);
            }}
            onDelete={(item) => void handleDeleteRepo(item)}
          />
        ))}
      </main>

      {/* Row 5+: Pure Option A Full-Width Field Notes Feed */}
      <FieldNotesSection
        notes={notesDraft}
        tags={tags}
        selectedTag={selectedTag}
        onSelectTag={setSelectedTag}
        hasMore={hasMore}
        loadingInitial={loadingInitial}
        loadingMore={loadingMore}
        loadError={feedError}
        statusMessage={notesStatus}
        onLoadMore={() => void handleLoadMore()}
        isOwner={isOwner}
        isDirtyOrder={isDirtyNotesOrder}
        savingOrder={savingNotesOrder}
        onReorderDraft={setNotesDraft}
        onSaveOrder={() => void handleSaveNotesOrder()}
        onResetOrder={() => setNotesDraft(notes)}
        onAddNote={() => {
          setEditingNote(null);
          setEditorOpen(true);
        }}
        onTogglePinNote={(note) => void handleTogglePinNote(note)}
        onEditNote={(note) => {
          setEditingNote(note);
          setEditorOpen(true);
        }}
        onDeleteNote={(note) => void handleDeleteNote(note)}
      />

      <footer className="site-footer">
        <span>
          {profile.name} · {profile.city}
        </span>
      </footer>

      <BackToTopButton />

      <ContactModal open={contactOpen} onClose={() => setContactOpen(false)} />

      <ProfileEditorModal
        open={profileEditorOpen}
        profile={profile}
        onClose={() => setProfileEditorOpen(false)}
        onSaved={(updatedProfile) => {
          setProfile(updatedProfile);
          setConfigStatus("Updated Profile.");
        }}
      />

      <CraftEditorModal
        open={craftEditorOpen}
        items={craftItems}
        onClose={() => setCraftEditorOpen(false)}
        onSaved={(updatedCraft) => {
          setCraftItems(updatedCraft);
          setConfigStatus("Updated Current Craft.");
        }}
      />

      <NoteEditorModal
        open={editorOpen}
        editingNote={editingNote}
        onClose={() => setEditorOpen(false)}
        onSaved={() => void loadInitialFeed()}
      />

      <RepoEditorModal
        open={repoEditorOpen}
        editingRepo={editingRepo}
        onClose={() => setRepoEditorOpen(false)}
        onSaved={(manifest) => {
          applyManifestRepos(manifest.repos);
          setRepoStatus(editingRepo ? "Updated Featured Repository." : "Added Featured Repository.");
        }}
      />

      <JsonImportModal
        open={configImportOpen}
        onClose={() => setConfigImportOpen(false)}
        onImport={handleImportConfig}
      />

      {devAuthPromptOpen && (
        <div
          className="modal-backdrop"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) handleCancelDevSignIn();
          }}
        >
          <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="dev-auth-title">
            <div className="modal-header">
              <div>
                <h2 id="dev-auth-title" className="modal-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Lock size={16} />
                  <span>Owner Sign-In (Local Dev)</span>
                </h2>
                <p className="modal-subtitle">
                  In production, <code>/owner</code> redirects to Cognito Hosted UI PKCE.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-icon"
                onClick={handleCancelDevSignIn}
                aria-label="Close sign-in dialog"
              >
                <X size={16} />
              </button>
            </div>
            <div className="modal-actions" style={{ marginTop: 18 }}>
              <button type="button" className="btn" onClick={handleCancelDevSignIn}>
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => void handleConfirmDevSignIn()}
              >
                Sign in as Dev Owner
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
