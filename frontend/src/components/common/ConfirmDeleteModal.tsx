import { useEffect } from "react";
import { AlertTriangle, LoaderCircle, X } from "lucide-react";
import { useLockBodyScroll } from "../../hooks/useLockBodyScroll.ts";

interface ConfirmDeleteModalProps {
  isOpen: boolean;
  drugName: string;
  isDeleting: boolean;
  onConfirm: () => void;
  onClose: () => void;
}

export function ConfirmDeleteModal({
  isOpen,
  drugName,
  isDeleting,
  onConfirm,
  onClose,
}: ConfirmDeleteModalProps) {
  useLockBodyScroll(isOpen);

  useEffect(() => {
    if (!isOpen || isDeleting) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, isDeleting, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-pine/45 p-4 backdrop-blur-sm"
      data-lenis-prevent
      onMouseDown={(event) => {
        if (!isDeleting && event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="w-full max-w-md rounded-3xl border border-sage/50 bg-card p-5 shadow-xl sm:p-7"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-delete-title"
        aria-describedby="confirm-delete-description"
        dir="rtl"
        data-lenis-prevent
      >
        <header className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-base text-forest">
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h2 id="confirm-delete-title" className="text-lg font-bold text-pine">
                تأكيد حذف الدواء
              </h2>
              <p id="confirm-delete-description" className="mt-2 text-sm leading-6 text-forest/85">
                هل تريد حذف <span dir="ltr" className="font-english font-semibold text-pine">{drugName}</span> من جدولك؟
              </p>
            </div>
          </div>
          <button
            type="button"
            className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-sage/50 text-forest hover:bg-base disabled:cursor-not-allowed disabled:opacity-55"
            onClick={onClose}
            disabled={isDeleting}
            aria-label="إغلاق نافذة تأكيد الحذف"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </header>

        <p className="mt-4 rounded-xl border border-sage/40 bg-base p-3 text-xs leading-5 text-forest/80">
          لا يمكن التراجع عن هذا الإجراء
        </p>

        <footer className="mt-5 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            className="inline-flex min-h-11 items-center justify-center rounded-xl border border-sage/50 px-4 py-2 text-sm font-semibold text-pine transition-colors hover:bg-base disabled:cursor-not-allowed disabled:opacity-55"
            onClick={onClose}
            disabled={isDeleting}
          >
            إلغاء
          </button>
          <button
            type="button"
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-pine px-4 py-2 text-sm font-bold text-base transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
            onClick={onConfirm}
            disabled={isDeleting}
          >
            {isDeleting && <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />}
            {isDeleting ? "جاري الحذف..." : "نعم، احذف الدواء"}
          </button>
        </footer>
      </section>
    </div>
  );
}
