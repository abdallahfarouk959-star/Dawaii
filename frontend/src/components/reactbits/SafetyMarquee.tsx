import { useEffect, useRef, useState, type FocusEvent, type MouseEvent, type PointerEvent } from "react";
import { useReducedMotion } from "framer-motion";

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

type MarqueeRowProps = {
  items: SafetyRule[];
  reverse: boolean;
  onSelect: (id: string) => void;
  selectedId: string;
};

function MarqueeRow({ items, reverse, onSelect, selectedId }: MarqueeRowProps) {
  const reducedMotion = useReducedMotion();
  const trackRef = useRef<HTMLDivElement>(null);
  const firstTrackRef = useRef<HTMLDivElement>(null);
  const offsetRef = useRef(0);
  const widthRef = useRef(0);
  const frameRef = useRef(0);
  const previousFrameRef = useRef(0);
  const hoveredRef = useRef(false);
  const draggingRef = useRef(false);
  const pointerIdRef = useRef<number | null>(null);
  const pointerTypeRef = useRef<string | null>(null);
  const startPointRef = useRef({ x: 0, y: 0 });
  const previousPointRef = useRef({ x: 0, time: 0 });
  const maximumTravelRef = useRef(0);
  const velocityRef = useRef(0);
  const momentumEndRef = useRef(0);
  const suppressClickRef = useRef(false);
  const [dragging, setDragging] = useState(false);

  const wrapOffset = (value: number) => {
    const width = widthRef.current;
    if (!width) return value;
    const wrapped = value % width;
    return wrapped > 0 ? wrapped - width : wrapped;
  };

  const applyOffset = () => {
    const track = trackRef.current;
    if (track) track.style.transform = "translate3d(" + offsetRef.current + "px, 0, 0)";
  };

  const setHovered = (value: boolean) => {
    hoveredRef.current = value;
  };

  useEffect(() => {
    const firstTrack = firstTrackRef.current;
    if (!firstTrack) return;

    const measure = () => {
      widthRef.current = firstTrack.getBoundingClientRect().width;
      offsetRef.current = wrapOffset(offsetRef.current);
      applyOffset();
    };

    const resizeObserver = new ResizeObserver(measure);
    resizeObserver.observe(firstTrack);
    measure();

    if (reducedMotion) {
      return () => resizeObserver.disconnect();
    }

    const tick = (now: number) => {
      const previous = previousFrameRef.current || now;
      const delta = Math.min(40, now - previous);
      previousFrameRef.current = now;
      const width = widthRef.current;

      if (width && !draggingRef.current) {
        if (momentumEndRef.current && now < momentumEndRef.current) {
          offsetRef.current += velocityRef.current * delta;
          velocityRef.current *= Math.exp(-delta / 135);
        } else if (momentumEndRef.current) {
          momentumEndRef.current = 0;
          velocityRef.current = 0;
        } else if (!hoveredRef.current && !reducedMotion) {
          offsetRef.current += (reverse ? 1 : -1) * 18 * delta / 1000;
        }

        offsetRef.current = wrapOffset(offsetRef.current);
        applyOffset();
      }

      frameRef.current = window.requestAnimationFrame(tick);
    };

    frameRef.current = window.requestAnimationFrame(tick);
    return () => {
      resizeObserver.disconnect();
      window.cancelAnimationFrame(frameRef.current);
    };
  }, [reducedMotion, reverse]);

  const onPointerEnter = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType === "touch" || draggingRef.current) return;
    setHovered(true);
  };

  const onPointerLeave = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType === "touch" || draggingRef.current) return;
    setHovered(false);
  };

  const onFocus = () => setHovered(true);

  const onBlur = (event: FocusEvent<HTMLDivElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null) && !draggingRef.current) {
      setHovered(false);
    }
  };

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    pointerIdRef.current = event.pointerId;
    pointerTypeRef.current = event.pointerType;
    draggingRef.current = true;
    setDragging(true);
    setHovered(true);
    suppressClickRef.current = false;
    maximumTravelRef.current = 0;
    velocityRef.current = 0;
    momentumEndRef.current = 0;
    startPointRef.current = { x: event.clientX, y: event.clientY };
    previousPointRef.current = { x: event.clientX, time: performance.now() };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current || pointerIdRef.current !== event.pointerId) return;
    const now = performance.now();
    const start = startPointRef.current;
    maximumTravelRef.current = Math.max(
      maximumTravelRef.current,
      Math.hypot(event.clientX - start.x, event.clientY - start.y),
    );

    const previous = previousPointRef.current;
    const deltaX = event.clientX - previous.x;
    const deltaTime = Math.max(1, now - previous.time);
    offsetRef.current = wrapOffset(offsetRef.current + deltaX);
    applyOffset();
    velocityRef.current = velocityRef.current * 0.55 + (deltaX / deltaTime) * 0.45;
    previousPointRef.current = { x: event.clientX, time: now };
  };

  const finishPointer = (event: PointerEvent<HTMLDivElement>, cancelled: boolean) => {
    if (!draggingRef.current || pointerIdRef.current !== event.pointerId) return;
    draggingRef.current = false;
    setDragging(false);
    suppressClickRef.current = maximumTravelRef.current > 6;
    const pointerType = pointerTypeRef.current;
    pointerIdRef.current = null;
    pointerTypeRef.current = null;

    if (cancelled || !suppressClickRef.current) {
      velocityRef.current = 0;
      momentumEndRef.current = 0;
    } else {
      velocityRef.current = Math.max(-1.5, Math.min(1.5, velocityRef.current));
      momentumEndRef.current = performance.now() + 400;
    }

    if (pointerType === "touch" || cancelled) setHovered(false);
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  const onCardClick = (event: MouseEvent<HTMLButtonElement>, id: string) => {
    if (suppressClickRef.current) {
      suppressClickRef.current = false;
      event.preventDefault();
      event.stopPropagation();
      return;
    }
    onSelect(id);
  };

  const renderTrack = (copy: number) => (
    <div
      key={copy}
      ref={copy === 0 ? firstTrackRef : undefined}
      className="flex w-max shrink-0 gap-4 py-2 pe-4"
      aria-hidden={copy === 1 ? true : undefined}
    >
      {items.map((rule) => (
        <button
          key={rule.id}
          type="button"
          tabIndex={copy === 1 ? -1 : undefined}
          aria-pressed={selectedId === rule.id}
          onClick={(event) => onCardClick(event, rule.id)}
          className={"group w-[280px] shrink-0 rounded-2xl border bg-card p-5 text-start transition-colors md:w-[330px] " + (selectedId === rule.id ? "border-forest" : "border-sage/50 hover:border-forest")}
          dir="rtl"
        >
          <span className="font-english text-xs tracking-[0.12em] text-forest/80" dir="ltr">{rule.id === "insufficient" ? "DATA GATE" : "RULE " + rule.id.toUpperCase()}</span>
          <h3 className="mt-4 text-base font-bold leading-7 text-pine">{rule.title}</h3>
          <p className="mt-2 text-sm leading-7 text-forest/85">{rule.body}</p>
        </button>
      ))}
    </div>
  );

  return (
    <div
      className={"overflow-hidden touch-pan-y select-none " + (dragging ? "cursor-grabbing" : "cursor-grab")}
      dir="ltr"
      data-cursor="drag"
      style={{ touchAction: "pan-y" }}
      onPointerEnter={onPointerEnter}
      onPointerLeave={onPointerLeave}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={(event) => finishPointer(event, false)}
      onPointerCancel={(event) => finishPointer(event, true)}
      onFocus={onFocus}
      onBlur={onBlur}
    >
      <div ref={trackRef} className="flex w-max" style={{ willChange: "transform" }}>
        {renderTrack(0)}
        {renderTrack(1)}
      </div>
    </div>
  );
}

export function SafetyMarquee() {
  const [selectedId, setSelectedId] = useState(SAFETY_RULES[0].id);
  const selectedRule = SAFETY_RULES.find((rule) => rule.id === selectedId) ?? SAFETY_RULES[0];

  return (
    <div>
      <div className="space-y-2" aria-label="قواعد الأمان المتحركة">
        <MarqueeRow items={SAFETY_RULES.slice(0, 4)} reverse={false} onSelect={setSelectedId} selectedId={selectedId} />
        <MarqueeRow items={SAFETY_RULES.slice(4)} reverse={true} onSelect={setSelectedId} selectedId={selectedId} />
      </div>
      <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-5" aria-live="polite">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs text-forest/80">معاينة القاعدة الحتمية</p>
            <h3 className="mt-1 text-lg font-bold text-pine">{selectedRule.title}</h3>
          </div>
          <span className="rounded-full bg-pine px-3 py-1 font-english text-xs font-bold text-base" dir="ltr">FIXED TABLE</span>
        </div>
        <p className="mt-4 text-sm leading-7 text-forest/90">{selectedRule.example}</p>
      </div>
    </div>
  );
}
