/** Pure navigation helpers decoupled from React UI components. */

export type NavigationWindowLike = Pick<Window, "location" | "history" | "scrollTo">;

export const BACK_TO_TOP_SCROLL_THRESHOLD = 320;

export function shouldShowBackToTop(
  scrollY: number,
  threshold: number = BACK_TO_TOP_SCROLL_THRESHOLD
): boolean {
  return scrollY >= threshold;
}

export function resetUrlToRoot(win: NavigationWindowLike = window): void {
  const { pathname, search, hash } = win.location;
  if (pathname !== "/" || search !== "" || hash !== "") {
    win.history.replaceState(null, "", "/");
  }
  win.scrollTo({ top: 0, behavior: "smooth" });
}
