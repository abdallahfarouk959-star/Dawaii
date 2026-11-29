import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Menu, X } from "lucide-react";

const links = [
  { to: "/", label: "الرئيسية", isRoute: true },
  { to: "/search", label: "بحث الأدوية", isRoute: true },
  { to: "/categories", label: "تصنيفات الأدوية", isRoute: true },
  { to: "/scan-rx", label: "مسح الروشتة", isRoute: true },
  { to: "#how-it-works", label: "كيف يعمل دوائي", isRoute: false },
];

export function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  const isHome = pathname === "/";

  return (
    <header className="sticky top-0 z-50 h-16 border-b border-sage/40 bg-base/90 backdrop-blur-md" dir="rtl">
      <div className="mx-auto flex h-full max-w-6xl items-center justify-between gap-4 px-6 lg:grid lg:grid-cols-[1fr_auto_1fr]">
        <Link
          to="/"
          aria-label="دوائي Dawai - الرئيسية"
          className="flex shrink-0 items-center gap-2 text-pine lg:justify-self-start"
          onClick={() => setMenuOpen(false)}
        >
          <span className="text-xl font-bold leading-none">دوائي</span>
          <span className="font-english text-xs text-forest/80">Dawai</span>
        </Link>

        <nav aria-label="التنقل الرئيسي" className="hidden items-center gap-6 lg:flex lg:justify-self-center">
          {links.map(({ to, label, isRoute }) =>
            isRoute ? (
              <Link
                key={to}
                to={to}
                className={`whitespace-nowrap text-sm transition-colors hover:text-forest ${pathname === to ? "font-bold text-forest" : "text-pine/80"}`}
              >
                {label}
              </Link>
            ) : (
              <a
                key={to}
                href={isHome ? to : `/${to}`}
                className="whitespace-nowrap text-sm text-forest/90 transition-colors hover:text-forest"
              >
                {label}
              </a>
            ),
          )}
        </nav>

        <div className="flex shrink-0 items-center justify-end lg:justify-self-end">
          <button
            type="button"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-sage/50 text-pine lg:hidden"
            aria-label={menuOpen ? "إغلاق القائمة" : "فتح القائمة"}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {menuOpen && (
        <nav aria-label="التنقل الرئيسي" className="absolute inset-x-0 top-full flex flex-col border-b border-sage/50 bg-base px-6 py-2 lg:hidden">
          {links.map(({ to, label, isRoute }) =>
            isRoute ? (
              <Link
                key={to}
                to={to}
                onClick={() => setMenuOpen(false)}
                className={`border-b border-sage/50 py-3 text-sm last:border-b-0 ${pathname === to ? "font-bold text-forest" : "text-pine/80"}`}
              >
                {label}
              </Link>
            ) : (
              <a
                key={to}
                href={isHome ? to : `/${to}`}
                onClick={() => setMenuOpen(false)}
                className="border-b border-sage/50 py-3 text-sm text-forest/90 last:border-b-0"
              >
                {label}
              </a>
            ),
          )}
        </nav>
      )}
    </header>
  );
}
