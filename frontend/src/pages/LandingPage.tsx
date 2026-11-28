import { useEffect, useState, type FormEvent } from "react";
import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { Search, ShieldAlert, ShieldCheck } from "lucide-react";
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
  aliases?: string[];
  alternative?: string;
  alternativePrice?: string;
  saving?: string;
  savingPercent?: string;
  alert?: string;
  release: "IMMEDIATE" | "EXTENDED";
  grade: "A" | "B" | "C" | "D";
};

const DRUGS: Drug[] = [
  { query: "Paracetamol 500", aliases: ["باراسيتامول"], name: "Paracetamol 500", ingredient: "Paracetamol", strength: "500 mg", form: "قرص", officialPrice: "32.00", alternative: "BrandB 500", alternativePrice: "24.50", saving: "7.50", savingPercent: "23%", release: "IMMEDIATE", grade: "A" },
  { query: "Metformin 500 XR", aliases: ["ميتفورمين"], name: "Metformin 500 XR", ingredient: "Metformin hydrochloride", strength: "500 mg", form: "قرص ممتد المفعول", officialPrice: "45.00", alert: "لا يسحق ولا يمضغ هذا القرص. لا تخلط ممتد المفعول (XR) مع العادي (IR).", release: "EXTENDED", grade: "B" },
  { query: "Warfarin 5mg", aliases: ["وارفارين"], name: "Warfarin 5mg", ingredient: "Warfarin sodium", strength: "5 mg", form: "قرص", officialPrice: "38.00", alert: "دواء حساس (NTI): لا تغير الاسم التجاري دون استشارة الصيدلي أو الطبيب.", release: "IMMEDIATE", grade: "D" },
];

const footerLinks = [
  { href: "#home", label: "الرئيسية" },
  { href: "#comparison", label: "المقارنة الفورية" },
  { href: "#safety", label: "قواعد الأمان" },
  { href: "#how-it-works", label: "كيف يعمل دوائي" },
];

function readPharmacistPreference() {
  try {
    return window.localStorage.getItem("dawai-pharmacist-view") === "true";
  } catch {
    return false;
  }
}

function EvidenceCard({ drug }: { drug: Drug }) {
  return (
    <div className="mt-4 rounded-xl border border-slate/50 bg-base p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-teal/75">
        <span className="font-english" dir="ltr">Source · eg-drugs dataset</span>
        <span className="font-english" dir="ltr">Updated · 2026-06-01</span>
      </div>
      <p className="mt-3 text-xs leading-relaxed text-teal/75" dir="ltr">Matched: Active Ingredient, Strength, Form, Release</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <span className="rounded-full bg-teal px-2.5 py-1 font-english text-[0.65rem] font-bold text-base" dir="ltr">Grade {drug.grade}</span>
        <span className="rounded-full border border-slate/60 px-2.5 py-1 font-english text-[0.65rem] text-teal/80" dir="ltr">{drug.release}</span>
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
    <SpotlightCard className="w-full rounded-2xl border border-slate/60 bg-card">
      <div className="flex items-center justify-between gap-4 border-b border-slate/50 p-5 sm:p-6">
        <div>
          <p className="text-xs text-teal/60">مقارنة مباشرة</p>
          <h2 className="mt-1 text-lg font-bold text-teal">محاكاة المقارنة الفورية</h2>
        </div>
        <span className="shrink-0 rounded-full border border-slate/60 bg-base px-3 py-1 text-[0.68rem] text-teal/85">
          {pharmacistMode ? "وضع الصيدلي" : "وضع المريض"}
        </span>
      </div>

      <div className="p-5 sm:p-6">
        <LayoutGroup id="comparison-cases">
          <div className="mb-5 flex flex-wrap gap-2">
            {DRUGS.map((item, index) => (
              <MagneticPill key={item.query} onClick={() => onSelect(index)} className="relative rounded-full border border-slate/60 px-3 py-1.5 font-english text-xs text-teal/80 transition-colors hover:text-teal" ariaLabel={item.query}>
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
                <p className="font-english text-base font-bold text-teal" dir="ltr">{drug.name}</p>
                <p className="mt-2 text-sm text-teal/75">{drug.ingredient}</p>
                <p className="mt-1 text-xs text-teal/60">{drug.strength} · {drug.form} · {drug.release}</p>
              </div>
              <div className="shrink-0 text-end" dir="ltr">
                <p className="text-[0.65rem] text-teal/60">السعر الرسمي</p>
                <p className="mt-1 font-english text-xl font-bold text-teal">{drug.officialPrice} <span className="text-xs font-medium text-teal/70">EGP</span></p>
              </div>
            </div>

            <div className="mt-4">
              {drug.alternative ? (
                <div className="rounded-xl border border-slate/50 bg-base p-4">
                  <div className="flex items-center justify-between gap-4">
                    <div>
                      <p className="text-xs text-teal/70">المثيل المطابق الأرخص</p>
                      <p className="mt-1 font-english text-base font-bold text-teal" dir="ltr">{drug.alternative}</p>
                    </div>
                    <p className="font-english text-lg font-bold text-teal" dir="ltr">{drug.alternativePrice} <span className="text-xs font-medium text-teal/70">EGP</span></p>
                  </div>
                  <span className="mt-4 inline-flex rounded-full bg-teal px-2.5 py-1 text-xs font-bold text-base">وفر {drug.saving} ج.م · {drug.savingPercent}</span>
                </div>
              ) : (
                <div className="rounded-xl border border-teal/70 bg-base p-4 text-teal" role="alert">
                  <div className="flex items-start gap-3"><ShieldAlert className="mt-0.5 h-5 w-5" aria-hidden="true" /><p className="text-sm font-bold leading-7">{drug.alert}</p></div>
                </div>
              )}
            </div>
          </motion.div>
        </AnimatePresence>

        <AnimatePresence initial={false}>
          {pharmacistMode && (
            <motion.div initial={{ height: 0, opacity: 0, marginTop: 0 }} animate={{ height: "auto", opacity: 1, marginTop: 20 }} exit={{ height: 0, opacity: 0, marginTop: 0 }} transition={{ duration: 0.28, ease: "easeOut" }} className="overflow-hidden border-t border-slate/50 pt-5" aria-label="تفاصيل وضع الصيدلي">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="text-sm font-bold text-teal">تفاصيل المطابقة</span>
                <span className="rounded-full bg-teal px-3 py-1 font-english text-xs font-bold text-base" dir="ltr">Grade {drug.grade}</span>
              </div>
              <div className="mt-3 flex flex-wrap gap-2"><span className="rounded-full border border-slate/60 px-3 py-1 font-english text-xs text-teal/80" dir="ltr">{drug.release}</span><span className="rounded-full border border-slate/60 px-3 py-1 text-xs text-teal/75">تطابق موثق</span></div>
              <EvidenceCard drug={drug} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </SpotlightCard>
  );
}

export function LandingPage() {
  const [pharmacistMode, setPharmacistMode] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [query, setQuery] = useState("");
  const [searchMessage, setSearchMessage] = useState("");
  const [suggestionsOpen, setSuggestionsOpen] = useState(false);
  const selectedDrug = DRUGS[selectedIndex]!;
  const normalizedQuery = query.trim().toLocaleLowerCase();
  const suggestions = normalizedQuery
    ? DRUGS.filter((drug) => [drug.query, drug.name, drug.ingredient, ...(drug.aliases ?? [])].some((value) => value.toLocaleLowerCase().includes(normalizedQuery)))
    : [];

  useEffect(() => setPharmacistMode(readPharmacistPreference()), []);

  const updatePharmacistMode = (enabled: boolean) => {
    setPharmacistMode(enabled);
    try {
      window.localStorage.setItem("dawai-pharmacist-view", String(enabled));
    } catch {
      // Storage is optional for the demo.
    }
  };

  const selectDrug = (index: number) => {
    setSelectedIndex(index);
    setQuery(DRUGS[index]!.query);
    setSearchMessage("");
    setSuggestionsOpen(false);
  };

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const normalized = query.trim().toLowerCase();
    if (!normalized) {
      setSearchMessage("اكتب اسم دواء أو اختر أحد الأمثلة.");
      return;
    }
    const index = DRUGS.findIndex((drug) => [drug.query, drug.name, drug.ingredient, ...(drug.aliases ?? [])].some((value) => value.toLowerCase().includes(normalized)));
    if (index >= 0) selectDrug(index);
    else setSearchMessage("جرب أحد الأمثلة السريعة لعرض مقارنة توضيحية.");
  };

  const scrollToComparison = () => document.getElementById("comparison")?.scrollIntoView({ behavior: "smooth", block: "center" });

  return (
    <div className="min-h-screen bg-base text-teal" dir="rtl">
      <Navbar pharmacistMode={pharmacistMode} onPharmacistModeChange={updatePharmacistMode} />
      <main>
        <section id="home" className="relative isolate flex min-h-[calc(100vh-4rem)] items-center justify-center overflow-hidden bg-base py-16">
          <HeroAmbientField />
          <div className="relative z-10 mx-auto flex w-full max-w-3xl flex-col items-center px-6 text-center">
              <h1 className="text-3xl font-bold leading-[1.35] text-teal sm:text-5xl">
                <ArabicWordReveal text="اعرف السعر الرسمي لدوائك واكتشف المثيل المطابق الأرخص." />
              </h1>
              <p className="mt-4 max-w-2xl text-base leading-relaxed text-teal/75 sm:text-lg">نقارن الأدوية في السوق المصري بناء على تطابق المادة الفعالة التركيز الشكل الصيدلي ونوع الإطلاق  بدون تخمين.</p>

              <form onSubmit={submitSearch} role="search" className="relative mt-8 w-full max-w-xl">
                <div className="flex items-center rounded-xl border border-slate/70 bg-card p-1.5 transition-colors focus-within:border-teal">
                  <Search className="mx-2 h-5 w-5 text-teal/60" aria-hidden="true" />
                  <input value={query} onFocus={() => setSuggestionsOpen(true)} onChange={(event) => { setQuery(event.target.value); setSearchMessage(""); setSuggestionsOpen(true); }} onKeyDown={(event) => { if (event.key === "Escape") setSuggestionsOpen(false); }} className="min-w-0 flex-1 px-2 py-2 text-sm text-teal outline-none" placeholder="اكتب اسم الدواء بالعربي أو الإنجليزي (مثال: Paracetamol 500)..." aria-label="اسم الدواء" aria-expanded={suggestionsOpen && normalizedQuery.length > 0} aria-controls={suggestionsOpen && normalizedQuery.length > 0 ? "drug-suggestions" : undefined} autoComplete="off" />
                  <button type="submit" className="rounded-lg bg-teal px-5 py-2.5 text-sm font-bold text-base transition-opacity hover:opacity-90">ابحث</button>
                </div>
                {suggestionsOpen && normalizedQuery.length > 0 && (
                  <div id="drug-suggestions" role="listbox" aria-label="نتائج البحث المحلية" className="absolute inset-x-0 top-full z-30 mt-2 overflow-hidden rounded-xl border border-slate/60 bg-card text-start shadow-lg">
                    {suggestions.length > 0 ? suggestions.map((drug) => {
                      const index = DRUGS.indexOf(drug);
                      return <button key={drug.query} type="button" role="option" aria-selected={index === selectedIndex} onMouseDown={(event) => event.preventDefault()} onClick={() => selectDrug(index)} className="flex w-full items-center justify-between gap-4 border-b border-slate/40 px-4 py-3 text-start last:border-b-0 hover:bg-base"><span className="font-english text-sm text-teal" dir="ltr">{drug.query}</span><span className="text-xs text-teal/65">{drug.ingredient}</span></button>;
                    }) : <p className="px-4 py-3 text-sm text-teal/70">لا توجد نتائج في الأمثلة المحلية.</p>}
                  </div>
                )}
                <p aria-live="polite" className="mt-2 min-h-5 text-xs text-teal/70">{searchMessage}</p>
              </form>

              <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
                <span className="me-1 text-xs text-teal/70">جرب:</span>
                {DRUGS.map((item, index) => (
                  <MagneticPill key={item.query} onClick={() => selectDrug(index)} ariaLabel={item.query} className="rounded-full border border-slate/60 bg-card px-3 py-1 text-xs text-teal/90 transition-colors hover:border-teal">
                    {item.query}
                  </MagneticPill>
                ))}
              </div>
              <MagneticPill onClick={scrollToComparison} className="mt-6 inline-flex items-center gap-2 rounded-lg bg-teal px-5 py-3 text-sm font-bold text-base transition-opacity hover:opacity-90">
                قارن الآن <span aria-hidden="true">←</span>
              </MagneticPill>
          </div>
        </section>

        <section id="comparison" aria-labelledby="comparison-heading" className="scroll-mt-16 border-y border-slate/50 bg-card py-16 sm:py-20">
          <div className="mx-auto grid max-w-6xl items-center gap-8 px-6 lg:grid-cols-[0.8fr_1.2fr] lg:gap-14">
            <div>
              <p className="font-english text-xs tracking-[0.16em] text-teal/60" dir="ltr">LIVE COMPARISON</p>
              <h2 id="comparison-heading" className="mt-3 text-2xl font-bold leading-relaxed text-teal sm:text-3xl">جرّب المقارنة على أمثلة حية</h2>
              <p className="mt-4 text-sm leading-7 text-teal/75">اختر دواءً لتشاهد كيف تتغير المطابقة أو يظهر تنبيه الأمان. الأمثلة توضيحية وليست أسعارًا فعلية.</p>
            </div>
            <ComparisonCard drug={selectedDrug} pharmacistMode={pharmacistMode} selectedIndex={selectedIndex} onSelect={selectDrug} />
          </div>
        </section>

        <section id="safety" aria-labelledby="safety-heading" className="bg-base py-16">
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-2xl">
              <p className="font-english text-xs tracking-[0.16em] text-teal/60" dir="ltr">DETERMINISTIC SAFETY</p>
              <h2 id="safety-heading" className="mt-3 text-2xl font-bold text-teal sm:text-3xl">لكل تطابق قاعدة واضحة</h2>
              <p className="mt-3 text-sm leading-7 text-teal/75">استكشف كيف نفرّق بين المثيل المطابق، والاختلاف الذي يحتاج مراجعة، وما لا يجوز خلطه.</p>
            </div>
            <div className="mt-9"><SafetyMarquee /></div>
          </div>
        </section>

        <ScrollytellingSection />

      </main>

      <footer className="border-t border-slate/50 bg-card">
        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 px-6 py-12 md:grid-cols-12">
          <div className="md:col-span-5">
            <a href="#home" className="inline-flex items-center gap-2 text-teal">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
              <span className="text-xl font-bold">دوائي</span>
              <span className="font-english text-xs text-teal/65">Dawai</span>
            </a>
            <p className="mt-4 max-w-sm text-sm leading-7 text-teal/75">مساعدة المريض المصري في معرفة السعر الرسمي والمثيل المطابق الآمن بوضوح وشفافية.</p>
          </div>

          <div className="md:col-span-3">
            <h2 className="text-sm font-bold text-teal">روابط سريعة</h2>
            <nav aria-label="روابط التذييل" className="mt-3 flex flex-col items-start gap-2">
              {footerLinks.map(({ href, label }) => <a key={href} href={href} className="text-sm text-teal/75 transition-colors hover:text-teal">{label}</a>)}
              <button type="button" role="switch" aria-checked={pharmacistMode} onClick={() => updatePharmacistMode(!pharmacistMode)} className="mt-1 text-sm text-teal/75 transition-colors hover:text-teal">وضع الصيدلي · {pharmacistMode ? "مفعل" : "غير مفعل"}</button>
            </nav>
          </div>

          <div className="md:col-span-4">
            <div className="rounded-xl border border-slate/60 bg-base p-4">
              <div className="flex items-start gap-3">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-teal/80" aria-hidden="true" />
                <div>
                  <h2 className="text-sm font-bold text-teal">تنبيه طبي</h2>
                  <p className="mt-2 text-sm leading-7 text-teal/80">هذه المعلومات استرشادية فقط راجع الصيدلي أو الطبيب قبل تغيير أي دواء وتأكد من السعر في الصيدلية.</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-slate/40">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5 text-xs text-teal/65">
            <p>© 2026 دوائي (Dawai) · جميع الحقوق محفوظة</p>
            <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} className="rounded-lg border border-slate/50 px-3 py-2 text-teal/80 transition-colors hover:border-teal hover:text-teal">العودة للأعلى ↑</button>
          </div>
        </div>
      </footer>
    </div>
  );
}
