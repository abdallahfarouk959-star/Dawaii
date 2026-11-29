import { useLocation } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Maximize2, MessageSquare, Minimize2, RotateCcw, X } from "lucide-react";
import { useChat } from "../context/ChatContext.tsx";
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

  // Avoid rendering a duplicate floating widget on the dedicated /chat page
  if (pathname === "/chat") {
    return null;
  }

  return (
    <div dir="rtl">
      {/* Floating / side trigger button */}
      {!isOpen && (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          aria-label="افتح المساعد الطبي دوائي"
          className="fixed bottom-6 end-6 z-50 inline-flex items-center gap-2 rounded-full border border-forest/40 bg-pine px-5 py-3.5 text-sm font-bold text-base transition-transform hover:scale-[1.03] hover:opacity-95"
        >
          <MessageSquare className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>اسأل دوائي</span>
        </button>
      )}

      {/* Drawer / Expanded panel */}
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
                className="fixed inset-0 z-40 bg-pine/30 backdrop-blur-[2px]"
              />
            )}

            <motion.aside
              role="dialog"
              aria-label="المساعد الطبي دوائي"
              initial={reducedMotion ? false : { opacity: 0, y: 16, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={reducedMotion ? undefined : { opacity: 0, y: 16, scale: 0.98 }}
              transition={{ duration: reducedMotion ? 0 : 0.2 }}
              className={`fixed z-50 flex flex-col overflow-hidden rounded-2xl border border-forest/50 bg-base ${
                isExpanded
                  ? "inset-4 sm:inset-auto sm:bottom-6 sm:end-6 sm:h-[85vh] sm:w-[min(54rem,calc(100vw-3rem))]"
                  : "bottom-4 end-4 h-[34rem] max-h-[82vh] w-[calc(100vw-2rem)] sm:bottom-6 sm:end-6 sm:w-[26rem]"
              }`}
            >
              {/* Drawer Header */}
              <div className="flex shrink-0 items-center justify-between gap-2 border-b border-sage bg-card px-4 py-3">
                <div className="flex items-center gap-2 min-w-0">
                  <MessageSquare
                    className="h-4 w-4 shrink-0 text-pine"
                    aria-hidden="true"
                  />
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
                      className="flex h-8 w-8 items-center justify-center rounded-lg border border-forest/40 bg-base text-pine transition-colors hover:bg-pine hover:text-base"
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => setIsExpanded(!isExpanded)}
                    aria-label={isExpanded ? "تصغير المحادثة" : "توسيع المحادثة"}
                    title={isExpanded ? "تصغير المحادثة" : "توسيع المحادثة"}
                    className="flex h-8 w-8 items-center justify-center rounded-lg border border-forest/40 bg-base text-pine transition-colors hover:bg-pine hover:text-base"
                  >
                    {isExpanded ? (
                      <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={() => setIsOpen(false)}
                    aria-label="إغلاق المحادثة"
                    title="إغلاق المحادثة"
                    className="flex h-8 w-8 items-center justify-center rounded-lg border border-forest/40 bg-base text-pine transition-colors hover:bg-pine hover:text-base"
                  >
                    <X className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              </div>

              {/* Drawer Body */}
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
