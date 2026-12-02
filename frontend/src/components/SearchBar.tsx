import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Search, X } from "lucide-react";

const MAX_LENGTH = 100;
const DEBOUNCE_MS = 300;

interface SearchBarProps {
  initialQuery?: string;
  onSearch: (query: string) => void;
  onClear?: () => void;
  statusMessage?: string;
  disabled?: boolean;
}

export function SearchBar({
  initialQuery = "",
  onSearch,
  onClear,
  statusMessage,
  disabled = false,
}: SearchBarProps) {
  const [value, setValue] = useState(initialQuery);
  const lastEmittedRef = useRef(initialQuery);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearDebounce = useCallback(() => {
    if (debounceRef.current !== null) {
      clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
  }, []);

  useEffect(() => {
    clearDebounce();
    setValue(initialQuery);
    lastEmittedRef.current = initialQuery;
  }, [initialQuery, clearDebounce]);

  useEffect(() => clearDebounce, [clearDebounce]);

  const emitDebounced = useCallback(
    (q: string) => {
      clearDebounce();
      debounceRef.current = setTimeout(() => {
        debounceRef.current = null;
        const trimmed = q.trim();
        if (trimmed === lastEmittedRef.current.trim()) return;
        lastEmittedRef.current = trimmed;
        if (trimmed.length >= 2) onSearch(trimmed);
        else if (trimmed.length === 0) onClear?.();
      }, DEBOUNCE_MS);
    },
    [clearDebounce, onSearch, onClear],
  );

  const handleChange = (text: string) => {
    if (text.length > MAX_LENGTH) return;
    setValue(text);
    emitDebounced(text);
  };

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    clearDebounce();
    const trimmed = value.trim();
    if (trimmed.length < 2) return;
    lastEmittedRef.current = trimmed;
    onSearch(trimmed);
  };

  const handleClear = () => {
    clearDebounce();
    setValue("");
    lastEmittedRef.current = "";
    onClear?.();
  };

  const isLtr = /^[\x20-\x7E]/.test(value);

  return (
    <form onSubmit={handleSubmit} role="search" className="w-full">
      <div className="flex items-center rounded-2xl border border-sage/40 bg-card p-1.5 transition-colors focus-within:border-pine focus-within:ring-2 focus-within:ring-pine/25">
        <Search className="mx-2 h-5 w-5 shrink-0 text-forest/80" aria-hidden="true" />
        <input
          value={value}
          onChange={(e) => handleChange(e.target.value)}
          dir={isLtr ? "ltr" : "rtl"}
          inputMode="search"
          className={`min-h-11 min-w-0 flex-1 border-0 bg-transparent px-2 py-2 text-sm text-pine outline-none focus:outline-none focus:ring-0 ${isLtr ? "font-english" : ""}`}
          placeholder="ابحث بالاسم العربي أو الإنجليزي أو المادة الفعالة أو الباركود"
          aria-label="البحث عن دواء"
          maxLength={MAX_LENGTH}
          autoComplete="off"
          disabled={disabled}
        />
        {value.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            disabled={disabled}
            className="mx-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-forest/80 transition-colors hover:text-forest"
            aria-label="مسح البحث"
          >
            <X className="h-4 w-4" />
          </button>
        )}
        <button
          type="submit"
          disabled={disabled || value.trim().length < 2}
          className="min-h-11 shrink-0 rounded-xl bg-pine px-3 py-2.5 text-sm font-bold text-base transition-opacity hover:opacity-90 disabled:opacity-50 sm:px-5"
        >
          ابحث
        </button>
      </div>
      <p aria-live="polite" className="mt-2 min-h-5 text-xs text-forest/85">
        {statusMessage ?? ""}
      </p>
    </form>
  );
}
