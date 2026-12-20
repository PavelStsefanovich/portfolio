import { describe, expect, it, vi } from "vitest";
import { resetUrlToRoot, type NavigationWindowLike } from "../navigation";

function createMockWindow(
  pathname: string,
  search = "",
  hash = ""
): {
  win: NavigationWindowLike;
  replaceState: ReturnType<typeof vi.fn>;
  scrollTo: ReturnType<typeof vi.fn>;
} {
  const replaceState = vi.fn();
  const scrollTo = vi.fn();
  const win = {
    location: { pathname, search, hash },
    history: { replaceState },
    scrollTo,
  } as unknown as NavigationWindowLike;
  return { win, replaceState, scrollTo };
}

describe("resetUrlToRoot", () => {
  it("clears hash fragments like /#projects and /#field-notes to /", () => {
    for (const hash of ["#projects", "#field-notes"]) {
      const { win, replaceState, scrollTo } = createMockWindow("/", "", hash);
      resetUrlToRoot(win);
      expect(replaceState).toHaveBeenCalledTimes(1);
      expect(replaceState).toHaveBeenCalledWith(null, "", "/");
      expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "smooth" });
    }
  });

  it("clears non-root path, query string, and hash to /", () => {
    const { win, replaceState, scrollTo } = createMockWindow("/owner", "?foo=bar", "#field-notes");
    resetUrlToRoot(win);
    expect(replaceState).toHaveBeenCalledTimes(1);
    expect(replaceState).toHaveBeenCalledWith(null, "", "/");
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "smooth" });
  });

  it("does not call replaceState when already at /, while still scrolling to top", () => {
    const { win, replaceState, scrollTo } = createMockWindow("/", "", "");
    resetUrlToRoot(win);
    expect(replaceState).not.toHaveBeenCalled();
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "smooth" });
  });
});
