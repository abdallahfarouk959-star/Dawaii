import { useRef } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring } from "framer-motion";
import type { PointerEvent, ReactNode } from "react";

type MagneticPillProps = {
  children: ReactNode;
  className?: string;
  onClick?: () => void;
  ariaLabel?: string;
};

export function MagneticPill({ children, className = "", onClick, ariaLabel }: MagneticPillProps) {
  const reducedMotion = useReducedMotion();
  const elementRef = useRef<HTMLButtonElement>(null);
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const springX = useSpring(x, { stiffness: 260, damping: 18, mass: 0.3 });
  const springY = useSpring(y, { stiffness: 260, damping: 18, mass: 0.3 });

  const move = (event: PointerEvent<HTMLButtonElement>) => {
    if (reducedMotion || event.pointerType !== "mouse") return;
    const bounds = elementRef.current?.getBoundingClientRect();
    if (!bounds) return;
    x.set(((event.clientX - bounds.left) / bounds.width - 0.5) * 8);
    y.set(((event.clientY - bounds.top) / bounds.height - 0.5) * 8);
  };

  const reset = () => {
    x.set(0);
    y.set(0);
  };

  return (
    <motion.button
      ref={elementRef}
      type="button"
      aria-label={ariaLabel}
      onClick={onClick}
      onPointerMove={move}
      onPointerLeave={reset}
      onPointerCancel={reset}
      onBlur={reset}
      style={{ x: springX, y: springY }}
      whileTap={reducedMotion ? undefined : { scale: 0.97 }}
      className={className}
    >
      {children}
    </motion.button>
  );
}

