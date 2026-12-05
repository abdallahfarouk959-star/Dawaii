import { useCallback, useEffect, useRef, useState } from "react";
import { Upload, X } from "lucide-react";
import { isRxScannerEnabled } from "../utils/rxScanner.ts";

const MAX_SIZE = 8 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/png", "image/webp"];

interface RxUploaderProps {
  onFileSelected: (file: File) => void;
  onCancel: () => void;
  onReset: () => void;
  uploading?: boolean;
  disabled?: boolean;
}

export function RxUploader({
  onFileSelected,
  onCancel,
  onReset,
  uploading = false,
  disabled = false,
}: RxUploaderProps) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const prevUrlRef = useRef<string | null>(null);

  const revokePreview = useCallback(() => {
    if (prevUrlRef.current) {
      URL.revokeObjectURL(prevUrlRef.current);
      prevUrlRef.current = null;
    }
  }, []);

  useEffect(() => () => revokePreview(), [revokePreview]);

  const validate = (f: File): string | null => {
    if (!ACCEPTED.includes(f.type)) {
      return "يُرجى اختيار صورة ثابتة بصيغة JPEG أو PNG أو WebP فقط.";
    }
    if (f.size >= MAX_SIZE) {
      return "حجم الصورة كبير جدًا. يُرجى اختيار صورة أصغر من ٨ ميجابايت.";
    }
    if (f.size === 0) {
      return "ملف الصورة فارغ. يُرجى اختيار صورة أخرى.";
    }
    return null;
  };

  const handleFile = (f: File) => {
    if (!isRxScannerEnabled || disabled || uploading) return;
    const err = validate(f);
    if (err) {
      setValidationError(err);
      return;
    }
    setValidationError(null);

    revokePreview();
    const url = URL.createObjectURL(f);
    prevUrlRef.current = url;
    setPreviewUrl(url);
    setFile(f);
    onFileSelected(f);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) handleFile(f);
    e.target.value = "";
  };

  const handleReset = () => {
    revokePreview();
    setFile(null);
    setPreviewUrl(null);
    setValidationError(null);
    onReset();
  };

  if (!isRxScannerEnabled) return null;

  return (
    <div className="min-w-0 rounded-2xl border border-sage/50 bg-card p-4 sm:p-6" dir="rtl">
      <div className="mb-5 rounded-xl border border-sage/50 bg-base p-4">
        <p className="text-xs leading-5 text-forest/85">
          الصور مؤقتة ولا يتم تخزينها. تُعالج الصورة لاستخراج النص فقط ثم تُحذف فورًا.
        </p>
      </div>

      {file === null ? (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={disabled || uploading}
          className="flex min-h-36 w-full min-w-0 flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-sage/50 bg-base p-5 text-center text-forest/85 transition-colors hover:border-forest hover:text-forest disabled:opacity-50 sm:p-8"
        >
          <Upload className="h-8 w-8" aria-hidden="true" />
          <span className="text-sm font-bold">اختر صورة الروشتة</span>
          <span className="text-xs text-forest/75">JPEG أو PNG أو WebP · أقل من ٨ ميجابايت</span>
        </button>
      ) : (
        <div className="space-y-4">
          {previewUrl && (
            <div className="relative overflow-hidden rounded-xl border border-sage/50">
              <img
                src={previewUrl}
                alt="معاينة صورة الروشتة"
                onError={() => {
                  revokePreview();
                  setPreviewUrl(null);
                  setValidationError("تعذر عرض الصورة. تأكد من أنها صورة سليمة واختر ملفًا آخر عند الحاجة.");
                }}
                className="max-h-64 w-full object-contain bg-base"
              />
            </div>
          )}

          <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 text-xs text-forest/85">
            <span className="min-w-0 truncate font-english" dir="ltr">
              {file.name}
            </span>
            <span className="shrink-0">
              {(file.size / 1024).toFixed(0)} كيلوبايت
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            {uploading ? (
              <button
                type="button"
                onClick={onCancel}
                className="inline-flex min-h-11 items-center justify-center rounded-xl border border-forest/70 px-4 py-2 text-xs text-pine transition-colors hover:bg-base"
              >
                إلغاء الرفع
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  disabled={disabled || uploading}
                  className="inline-flex min-h-11 min-w-0 flex-1 items-center justify-center rounded-xl border border-sage/50 px-3 py-2 text-center text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest sm:flex-none sm:px-4"
                >
                  اختيار صورة أخرى
                </button>
                <button
                  type="button"
                  onClick={handleReset}
                  className="inline-flex min-h-11 min-w-0 flex-1 items-center justify-center gap-1.5 rounded-xl border border-sage/50 px-3 py-2 text-xs text-forest/85 transition-colors hover:border-forest hover:text-forest sm:flex-none sm:px-4"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                  إزالة
                </button>
              </>
            )}
          </div>
        </div>
      )}

      <input
        ref={inputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        disabled={disabled || uploading}
        onChange={handleInputChange}
        className="hidden"
        aria-hidden="true"
      />

      {validationError && (
        <p className="mt-3 text-xs text-forest/95" role="alert">
          {validationError}
        </p>
      )}
    </div>
  );
}
