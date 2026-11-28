import { useCallback, useEffect, useRef, useState } from "react";
import { Upload, X, ShieldCheck } from "lucide-react";

const MAX_SIZE = 10 * 1024 * 1024; // 10 MiB
const ACCEPTED = ["image/jpeg", "image/png"];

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

  // Revoke previous preview URL
  const revokePreview = useCallback(() => {
    if (prevUrlRef.current) {
      URL.revokeObjectURL(prevUrlRef.current);
      prevUrlRef.current = null;
    }
  }, []);

  // Cleanup on unmount
  useEffect(() => () => revokePreview(), [revokePreview]);

  const validate = (f: File): string | null => {
    if (!ACCEPTED.includes(f.type)) {
      return "يُرجى اختيار صورة بصيغة JPEG أو PNG فقط.";
    }
    if (f.size > MAX_SIZE) {
      return "حجم الصورة يتجاوز الحد الأقصى (١٠ ميجابايت).";
    }
    return null;
  };

  const handleFile = (f: File) => {
    const err = validate(f);
    if (err) {
      setValidationError(err);
      return;
    }
    setValidationError(null);

    // Revoke old, create new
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
    // Reset input so re-selecting same file still triggers
    e.target.value = "";
  };

  const handleReset = () => {
    revokePreview();
    setFile(null);
    setPreviewUrl(null);
    setValidationError(null);
    onReset();
  };

  return (
    <div className="rounded-2xl border border-slate/50 bg-card p-5 sm:p-6">
      {/* Privacy notice */}
      <div className="mb-5 flex items-start gap-3 rounded-xl border border-slate/50 bg-base p-4">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-teal/80" aria-hidden="true" />
        <p className="text-xs leading-5 text-teal/75">
          الصور مؤقتة ولا يتم تخزينها. تُعالج الصورة لاستخراج النص فقط ثم تُحذف فورًا.
        </p>
      </div>

      {/* File picker area */}
      {file === null ? (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={disabled}
          className="flex w-full flex-col items-center gap-3 rounded-xl border-2 border-dashed border-slate/50 bg-base p-8 text-teal/70 transition-colors hover:border-teal/60 hover:text-teal disabled:opacity-50"
        >
          <Upload className="h-8 w-8" aria-hidden="true" />
          <span className="text-sm font-bold">اختر صورة الروشتة</span>
          <span className="text-xs text-teal/50">JPEG أو PNG · حد أقصى ١٠ ميجابايت</span>
        </button>
      ) : (
        <div className="space-y-4">
          {/* Preview */}
          {previewUrl && (
            <div className="relative overflow-hidden rounded-xl border border-slate/50">
              <img
                src={previewUrl}
                alt="معاينة صورة الروشتة"
                className="max-h-64 w-full object-contain bg-base"
              />
            </div>
          )}

          {/* File info */}
          <div className="flex items-center justify-between gap-3 text-xs text-teal/70">
            <span className="truncate font-english" dir="ltr">
              {file.name}
            </span>
            <span className="shrink-0 font-english" dir="ltr">
              {(file.size / 1024).toFixed(0)} KB
            </span>
          </div>

          {/* Controls */}
          <div className="flex flex-wrap gap-2">
            {uploading ? (
              <button
                type="button"
                onClick={onCancel}
                className="rounded-lg border border-teal/70 px-4 py-2 text-xs text-teal transition-colors hover:bg-base"
              >
                إلغاء الرفع
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  disabled={disabled}
                  className="rounded-lg border border-slate/60 px-4 py-2 text-xs text-teal/80 transition-colors hover:border-teal hover:text-teal"
                >
                  اختيار صورة أخرى
                </button>
                <button
                  type="button"
                  onClick={handleReset}
                  className="flex items-center gap-1.5 rounded-lg border border-slate/60 px-4 py-2 text-xs text-teal/70 transition-colors hover:border-teal hover:text-teal"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                  إزالة
                </button>
              </>
            )}
          </div>
        </div>
      )}

      {/* Hidden file input */}
      <input
        ref={inputRef}
        type="file"
        accept=".jpg,.jpeg,.png,image/jpeg,image/png"
        onChange={handleInputChange}
        className="hidden"
        aria-hidden="true"
      />

      {/* Validation error */}
      {validationError && (
        <p className="mt-3 text-xs text-teal/90" role="alert">
          {validationError}
        </p>
      )}
    </div>
  );
}
