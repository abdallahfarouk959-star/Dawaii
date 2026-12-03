import { useState } from "react";
import type { NextQuestion } from "../types/api.ts";
import type { ScreeningGroupMode } from "../lib/triageGroup.ts";

interface ScreeningQuestionGroupProps {
  questions: NextQuestion[];
  disabled: boolean;
  onConfirm: (selectedYes: string[], mode: ScreeningGroupMode) => void;
}

export function ScreeningQuestionGroup({ questions, disabled, onConfirm }: ScreeningQuestionGroupProps) {
  const [selectedYes, setSelectedYes] = useState<string[]>([]);

  return (
    <fieldset disabled={disabled} className="space-y-3">
      <legend className="text-sm font-bold leading-7 text-pine">فحص علامات الخطر في خطوة واحدة</legend>
      <p className="text-xs leading-6 text-pine/85">
        اقرأ القائمة كلها وحدد أي علامة موجودة. ترك المربعات فارغة لا يُسجل إجابة قبل تأكيدك.
      </p>
      <div className="space-y-2">
        {questions.map((question) => (
          <label key={question.id} className="flex items-start gap-3 rounded-lg border border-sage bg-base p-3 text-xs leading-6 text-pine">
            <input
              type="checkbox"
              checked={selectedYes.includes(question.id)}
              onChange={(event) => setSelectedYes((current) =>
                event.target.checked
                  ? [...current, question.id]
                  : current.filter((id) => id !== question.id),
              )}
              className="mt-1 h-4 w-4 shrink-0 accent-pine"
            />
            <span>{question.text_ar}</span>
          </label>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={disabled || selectedYes.length > 0}
          onClick={() => onConfirm([], "none")}
          className="rounded-lg bg-pine px-4 py-2 text-xs font-bold text-base disabled:cursor-not-allowed disabled:opacity-50"
        >
          قرأت القائمة ولا توجد أي من هذه العلامات
        </button>
        <button
          type="button"
          disabled={disabled || selectedYes.length === 0}
          onClick={() => onConfirm(selectedYes, "selected")}
          className="rounded-lg border border-forest/60 bg-base px-4 py-2 text-xs font-bold text-pine disabled:cursor-not-allowed disabled:opacity-50"
        >
          العلامات المحددة موجودة ولا يوجد الباقي
        </button>
        <button
          type="button"
          onClick={() => onConfirm(selectedYes, "unknown")}
          className="rounded-lg border border-forest/60 bg-base px-4 py-2 text-xs font-bold text-pine disabled:cursor-not-allowed disabled:opacity-50"
        >
          {selectedYes.length > 0 ? "مش متأكد من باقي العلامات" : "مش متأكد من الإجابة"}
        </button>
      </div>
    </fieldset>
  );
}
