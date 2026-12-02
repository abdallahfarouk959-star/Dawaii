import { useLayoutEffect } from "react";

let activeLocks = 0;
let previousDocumentOverflow = "";
let previousBodyOverflow = "";

function lockBodyScroll() {
  if (activeLocks === 0) {
    previousDocumentOverflow = document.documentElement.style.overflow;
    previousBodyOverflow = document.body.style.overflow;
    document.documentElement.style.overflow = "hidden";
    document.body.style.overflow = "hidden";
  }

  activeLocks += 1;

  return () => {
    activeLocks = Math.max(0, activeLocks - 1);
    if (activeLocks > 0) return;
    document.documentElement.style.overflow = previousDocumentOverflow;
    document.body.style.overflow = previousBodyOverflow;
    previousDocumentOverflow = "";
    previousBodyOverflow = "";
  };
}

export function useLockBodyScroll(isLocked: boolean) {
  useLayoutEffect(() => {
    if (!isLocked) return;
    return lockBodyScroll();
  }, [isLocked]);
}
