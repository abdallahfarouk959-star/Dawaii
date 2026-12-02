import { useEffect, useState } from "react";
import {
  containsPredominantlyEnglish,
  getCachedMedicalTranslation,
  translateMedicalText,
} from "../utils/medicalTranslator.ts";

interface UseTranslatedMedicalTextOptions {
  preserveTerms?: string[];
}

interface TranslatedMedicalTextResult {
  text: string;
  loading: boolean;
  key: string;
}

export function useTranslatedMedicalText(
  text: string | null | undefined,
  options: UseTranslatedMedicalTextOptions = {},
): TranslatedMedicalTextResult {
  const source = text?.trim() ?? "";
  const preserveTerms = options.preserveTerms ?? [];
  const preserveKey = preserveTerms.join("\u0000");
  const resultKey = source + "\u0000" + preserveKey;
  const [result, setResult] = useState<TranslatedMedicalTextResult>(() => {
    const cached = getCachedMedicalTranslation(source, preserveTerms);
    const needsTranslation = containsPredominantlyEnglish(source);
    return {
      text: cached ?? (needsTranslation ? "" : source),
      loading: needsTranslation && cached === null,
      key: resultKey,
    };
  });

  useEffect(() => {
    const cached = getCachedMedicalTranslation(source, preserveTerms);
    const needsTranslation = containsPredominantlyEnglish(source);
    setResult({
      text: cached ?? (needsTranslation ? "" : source),
      loading: needsTranslation && cached === null,
      key: resultKey,
    });
    if (!needsTranslation || cached !== null) return;

    const controller = new AbortController();
    void translateMedicalText(source, { signal: controller.signal, preserveTerms })
      .then((translated) => {
        if (!controller.signal.aborted) setResult({ text: translated, loading: false, key: resultKey });
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setResult({
          text: "تعذرت ترجمة المعلومات الطبية. راجع الطبيب أو الصيدلي للحصول على شرح دقيق.",
          loading: false,
          key: resultKey,
        });
      });
    return () => controller.abort();
  }, [source, preserveKey]);

  if (result.key === resultKey) return result;
  const cached = getCachedMedicalTranslation(source, preserveTerms);
  const needsTranslation = containsPredominantlyEnglish(source);
  return {
    text: cached ?? (needsTranslation ? "" : source),
    loading: needsTranslation && cached === null,
    key: resultKey,
  };
}

export function TranslatedMedicalText({
  text,
  preserveTerms,
  className,
}: {
  text: string | null | undefined;
  preserveTerms?: string[];
  className?: string;
}) {
  const { text: translated, loading } = useTranslatedMedicalText(text, { preserveTerms });

  if (loading) {
    return (
      <span className={["text-xs text-forest/65", className].filter(Boolean).join(" ")} dir="rtl" aria-live="polite">
        جارٍ ترجمة المعلومات الدوائية...
      </span>
    );
  }

  if (!translated) return null;
  return <span className={className} dir="rtl">{translated}</span>;
}
