import { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Maximize2, Minimize2, RotateCcw, X } from "lucide-react";
import { useChat } from "../context/ChatContext.tsx";
import { useLockBodyScroll } from "../hooks/useLockBodyScroll.ts";
import { ChatPanel } from "./ChatPanel.tsx";

export function ChatWidget() {
  const { pathname } = useLocation();
  const reducedMotion = useReducedMotion();
  const {
    messages,
    isOpen,
    setIsOpen,
    isExpanded,
    setIsExpanded,
    handleNewChat,
  } = useChat();
  const panelRef = useRef<HTMLElement | null>(null);
  const closeRef = useRef<HTMLButtonElement | null>(null);

  useLockBodyScroll(isOpen && pathname !== "/chat");

  useEffect(() => {
    if (!isOpen || pathname === "/chat") return;
    const previousFocus = document.activeElement;
    closeRef.current?.focus();
    return () => {
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
    };
  }, [isOpen, pathname]);

  if (pathname === "/chat") {
    return null;
  }

  return (
    <div dir="rtl">
      {!isOpen && (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          aria-label="افتح المساعد الطبي دوائي"
          className="fixed bottom-6 end-6 z-50 inline-flex items-center gap-2 rounded-full border border-forest/40 bg-pine px-5 py-3.5 text-sm font-bold text-base transition-transform hover:scale-[1.03] hover:opacity-95"
        >
          <img src="/logo-mark.svg" className="h-6 w-6 object-contain shrink-0" alt="دوائي" />
          <span>اسأل دوائي</span>
        </button>
      )}

      <AnimatePresence>
        {isOpen && (
          <>
            {isExpanded && (
              <motion.div
                initial={reducedMotion ? false : { opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={reducedMotion ? undefined : { opacity: 0 }}
                transition={{ duration: reducedMotion ? 0 : 0.2 }}
                onClick={() => setIsExpanded(false)}
                aria-hidden="true"
                className="fixed inset-0 z-40 overscroll-none bg-pine/30 backdrop-blur-[2px]"
                data-lenis-prevent
              />
            )}

            <motion.aside
              ref={panelRef}
              role="dialog"
              aria-modal={isExpanded || undefined}
              aria-label="المساعد الطبي دوائي"
              data-lenis-prevent
              onKeyDown={(event) => {
                if (event.key === "Escape") {
                  event.stopPropagation();
                  setIsOpen(false);
                }
                if (event.key !== "Tab" || !isExpanded) return;
                const controls = panelRef.current?.querySelectorAll<HTMLElement>('button:not([disabled]), a[href], textarea:not([disabled]), input:not([disabled]), [tabindex="0"]');
                const first = controls?.[0];
                const last = controls?.[controls.length - 1];
                if (event.shiftKey && document.activeElement === first && last) {
                  event.preventDefault();
                  last.focus();
                } else if (!event.shiftKey && document.activeElement === last && first) {
                  event.preventDefault();
                  first.focus();
                }
              }}
              initial={reducedMotion ? false : { opacity: 0, y: 16, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={reducedMotion ? undefined : { opacity: 0, y: 16, scale: 0.98 }}
              transition={{ duration: reducedMotion ? 0 : 0.2 }}
              className={`fixed z-50 flex flex-col overflow-hidden overscroll-contain rounded-2xl border border-forest/50 bg-base ${
                isExpanded
                  ? "inset-4 sm:inset-auto sm:bottom-6 sm:end-6 sm:h-[85vh] sm:w-[min(54rem,calc(100vw-3rem))]"
                  : "bottom-4 end-4 h-[34rem] max-h-[82vh] w-[calc(100vw-2rem)] sm:bottom-6 sm:end-6 sm:w-[26rem]"
              }`}
            >
              <div className="flex shrink-0 items-center justify-between gap-2 border-b border-sage bg-card px-4 py-3">
                <div className="flex items-center gap-2 min-w-0">
                  <img src="/logo-mark.svg" className="h-8 w-8 object-contain shrink-0" alt="دوائي" />
                  <div className="min-w-0">
                    <h2 className="truncate text-sm font-bold text-pine">
                      اسأل دوائي
                    </h2>
                    <p className="truncate text-[0.7rem] font-medium text-pine/80">
                      معلومات الأدوية والبدائل الرسمية
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-1.5">
                  {messages.length > 0 && (
                    <button
                      type="button"
                      onClick={handleNewChat}
                      aria-label="محادثة جديدة"
                      title="محادثة جديدة"
                      className="flex h-10 w-10 items-center justify-center rounded-lg border border-forest/40 bg-base text-pine transition-colors hover:bg-pine hover:text-base"
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => setIsExpanded(!isExpanded)}
                    aria-label={isExpanded ? "تصغير المحادثة" : "توسيع المحادثة"}
                    title={isExpanded ? "تصغير المحادثة" : "توسيع المحادثة"}
                    className="flex h-10 w-10 items-center justify-center rounded-lg border border-forest/40 bg-base text-pine transition-colors hover:bg-pine hover:text-base"
                  >
                    {isExpanded ? (
                      <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                  </button>

                  <button
                    ref={closeRef}
                    type="button"
                    onClick={() => setIsOpen(false)}
                    aria-label="إغلاق المحادثة"
                    title="إغلاق المحادثة"
                    className="flex h-10 w-10 items-center justify-center rounded-lg border border-forest/40 bg-base text-pine transition-colors hover:bg-pine hover:text-base"
                  >
                    <X className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              </div>

              <div className="flex-1 min-h-0 p-4">
                <ChatPanel compact={!isExpanded} />
              </div>
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
