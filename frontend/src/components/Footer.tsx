import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { DawaiiLogo } from "./DawaiiLogo.tsx";
import { RxComingSoonBadge } from "./RxComingSoonBadge.tsx";

const links = [
  { to: "/", label: "الرئيسية" },
  { to: "/search", label: "بحث الأدوية والباركود" },
  { to: "/categories", label: "تصنيفات الأدوية" },
  { to: "/pharmacies", label: "أقرب صيدلية" },
  { to: "/scan-rx", label: "قراءة الروشتة" },
  { to: "/chat", label: "اسأل دوائي" },
  { to: "/about", label: "عن دوائي" },
];

export function Footer() {
  return (
    <footer className="border-t border-sage/50 bg-base pb-28 text-pine sm:pb-12" dir="rtl">
      <div className="mx-auto flex max-w-6xl flex-col space-y-6 px-6 pt-12 md:grid md:grid-cols-12 md:gap-8 md:space-y-0">
        <div className="min-w-0 md:col-span-5">
          <Link to="/" className="inline-flex min-h-11 items-center text-pine">
            <DawaiiLogo className="h-12 w-auto" />
          </Link>
          <p className="mt-4 max-w-sm text-sm leading-7 text-forest/85">
            مساعدة المريض المصري في معرفة بيانات الأدوية والأسعار والبدائل المحتملة بوضوح وشفافية.
          </p>
          <p className="mt-3 text-sm leading-7">
            تطوير فريق <bdi dir="ltr">Dawaii / AO Nexus</bdi>.
          </p>
          <a href="https://github.com/abdallahfarouk959-star/Dawaii/issues" target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center text-sm underline">
            تواصل مع الفريق وأبلغ عن مشكلة
          </a>
        </div>
        <div className="min-w-0 border-t border-sage/25 pt-6 md:col-span-3 md:border-t-0 md:pt-0">
          <h2 className="text-sm font-bold">روابط سريعة</h2>
          <nav aria-label="روابط التذييل" className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 sm:grid-cols-1 md:flex md:flex-col md:items-start">
            {links.map(({ to, label }) => (
              <Link key={to} to={to} className="flex min-h-10 min-w-0 flex-wrap items-center text-sm text-forest/85 hover:text-pine">
                {label}
                {to === "/scan-rx" && <RxComingSoonBadge />}
              </Link>
            ))}
          </nav>
        </div>
        <div className="min-w-0 space-y-4 border-t border-sage/25 pt-6 md:col-span-4 md:border-t-0 md:pt-0">
          <div className="rounded-xl border border-sage/60 bg-card p-4">
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <h2 className="text-sm font-bold">تنبيه طبي</h2>
                <p className="mt-2 text-sm leading-7">
                  المعلومات تعليمية واسترشادية فقط ولا تغني عن استشارة الطبيب أو الصيدلي. لا تبدأ دواءً أو تغيّره بناءً عليها، وتأكد من السعر والتوافر لدى الصيدلية.
                </p>
              </div>
            </div>
          </div>
          <div className="rounded-xl border border-sage/60 p-4">
            <h2 className="text-sm font-bold">خصوصية الروشتة</h2>
            <p className="mt-2 text-sm leading-7">
              تُعالج صور الروشتات فقط لاستخراج البيانات، ولا تُخزّن أو تُباع. أخفِ بياناتك الشخصية قبل الرفع.
            </p>
            <Link to="/about#privacy" className="inline-flex min-h-11 items-center text-sm underline">تفاصيل الخصوصية</Link>
          </div>
        </div>
      </div>
      <div className="border-t border-sage/50">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5 text-xs text-pine">
          <p>© {new Date().getFullYear()} دوائي · <bdi dir="ltr">Dawaii / AO Nexus</bdi></p>
          <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" })} className="min-h-11 rounded-lg border border-sage/50 bg-base px-3 py-2 text-pine hover:border-forest hover:bg-card">العودة للأعلى ↑</button>
        </div>
      </div>
    </footer>
  );
}
