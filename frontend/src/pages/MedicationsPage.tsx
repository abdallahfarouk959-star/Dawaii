import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Bell, CalendarDays, Check, CheckCircle2, CircleDashed, Clock3, LoaderCircle, Pause, Pill, Play, Plus, Search, SkipForward, Trash2, X } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { Navbar } from "../components/Navbar.tsx";
import { SupabaseConfigurationNotice } from "../components/ProtectedPatientRoute.tsx";
import { ConfirmDeleteModal } from "../components/common/ConfirmDeleteModal.tsx";
import { usePatient, type DoseStatus, type NewPatientMedication, type PatientMedication } from "../context/PatientContext.tsx";
import { useLockBodyScroll } from "../hooks/useLockBodyScroll.ts";
import { deleteMedicationCalendarEvents, downloadMedicationIcs, syncMedicationToGoogleCalendar } from "../services/googleCalendar.ts";
import { ApiTransportError, searchDrugs } from "../services/dawaiApi.ts";
import type { SearchItem } from "../types/api.ts";

const fieldWrapperClass = "rounded-2xl border border-sage/40 bg-base/60 px-3 transition-colors focus-within:border-pine focus-within:ring-2 focus-within:ring-pine/25";
const fieldClass = "min-h-[44px] w-full min-w-0 flex-1 border-0 bg-transparent py-2.5 text-sm text-pine placeholder:text-forest/65 outline-none focus:outline-none focus:ring-0";
const buttonClass = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-sage/50 px-3 py-2 text-sm font-semibold text-pine transition-colors hover:bg-base disabled:cursor-not-allowed disabled:opacity-55";

interface SuggestedMedicationDraft {
  action: "add_medication" | "create_reminder";
  drugId: number;
  drugName: string;
  ingredients: string[];
}

function dateLabel(date: string) {
  return new Intl.DateTimeFormat("ar-EG", {
    timeZone: "Africa/Cairo",
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date(`${date}T12:00:00+02:00`));
}

function StatusTag({ status }: { status: DoseStatus | undefined }) {
  if (status === "taken") return <span className="inline-flex items-center gap-1 rounded-full bg-pine px-2.5 py-1 text-xs font-semibold text-base"><Check className="h-3.5 w-3.5" />تم التناول</span>;
  if (status === "skipped") return <span className="inline-flex items-center gap-1 rounded-full border border-sage/50 px-2.5 py-1 text-xs text-forest">تم التخطي</span>;
  return <span className="inline-flex items-center gap-1 rounded-full border border-sage/50 px-2.5 py-1 text-xs text-forest"><CircleDashed className="h-3.5 w-3.5" />بانتظار الجرعة</span>;
}

function AddMedicationDialog({ onClose, initialDrug }: { onClose: () => void; initialDrug?: SuggestedMedicationDraft }) {
  const { addMedication, todayDate } = usePatient();
  useLockBodyScroll(true);
  const [query, setQuery] = useState(initialDrug?.drugName ?? "");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selectedDrug, setSelectedDrug] = useState<SearchItem | null>(null);
  const [manualEntry, setManualEntry] = useState(Boolean(initialDrug));
  const [drugName, setDrugName] = useState(initialDrug?.drugName ?? "");
  const [productId, setProductId] = useState<number | null>(initialDrug?.drugId ?? null);
  const [activeIngredient, setActiveIngredient] = useState(initialDrug?.ingredients.join(", ") ?? "");
  const [dosage, setDosage] = useState("");
  const [times, setTimes] = useState(initialDrug ? [""] : ["08:00"]);
  const [startDate, setStartDate] = useState(todayDate);
  const [endDate, setEndDate] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const searchAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const normalized = query.trim();
    if (manualEntry || selectedDrug || normalized.length < 2) {
      setResults([]);
      setSearching(false);
      searchAbortRef.current?.abort();
      return;
    }
    const controller = new AbortController();
    searchAbortRef.current?.abort();
    searchAbortRef.current = controller;
    const timeout = window.setTimeout(() => {
      setSearching(true);
      setSearchError(null);
      void searchDrugs(normalized, 8, controller.signal)
        .then((result) => {
          if (!controller.signal.aborted) setResults(result.items);
        })
        .catch((error: unknown) => {
          if (controller.signal.aborted) return;
          setSearchError(error instanceof ApiTransportError ? error.message : "تعذر البحث عن الدواء. يمكنك إدخاله يدويًا.");
        })
        .finally(() => {
          if (!controller.signal.aborted) setSearching(false);
        });
    }, 280);
    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [manualEntry, query, selectedDrug]);

  const chooseDrug = (drug: SearchItem) => {
    setSelectedDrug(drug);
    setDrugName(drug.name_en);
    setProductId(drug.id);
    setActiveIngredient(drug.active_ingredients.join("، "));
    setQuery(drug.name_ar?.trim() || drug.name_en);
    setResults([]);
    setSearchError(null);
  };

  const updateTime = (index: number, value: string) => {
    setTimes((current) => current.map((time, timeIndex) => timeIndex === index ? value : time));
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const cleanName = drugName.trim();
    const cleanTimes = [...new Set(times.filter(Boolean))].sort();
    if (!cleanName || cleanTimes.length === 0) {
      setSaveError("اكتب اسم الدواء وحدد وقت جرعة واحدًا على الأقل.");
      return;
    }
    setSaving(true);
    setSaveError(null);
    const medication: NewPatientMedication = {
      product_id: productId,
      drug_name: cleanName,
      active_ingredient: activeIngredient.trim() || null,
      dosage: dosage.trim() || null,
      schedule_times: cleanTimes,
      start_date: startDate,
      end_date: endDate || null,
      notes: notes.trim() || null,
      is_active: true,
      calendar_synced: false,
      google_event_ids: [],
    };
    try {
      await addMedication(medication);
      onClose();
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : "تعذر حفظ الدواء. حاول مرة أخرى.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[70] flex items-end justify-center overflow-hidden overscroll-none bg-pine/45 p-0 backdrop-blur-sm sm:items-center sm:p-4" data-lenis-prevent onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section className="flex max-h-[90dvh] min-h-0 w-full max-w-2xl flex-col overflow-hidden rounded-t-3xl border border-sage/50 bg-card shadow-xl sm:rounded-3xl" role="dialog" aria-modal="true" aria-labelledby="medication-dialog-title" dir="rtl" data-lenis-prevent>
        <header className="flex shrink-0 items-start justify-between gap-4 px-4 pt-4 sm:px-7 sm:pt-7">
          <div>
            <p className="text-xs font-bold text-forest">جدولك العلاجي</p>
            <h2 id="medication-dialog-title" className="mt-1 text-xl font-bold text-pine">
              {initialDrug?.action === "create_reminder" ? "إعداد تذكير لدواء" : "إضافة دواء"}
            </h2>
          </div>
          <button type="button" className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-sage/50 text-forest hover:bg-base" onClick={onClose} aria-label="إغلاق نافذة إضافة الدواء"><X className="h-4 w-4" /></button>
        </header>

        <form className="flex min-h-0 flex-1 flex-col" onSubmit={(event) => void submit(event)}>
          <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-4 sm:px-7" data-lenis-prevent>
            <div className="space-y-4">
              <div className="relative">
                <label htmlFor="medicine-search" className="text-sm font-semibold text-pine">اسم الدواء</label>
                <div className={`relative mt-1 flex items-center gap-2.5 ${fieldWrapperClass}`}>
                  <Search className="h-4 w-4 shrink-0 text-forest/75" aria-hidden="true" />
                  <input id="medicine-search" value={query} onChange={(event) => {
                    const value = event.target.value;
                    setQuery(value);
                    setDrugName(value);
                    setSelectedDrug(null);
                    setProductId(null);
                    setActiveIngredient("");
                  }} className={fieldClass} autoComplete="off" placeholder="ابحث بالاسم العربي أو الإنجليزي" required />
                  {searching && <LoaderCircle className="h-4 w-4 shrink-0 animate-spin text-forest" aria-label="جارٍ البحث" />}
                </div>
                {!manualEntry && results.length > 0 && (
                  <ul className="absolute inset-x-0 top-full z-10 mt-1 max-h-60 overflow-y-auto overscroll-contain rounded-xl border border-sage/50 bg-base p-1 shadow-lg" role="listbox" aria-label="نتائج البحث عن الدواء" data-lenis-prevent>
                    {results.map((drug) => (
                      <li key={drug.id}>
                        <button type="button" className="min-h-11 w-full rounded-lg px-3 py-2.5 text-right transition-colors hover:bg-card" onClick={() => chooseDrug(drug)} role="option" aria-selected={selectedDrug?.id === drug.id}>
                          <span className="block text-sm font-bold text-pine">{drug.name_ar?.trim() || drug.name_en}</span>
                          {drug.name_ar?.trim() && <span className="mt-0.5 block font-english text-xs text-forest/80" dir="ltr">{drug.name_en}</span>}
                          {drug.active_ingredients.length > 0 && <span className="mt-1 block text-xs text-forest/80">المادة الفعالة: {drug.active_ingredients.join("، ")}</span>}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {searchError && <p className="mt-2 text-xs leading-5 text-forest" role="status">{searchError}</p>}
                <button type="button" className="mt-2 min-h-11 text-xs font-semibold text-forest underline underline-offset-4" onClick={() => {
                  setManualEntry((current) => !current);
                  setSelectedDrug(null);
                  setProductId(null);
                  setResults([]);
                }}>{manualEntry ? "العودة إلى البحث في قاعدة الأدوية" : "إدخال دواء يدويًا"}</button>
                {selectedDrug && <p className="mt-1 text-xs text-forest">تم اختيار دواء من قاعدة دوائي.</p>}
                {initialDrug && <p className="mt-1 text-xs leading-5 text-forest">تم تمرير هوية الدواء من المساعد. راجع البيانات وحدد مواعيدك بنفسك؛ لن تُملأ جرعة تلقائياً.</p>}
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="text-sm font-semibold text-pine">المادة الفعالة
                  <span className={`mt-1 block ${fieldWrapperClass}`}><input value={activeIngredient} onChange={(event) => setActiveIngredient(event.target.value)} className={fieldClass} placeholder="اختياري" /></span>
                </label>
                <label className="text-sm font-semibold text-pine">الجرعة أو التركيز
                  <span className={`mt-1 block ${fieldWrapperClass}`}><input value={dosage} onChange={(event) => setDosage(event.target.value)} className={fieldClass} placeholder="مثال: قرص واحد" /></span>
                </label>
                <label className="text-sm font-semibold text-pine">تاريخ البدء
                  <span className={`mt-1 block ${fieldWrapperClass}`}><input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} className={fieldClass} required /></span>
                </label>
                <label className="text-sm font-semibold text-pine">تاريخ الانتهاء <span className="font-normal text-forest/75">(اختياري)</span>
                  <span className={`mt-1 block ${fieldWrapperClass}`}><input type="date" value={endDate} min={startDate} onChange={(event) => setEndDate(event.target.value)} className={fieldClass} /></span>
                </label>
              </div>

              <fieldset>
                <legend className="text-sm font-semibold text-pine">{initialDrug?.action === "create_reminder" ? "مواعيد التذكير اليومية" : "أوقات الجرعات اليومية"}</legend>
                <div className="mt-2 space-y-2">
                  {times.map((time, index) => (
                    <div key={`dose-time-${index}`} className="flex min-w-0 items-center gap-2">
                      <span className={`flex min-w-0 flex-1 items-center gap-2.5 ${fieldWrapperClass}`}>
                        <Clock3 className="h-4 w-4 shrink-0 text-forest/75" aria-hidden="true" />
                        <input aria-label={`وقت الجرعة ${index + 1}`} type="time" value={time} onChange={(event) => updateTime(index, event.target.value)} className={fieldClass} required />
                      </span>
                      {times.length > 1 && <button type="button" className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-sage/50 text-forest hover:bg-base" onClick={() => setTimes((current) => current.filter((_, timeIndex) => timeIndex !== index))} aria-label={`حذف وقت الجرعة ${index + 1}`}><X className="h-4 w-4" /></button>}
                    </div>
                  ))}
                </div>
                <button type="button" className="mt-2 inline-flex min-h-11 items-center gap-1.5 rounded-lg px-2 text-sm font-bold text-forest hover:bg-base" onClick={() => setTimes((current) => [...current, "12:00"])}><Plus className="h-3.5 w-3.5" />إضافة وقت آخر</button>
              </fieldset>

              <label className="block text-sm font-semibold text-pine">ملاحظات
                <span className={`mt-1 block ${fieldWrapperClass}`}><textarea value={notes} onChange={(event) => setNotes(event.target.value)} className={`${fieldClass} min-h-24`} rows={3} placeholder="تعليمات إضافية أو ملاحظات" /></span>
              </label>
              {saveError && <p className="rounded-xl border border-sage/50 bg-base p-3 text-sm leading-6 text-forest" role="alert">{saveError}</p>}
            </div>
          </div>
          <footer className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-sage/30 bg-card px-4 py-3 sm:px-7">
            <button type="button" className={buttonClass} onClick={onClose}>إلغاء</button>
            <button type="submit" disabled={saving} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-pine px-5 py-2 text-sm font-bold text-base hover:opacity-90 disabled:opacity-60">
              {saving && <LoaderCircle className="h-4 w-4 animate-spin" />}{saving ? "جارٍ الحفظ…" : initialDrug?.action === "create_reminder" ? "حفظ الدواء والتذكير" : "حفظ الدواء"}
            </button>
          </footer>
        </form>
      </section>
    </div>
  );
}

function MedicationCard({ medication, onActionError }: { medication: PatientMedication; onActionError: (message: string | null) => void }) {
  const { googleProviderToken, updateMedication, removeMedication } = usePatient();
  const [busy, setBusy] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [calendarNote, setCalendarNote] = useState<string | null>(null);

  const syncCalendar = async () => {
    if (!googleProviderToken) return;
    setBusy(true);
    setCalendarNote(null);
    onActionError(null);
    let createdIds: string[] = [];
    try {
      if (medication.google_event_ids.length > 0) {
        await deleteMedicationCalendarEvents(medication.google_event_ids, googleProviderToken);
        await updateMedication(medication.id, { calendar_synced: false, google_event_ids: [] });
      }
      createdIds = await syncMedicationToGoogleCalendar(medication, googleProviderToken);
      try {
        await updateMedication(medication.id, { calendar_synced: true, google_event_ids: createdIds });
      } catch (error) {
        await deleteMedicationCalendarEvents(createdIds, googleProviderToken).catch(() => undefined);
        throw error;
      }
      setCalendarNote("تمت المزامنة. ستظهر الجرعات كتذكيرات يومية في تقويم Google.");
    } catch (error) {
      onActionError(error instanceof Error ? error.message : "تعذرت مزامنة الدواء مع التقويم.");
    } finally {
      setBusy(false);
    }
  };

  const toggleActive = async () => {
    setBusy(true);
    setCalendarNote(null);
    onActionError(null);
    try {
      const updates: Partial<PatientMedication> = { is_active: !medication.is_active };
      if (medication.is_active && medication.google_event_ids.length > 0) {
        if (googleProviderToken) {
          await deleteMedicationCalendarEvents(medication.google_event_ids, googleProviderToken);
          updates.calendar_synced = false;
          updates.google_event_ids = [];
        } else {
          updates.calendar_synced = false;
          setCalendarNote("تم إيقاف الدواء، لكن تعذر إزالة تذكير Google لعدم توفر رمز الاتصال.");
        }
      }
      await updateMedication(medication.id, updates);
    } catch (error) {
      onActionError(error instanceof Error ? error.message : "تعذر تحديث حالة الدواء.");
    } finally {
      setBusy(false);
    }
  };

  const deleteMedication = async () => {
    setBusy(true);
    setCalendarNote(null);
    onActionError(null);
    let calendarWarning: string | null = null;
    try {
      if (medication.google_event_ids.length > 0 && googleProviderToken) {
        try {
          await deleteMedicationCalendarEvents(medication.google_event_ids, googleProviderToken);
        } catch {
          calendarWarning = "تم حذف الدواء، لكن تعذر إزالة بعض تذكيرات Google.";
        }
      } else if (medication.google_event_ids.length > 0) {
        calendarWarning = "تم حذف الدواء، لكن تعذر إزالة تذكيرات Google لعدم توفر رمز الاتصال.";
      }
      await removeMedication(medication.id);
      setDeleteOpen(false);
      if (calendarWarning) onActionError(calendarWarning);
    } catch (error) {
      onActionError(error instanceof Error ? error.message : "تعذر حذف الدواء.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className={`rounded-2xl border border-sage/50 bg-card p-4 sm:p-5 ${medication.is_active ? "" : "opacity-75"}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-base text-forest"><Pill className="h-5 w-5" aria-hidden="true" /></span>
          <div className="min-w-0">
            <h3 className="break-words text-base font-bold text-pine" dir="auto">{medication.drug_name}</h3>
            {medication.active_ingredient && <p className="mt-1 break-words text-xs text-forest/85" dir="auto">{medication.active_ingredient}</p>}
            {medication.dosage && <p className="mt-1 text-xs text-forest/80">الجرعة: <bdi dir="auto">{medication.dosage}</bdi></p>}
          </div>
        </div>
        <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${medication.is_active ? "border-sage/50 text-forest" : "border-sage/50 text-forest/70"}`}>{medication.is_active ? "نشط" : "متوقف"}</span>
      </div>

      <div className="mt-4 flex flex-wrap gap-2" aria-label="أوقات الجرعات">
        {medication.schedule_times.map((time) => <span key={time} className="inline-flex items-center gap-1 rounded-full border border-sage/50 px-2.5 py-1 text-xs text-forest"><Clock3 className="h-3 w-3" /><bdi dir="ltr">{time}</bdi></span>)}
      </div>
      <p className="mt-3 text-xs text-forest/80">
        من <bdi dir="ltr">{medication.start_date}</bdi>{medication.end_date ? <> إلى <bdi dir="ltr">{medication.end_date}</bdi></> : " · مستمر"}
      </p>
      {medication.notes && <p className="mt-3 whitespace-pre-line text-sm leading-6 text-forest/90">{medication.notes}</p>}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-sage/30 pt-4">
        <span className="inline-flex items-center gap-1.5 text-xs text-forest/90">
          <Bell className="h-3.5 w-3.5" aria-hidden="true" />
          {medication.calendar_synced ? "متزامن مع تقويم Google" : "تذكيرات التقويم غير مفعلة"}
        </span>
        <div className="flex flex-wrap gap-2">
          {medication.is_active && (googleProviderToken ? (
            <button type="button" className={buttonClass} onClick={() => void syncCalendar()} disabled={busy}>
              {busy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <CalendarDays className="h-4 w-4" />}
              {medication.calendar_synced ? "إعادة المزامنة" : "مزامنة مع Google"}
            </button>
          ) : (
            <button type="button" className={buttonClass} onClick={() => {
              try {
                downloadMedicationIcs(medication);
                setCalendarNote("تم تنزيل ملف التقويم. افتحه لإضافة التذكيرات إلى تطبيق التقويم.");
              } catch (error) {
                onActionError(error instanceof Error ? error.message : "تعذر إنشاء ملف التقويم.");
              }
            }}><CalendarDays className="h-4 w-4" />تحميل تقويم (.ics)</button>
          ))}
          <button type="button" className={buttonClass} onClick={() => void toggleActive()} disabled={busy} aria-label={medication.is_active ? "إيقاف الدواء" : "تفعيل الدواء"}>
            {medication.is_active ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}{medication.is_active ? "إيقاف" : "تفعيل"}
          </button>
          <button type="button" className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-sage/50 px-3 py-2 text-sm text-forest hover:bg-base disabled:opacity-55" onClick={() => setDeleteOpen(true)} disabled={busy}>
            <Trash2 className="h-4 w-4" />حذف
          </button>
        </div>
      </div>
      {calendarNote && <p className="mt-3 rounded-xl border border-sage/50 bg-base p-3 text-xs leading-5 text-forest" role="status">{calendarNote}</p>}
      <ConfirmDeleteModal
        isOpen={deleteOpen}
        drugName={medication.drug_name}
        isDeleting={busy}
        onConfirm={() => void deleteMedication()}
        onClose={() => {
          if (!busy) setDeleteOpen(false);
        }}
      />
    </article>
  );
}

export default function MedicationsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const {
    isConfigured,
    loading,
    dataError,
    profile,
    medications,
    todayLogs,
    todayDate,
    setDoseStatus,
    refreshPatientData,
  } = usePatient();
  const action = searchParams.get("chatAction");
  const rawDrugId = Number(searchParams.get("drugId"));
  const initialDrug: SuggestedMedicationDraft | undefined =
    (action === "add_medication" || action === "create_reminder") && Number.isSafeInteger(rawDrugId) && rawDrugId > 0
      ? {
        action,
        drugId: rawDrugId,
        drugName: searchParams.get("drugName")?.slice(0, 200) ?? "",
        ingredients: (searchParams.get("ingredients") ?? "").split(",").map((value) => value.trim()).filter(Boolean).slice(0, 16),
      }
      : undefined;
  const [dialogOpen, setDialogOpen] = useState(Boolean(initialDrug));
  const [pageError, setPageError] = useState<string | null>(null);
  const [pendingDose, setPendingDose] = useState<string | null>(null);

  useEffect(() => {
    if (initialDrug) setDialogOpen(true);
  }, [initialDrug?.action, initialDrug?.drugId]);

  const closeMedicationDialog = () => {
    setDialogOpen(false);
    if (searchParams.has("chatAction")) setSearchParams({}, { replace: true });
  };

  const todayDoses = useMemo(() => medications
    .filter((medication) => medication.is_active && medication.start_date <= todayDate && (!medication.end_date || medication.end_date >= todayDate))
    .flatMap((medication) => medication.schedule_times.map((time) => ({
      medication,
      time,
      log: todayLogs.find((item) => item.medication_id === medication.id && item.scheduled_time === time),
    })))
    .sort((first, second) => first.time.localeCompare(second.time)), [medications, todayDate, todayLogs]);
  const takenCount = todayDoses.filter((dose) => dose.log?.status === "taken").length;
  const progress = todayDoses.length > 0 ? Math.round((takenCount / todayDoses.length) * 100) : 0;
  const activeMedications = medications.filter((medication) => medication.is_active);

  const updateDose = async (medicationId: string, time: string, status: DoseStatus) => {
    const key = `${medicationId}-${time}`;
    setPendingDose(key);
    setPageError(null);
    try {
      await setDoseStatus(medicationId, time, status);
    } catch (error) {
      setPageError(error instanceof Error ? error.message : "تعذر تحديث حالة الجرعة.");
    } finally {
      setPendingDose(null);
    }
  };

  if (!isConfigured) return <><Navbar /><SupabaseConfigurationNotice /></>;

  return (
    <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold text-forest">مساحة المريض</p>
            <h1 className="mt-1 text-2xl font-bold text-pine sm:text-3xl">أدويتي</h1>
            <p className="mt-2 text-sm text-forest/85">{profile?.full_name ? `أهلاً ${profile.full_name}، ` : ""}تابع جرعاتك اليومية وجدولك العلاجي.</p>
          </div>
          <button type="button" onClick={() => setDialogOpen(true)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-pine px-4 py-2.5 text-sm font-bold text-base transition-opacity hover:opacity-90">
            <Plus className="h-4 w-4" />إضافة دواء
          </button>
        </header>

        {dataError && <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sage/50 bg-card p-4 text-sm text-forest" role="alert"><p className="min-w-0 flex-1 break-words">{dataError}</p><button type="button" className="min-h-11 shrink-0 font-bold underline" onClick={() => void refreshPatientData()}>إعادة المحاولة</button></div>}
        {pageError && <div className="mt-5 rounded-2xl border border-sage/50 bg-card p-4 text-sm leading-6 text-forest" role="alert">{pageError}</div>}

        <section className="mt-7 rounded-3xl border border-sage/50 bg-card p-5 sm:p-7" aria-labelledby="today-doses-title">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 text-forest"><CalendarDays className="h-4 w-4" /><span className="text-xs font-semibold">{dateLabel(todayDate)}</span></div>
              <h2 id="today-doses-title" className="mt-2 text-xl font-bold text-pine">جرعات اليوم</h2>
            </div>
            <div className="min-w-36 text-left" dir="ltr">
              <p className="text-lg font-bold text-pine">{takenCount} / {todayDoses.length}</p>
              <p className="text-xs text-forest/80" dir="rtl">جرعة تم تناولها</p>
            </div>
          </div>
          <div className="mt-5 h-2.5 overflow-hidden rounded-full bg-base" role="progressbar" aria-label="نسبة الالتزام بجرعات اليوم" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
            <div className="h-full rounded-full bg-forest transition-all" style={{ width: `${progress}%` }} />
          </div>
          <p className="mt-2 text-xs text-forest/80">نسبة الالتزام: {progress}%</p>

          {loading ? (
            <div className="flex min-h-32 items-center justify-center gap-2 text-sm text-forest" role="status"><LoaderCircle className="h-4 w-4 animate-spin" />جارٍ تحميل الجرعات…</div>
          ) : todayDoses.length > 0 ? (
            <div className="mt-5 space-y-3">
              {todayDoses.map(({ medication, time, log }) => {
                const key = `${medication.id}-${time}`;
                const busy = pendingDose === key;
                return (
                  <article key={key} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sage/40 bg-base p-4">
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-card text-forest"><Pill className="h-4 w-4" /></span>
                      <div className="min-w-0">
                        <h3 className="break-words text-sm font-bold text-pine" dir="auto">{medication.drug_name}</h3>
                        <p className="mt-1 text-xs text-forest/80">الساعة <bdi dir="ltr">{time}</bdi>{medication.dosage ? ` · ${medication.dosage}` : ""}</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusTag status={log?.status} />
                      <button type="button" className="inline-flex min-h-11 items-center justify-center gap-1 rounded-lg bg-pine px-3 py-1.5 text-xs font-bold text-base disabled:opacity-55" onClick={() => void updateDose(medication.id, time, "taken")} disabled={busy || log?.status === "taken"}>
                        {busy ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}تم التناول
                      </button>
                      <button type="button" className="inline-flex min-h-11 items-center justify-center gap-1 rounded-lg border border-sage/50 px-3 py-1.5 text-xs font-semibold text-forest hover:bg-card disabled:opacity-55" onClick={() => void updateDose(medication.id, time, "skipped")} disabled={busy || log?.status === "skipped"}>
                        <SkipForward className="h-3.5 w-3.5" />تخطي
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="mt-5 rounded-2xl border border-dashed border-sage/60 bg-base p-6 text-center">
              <CircleDashed className="mx-auto h-8 w-8 text-forest/65" aria-hidden="true" />
              <h3 className="mt-3 text-sm font-bold text-pine">لا توجد جرعات مجدولة اليوم</h3>
              <p className="mt-1 text-xs leading-6 text-forest/80">أضف دواءً وحدد مواعيد تناوله ليظهر هنا.</p>
            </div>
          )}
        </section>

        <section className="mt-9" aria-labelledby="medication-list-title">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 id="medication-list-title" className="text-xl font-bold text-pine">جدول الأدوية</h2>
              <p className="mt-1 text-sm text-forest/80">{activeMedications.length} أدوية نشطة</p>
            </div>
            <Link to="/profile" className="inline-flex min-h-11 items-center text-xs font-semibold text-forest underline underline-offset-4">تحديث ملفك الصحي</Link>
          </div>
          {loading ? (
            <div className="mt-4 flex min-h-36 items-center justify-center gap-2 text-sm text-forest" role="status"><LoaderCircle className="h-4 w-4 animate-spin" />جارٍ تحميل الأدوية…</div>
          ) : medications.length > 0 ? (
            <div className="mt-4 grid gap-4 lg:grid-cols-2">
              {medications.map((medication) => <MedicationCard key={medication.id} medication={medication} onActionError={setPageError} />)}
            </div>
          ) : (
            <div className="mt-4 rounded-3xl border border-dashed border-sage/60 bg-card p-7 text-center">
              <Pill className="mx-auto h-8 w-8 text-forest/70" aria-hidden="true" />
              <h3 className="mt-3 text-base font-bold text-pine">قائمة أدويتك فارغة</h3>
              <p className="mt-1 text-sm leading-6 text-forest/80">ابدأ بإضافة أول دواء لتنظيم جرعاتك اليومية.</p>
              <button type="button" className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-xl bg-pine px-4 py-2 text-sm font-bold text-base" onClick={() => setDialogOpen(true)}><Plus className="h-4 w-4" />إضافة دواء</button>
            </div>
          )}
        </section>
      </main>
      {dialogOpen && <AddMedicationDialog key={`${initialDrug?.action ?? "manual"}-${initialDrug?.drugId ?? "new"}`} initialDrug={initialDrug} onClose={closeMedicationDialog} />}
    </div>
  );
}
