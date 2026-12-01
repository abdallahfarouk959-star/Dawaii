import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { motion, useReducedMotion } from "framer-motion";
import { X } from "lucide-react";
import { displayPrice } from "../utils/drugDisplay.ts";

interface DrugImageLightboxProps {
  imageUrl: string;
  name: string;
  priceEgp?: number | null;
  barcode?: string | null;
  onClose: () => void;
}

export function DrugImageLightbox({
  imageUrl,
  name,
  priceEgp,
  barcode,
  onClose,
}: DrugImageLightboxProps) {
  const reducedMotion = useReducedMotion();
  const overlayRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;

    const previousFocus = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    const backgroundElements = Array.from(document.body.children)
      .filter((element): element is HTMLElement => element instanceof HTMLElement && element !== overlay)
      .map((element) => ({ element, inert: element.inert }));

    backgroundElements.forEach(({ element }) => { element.inert = true; });
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus({ preventScroll: true });

    return () => {
      backgroundElements.forEach(({ element, inert }) => { element.inert = inert; });
      document.body.style.overflow = previousOverflow;
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) {
        previousFocus.focus({ preventScroll: true });
      }
    };
  }, []);

  return createPortal(
    <motion.div
      ref={overlayRef}
      data-lenis-prevent
      initial={reducedMotion ? false : { opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ type: "tween", duration: reducedMotion ? 0 : 0.2, ease: [0.22, 1, 0.36, 1] }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#000]/70 p-4"
      onClick={(event) => {
        // Portal events still bubble through the medicine card's React tree.
        event.stopPropagation();
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <motion.div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        tabIndex={-1}
        dir="rtl"
        initial={reducedMotion ? false : { opacity: 0, scale: 0.9, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ type: "tween", duration: reducedMotion ? 0 : 0.25, ease: [0.22, 1, 0.36, 1] }}
        className="flex h-[92dvh] max-h-[92dvh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-sage/50 bg-base p-4 text-pine sm:p-5"
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            onClose();
          } else if (event.key === "Tab") {
            const focusable = event.currentTarget.querySelectorAll<HTMLElement>(
              'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
            );
            const first = focusable[0];
            const last = focusable[focusable.length - 1];
            if (!first || !last) {
              event.preventDefault();
              event.currentTarget.focus();
            } else if (event.shiftKey && (document.activeElement === first || document.activeElement === event.currentTarget)) {
              event.preventDefault();
              last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
              event.preventDefault();
              first.focus();
            }
          }
        }}
      >
        <header className="flex shrink-0 items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="m-0 text-base text-forest">صورة عبوة الدواء</p>
            <h2 id={titleId} className="m-0 mt-1 break-words text-xl font-bold leading-relaxed sm:text-2xl" dir="auto">
              {name}
            </h2>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="إغلاق الصورة المكبرة"
            className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2 rounded-xl border border-pine bg-pine px-4 py-2 text-base font-bold text-[color:theme(colors.base)] hover:bg-forest focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pine"
          >
            <X className="h-5 w-5" aria-hidden="true" />
            إغلاق
          </button>
        </header>

        <div className="my-3 flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-xl bg-[#fff]">
          {hasError ? (
            <p role="alert" className="text-center text-lg">تعذر تحميل صورة الدواء.</p>
          ) : (
            <img
              src={imageUrl}
              alt={`صورة عبوة ${name}`}
              onError={() => setHasError(true)}
              className="block h-auto max-h-full w-auto max-w-full object-contain"
            />
          )}
        </div>

        <footer className="shrink-0">
          {(priceEgp != null || barcode?.trim()) && (
            <dl className="m-0 flex flex-wrap gap-x-6 gap-y-1 text-base leading-6 text-pine">
              {priceEgp != null && (
                <div>
                  <dt className="text-forest">السعر المسجل</dt>
                  <dd className="m-0 font-english text-lg font-bold" dir="auto">{displayPrice(priceEgp)}</dd>
                </div>
              )}
              {barcode?.trim() && (
                <div className="min-w-0">
                  <dt className="text-forest">الباركود</dt>
                  <dd className="m-0 break-all font-english text-lg font-bold"><bdi dir="ltr">{barcode.trim()}</bdi></dd>
                </div>
              )}
            </dl>
          )}
          <p id={descriptionId} className="m-0 mt-2 text-sm leading-6 text-forest">
            لإغلاق الصورة، اضغط على إغلاق أو خارج النافذة أو مفتاح Escape.
          </p>
        </footer>
      </motion.div>
    </motion.div>,
    document.body,
  );
}
