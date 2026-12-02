import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

type CursorMode = "default" | "interactive" | "drag" | "text";

const getCursorMode = (target: EventTarget | null): CursorMode => {
  if (!(target instanceof Element)) return "default";
  if (target.closest("input, textarea, select")) return "text";
  if (target.closest('[data-cursor="drag"]')) return "drag";
  if (target.closest('a, button, [role="button"], [data-cursor="pointer"]')) return "interactive";
  return "default";
};

export function CapsuleCursor() {
  const [enabled, setEnabled] = useState(false);
  const [mode, setMode] = useState<CursorMode>("default");
  const wrapperRef = useRef<HTMLDivElement>(null);
  const capsuleRef = useRef<SVGSVGElement>(null);
  const frameRef = useRef(0);
  const pointRef = useRef({ x: -100, y: -100 });
  const previousRef = useRef({ x: -100, y: -100, time: 0 });
  const velocityXRef = useRef(0);
  const visibleRef = useRef(false);
  const modeRef = useRef<CursorMode>("default");

  useEffect(() => {
    const finePointer = window.matchMedia("(pointer: fine)");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setEnabled(finePointer.matches && !reducedMotion.matches);
    sync();
    finePointer.addEventListener("change", sync);
    reducedMotion.addEventListener("change", sync);
    return () => {
      finePointer.removeEventListener("change", sync);
      reducedMotion.removeEventListener("change", sync);
    };
  }, []);

  useEffect(() => {
    if (!enabled) return;
    const root = document.documentElement;
    root.classList.add("capsule-cursor-active");

    const hide = () => {
      visibleRef.current = false;
      if (wrapperRef.current) wrapperRef.current.style.opacity = "0";
    };

    const animate = () => {
      frameRef.current = 0;
      const wrapper = wrapperRef.current;
      const capsule = capsuleRef.current;
      if (!wrapper || !capsule) return;
      wrapper.style.transform = `translate3d(${pointRef.current.x - 1}px, ${pointRef.current.y - 6}px, 0)`;
      const tilt = Math.max(-8, Math.min(8, velocityXRef.current * 7));
      capsule.style.transform = `rotate(${tilt}deg)`;
      wrapper.style.opacity = visibleRef.current ? "1" : "0";
    };

    const onMove = (event: PointerEvent) => {
      if (event.pointerType === "touch") return;
      const now = performance.now();
      const previous = previousRef.current;
      if (previous.time > 0) {
        const elapsed = Math.max(1, Math.min(40, now - previous.time));
        const sample = (event.clientX - previous.x) / elapsed;
        velocityXRef.current = velocityXRef.current * 0.6 + sample * 0.4;
      }
      previousRef.current = { x: event.clientX, y: event.clientY, time: now };
      pointRef.current = { x: event.clientX, y: event.clientY };
      visibleRef.current = true;

      const nextMode = getCursorMode(event.target);
      if (nextMode !== modeRef.current) {
        modeRef.current = nextMode;
        setMode(nextMode);
      }

      if (!frameRef.current) frameRef.current = window.requestAnimationFrame(animate);
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("pointerleave", hide);
    window.addEventListener("blur", hide);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerleave", hide);
      window.removeEventListener("blur", hide);
      window.cancelAnimationFrame(frameRef.current);
      root.classList.remove("capsule-cursor-active");
    };
  }, [enabled]);

  if (!enabled) return null;

  return createPortal(
    <div
      ref={wrapperRef}
      className="capsule-cursor pointer-events-none z-[9999]"
      data-mode={mode}
      aria-hidden="true"
      style={{ transform: "translate3d(-100px, -100px, 0)", opacity: 0 }}
    >
      <span className="capsule-cursor__aura" />
      <svg
        ref={capsuleRef}
        className="capsule-cursor__capsule"
        width="32"
        height="32"
        viewBox="0 0 32 32"
        fill="none"
      >
        <defs>
          <clipPath id="capsule-cursor-shape">
            <rect x="0" y="-6" width="28" height="12" rx="6" />
          </clipPath>
        </defs>
        <g transform="translate(1 6) rotate(-35 0 0)">
          <rect x="0" y="-6" width="28" height="12" rx="6" fill="var(--color-base)" />
          <g clipPath="url(#capsule-cursor-shape)">
            <rect className="capsule-cursor__half capsule-cursor__half--pine" x="0" y="-6" width="14" height="12" fill="var(--color-pine)" />
            <rect className="capsule-cursor__half capsule-cursor__half--forest" x="14" y="-6" width="14" height="12" fill="var(--color-forest)" />
            <rect x="13.25" y="-6" width="1.5" height="12" fill="var(--color-base)" />
          </g>
          <path d="M2 1.5C3.5-2 7-4.5 11-4.7" stroke="var(--color-sage)" strokeWidth="1" strokeLinecap="round" />
          <rect x="0.625" y="-5.375" width="26.75" height="10.75" rx="5.375" stroke="var(--color-pine)" strokeWidth="1.25" />
        </g>
      </svg>
      <span className="capsule-cursor__text-beam" />
      {mode === "drag" && (
        <svg className="capsule-cursor__drag-indicator" width="22" height="14" viewBox="0 0 22 14" fill="none" aria-hidden="true">
          <path d="M7 2 3 7l4 5M15 2l4 5-4 5" stroke="var(--color-pine)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
    </div>,
    document.body,
  );
}
