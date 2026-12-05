import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";
import { LogIn, LogOut, Menu, Moon, Sun, UserRound, X } from "lucide-react";
import { DawaiiLogo } from "./DawaiiLogo.tsx";
import { useTheme } from "../context/ThemeContext.tsx";
import { usePatient } from "../context/PatientContext.tsx";
import { useLockBodyScroll } from "../hooks/useLockBodyScroll.ts";
import { RxComingSoonBadge } from "./RxComingSoonBadge.tsx";

const links = [
  { to: "/", label: "الرئيسية" },
  { to: "/search", label: "بحث الأدوية" },
  { to: "/categories", label: "تصنيفات الأدوية" },
  { to: "/pharmacies", label: "أقرب صيدلية" },
  { to: "/scan-rx", label: "قراءة الروشتة" },
  { to: "/medications", label: "أدويتي" },
  { to: "/about", label: "عن دوائي" },
];

export function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  const { theme, toggleTheme } = useTheme();
  const { user, profile, signOut } = usePatient();
  useLockBodyScroll(menuOpen);

  const handleSignOut = async () => {
    try {
      await signOut();
      setMenuOpen(false);
    } catch {
      return;
    }
  };

  useEffect(() => {
    if (!menuOpen) return;
    const desktop = window.matchMedia("(min-width: 1024px)");
    const closeOnDesktop = () => {
      if (desktop.matches) setMenuOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setMenuOpen(false);
      menuButtonRef.current?.focus();
    };
    closeOnDesktop();
    desktop.addEventListener("change", closeOnDesktop);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      desktop.removeEventListener("change", closeOnDesktop);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [menuOpen]);

  return (
    <>
    <header className="sticky top-0 z-50 h-16 overflow-visible border-b border-sage/40 bg-base/90 backdrop-blur-md" dir="rtl">
      <div className="mx-auto flex h-full w-full max-w-6xl items-center justify-between gap-2 px-4 sm:gap-4 sm:px-6 lg:grid lg:grid-cols-[auto_minmax(0,1fr)_auto] lg:gap-3 xl:gap-4">
        <div className="flex min-w-0 shrink-0 items-center lg:justify-self-start">
          <Link
            to="/"
            aria-label="دوائي Dawai - الرئيسية"
            className="flex min-h-11 min-w-0 items-center text-pine"
            onClick={() => setMenuOpen(false)}
          >
            <DawaiiLogo variant="lockup" className="h-8 w-auto max-w-[6rem] sm:h-10 sm:max-w-[9rem] xl:max-w-[10.5rem]" />
          </Link>
        </div>

        <nav aria-label="التنقل الرئيسي" className="hidden min-w-0 items-center justify-center gap-2 lg:flex lg:justify-self-center xl:gap-3 2xl:gap-4">
          {links.map(({ to, label }) => (
            <Link
              key={to}
              to={to}
              aria-current={pathname === to ? "page" : undefined}
              className={`inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap text-[13px] font-medium transition-colors hover:text-forest xl:text-[15px] ${pathname === to ? "font-bold text-forest" : "text-pine/80"}`}
            >
              {label}
              {to === "/scan-rx" && <RxComingSoonBadge />}
            </Link>
          ))}
        </nav>

        <div className="flex min-w-0 shrink-0 items-center justify-end gap-2.5 lg:justify-self-end">
          <button
            type="button"
            onClick={toggleTheme}
            className={`${menuOpen ? "hidden lg:inline-flex" : "inline-flex"} min-h-11 min-w-11 items-center justify-center rounded-xl border border-sage/50 text-pine transition-colors hover:bg-card`}
            aria-label={theme === "dark" ? "التبديل إلى الوضع الفاتح" : "التبديل إلى الوضع الداكن"}
            title={theme === "dark" ? "التبديل إلى الوضع الفاتح" : "التبديل إلى الوضع الداكن"}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
          </button>
          <div className="hidden items-center gap-2.5 lg:flex">
            {user ? (
              <>
                <button
                  type="button"
                  onClick={() => void handleSignOut()}
                  className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-full border border-sage/40 text-forest/75 transition-colors hover:bg-card hover:text-pine"
                  title="تسجيل الخروج"
                  aria-label="تسجيل الخروج"
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                </button>
                <Link
                  to="/profile"
                  title={profile?.full_name || "بروفايلي"}
                  aria-current={pathname === "/profile" ? "page" : undefined}
                  className="inline-flex min-h-11 min-w-0 max-w-[148px] items-center gap-1.5 rounded-full border border-sage/50 bg-card px-2 text-xs font-semibold text-pine transition-colors hover:bg-base xl:max-w-[190px] xl:gap-2 xl:px-3 xl:text-sm"
                >
                  <UserRound className="h-4 w-4 shrink-0 text-forest" aria-hidden="true" />
                  <span className="max-w-[120px] truncate">{profile?.full_name || "بروفايلي"}</span>
                </Link>
              </>
            ) : (
              <Link
                to="/auth"
                className="inline-flex min-h-11 shrink-0 items-center justify-center gap-1.5 rounded-full bg-pine px-3 text-xs font-bold text-base transition-opacity hover:opacity-90 xl:gap-2 xl:px-4 xl:text-sm"
              >
                <LogIn className="h-4 w-4" aria-hidden="true" />
                تسجيل الدخول
              </Link>
            )}
          </div>
          <button
            ref={menuButtonRef}
            type="button"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-sage/50 text-pine lg:hidden"
            aria-label={menuOpen ? "إغلاق القائمة" : "فتح القائمة"}
            aria-expanded={menuOpen}
            aria-controls="mobile-navigation"
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>

      {menuOpen && createPortal(
        <div className="fixed inset-x-0 bottom-0 top-16 z-[70] overflow-hidden bg-pine/25 backdrop-blur-[1px] lg:hidden" dir="rtl" data-lenis-prevent onMouseDown={(event) => {
          if (event.target === event.currentTarget) setMenuOpen(false);
        }}>
          <nav id="mobile-navigation" aria-label="التنقل الرئيسي" className="absolute inset-x-0 top-0 flex max-h-full flex-col overflow-y-auto overscroll-contain border-b border-sage/50 bg-base px-4 py-2 text-right text-pine sm:px-6" data-lenis-prevent onMouseDown={(event) => event.stopPropagation()}>
            {links.map(({ to, label }) => (
              <Link
                key={to}
                to={to}
                aria-current={pathname === to ? "page" : undefined}
                onClick={() => setMenuOpen(false)}
                className={`flex min-h-11 w-full items-center gap-1.5 border-b border-sage/50 py-3 text-base font-medium transition-colors hover:bg-card hover:text-pine ${pathname === to ? "font-bold text-forest" : "text-pine/80"}`}
              >
                {label}
                {to === "/scan-rx" && <RxComingSoonBadge />}
              </Link>
            ))}
            <div className="mt-3 flex items-center justify-between gap-3 border-t border-sage/50 pt-3">
              <span className="text-sm font-medium text-pine">المظهر</span>
              <button
                type="button"
                onClick={toggleTheme}
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-sage/50 bg-card px-4 text-sm font-semibold text-pine transition-colors hover:bg-base"
                aria-label={theme === "dark" ? "التبديل إلى الوضع الفاتح" : "التبديل إلى الوضع الداكن"}
                title={theme === "dark" ? "التبديل إلى الوضع الفاتح" : "التبديل إلى الوضع الداكن"}
              >
                {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
                {theme === "dark" ? "الوضع الفاتح" : "الوضع الداكن"}
              </button>
            </div>
            <div className="mt-3 flex items-center gap-2 border-t border-sage/50 pt-3">
              {user ? (
                <>
                  <Link
                    to="/profile"
                    aria-current={pathname === "/profile" ? "page" : undefined}
                    onClick={() => setMenuOpen(false)}
                    className="inline-flex min-h-11 min-w-0 flex-1 items-center gap-2 rounded-xl border border-sage/50 bg-card px-4 text-sm font-semibold text-pine transition-colors hover:bg-base"
                  >
                    <UserRound className="h-4 w-4 shrink-0 text-forest" aria-hidden="true" />
                    <span className="truncate">{profile?.full_name || "بروفايلي"}</span>
                  </Link>
                  <button
                    type="button"
                    onClick={() => void handleSignOut()}
                    className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-sage/50 px-3 text-sm font-semibold text-forest transition-colors hover:bg-card hover:text-pine"
                    title="تسجيل الخروج"
                    aria-label="تسجيل الخروج"
                  >
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                    <span>تسجيل الخروج</span>
                  </button>
                </>
              ) : (
                <Link
                  to="/auth"
                  onClick={() => setMenuOpen(false)}
                  className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-pine px-4 text-sm font-bold text-base transition-opacity hover:opacity-90"
                >
                  <LogIn className="h-4 w-4" aria-hidden="true" />
                  تسجيل الدخول
                </Link>
              )}
            </div>
          </nav>
        </div>,
        document.body,
      )}
    </>
  );
}
