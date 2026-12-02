import type { Evidence } from "../types/api.ts";
import { trustedSourceLabel } from "../utils/trustedSources.ts";
import { TranslatedMedicalText } from "./TranslatedMedicalText.tsx";

const FIELD_AR: Record<string, string> = {
  active_ingredient: "المادة الفعالة",
  strength: "التركيز",
  dosage_form: "الشكل الصيدلي",
  release_type: "نوع الإطلاق",
  route: "طريقة الاستخدام",
};

const BIOEQUIVALENCE_AR: Record<string, string> = {
  NOT_VERIFIED: "لم يتم التحقق من التكافؤ الحيوي",
  BIOEQUIVALENT: "متكافئ حيويًا",
  EQUIVALENT: "متكافئ",
  NOT_EQUIVALENT: "غير متكافئ",
  VERIFIED: "تم التحقق من التكافؤ الحيوي",
  UNKNOWN: "لا تتوفر نتيجة للتحقق من التكافؤ الحيوي",
};

export function EvidenceCard({ evidence }: { evidence: Evidence }) {
  return (
    <div className="rounded-xl border border-sage/50 bg-base p-4">
      <p className="text-xs font-bold text-forest/95" dir="auto">{trustedSourceLabel(evidence.data_source)}</p>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-xs text-forest/80">
        <span>تحديث البيانات: {evidence.data_updated_at ?? "غير متاح"}</span>
        <span>
          {evidence.verification_status === "PHARMACIST_REVIEWED"
            ? "تمت المراجعة بواسطة صيدلي"
            : "بيانات أولية"}
        </span>
        <span>
          التكافؤ الحيوي: {BIOEQUIVALENCE_AR[evidence.bioequivalence] ??
            (/^[A-Z0-9_]+$/.test(evidence.bioequivalence)
              ? "لا تتوفر نتيجة للتحقق من التكافؤ الحيوي"
              : <TranslatedMedicalText text={evidence.bioequivalence} />)}
        </span>
      </div>
      <dl className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-xs text-forest/85">
        {Object.entries(evidence.matched_fields).map(([field, matched]) => (
          <div key={field} className="flex gap-1">
            <dt>{FIELD_AR[field] ?? field}:</dt>
            <dd>{matched ? "مطابق" : "غير مطابق"}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
