import { useEffect, useLayoutEffect, useRef, useState, type PointerEvent } from "react";
import { useReducedMotion } from "framer-motion";

export type SafetyRule = {
  id: string;
  title: string;
  body: string;
};

export const SAFETY_RULES: SafetyRule[] = [
  { id: "grade-a", title: "مثيل مطابق (A)", body: "نفس المادة الفعالة التركيز الشكل الصيدلي ونوع الإطلاق  مرتب من الأرخص." },
  { id: "grade-b", title: "تركيز مختلف (B)", body: "نفس المادة والشكل الصيدلي بتركيز مختلف  مطوي مع تنبيه استشارة الصيدلي وبدون حساب جرعات." },
  { id: "grade-c", title: "شكل أو إطلاق مختلف (C)", body: "نفس المادة بشكل صيدلي أو نوع إطلاق مختلف (مثل أقراص عادية IR مقابل ممتدة المفعول XR)." },
  { id: "grade-d", title: "بديل علاجي (D)", body: "مادة فعالة مختلفة لنفس الاستخدام الطبي  يتطلب قرار الطبيب." },
  { id: "xr", title: "ممتد المفعول (XR) · لا يسحق", body: "الأقراص ممتدة المفعول لا تسحق ولا تخلط أبدا مع العادية." },
  { id: "nti", title: "أدوية حساسة (NTI)", body: "أدوية ضيقة النطاق العلاجي  ثبت الاسم التجاري ولا تغيره دون استشارة." },
  { id: "insufficient", title: "بيانات غير كافية", body: "عند نقص بيانات التركيز أو الشكل نظهر «بيانات غير كافية» بدل اقتراح بديل غير مؤكد." },
];

type MarqueeRowProps = {
  items: SafetyRule[];
  reverse: boolean;
  paused: boolean;
  reducedMotion: boolean;
};

function DirectionalText({ text }: { text: string }) {
  return text.split(/([A-Za-z][A-Za-z0-9_]*(?:[ .-]+[A-Za-z0-9_]+)*)/g).map((part, index) => (
    /^[A-Za-z]/.test(part) ? <bdi key={index} dir="ltr">{part}</bdi> : part
  ));
}

function MarqueeRow({ items, reverse, paused, reducedMotion }: MarqueeRowProps) {
  const viewportRef = useRef<HTMLDivElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const boundsRef = useRef({ minOffset: 0, maxOffset: 0 });
  const offsetRef = useRef(0);
  const directionRef = useRef(reverse ? -1 : 1);
  const hoveredRef = useRef(false);
  const draggingRef = useRef(false);
  const pointerIdRef = useRef<number | null>(null);
  const previousPointRef = useRef({ x: 0, time: 0 });
  const velocityRef = useRef(0);
  const momentumEndRef = useRef(0);
  const [canScroll, setCanScroll] = useState(false);
  const [dragging, setDragging] = useState(false);

  const clampOffset = (value: number) => {
    const { minOffset, maxOffset } = boundsRef.current;
    return Math.max(minOffset, Math.min(maxOffset, value));
  };

  const applyOffset = (value: number) => {
    offsetRef.current = clampOffset(value);
    const track = trackRef.current;
    if (track) track.style.transform = "translate3d(" + offsetRef.current + "px, 0, 0)";
  };

  const faceInward = () => {
    const { minOffset, maxOffset } = boundsRef.current;
    if (minOffset === maxOffset) return;
    if (offsetRef.current <= minOffset) directionRef.current = 1;
    else if (offsetRef.current >= maxOffset) directionRef.current = -1;
  };

  useLayoutEffect(() => {
    const viewport = viewportRef.current;
    const track = trackRef.current;
    if (!viewport || !track) return;
    let wasScrollable: boolean | null = null;

    const measure = () => {
      const trackWidth = track.getBoundingClientRect().width;
      const viewportWidth = viewport.getBoundingClientRect().width;
      const scrollable = trackWidth > viewportWidth;
      const centeredOffset = Math.round((viewportWidth - trackWidth) / 2);
      const maxTravel = Math.max(0, trackWidth - viewportWidth);
      boundsRef.current = scrollable
        ? { minOffset: -maxTravel, maxOffset: 0 }
        : { minOffset: centeredOffset, maxOffset: centeredOffset };
      setCanScroll(scrollable);
      velocityRef.current = 0;
      momentumEndRef.current = 0;
      if (reducedMotion) track.style.removeProperty("transform");

      if (!scrollable) {
        offsetRef.current = centeredOffset;
        draggingRef.current = false;
        setDragging(false);
        const pointerId = pointerIdRef.current;
        pointerIdRef.current = null;
        if (pointerId !== null && viewport.hasPointerCapture(pointerId)) {
          viewport.releasePointerCapture(pointerId);
        }
        if (reducedMotion) viewport.scrollLeft = 0;
      } else if (wasScrollable !== true) {
        offsetRef.current = reverse ? 0 : -maxTravel;
        directionRef.current = reverse ? -1 : 1;
        if (reducedMotion) viewport.scrollLeft = reverse ? 0 : maxTravel;
      } else {
        offsetRef.current = clampOffset(offsetRef.current);
      }
      wasScrollable = scrollable;

      if (!reducedMotion) {
        viewport.scrollLeft = 0;
        applyOffset(offsetRef.current);
        faceInward();
      }
    };

    const observer = new ResizeObserver(measure);
    observer.observe(viewport);
    observer.observe(track);
    window.addEventListener("resize", measure);
    measure();

    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [reducedMotion, reverse]);

  useEffect(() => {
    draggingRef.current = false;
    pointerIdRef.current = null;
    hoveredRef.current = false;
    velocityRef.current = 0;
    momentumEndRef.current = 0;
    setDragging(false);
    if (reducedMotion) return;

    let frame = 0;
    let previousFrame = 0;
    const tick = (now: number) => {
      const delta = Math.min(40, now - (previousFrame || now));
      previousFrame = now;
      const { minOffset, maxOffset } = boundsRef.current;

      if (minOffset < maxOffset && !draggingRef.current && !document.hidden) {
        if (momentumEndRef.current && now < momentumEndRef.current) {
          applyOffset(offsetRef.current + velocityRef.current * delta);
          velocityRef.current *= Math.exp(-delta / 135);
          if (offsetRef.current <= minOffset || offsetRef.current >= maxOffset) {
            velocityRef.current = 0;
            momentumEndRef.current = 0;
            faceInward();
          }
        } else {
          momentumEndRef.current = 0;
          velocityRef.current = 0;
          if (!paused && !hoveredRef.current && delta > 0) {
            applyOffset(offsetRef.current + directionRef.current * 22 * delta / 1000);
            if (offsetRef.current >= maxOffset || offsetRef.current <= minOffset) {
              directionRef.current *= -1;
            }
          }
        }
      }

      frame = window.requestAnimationFrame(tick);
    };

    frame = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frame);
  }, [paused, reducedMotion]);

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (!canScroll || !event.isPrimary || pointerIdRef.current !== null ||
        (event.pointerType === "mouse" && event.button !== 0)) return;
    pointerIdRef.current = event.pointerId;
    draggingRef.current = true;
    setDragging(true);
    velocityRef.current = 0;
    momentumEndRef.current = 0;
    previousPointRef.current = { x: event.clientX, time: performance.now() };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current || pointerIdRef.current !== event.pointerId) return;
    const now = performance.now();
    const previous = previousPointRef.current;
    const deltaX = event.clientX - previous.x;
    const deltaTime = Math.max(1, now - previous.time);
    const previousOffset = offsetRef.current;
    applyOffset(previousOffset + deltaX);
    const { minOffset, maxOffset } = boundsRef.current;
    if (offsetRef.current <= minOffset || offsetRef.current >= maxOffset) {
      velocityRef.current = 0;
      faceInward();
    } else {
      velocityRef.current = Math.max(-1.5, Math.min(
        1.5,
        velocityRef.current * 0.55 + (offsetRef.current - previousOffset) / deltaTime * 0.45,
      ));
    }
    previousPointRef.current = { x: event.clientX, time: now };
  };

  const finishPointer = (event: PointerEvent<HTMLDivElement>, cancelled: boolean) => {
    if (!draggingRef.current || pointerIdRef.current !== event.pointerId) return;
    draggingRef.current = false;
    pointerIdRef.current = null;
    setDragging(false);
    hoveredRef.current = !cancelled && event.pointerType !== "touch" &&
      event.currentTarget.matches(":hover");
    if (cancelled || Math.abs(velocityRef.current) < 0.02) {
      velocityRef.current = 0;
      momentumEndRef.current = 0;
    } else {
      momentumEndRef.current = performance.now() + 400;
    }
    faceInward();
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  return (
    <div
      ref={viewportRef}
      className={"min-w-0 select-none " + (reducedMotion
        ? "overflow-x-auto overscroll-x-contain" + (canScroll ? "" : " cursor-default")
        : "overflow-hidden touch-pan-y " + (!canScroll ? "cursor-default" : dragging ? "cursor-grabbing" : "cursor-grab"))}
      dir="ltr"
      role="region"
      aria-label={reverse ? "قواعد أمان إضافية" : "درجات مطابقة الأدوية"}
      tabIndex={reducedMotion ? 0 : undefined}
      data-cursor={reducedMotion || !canScroll ? undefined : "drag"}
      onPointerEnter={reducedMotion ? undefined : (event) => {
        if (event.pointerType !== "touch") hoveredRef.current = true;
      }}
      onPointerLeave={reducedMotion ? undefined : () => { hoveredRef.current = false; }}
      onPointerDown={reducedMotion ? undefined : onPointerDown}
      onPointerMove={reducedMotion ? undefined : onPointerMove}
      onPointerUp={reducedMotion ? undefined : (event) => finishPointer(event, false)}
      onPointerCancel={reducedMotion ? undefined : (event) => finishPointer(event, true)}
      onLostPointerCapture={reducedMotion ? undefined : (event) => finishPointer(event, true)}
    >
      <div
        ref={trackRef}
        className={"flex w-max flex-row-reverse gap-4 py-2 px-1" + (reducedMotion ? " mx-auto" : "")}
        style={reducedMotion ? undefined : { willChange: "transform" }}
      >
        {items.map((rule) => (
          <article
            key={rule.id}
            className="w-[250px] sm:w-[290px] md:w-[330px] shrink-0 rounded-2xl border border-sage/50 bg-card p-5 text-start"
            dir="rtl"
          >
            <h3 className="mt-0 text-base font-bold leading-7 text-pine"><DirectionalText text={rule.title} /></h3>
            <p className="mt-2 text-sm leading-7 text-forest/85"><DirectionalText text={rule.body} /></p>
          </article>
        ))}
      </div>
    </div>
  );
}

export function SafetyMarquee() {
  const reducedMotion = useReducedMotion() === true;
  const [paused, setPaused] = useState(false);
  const motionPaused = paused || reducedMotion;

  return (
    <div className="min-w-0 space-y-2 overflow-x-hidden" aria-label="قواعد الأمان">
      <div className="flex justify-end pb-2">
        <button
          type="button"
          onClick={() => setPaused((value) => !value)}
          aria-pressed={motionPaused}
          disabled={reducedMotion}
          className="min-h-11 rounded-lg border border-sage/60 px-4 py-2 text-sm text-pine disabled:cursor-default disabled:opacity-60"
        >
          {motionPaused ? "تشغيل حركة البطاقات" : "إيقاف حركة البطاقات"}
        </button>
      </div>
      <MarqueeRow items={SAFETY_RULES.slice(0, 4)} reverse={false} paused={paused} reducedMotion={reducedMotion} />
      <MarqueeRow items={SAFETY_RULES.slice(4)} reverse={true} paused={paused} reducedMotion={reducedMotion} />
    </div>
  );
}
