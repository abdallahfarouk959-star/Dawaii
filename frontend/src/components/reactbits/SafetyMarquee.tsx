import { useEffect, useState } from "react";
import { motion, useAnimationControls, useReducedMotion } from "framer-motion";

export type SafetyRule = {
  id: string;
  title: string;
  body: string;
  example: string;
};

export const SAFETY_RULES: SafetyRule[] = [
  { id: "grade-a", title: "Grade A · مثيل مطابق", body: "نفس المادة الفعالة التركيز الشكل الصيدلي ونوع الإطلاق  مرتب من الأرخص.", example: "Paracetamol 500 وBrandB 500 يمران عندما تتطابق الحقول الأربعة." },
  { id: "grade-b", title: "Grade B · تركيز مختلف", body: "نفس المادة والشكل الصيدلي بتركيز مختلف  مطوي مع تنبيه استشارة الصيدلي وبدون حساب جرعات.", example: "يظهر الاختلاف في التركيز كخيار يحتاج مراجعة، ولا نحسب جرعة بديلة." },
  { id: "grade-c", title: "Grade C · شكل أو إطلاق مختلف", body: "نفس المادة بشكل صيدلي أو نوع إطلاق مختلف (مثل أقراص عادية IR vs ممتدة المفعول XR).", example: "Metformin XR لا يندمج مع Metformin IR لأن نوع الإطلاق جزء من المطابقة." },
  { id: "grade-d", title: "Grade D · بديل علاجي", body: "مادة فعالة مختلفة لنفس الاستخدام الطبي  يتطلب قرار الطبيب.", example: "البديل العلاجي لا يظهر كمثيل تلقائي؛ القرار للطبيب وحده." },
  { id: "xr", title: "XR / DO_NOT_CRUSH", body: "الأقراص ممتدة المفعول لا تسحق ولا تخلط أبدا مع العادية.", example: "تظهر شارة DO_NOT_CRUSH ويُحجب خلط XR مع IR." },
  { id: "nti", title: "NTI · أدوية حساسة", body: "أدوية ضيقة النطاق العلاجي  ثبت الاسم التجاري ولا تغيره دون استشارة.", example: "Warfarin 5mg يطلب تثبيت الاسم التجاري واستشارة الصيدلي أو الطبيب." },
  { id: "insufficient", title: "INSUFFICIENT_DATA", body: "عند نقص بيانات التركيز أو الشكل نظهر «بيانات غير كافية» بدل اقتراح بديل غير مؤكد.", example: "غياب التركيز أو الشكل يوقف الترتيب حتى تصل بيانات موثوقة." },
];

function MarqueeRow({ items, reverse, onPause, onResume, onSelect, selectedId, paused }: {
  items: SafetyRule[];
  reverse: boolean;
  onPause: () => void;
  onResume: () => void;
  onSelect: (id: string) => void;
  selectedId: string;
  paused: boolean;
}) {
  const controls = useAnimationControls();
  const reducedMotion = useReducedMotion();
  const repeated = items.concat(items);

  useEffect(() => {
    if (paused || reducedMotion) {
      controls.stop();
      return;
    }
    void controls.start({
      x: reverse ? ["-50%", "0%"] : ["0%", "-50%"],
      transition: { duration: reverse ? 38 : 34, ease: "linear", repeat: Infinity },
    });
    return () => controls.stop();
  }, [controls, paused, reducedMotion, reverse]);

  return (
    <div className="overflow-hidden" dir="ltr" onMouseEnter={onPause} onMouseLeave={onResume} onFocus={onPause} onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) onResume(); }}>
      <motion.div animate={controls} className="flex w-max gap-4 py-2" style={{ willChange: "transform" }}>
        {repeated.map((rule, index) => (
          <button
            key={rule.id + "-" + index}
            type="button"
            aria-pressed={selectedId === rule.id}
            onClick={() => onSelect(rule.id)}
            className={"group w-[280px] shrink-0 rounded-2xl border bg-card p-5 text-start transition-colors md:w-[330px] " + (selectedId === rule.id ? "border-teal" : "border-slate/50 hover:border-teal")}
            dir="rtl"
          >
            <span className="font-english text-xs tracking-[0.12em] text-teal/60" dir="ltr">{rule.id === "insufficient" ? "DATA GATE" : "RULE " + rule.id.toUpperCase()}</span>
            <h3 className="mt-4 text-base font-bold leading-7 text-teal">{rule.title}</h3>
            <p className="mt-2 text-sm leading-7 text-teal/75">{rule.body}</p>
          </button>
        ))}
      </motion.div>
    </div>
  );
}

export function SafetyMarquee() {
  const [selectedId, setSelectedId] = useState(SAFETY_RULES[0].id);
  const [pausedRows, setPausedRows] = useState([false, false]);
  const selectedRule = SAFETY_RULES.find((rule) => rule.id === selectedId) ?? SAFETY_RULES[0];

  const setPaused = (index: number, paused: boolean) => {
    setPausedRows((current) => current.map((value, row) => row === index ? paused : value));
  };

  return (
    <div>
      <div className="space-y-2" aria-label="قواعد الأمان المتحركة">
        <MarqueeRow items={SAFETY_RULES.slice(0, 4)} reverse={false} onPause={() => setPaused(0, true)} onResume={() => setPaused(0, false)} onSelect={setSelectedId} selectedId={selectedId} paused={pausedRows[0]} />
        <MarqueeRow items={SAFETY_RULES.slice(4)} reverse={true} onPause={() => setPaused(1, true)} onResume={() => setPaused(1, false)} onSelect={setSelectedId} selectedId={selectedId} paused={pausedRows[1]} />
      </div>
      <div className="mt-6 rounded-2xl border border-teal/50 bg-card p-5" aria-live="polite">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs text-teal/60">معاينة القاعدة الحتمية</p>
            <h3 className="mt-1 text-lg font-bold text-teal">{selectedRule.title}</h3>
          </div>
          <span className="rounded-full bg-teal px-3 py-1 font-english text-xs font-bold text-base" dir="ltr">FIXED TABLE</span>
        </div>
        <p className="mt-4 text-sm leading-7 text-teal/80">{selectedRule.example}</p>
      </div>
    </div>
  );
}





