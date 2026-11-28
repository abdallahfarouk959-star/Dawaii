import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

const chapters = [
  { id: "01", title: "تطبيع البحث أو قراءة الروشتة", description: "يبدأ Dawai من الاسم الذي كتبته أو النص المستخرج من الروشتة. بعد المراجعة، يرتب البيانات الأساسية للدواء." },
  { id: "02", title: "بوابة الأمان الحتمية", description: "قواعد ثابتة تتحقق من نوع الإطلاق والتنبيهات المسجلة. لا نخلط XR مع IR ولا نخمن تحذيرًا دوائيًا." },
  { id: "03", title: "ترتيب المثائل والتوفير الفعلي", description: "بعد اكتمال حقول التطابق، ترتب المنتجات ذات السعر المعروف من الأرخص. السعر غير المتاح يأتي أخيرًا." },
  { id: "04", title: "بطاقة الدليل وإخلاء المسؤولية", description: "كل مقارنة توضيحية تعرض مصدر بياناتها وحقول المطابقة. راجع الصيدلي أو الطبيب قبل تغيير أي دواء." },
];

function ChapterVisual({ index }: { index: number }) {
  if (index === 0) {
    return (
      <div className="space-y-5">
        <div className="rounded-xl border border-sage/50 bg-card p-4">
          <p className="text-xs text-forest/80">بحث وارد</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-base px-3 py-1.5 text-sm text-pine">باراسيتامول 500</span>
            <span className="text-xs text-forest/80">←</span>
            <span className="rounded-full border border-sage/50 px-3 py-1.5 font-english text-xs text-forest/90" dir="ltr">نص من الروشتة</span>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ["active_ingredient", "Paracetamol"],
            ["strength", "500 mg"],
            ["form", "Tablet"],
            ["release_type", "IMMEDIATE"],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-sage/50 bg-card p-3">
              <span className="block font-english text-[0.62rem] text-forest/80" dir="ltr">{label}</span>
              <span className="mt-2 block font-english text-xs font-bold text-pine" dir="ltr">{value}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (index === 1) {
    return (
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sage/60 bg-card p-4">
          <span className="font-english text-sm font-bold text-pine" dir="ltr">XR ↔ IR</span>
          <span className="rounded-full bg-pine px-3 py-1 font-english text-xs font-bold text-base" dir="ltr">LOCKED</span>
        </div>
        <p className="text-sm leading-7 text-forest/90">نوع الإطلاق جزء من التطابق؛ اختلافه يمنع دمج المنتجين في مثيل واحد.</p>
        <div className="flex flex-wrap gap-2">
          <span className="rounded-full border border-forest bg-sage/35 px-3 py-1.5 font-english text-xs font-bold text-pine" dir="ltr">DO_NOT_CRUSH</span>
          <span className="rounded-full border border-forest bg-sage/35 px-3 py-1.5 font-english text-xs font-bold text-pine" dir="ltr">NTI · REVIEW REQUIRED</span>
        </div>
      </div>
    );
  }

  if (index === 2) {
    return (
      <div className="space-y-5">
        {[
          { name: "BrandA 500", price: "32.00 EGP", width: "100%" },
          { name: "BrandB 500", price: "24.50 EGP", width: "76.5%" },
          { name: "السعر غير متاح", price: "—", width: "18%" },
        ].map((row, rowIndex) => (
          <div key={row.name}>
            <div className="mb-2 flex items-center justify-between gap-3 text-sm">
              <span className="font-english text-pine" dir="ltr">{row.name}</span>
              <span className="font-english text-forest/85" dir="ltr">{row.price}</span>
            </div>
            <div className="h-3 overflow-hidden rounded-full bg-card">
              <motion.div initial={{ width: 0 }} animate={{ width: row.width }} transition={{ delay: rowIndex * 0.1, duration: 0.7 }} className="h-full rounded-full bg-forest" />
            </div>
          </div>
        ))}
        <div className="inline-flex rounded-full bg-pine px-3 py-1.5 text-sm font-bold text-base">وفر 7.50 ج.م · 23%</div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-sage/60 bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-sm font-bold text-pine">تم التحقق من الدليل</span>
          <span className="rounded-full bg-pine px-3 py-1 font-english text-xs font-bold text-base" dir="ltr">VERIFIED</span>
        </div>
        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
          {[
            ["Source", "eg-drugs dataset"],
            ["Updated Date", "2026-06-01"],
            ["Matched Fields", "4 / 4"],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-sage/50 bg-base p-3">
              <span className="block font-english text-[0.62rem] text-forest/80" dir="ltr">{label}</span>
              <span className="mt-2 block font-english text-xs font-bold text-pine" dir="ltr">{value}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-xl border border-sage/50 bg-card p-4">
        <p className="text-sm leading-7 text-forest/90">هذه المعلومات استرشادية فقط. راجع الصيدلي أو الطبيب قبل تغيير أي دواء.</p>
      </div>
    </div>
  );
}

export function ScrollytellingSection() {
  const sectionRef = useRef<HTMLElement>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);
  const [activeStep, setActiveStep] = useState(0);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    const section = sectionRef.current;
    const wrapper = wrapperRef.current;
    if (!section || !wrapper) return;

    const desktop = window.matchMedia("(min-width: 1024px)");
    let trigger: ScrollTrigger | undefined;
    let scrubTween: gsap.core.Tween | undefined;

    const connect = () => {
      trigger?.kill();
      scrubTween?.kill();
      trigger = undefined;
      scrubTween = undefined;

      if (desktop.matches && !prefersReducedMotion) {
        const progress = { value: 0 };
        scrubTween = gsap.to(progress, {
          value: 1,
          ease: "none",
          scrollTrigger: {
            trigger: section,
            start: "top top+=64",
            end: "+=2200",
            pin: wrapper,
            pinSpacing: true,
            scrub: 0.5,
            invalidateOnRefresh: true,
            onUpdate: (self) => {
              const nextStep = Math.min(chapters.length - 1, Math.floor(self.progress * chapters.length));
              setActiveStep((current) => current === nextStep ? current : nextStep);
            },
          },
        });
        trigger = scrubTween.scrollTrigger ?? undefined;
      }
    };

    connect();
    desktop.addEventListener("change", connect);
    return () => {
      trigger?.kill();
      scrubTween?.kill();
      desktop.removeEventListener("change", connect);
    };
  }, [prefersReducedMotion]);

  return (
    <section ref={sectionRef} id="how-it-works" aria-labelledby="story-heading" className="border-y border-sage/50 bg-card lg:min-h-[calc(100vh-4rem)]">
      <div ref={wrapperRef} className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-8 px-6 py-14 lg:min-h-[calc(100vh-4rem)] lg:grid-cols-2 lg:gap-14 lg:py-12">
        <div className="text-start">
          <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">THE DAWAI METHOD</p>
          <h2 id="story-heading" className="mt-3 text-2xl font-bold leading-relaxed text-pine sm:text-3xl">من البحث إلى دليل واضح</h2>

          <div className="mt-8 flex flex-wrap gap-2" aria-label="مراحل المقارنة">
            {chapters.map((chapter, index) => (
              <button key={chapter.id} type="button" onClick={() => setActiveStep(index)} aria-current={activeStep === index ? "step" : undefined} className={"rounded-full border px-3 py-2 font-english text-xs transition-colors " + (activeStep === index ? "border-forest bg-forest text-base" : "border-sage/50 text-forest/80 hover:border-forest hover:text-forest")}>
                {chapter.id}
              </button>
            ))}
          </div>

          <div className="mt-4 h-1 overflow-hidden rounded-full bg-base" role="progressbar" aria-valuemin={1} aria-valuemax={chapters.length} aria-valuenow={activeStep + 1}>
            <motion.div className="h-full rounded-full bg-forest" animate={{ width: `${((activeStep + 1) / chapters.length) * 100}%` }} transition={{ duration: prefersReducedMotion ? 0 : 0.35 }} />
          </div>

          <div className="mt-8 min-h-48">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={activeStep} initial={prefersReducedMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={prefersReducedMotion ? undefined : { opacity: 0, y: -10 }} transition={{ duration: prefersReducedMotion ? 0 : 0.24 }}>
                <span className="inline-flex rounded-full bg-base px-3 py-1 font-english text-xs font-bold text-forest/90" dir="ltr">{chapters[activeStep].id}</span>
                <h3 className="mt-4 text-2xl font-bold leading-relaxed text-pine sm:text-3xl">{chapters[activeStep].title}</h3>
                <p className="mt-4 max-w-lg text-sm leading-8 text-forest/85">{chapters[activeStep].description}</p>
              </motion.div>
            </AnimatePresence>
          </div>
        </div>

        <div className="min-w-0">
          <div className="min-h-[410px] rounded-2xl border border-sage/60 bg-base p-5 sm:min-h-[440px] sm:p-6">
            <div className="mb-7 flex items-center justify-between gap-4 border-b border-sage/50 pb-4">
              <span className="font-english text-xs tracking-[0.14em] text-forest/80" dir="ltr">LIVE EXAMPLE</span>
              <span className="rounded-full bg-card px-3 py-1 font-english text-xs font-bold text-pine" dir="ltr">{chapters[activeStep].id}</span>
            </div>
            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={activeStep} initial={prefersReducedMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={prefersReducedMotion ? undefined : { opacity: 0, y: -10 }} transition={{ duration: prefersReducedMotion ? 0 : 0.26 }}>
                <ChapterVisual index={activeStep} />
              </motion.div>
            </AnimatePresence>
          </div>
        </div>
      </div>
    </section>
  );
}
