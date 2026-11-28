import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { Camera, Search, ShieldAlert, ShieldCheck } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { ArabicWordReveal } from "../components/reactbits/ArabicWordReveal";
import { HeroAmbientField } from "../components/reactbits/HeroAmbientField";
import { MagneticPill } from "../components/reactbits/MagneticPill";
import { SafetyMarquee } from "../components/reactbits/SafetyMarquee";
import { ScrollytellingSection } from "../components/reactbits/ScrollytellingSection";
import { SpotlightCard } from "../components/reactbits/SpotlightCard";

type Drug = {
  query: string;
  name: string;
  ingredient: string;
  strength: string;
  form: string;
  officialPrice: string;
  alternative?: string;
  alternativePrice?: string;
  saving?: string;
  savingPercent?: string;
  alert?: string;
  release: "IMMEDIATE" | "EXTENDED";
  grade: "A" | "B" | "C" | "D";
};

const DRUGS: Drug[] = [
  { query: "Paracetamol 500", name: "Paracetamol 500", ingredient: "Paracetamol", strength: "500 mg", form: "قرص", officialPrice: "32.00", alternative: "BrandB 500", alternativePrice: "24.50", saving: "7.50", savingPercent: "23%", release: "IMMEDIATE", grade: "A" },
  { query: "Metformin 500 XR", name: "Metformin 500 XR", ingredient: "Metformin hydrochloride", strength: "500 mg", form: "قرص ممتد المفعول", officialPrice: "45.00", alert: "لا يسحق ولا يمضغ هذا القرص. لا تخلط ممتد المفعول (XR) مع العادي (IR).", release: "EXTENDED", grade: "B" },
  { query: "Warfarin 5mg", name: "Warfarin 5mg", ingredient: "Warfarin sodium", strength: "5 mg", form: "قرص", officialPrice: "38.00", alert: "دواء حساس (NTI): لا تغير الاسم التجاري دون استشارة الصيدلي أو الطبيب.", release: "IMMEDIATE", grade: "D" },
];

const footerLinks = [
  { href: "#home", label: "الرئيسية" },
  { href: "#comparison", label: "المقارنة الفورية" },
  { href: "#safety", label: "قواعد الأمان" },
  { href: "#how-it-works", label: "كيف يعمل دوائي" },
];

function EvidenceCard({ drug }: { drug: Drug }) {
  return (
    <div className="mt-4 rounded-xl border border-sage/50 bg-base p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-forest/85">
        <span className="font-english" dir="ltr">Source · eg-drugs dataset</span>
        <span className="font-english" dir="ltr">Updated · 2026-06-01</span>
      </div>
      <p className="mt-3 text-xs leading-relaxed text-forest/85" dir="ltr">Matched: Active Ingredient, Strength, Form, Release</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <span className="rounded-full bg-pine px-2.5 py-1 font-english text-[0.65rem] font-bold text-base" dir="ltr">Grade {drug.grade}</span>
        <span className="rounded-full border border-sage/50 px-2.5 py-1 font-english text-[0.65rem] text-forest/90" dir="ltr">{drug.release}</span>
      </div>
    </div>
  );
}

function ComparisonCard({ drug, pharmacistMode, selectedIndex, onSelect }: {
  drug: Drug;
  pharmacistMode: boolean;
  selectedIndex: number;
  onSelect: (index: number) => void;
}) {
  return (
    <SpotlightCard className="w-full rounded-2xl border border-sage/50 bg-base">
      <div className="flex items-center justify-between gap-4 border-b border-sage/50 p-5 sm:p-6">
        <div>
          <p className="text-xs text-forest/80">مقارنة مباشرة</p>
          <h2 className="mt-1 text-lg font-bold text-pine">محاكاة المقارنة الفورية</h2>
        </div>
        <span className="shrink-0 rounded-full border border-sage/50 bg-base px-3 py-1 text-[0.68rem] text-forest/90">
          {pharmacistMode ? "وضع الصيدلي" : "وضع المريض"}
        </span>
      </div>

      <div className="p-5 sm:p-6">
        <LayoutGroup id="comparison-cases">
          <div className="mb-5 flex flex-wrap gap-2">
            {DRUGS.map((item, index) => (
              <MagneticPill key={item.query} onClick={() => onSelect(index)} className="relative rounded-full border border-sage/50 px-3 py-1.5 font-english text-xs text-forest/90 transition-colors hover:text-forest" ariaLabel={item.query}>
                {selectedIndex === index && <motion.span layoutId="active-case" className="absolute inset-0 -z-0 rounded-full bg-card" transition={{ type: "spring", stiffness: 380, damping: 32 }} />}
                <span className="relative z-10">{item.query}</span>
              </MagneticPill>
            ))}
          </div>
        </LayoutGroup>

        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={drug.query} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.2 }}>
            <div className="flex items-start justify-between gap-4 rounded-xl bg-base p-4">
              <div className="min-w-0">
                <p className="font-english text-base font-bold text-pine" dir="ltr">{drug.name}</p>
                <p className="mt-2 text-sm text-forest/85">{drug.ingredient}</p>
                <p className="mt-1 text-xs text-forest/80">{drug.strength} · {drug.form} · {drug.release}</p>
              </div>
              <div className="shrink-0 text-end" dir="ltr">
                <p className="text-[0.65rem] text-forest/80">السعر الرسمي</p>
                <p className="mt-1 font-english text-xl font-bold text-pine">{drug.officialPrice} <span className="text-xs font-medium text-forest/85">EGP</span></p>
              </div>
            </div>

            <div className="mt-4">
              {drug.alternative ? (
                <div className="rounded-xl border border-sage/50 bg-base p-4">
                  <div className="flex items-center justify-between gap-4">
                    <div>
                      <p className="text-xs text-forest/85">المثيل المطابق الأرخص</p>
                      <p className="mt-1 font-english text-base font-bold text-pine" dir="ltr">{drug.alternative}</p>
                    </div>
                    <p className="font-english text-lg font-bold text-pine" dir="ltr">{drug.alternativePrice} <span className="text-xs font-medium text-forest/85">EGP</span></p>
                  </div>
                  <span className="mt-4 inline-flex rounded-full bg-pine px-2.5 py-1 text-xs font-bold text-base">وفر {drug.saving} ج.م · {drug.savingPercent}</span>
                </div>
              ) : (
                <div className="rounded-xl border border-forest/70 bg-base p-4 text-pine" role="alert">
                  <div className="flex items-start gap-3"><ShieldAlert className="mt-0.5 h-5 w-5" aria-hidden="true" /><p className="text-sm font-bold leading-7">{drug.alert}</p></div>
                </div>
              )}
            </div>
          </motion.div>
        </AnimatePresence>

        <AnimatePresence initial={false}>
          {pharmacistMode && (
            <motion.div initial={{ height: 0, opacity: 0, marginTop: 0 }} animate={{ height: "auto", opacity: 1, marginTop: 20 }} exit={{ height: 0, opacity: 0, marginTop: 0 }} transition={{ duration: 0.28, ease: "easeOut" }} className="overflow-hidden border-t border-sage/50 pt-5" aria-label="تفاصيل وضع الصيدلي">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="text-sm font-bold text-pine">تفاصيل المطابقة</span>
                <span className="rounded-full bg-pine px-3 py-1 font-english text-xs font-bold text-base" dir="ltr">Grade {drug.grade}</span>
              </div>
              <div className="mt-3 flex flex-wrap gap-2"><span className="rounded-full border border-sage/50 px-3 py-1 font-english text-xs text-forest/90" dir="ltr">{drug.release}</span><span className="rounded-full border border-sage/50 px-3 py-1 text-xs text-forest/85">تطابق موثق</span></div>
              <EvidenceCard drug={drug} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </SpotlightCard>
  );
}

interface LandingPageProps {
  pharmacistMode: boolean;
  onPharmacistModeChange: (enabled: boolean) => void;
}

export function LandingPage({ pharmacistMode, onPharmacistModeChange }: LandingPageProps) {
  const navigate = useNavigate();
  const [selectedIndex, setSelectedIndex] = useState(0);
  const selectedDrug = DRUGS[selectedIndex]!;
  const selectDrug = (index: number) => {
    setSelectedIndex(index);
  };

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar pharmacistMode={pharmacistMode} onPharmacistModeChange={onPharmacistModeChange} />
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

        <section id="comparison" aria-labelledby="comparison-heading" className="scroll-mt-16 border-y border-sage/50 bg-card py-16 sm:py-20">
          <div className="mx-auto grid max-w-6xl items-center gap-8 px-6 lg:grid-cols-[0.8fr_1.2fr] lg:gap-14">
            <div>
              <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">LIVE COMPARISON</p>
              <h2 id="comparison-heading" className="mt-3 text-2xl font-bold leading-relaxed text-pine sm:text-3xl">جرّب المقارنة على أمثلة حية</h2>
              <p className="mt-4 text-sm leading-7 text-forest/85">اختر دواءً لتشاهد كيف تتغير المطابقة أو يظهر تنبيه الأمان. الأمثلة توضيحية وليست أسعارًا فعلية.</p>
            </div>
            <ComparisonCard drug={selectedDrug} pharmacistMode={pharmacistMode} selectedIndex={selectedIndex} onSelect={selectDrug} />
          </div>
        </section>

        <section id="safety" aria-labelledby="safety-heading" className="bg-base py-16">
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-2xl">
              <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">DETERMINISTIC SAFETY</p>
              <h2 id="safety-heading" className="mt-3 text-2xl font-bold text-pine sm:text-3xl">لكل تطابق قاعدة واضحة</h2>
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
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
              <span className="text-xl font-bold">دوائي</span>
              <span className="font-english text-xs text-forest/80">Dawai</span>
            </a>
            <p className="mt-4 max-w-sm text-sm leading-7 text-forest/85">مساعدة المريض المصري في معرفة السعر الرسمي والمثيل المطابق الآمن بوضوح وشفافية.</p>
          </div>

          <div className="md:col-span-3">
            <h2 className="text-sm font-bold text-pine">روابط سريعة</h2>
            <nav aria-label="روابط التذييل" className="mt-3 flex flex-col items-start gap-2">
              {footerLinks.map(({ href, label }) => <a key={href} href={href} className="text-sm text-forest/85 transition-colors hover:text-forest">{label}</a>)}
              <button type="button" role="switch" aria-checked={pharmacistMode} onClick={() => onPharmacistModeChange(!pharmacistMode)} className="mt-1 text-sm text-forest/85 transition-colors hover:text-forest">وضع الصيدلي · {pharmacistMode ? "مفعل" : "غير مفعل"}</button>
            </nav>
          </div>

          <div className="md:col-span-4">
            <div className="rounded-xl border border-sage/60 bg-card p-4">
              <div className="flex items-start gap-3">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-forest/90" aria-hidden="true" />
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
