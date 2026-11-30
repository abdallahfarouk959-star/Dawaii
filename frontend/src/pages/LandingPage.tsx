import { useEffect } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Camera, Grid2X2, MapPin, Search, ShieldAlert } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { ArabicWordReveal } from "../components/reactbits/ArabicWordReveal";
import { HeroAmbientField } from "../components/reactbits/HeroAmbientField";
import { MagneticPill } from "../components/reactbits/MagneticPill";
import { SafetyMarquee } from "../components/reactbits/SafetyMarquee";
import { ScrollytellingSection } from "../components/reactbits/ScrollytellingSection";

const footerLinks = [
  { href: "#home", label: "الرئيسية" },
  { href: "#safety", label: "قواعد الأمان" },
];

function scrollToSection(id: string): boolean {
  const target = document.getElementById(id);
  if (!target) return false;
  const rect = target.getBoundingClientRect();
  if (rect.height <= 0) return false;

  const navbarOffset = 64;
  const top = Math.max(0, window.scrollY + rect.top - navbarOffset);
  window.scrollTo({ top, behavior: "smooth" });
  return true;
}

export function LandingPage() {
  const navigate = useNavigate();
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (pathname !== "/" || !hash) return;
    const id = hash.slice(1);
    if (!id) return;

    let cancelled = false;
    let rafId = 0;
    let timerId: ReturnType<typeof setTimeout> | undefined;
    const deadline = Date.now() + 1500;

    const tryScroll = () => {
      if (cancelled) return;
      if (scrollToSection(id)) return;
      if (Date.now() >= deadline) return;
      timerId = setTimeout(() => {
        rafId = requestAnimationFrame(tryScroll);
      }, 60);
    };

    rafId = requestAnimationFrame(() => {
      rafId = requestAnimationFrame(tryScroll);
    });

    return () => {
      cancelled = true;
      cancelAnimationFrame(rafId);
      if (timerId !== undefined) clearTimeout(timerId);
    };
  }, [pathname, hash]);

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />
      <main>
        <section id="home" className="relative isolate flex min-h-[calc(100vh-4rem)] items-center justify-center overflow-hidden bg-base py-20 sm:py-24">
          <HeroAmbientField />
          <div className="relative z-10 mx-auto flex w-full max-w-3xl flex-col items-center px-6 text-center">
            <h1 className="text-3xl font-bold leading-[1.35] text-pine sm:text-5xl">
              <ArabicWordReveal text="دواؤك بسعره الرسمي ومثيله المطابق بأمان تام" />
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-pine/80 sm:text-lg">
              نقارن الأدوية في السوق المصري بناء على تطابق المادة الفعالة التركيز الشكل الصيدلي ونوع الإطلاق  من اسم الدواء أو صورة الروشتة بدون تخمين.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
              <MagneticPill
                onClick={() => navigate("/search")}
                ariaLabel="ابحث عن دواء"
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-pine px-6 py-3 text-sm font-bold text-base transition-opacity hover:opacity-90"
              >
                <Search className="h-4 w-4" aria-hidden="true" />
                ابحث عن دواء
              </MagneticPill>
              <Link
                to="/categories"
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-sage/60 bg-card/80 px-6 py-3 text-sm font-bold text-pine transition-colors hover:border-forest"
              >
                <Grid2X2 className="h-4 w-4" aria-hidden="true" />
                تصنيفات الأدوية
              </Link>
              <Link
                to="/pharmacies"
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-sage/60 bg-card/80 px-6 py-3 text-sm font-bold text-pine transition-colors hover:border-forest"
              >
                <MapPin className="h-4 w-4" aria-hidden="true" />
                أقرب صيدلية
              </Link>
              <MagneticPill
                onClick={() => navigate("/scan-rx")}
                ariaLabel="امسح الروشتة"
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-sage/60 bg-card/80 px-6 py-3 text-sm font-bold text-pine transition-colors hover:border-forest"
              >
                <Camera className="h-4 w-4" aria-hidden="true" />
                امسح الروشتة
              </MagneticPill>
            </div>
          </div>
        </section>

        <section id="safety" aria-labelledby="safety-heading" className="bg-base py-16">
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-2xl">
              <h2 id="safety-heading" className="mt-0 text-2xl font-bold text-pine sm:text-3xl">لكل تطابق قاعدة واضحة</h2>
              <p className="mt-3 text-sm leading-7 text-forest/85">استكشف كيف نفرّق بين المثيل المطابق، والاختلاف الذي يحتاج مراجعة، وما لا يجوز خلطه.</p>
            </div>
            <div className="mt-9"><SafetyMarquee /></div>
          </div>
        </section>

        <ScrollytellingSection />

      </main>

      <footer className="border-t border-sage/50 bg-base">
        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 px-6 py-12 md:grid-cols-12">
          <div className="md:col-span-5">
            <a href="#home" className="inline-flex items-center gap-2 text-pine">
              <span className="text-xl font-bold">دوائي</span>
              <span className="font-english text-xs text-forest/80">Dawai</span>
            </a>
            <p className="mt-4 max-w-sm text-sm leading-7 text-forest/85">مساعدة المريض المصري في معرفة السعر الرسمي والمثيل المطابق الآمن بوضوح وشفافية.</p>
          </div>

          <div className="md:col-span-3">
            <h2 className="text-sm font-bold text-pine">روابط سريعة</h2>
            <nav aria-label="روابط التذييل" className="mt-3 flex flex-col items-start gap-2">
              {footerLinks.map(({ href, label }) => <a key={href} href={href} className="text-sm text-forest/85 transition-colors hover:text-forest">{label}</a>)}
              <Link
                to="/#how-it-works"
                onClick={() => scrollToSection("how-it-works")}
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                كيف يعمل دوائي
              </Link>
              <Link to="/categories" className="text-sm text-forest/85 transition-colors hover:text-forest">تصنيفات الأدوية</Link>
              <Link to="/pharmacies" className="text-sm text-forest/85 transition-colors hover:text-forest">أقرب صيدلية</Link>
              <Link to="/about" className="text-sm text-forest/85 transition-colors hover:text-forest">عن دوائي</Link>
            </nav>
          </div>

          <div className="md:col-span-4">
            <div className="rounded-xl border border-sage/60 bg-card p-4">
              <div className="flex items-start gap-3">
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-forest/90" aria-hidden="true" />
                <div>
                  <h2 className="text-sm font-bold text-pine">تنبيه طبي</h2>
                  <p className="mt-2 text-sm leading-7 text-forest/90">هذه المعلومات استرشادية فقط راجع الصيدلي أو الطبيب قبل تغيير أي دواء وتأكد من السعر في الصيدلية.</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-sage/50">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5 text-xs text-forest/80">
            <p>© 2026 دوائي (Dawai) · جميع الحقوق محفوظة</p>
            <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} className="rounded-lg border border-sage/50 px-3 py-2 text-forest/90 transition-colors hover:border-forest hover:text-forest">العودة للأعلى ↑</button>
          </div>
        </div>
      </footer>
    </div>
  );
}
