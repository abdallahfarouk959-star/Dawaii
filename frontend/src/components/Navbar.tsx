import { useState } from "react";
import { Menu, ShieldCheck, X } from "lucide-react";

type NavbarProps = {
  pharmacistMode: boolean;
  onPharmacistModeChange: (enabled: boolean) => void;
};

const links = [
  { href: "#home", label: "الرئيسية" },
  { href: "#comparison", label: "المقارنة الفورية" },
  { href: "#safety", label: "قواعد الأمان" },
  { href: "#how-it-works", label: "كيف يعمل دوائي" },
];

export function Navbar({ pharmacistMode, onPharmacistModeChange }: NavbarProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 h-16 border-b border-slate/40 bg-base/90 backdrop-blur-md" dir="rtl">
      <div className="mx-auto flex h-full max-w-6xl items-center justify-between gap-4 px-6">
        <a href="#home" aria-label="دوائي Dawai - الرئيسية" className="flex shrink-0 items-center gap-2 text-teal" onClick={() => setMenuOpen(false)}>
          <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          <span className="text-xl font-bold leading-none">دوائي</span>
          <span className="font-english text-xs text-teal/65">Dawai</span>
        </a>

        <nav aria-label="التنقل الرئيسي" className="hidden items-center gap-6 lg:flex">
          {links.map(({ href, label }) => (
            <a key={href} href={href} className="whitespace-nowrap text-sm text-teal/80 transition-colors hover:text-teal">
              {label}
            </a>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <button
            type="button"
            role="switch"
            aria-checked={pharmacistMode}
            aria-label="وضع الصيدلي"
            onClick={() => onPharmacistModeChange(!pharmacistMode)}
            className="flex items-center gap-2 text-xs font-medium text-teal transition-colors hover:text-teal"
          >
            <span className="hidden sm:inline">وضع الصيدلي</span>
            <span className={`relative h-6 w-11 rounded-full border transition-colors ${pharmacistMode ? "border-teal bg-teal/20" : "border-slate bg-card"}`} aria-hidden="true">
              <span className={`absolute top-1 h-4 w-4 rounded-full bg-teal transition-[inset-inline-start] duration-200 ${pharmacistMode ? "start-6" : "start-1"}`} />
            </span>
          </button>
          <a href="#comparison" className="hidden rounded-lg bg-teal px-4 py-2 text-xs font-bold text-base transition-opacity hover:opacity-90 sm:inline-flex">
            جرب المقارنة
          </a>
          <button type="button" className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate/60 text-teal lg:hidden" aria-label={menuOpen ? "إغلاق القائمة" : "فتح القائمة"} aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
            {menuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {menuOpen && (
        <nav aria-label="التنقل الرئيسي" className="absolute inset-x-0 top-full flex flex-col border-b border-slate/50 bg-base px-6 py-2 lg:hidden">
          {links.map(({ href, label }) => (
            <a key={href} href={href} onClick={() => setMenuOpen(false)} className="border-b border-slate/30 py-3 text-sm text-teal/85 last:border-b-0">
              {label}
            </a>
          ))}
          <a href="#comparison" onClick={() => setMenuOpen(false)} className="my-2 rounded-lg bg-teal px-4 py-2.5 text-center text-sm font-bold text-base sm:hidden">
            جرب المقارنة
          </a>
        </nav>
      )}
    </header>
  );
}
