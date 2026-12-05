import { Link, useNavigate } from "react-router-dom";
import { Camera, Grid2X2, MapPin, Search } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { RxComingSoonBadge } from "../components/RxComingSoonBadge.tsx";
import { isRxScannerEnabled } from "../utils/rxScanner.ts";
import { ArabicWordReveal } from "../components/reactbits/ArabicWordReveal";
import { HeroAmbientField } from "../components/reactbits/HeroAmbientField";
import { MagneticPill } from "../components/reactbits/MagneticPill";
import { SafetyMarquee } from "../components/reactbits/SafetyMarquee";
import { ScrollytellingSection } from "../components/reactbits/ScrollytellingSection";

export function LandingPage() {
  const navigate = useNavigate();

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
                ariaLabel={isRxScannerEnabled ? "قراءة الروشتة" : "قراءة الروشتة — قريباً"}
                className="inline-flex min-h-12 items-center justify-center gap-1.5 rounded-xl border border-sage/60 bg-card/80 px-6 py-3 text-sm font-bold text-pine transition-colors hover:border-forest"
              >
                <Camera className="h-4 w-4" aria-hidden="true" />
                قراءة الروشتة
                <RxComingSoonBadge />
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


    </div>
  );
}
