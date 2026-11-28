import { useEffect, type ReactNode } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";

gsap.registerPlugin(ScrollTrigger);

export function SmoothScroll({ children }: { children: ReactNode }) {
  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    let lenis: Lenis | undefined;
    let syncFrame: ((time: number) => void) | undefined;

    const connect = () => {
      lenis?.destroy();
      if (syncFrame) gsap.ticker.remove(syncFrame);
      lenis = undefined;
      syncFrame = undefined;

      if (preference.matches) {
        ScrollTrigger.getAll().forEach((trigger) => trigger.disable(false));
        return;
      }

      ScrollTrigger.getAll().forEach((trigger) => trigger.enable());
      lenis = new Lenis({ autoRaf: false, smoothWheel: true, lerp: 0.085 });
      lenis.on("scroll", ScrollTrigger.update);
      syncFrame = (time) => lenis?.raf(time * 1000);
      gsap.ticker.add(syncFrame);
      gsap.ticker.lagSmoothing(0);
    };

    connect();
    preference.addEventListener("change", connect);

    return () => {
      preference.removeEventListener("change", connect);
      lenis?.destroy();
      if (syncFrame) gsap.ticker.remove(syncFrame);
    };
  }, []);

  return children;
}
