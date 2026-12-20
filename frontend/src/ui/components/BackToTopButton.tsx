import { useEffect, useState } from "react";
import { ArrowUp } from "lucide-react";
import { resetUrlToRoot, shouldShowBackToTop } from "../../logic/navigation";

export function BackToTopButton() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const updateVisibility = () => {
      setVisible(shouldShowBackToTop(window.scrollY));
    };

    updateVisibility();
    window.addEventListener("scroll", updateVisibility, { passive: true });
    return () => window.removeEventListener("scroll", updateVisibility);
  }, []);

  return (
    <div className="back-to-top-dock">
      <button
        type="button"
        className={`back-to-top-btn${visible ? " is-visible" : ""}`}
        onClick={() => resetUrlToRoot()}
        aria-label="Back to top"
        title="Back to top"
        aria-hidden={!visible}
        tabIndex={visible ? 0 : -1}
      >
        <ArrowUp size={18} aria-hidden="true" />
      </button>
    </div>
  );
}
