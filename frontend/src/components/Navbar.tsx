import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Menu, Moon, Sun, X } from "lucide-react";
import { DawaiiLogo } from "./DawaiiLogo.tsx";
import { useTheme } from "../context/ThemeContext.tsx";

const links = [
  { to: "/", label: "الرئيسية", isRoute: true },
  { to: "/search", label: "بحث الأدوية", isRoute: true },
  { to: "/categories", label: "تصنيفات الأدوية", isRoute: true },
  { to: "/pharmacies", label: "أقرب صيدلية", isRoute: true },
  { to: "/scan-rx", label: "مسح الروشتة", isRoute: true },
  { to: "/#how-it-works", label: "كيف يعمل دوائي", isRoute: false },
  { to: "/about", label: "عن دوائي", isRoute: true },
];

export function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  const isHome = pathname === "/";
  const { theme, toggleTheme } = useTheme();

  const scrollToHowItWorks = () => {
    const target = document.getElementById("how-it-works");
    if (!target) return;
    const top = Math.max(0, window.scrollY + target.getBoundingClientRect().top - 64);
    window.scrollTo({ top, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  };

  useEffect(() => {
    if (!menuOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setMenuOpen(false);
      menuButtonRef.current?.focus();
    };
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  return (
    <header className="sticky top-0 z-50 h-16 border-b border-sage/40 bg-base/90 backdrop-blur-md" dir="rtl">
      <div className="mx-auto flex h-full max-w-6xl items-center justify-between gap-4 px-6 xl:grid xl:grid-cols-[1fr_auto_1fr]">
        <Link
          to="/"
          aria-label="دوائي Dawai - الرئيسية"
          className="flex min-h-11 shrink-0 items-center gap-2.5 text-pine xl:justify-self-start"
          onClick={() => setMenuOpen(false)}
        >
          <DawaiiLogo variant="lockup" className="h-10 w-auto max-w-[10.5rem]" />
        </Link>

        <nav aria-label="التنقل الرئيسي" className="hidden items-center gap-4 xl:flex xl:justify-self-center">
          {links.map(({ to, label, isRoute }) =>
            isRoute ? (
              <Link
                key={to}
                to={to}
                aria-current={pathname === to ? "page" : undefined}
                className={`inline-flex min-h-11 items-center whitespace-nowrap text-sm transition-colors hover:text-forest ${pathname === to ? "font-bold text-forest" : "text-pine/80"}`}
              >
                {label}
              </Link>
            ) : (
              <Link
                key={to}
                to={to}
                onClick={() => {
                  if (isHome) scrollToHowItWorks();
                }}
                className="inline-flex min-h-11 items-center whitespace-nowrap text-sm text-forest/90 transition-colors hover:text-forest"
              >
                {label}
              </Link>
            ),
          )}
        </nav>

        <div className="flex shrink-0 items-center justify-end gap-2 xl:justify-self-end">
          <button
            type="button"
            onClick={toggleTheme}
            className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-sage/50 text-pine transition-colors hover:bg-card"
            aria-label={theme === "dark" ? "التبديل إلى الوضع الفاتح" : "التبديل إلى الوضع الداكن"}
            title={theme === "dark" ? "التبديل إلى الوضع الفاتح" : "التبديل إلى الوضع الداكن"}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
          </button>
          <button
            ref={menuButtonRef}
            type="button"
            className="flex h-11 w-11 items-center justify-center rounded-lg border border-sage/50 text-pine xl:hidden"
            aria-label={menuOpen ? "إغلاق القائمة" : "فتح القائمة"}
            aria-expanded={menuOpen}
            aria-controls="mobile-navigation"
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {menuOpen && (
        <nav id="mobile-navigation" aria-label="التنقل الرئيسي" className="absolute inset-x-0 top-full flex max-h-[calc(100dvh-4rem)] flex-col overflow-y-auto overscroll-contain border-b border-sage/50 bg-base px-6 py-2 xl:hidden">
          {links.map(({ to, label, isRoute }) =>
            isRoute ? (
              <Link
                key={to}
                to={to}
                aria-current={pathname === to ? "page" : undefined}
                onClick={() => setMenuOpen(false)}
                className={`border-b border-sage/50 py-3 text-sm last:border-b-0 ${pathname === to ? "font-bold text-forest" : "text-pine/80"}`}
              >
                {label}
              </Link>
            ) : (
              <Link
                key={to}
                to={to}
                onClick={() => {
                  setMenuOpen(false);
                  if (isHome) scrollToHowItWorks();
                }}
                className="border-b border-sage/50 py-3 text-sm text-forest/90 last:border-b-0"
              >
                {label}
              </Link>
            ),
          )}
        </nav>
      )}
    </header>
  );
}
