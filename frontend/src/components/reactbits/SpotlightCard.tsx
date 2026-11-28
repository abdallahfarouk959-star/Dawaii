import { useRef, type MouseEvent, type ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";

export function SpotlightCard({ children, className = "" }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLElement>(null);
  const reducedMotion = useReducedMotion();

  const followPointer = (event: MouseEvent<HTMLElement>) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    ref.current?.style.setProperty("--spotlight-x", `${event.clientX - bounds.left}px`);
    ref.current?.style.setProperty("--spotlight-y", `${event.clientY - bounds.top}px`);
  };

  return (
    <motion.section
      ref={ref}
      onMouseMove={followPointer}
      initial={reducedMotion ? false : { opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.7, ease: [0.22, 1, 0.36, 1] }}
      className={`spotlight-card relative overflow-hidden rounded-2xl border border-slate/60 ${className}`}
    >
      {children}
    </motion.section>
  );
}


