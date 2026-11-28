import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Menu, ShieldCheck, X } from "lucide-react";

type NavbarProps = {
  pharmacistMode: boolean;
  onPharmacistModeChange: (enabled: boolean) => void;
};

const links = [
  { to: "/", label: "الرئيسية", isRoute: true },
  { to: "/search", label: "بحث الأدوية", isRoute: true },
  { to: "/scan-rx", label: "مسح الروشتة", isRoute: true },
  { to: "#comparison", label: "المقارنة الفورية", isRoute: false },
  { to: "#safety", label: "قواعد الأمان", isRoute: false },
  { to: "#how-it-works", label: "كيف يعمل دوائي", isRoute: false },
];

export function Navbar({ pharmacistMode, onPharmacistModeChange }: NavbarProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  const isHome = pathname === "/";

  return (
    <header className="sticky top-0 z-50 h-16 border-b border-sage/40 bg-base/90 backdrop-blur-md" dir="rtl">
      <div className="mx-auto flex h-full max-w-6xl items-center justify-between gap-4 px-6">
        <Link to="/" aria-label="دوائي Dawai - الرئيسية" className="flex shrink-0 items-center gap-2 text-pine" onClick={() => setMenuOpen(false)}>
          <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          <span className="text-xl font-bold leading-none">دوائي</span>
          <span className="font-english text-xs text-forest/80">Dawai</span>
        </Link>

        <nav aria-label="التنقل الرئيسي" className="hidden items-center gap-6 lg:flex">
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

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <button
            type="button"
            role="switch"
            aria-checked={pharmacistMode}
            aria-label="وضع الصيدلي"
            onClick={() => onPharmacistModeChange(!pharmacistMode)}
            className={`flex items-center gap-2 text-xs font-medium transition-colors hover:text-forest ${pharmacistMode ? "text-forest" : "text-pine"}`}
          >
            <span className="hidden sm:inline">وضع الصيدلي</span>
            <span className={`relative h-6 w-11 rounded-full border transition-colors ${pharmacistMode ? "border-forest bg-forest/20" : "border-sage/50 bg-card"}`} aria-hidden="true">
              <span className={`absolute top-1 h-4 w-4 rounded-full bg-forest transition-[inset-inline-start] duration-200 ${pharmacistMode ? "start-6" : "start-1"}`} />
            </span>
          </button>
          <a href={isHome ? "#comparison" : "/#comparison"} className="hidden rounded-lg bg-pine px-4 py-2 text-xs font-bold text-base transition-opacity hover:opacity-90 sm:inline-flex">
            جرب المقارنة
          </a>
          <button type="button" className="flex h-9 w-9 items-center justify-center rounded-lg border border-sage/50 text-pine lg:hidden" aria-label={menuOpen ? "إغلاق القائمة" : "فتح القائمة"} aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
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
          <a href={isHome ? "#comparison" : "/#comparison"} onClick={() => setMenuOpen(false)} className="my-2 rounded-lg bg-pine px-4 py-2.5 text-center text-sm font-bold text-base sm:hidden">
            جرب المقارنة
          </a>
        </nav>
      )}
    </header>
  );
}
