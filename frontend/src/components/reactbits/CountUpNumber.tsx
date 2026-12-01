import { useEffect, useRef } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useReducedMotion } from "framer-motion";

gsap.registerPlugin(ScrollTrigger);

export function CountUpNumber({ value = 26562 }: { value?: number }) {
  const numberRef = useRef<HTMLSpanElement>(null);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    const element = numberRef.current;
    if (!element) return;

    if (reducedMotion) {
      element.textContent = value.toLocaleString("en-US");
      return;
    }

    const counter = { value: 0 };
    const animation = gsap.to(counter, {
      value,
      duration: 1.75,
      ease: "power2.out",
      paused: true,
      onUpdate: () => { element.textContent = Math.round(counter.value).toLocaleString("en-US"); },
    });
    const trigger = ScrollTrigger.create({
      trigger: element,
      start: "top 88%",
      once: true,
      onEnter: () => animation.play(),
    });

    return () => { trigger.kill(); animation.kill(); };
  }, [reducedMotion, value]);

  return <span ref={numberRef} className="font-english tabular-nums" aria-label={`${value.toLocaleString("en-US")} رقم توضيحي للعرض`}>0</span>;
}
