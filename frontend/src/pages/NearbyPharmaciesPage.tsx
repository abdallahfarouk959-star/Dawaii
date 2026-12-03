import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Check, Clock, Copy, Info, MapPin, Navigation, Phone, RefreshCw, Truck } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { PharmacyMap } from "../components/PharmacyMap.tsx";
import { ApiTransportError, getNearbyPharmacies } from "../services/dawaiApi.ts";
import { toMapPharmacies, type MapPharmacy } from "../utils/pharmacies.ts";
import type { NearbyPharmaciesResponse } from "../types/api.ts";

type SearchLocation = {
  lat: number;
  lon: number;
  label: string;
  kind: "gps" | "custom";
};
type NearbyPharmacy = MapPharmacy;
type LookupResult = { key: string; data: NearbyPharmaciesResponse };
type LookupError = { key: string; message: string };

const ASWAN_MAP_CENTER = { lat: 24.0889, lon: 32.8998 };
const RADII = [
  { value: 1000, label: "1 كم" },
  { value: 3000, label: "3 كم" },
  { value: 5000, label: "5 كم" },
  { value: 10000, label: "10 كم" },
  { value: null, label: "الكل (حتى 10 كم)" },
];
const count = (value: number) => value.toLocaleString("ar-EG");

function distanceLabel(km: number): string {
  return km < 1
    ? `${count(Math.round(km * 1000))} م`
    : `${km.toLocaleString("ar-EG", { maximumFractionDigits: 1 })} كم`;
}

function phoneHref(phone: string | null): string | null {
  const first = phone?.split(/[;,]/)[0]?.trim() ?? "";
  const normalized = first
    .replace(/[٠-٩]/g, (digit) => String(digit.charCodeAt(0) - 0x0660))
    .replace(/[^\d+]/g, "");
  return /^\+?\d{5,20}$/.test(normalized) ? `tel:${normalized}` : null;
}

function friendlyError(error: unknown, fallback: string): string {
  return error instanceof ApiTransportError && /[\u0600-\u06ff]/.test(error.message)
    ? error.message : fallback;
}

async function copyText(text: string): Promise<void> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return;
    }
  } catch {
    return copyWithSelection(text);
  }
  return copyWithSelection(text);
}

function copyWithSelection(text: string): void {
  const previousFocus = document.activeElement;
  const input = document.createElement("textarea");
  input.value = text;
  input.readOnly = true;
  input.style.position = "fixed";
  input.style.opacity = "0";
  input.style.pointerEvents = "none";
  document.body.append(input);
  try {
    input.select();
    if (!document.execCommand("copy")) throw new Error("Copy failed");
  } finally {
    input.remove();
    if (previousFocus instanceof HTMLElement) previousFocus.focus({ preventScroll: true });
  }
}

function PharmacyCard({ pharmacy, selected, onSelect, referenceLabel }: {
  pharmacy: NearbyPharmacy;
  selected: boolean;
  onSelect: (id: string) => void;
  referenceLabel: string;
}) {
  const callHref = phoneHref(pharmacy.phone);
  const latinName = !/[\u0600-\u06ff]/.test(pharmacy.name);
  return (
    <article onClick={(event) => {
      if (event.target instanceof Element && !event.target.closest("a, button")) onSelect(pharmacy.id);
    }} className={`min-w-0 cursor-pointer rounded-2xl border bg-card p-5 transition-colors ${selected ? "border-forest" : "border-sage/60"}`}>
      <h3 className="m-0 text-base font-bold text-pine">
        <button
          type="button"
          onClick={() => onSelect(pharmacy.id)}
          aria-pressed={selected}
          aria-controls="nearby-pharmacy-map"
          className="flex w-full min-w-0 items-start justify-between gap-3 rounded-lg bg-transparent p-0 text-start"
        >
          <span dir={latinName ? "ltr" : "rtl"} className={`min-w-0 break-words [overflow-wrap:anywhere] ${latinName ? "font-english" : ""}`}>{pharmacy.name}</span>
          <span className="shrink-0 text-sm font-medium text-forest">{distanceLabel(pharmacy.distanceKm)}</span>
        </button>
      </h3>
      <p className="mb-0 mt-1 text-xs leading-6 text-forest/85">{referenceLabel}</p>
      {pharmacy.name_en && pharmacy.name_en !== pharmacy.name && (
        <p className="mb-0 mt-1 break-words font-english text-xs leading-6 text-forest/85 [overflow-wrap:anywhere]" dir="ltr">{pharmacy.name_en}</p>
      )}
      {pharmacy.is_24_7 && (
        <span className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-forest/35 bg-base px-2.5 py-1 text-xs font-bold text-pine">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" /> مفتوح 24 ساعة
        </span>
      )}
      {pharmacy.hasDelivery === true && (
        <span className="me-2 mt-3 inline-flex items-center gap-1.5 rounded-full border border-forest/35 bg-base px-2.5 py-1 text-xs font-bold text-pine">
          <Truck className="h-3.5 w-3.5" aria-hidden="true" /> توصيل
        </span>
      )}
      <p className="mb-0 mt-3 flex items-start gap-2 text-sm leading-7 text-forest/90">
        <MapPin className="mt-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span className="min-w-0 break-words [overflow-wrap:anywhere]">{pharmacy.address || "العنوان التفصيلي غير مسجل في الخريطة"}</span>
      </p>
      <p className="mb-0 mt-2 break-words text-xs leading-6 text-forest/85 [overflow-wrap:anywhere]">
        مواعيد العمل المسجلة: {pharmacy.opening_hours ? <bdi>{pharmacy.opening_hours}</bdi> : "غير متاحة"}
      </p>
      {pharmacy.phone && !callHref && (
        <p className="mb-0 mt-2 break-words text-xs leading-6 text-forest/85 [overflow-wrap:anywhere]">الهاتف المسجل: <bdi dir="ltr" className="font-english">{pharmacy.phone}</bdi></p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        {callHref && (
          <a href={callHref} onClick={(e) => e.stopPropagation()} aria-label={`الاتصال بـ ${pharmacy.name}`} className="inline-flex items-center gap-2 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold text-pine no-underline transition-colors hover:border-forest">
            <Phone className="h-4 w-4" aria-hidden="true" /> <span dir="ltr" className="break-all font-english">{pharmacy.phone}</span>
          </a>
        )}
        <a href={pharmacy.navigation_url} onClick={(e) => e.stopPropagation()} target="_blank" rel="noopener noreferrer" aria-label={`الاتجاهات إلى ${pharmacy.name}`} className="inline-flex items-center gap-2 rounded-xl bg-pine px-4 py-2.5 text-sm font-bold text-base no-underline transition-opacity hover:opacity-90">
          <Navigation className="h-4 w-4" aria-hidden="true" /> الاتجاهات
        </a>
      </div>
    </article>
  );
}

export default function NearbyPharmaciesPage() {
  const [params] = useSearchParams();
  const drugName = params.get("drug")?.trim() ?? "";
  const [location, setLocation] = useState<SearchLocation | null>(null);
  const [radius, setRadius] = useState<number | null>(3000);
  const [only24Hours, setOnly24Hours] = useState(false);
  const [onlyDelivery, setOnlyDelivery] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [result, setResult] = useState<LookupResult | null>(null);
  const [error, setError] = useState<LookupError | null>(null);
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");
  const mounted = useRef(false);
  const gpsRequest = useRef(0);
  const apiRadius = radius ?? 10000;
  const queryKey = location ? `${location.lat}:${location.lon}:${apiRadius}:${only24Hours}:${onlyDelivery}` : null;
  const currentResult = queryKey !== null && result?.key === queryKey ? result.data : null;
  const currentError = queryKey !== null && error?.key === queryKey ? error.message : null;
  const pending = location !== null && (loading || (currentResult === null && currentError === null));
  const pharmacies = useMemo(() => toMapPharmacies(currentResult?.items ?? []), [currentResult]);
  const resultsError = location !== null && !pending && pharmacies.length === 0
    ? currentError || (currentResult?.warnings.length
      ? "تعذر تحديث نتائج الخرائط، ولا توجد صيدليات محلية مطابقة ضمن النطاق والفلاتر الحالية. حاول مرة أخرى أو غيّر النطاق والفلاتر."
      : null)
    : null;
  const referenceLabel = location?.kind === "gps" ? "من موقعك"
    : location?.kind === "custom" ? "من النقطة المحددة" : "من نقطة البحث";
  const safeSelectedId = pharmacies.some((pharmacy) => pharmacy.id === selectedId) ? selectedId : null;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      gpsRequest.current += 1;
    };
  }, []);

  useEffect(() => setCopyStatus("idle"), [drugName]);

  useEffect(() => {
    if (!location || queryKey === null) {
      setResult(null);
      setError(null);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setResult(null);
    setError(null);
    setLoading(true);
    const key = queryKey;
    void getNearbyPharmacies(location.lat, location.lon, apiRadius, 60, controller.signal, {
      only_24_hours: only24Hours,
      only_delivery: onlyDelivery,
    }).then((data) => {
      if (!controller.signal.aborted) {
        setResult({ key, data });
      }
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setError({ key, message: friendlyError(cause, "تعذر تحميل الصيدليات القريبة. يُرجى المحاولة مرة أخرى.") });
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [location?.lat, location?.lon, apiRadius, only24Hours, onlyDelivery, queryKey, retry]);

  const chooseLocation = (next: SearchLocation) => {
    gpsRequest.current += 1;
    setLocating(false);
    setLocationError(null);
    setSelectedId(null);
    setLocation(next);
  };

  const locate = () => {
    if (!navigator.geolocation) {
      setLocationError("خدمة تحديد الموقع غير متاحة في هذا المتصفح. اضغط على الخريطة لتحديد نقطة البحث.");
      return;
    }
    const request = ++gpsRequest.current;
    setLocating(true);
    setLocationError(null);
    const failed = (message: string) => {
      if (mounted.current && gpsRequest.current === request) {
        setLocating(false);
        setLocationError(message);
      }
    };
    try {
      navigator.geolocation.getCurrentPosition((position) => {
        if (!mounted.current || gpsRequest.current !== request) return;
        chooseLocation({ lat: position.coords.latitude, lon: position.coords.longitude, label: "موقعي الحالي", kind: "gps" });
      }, (cause) => {
        const messages: Record<number, string> = {
          1: "لم يُسمح بالوصول إلى موقعك. اضغط على الخريطة لتحديد نقطة البحث.",
          2: "تعذر تحديد موقعك حالياً. اضغط على الخريطة لتحديد نقطة البحث.",
          3: "انتهت مهلة تحديد الموقع. حاول مرة أخرى أو اضغط على الخريطة لتحديد نقطة البحث.",
        };
        failed(messages[cause.code] ?? "تعذر استخدام موقعك. اضغط على الخريطة لتحديد نقطة البحث.");
      }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 120000 });
    } catch {
      failed("تعذر الوصول إلى خدمة الموقع. اضغط على الخريطة لتحديد نقطة البحث.");
    }
  };

  const copyDrug = async () => {
    try {
      await copyText(drugName);
      if (mounted.current) setCopyStatus("copied");
    } catch {
      if (mounted.current) setCopyStatus("error");
    }
  };

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 pb-28 pt-8 sm:px-6 sm:pt-12">
        <h1 className="mt-0 text-2xl font-bold text-pine sm:text-3xl">أقرب صيدلية</h1>
        <p className="mb-0 mt-3 max-w-3xl text-sm leading-7 text-forest/90">استعرض الصيدليات حول موقعك أو أي نقطة تختارها على الخريطة. يبدأ العرض من وسط أسوان.</p>

        {drugName && (
          <section aria-labelledby="pharmacy-drug-context" className="mt-6 rounded-2xl border border-forest/50 bg-card p-5">
            <h2 id="pharmacy-drug-context" className="m-0 text-sm font-bold">الدواء الذي تبحث عنه</h2>
            <p className="mb-0 mt-2 break-words text-base font-bold leading-8 text-pine [overflow-wrap:anywhere]" dir="auto">{drugName}</p>
            <button type="button" onClick={() => void copyDrug()} className="mt-3 inline-flex items-center gap-2 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold text-pine">
              {copyStatus === "copied" ? <Check className="h-4 w-4" aria-hidden="true" /> : <Copy className="h-4 w-4" aria-hidden="true" />}
              نسخ اسم الدواء
            </button>
            <p className="mb-0 mt-2 text-xs leading-6 text-forest/90" role="status">
              {copyStatus === "copied" ? "تم نسخ اسم الدواء." : copyStatus === "error" ? "تعذر النسخ التلقائي. يمكنك تحديد اسم الدواء ونسخه يدوياً." : "اسأل الصيدلي عن توفر الدواء قبل التوجّه إليه. لا يُرسل اسم الدواء إلى خدمة الخرائط."}
            </p>
          </section>
        )}

        <div className="mt-6 flex items-start gap-3 rounded-2xl border border-sage/70 bg-card p-4 sm:p-5" role="note">
          <Info className="mt-1 h-5 w-5 shrink-0 text-forest" aria-hidden="true" />
          <p className="m-0 text-sm leading-8 text-pine">نجمع بيانات صيدليات أسوان مع نتائج خرائط OpenStreetMap. قد تكون أرقام الهواتف ومواعيد العمل قديمة؛ يُرجى الاتصال بالصيدلية لتأكيد المواعيد والخدمات وتوفر الدواء قبل التوجه إليها.</p>
        </div>

        {currentResult && currentResult.warnings.length > 0 && (
          <div className="mt-4 flex items-start gap-3 rounded-2xl border border-sage/50 bg-card p-4 text-pine" role="status">
            <Info className="mt-1 h-5 w-5 shrink-0 text-forest" aria-hidden="true" />
            <ul className="m-0 min-w-0 list-inside list-disc space-y-1 p-0 text-sm leading-7 text-forest">
              {currentResult.warnings.map((warning, index) => <li key={`${index}:${warning}`}>{warning}</li>)}
            </ul>
          </div>
        )}

        <section aria-labelledby="pharmacy-location-controls" className="mt-6 rounded-2xl border border-sage/60 bg-card p-5 sm:p-6">
          <h2 id="pharmacy-location-controls" className="m-0 text-lg font-bold">اختر موقع البحث</h2>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button type="button" onClick={locate} disabled={locating} aria-busy={locating} className="inline-flex items-center gap-2 rounded-xl bg-pine px-5 py-3 text-sm font-bold text-base transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60">
              {locating ? <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Navigation className="h-4 w-4" aria-hidden="true" />}
              {locating ? "جارٍ تحديد موقعك…" : "تحديد موقعي الحالي"}
            </button>
            <span className="text-xs text-forest/85">أو اضغط على الخريطة لتحديد نقطة البحث</span>
          </div>
          {locationError && <p className="mb-0 mt-3 text-sm leading-7 text-pine" role="alert">{locationError}</p>}

          <div className="mt-5 flex flex-wrap items-end justify-between gap-5 border-t border-sage/60 pt-5">
            <fieldset className="m-0 min-w-0 border-0 p-0">
              <legend className="mb-2 text-sm font-bold">نطاق البحث</legend>
              <div className="flex flex-wrap gap-2">
                {RADII.map((option) => (
                  <button key={option.value ?? "all"} type="button" aria-pressed={radius === option.value} onClick={() => {
                    setRadius(option.value);
                    setSelectedId(null);
                  }} className={`rounded-full border px-4 py-2 text-sm font-bold transition-colors ${radius === option.value ? "border-pine bg-pine text-base" : "border-sage/70 bg-base text-pine hover:border-forest"}`}>{option.label}</button>
                ))}
              </div>
            </fieldset>
            <div className="flex flex-wrap gap-4">
              <label className="inline-flex min-h-10 cursor-pointer items-center gap-2 text-sm text-pine">
                <input type="checkbox" checked={only24Hours} onChange={(event) => {
                  setOnly24Hours(event.target.checked);
                  setSelectedId(null);
                }} className="h-4 w-4 appearance-auto accent-forest" />
                24 ساعة
              </label>
              <label className="inline-flex min-h-10 cursor-pointer items-center gap-2 text-sm text-pine">
                <input type="checkbox" checked={onlyDelivery} onChange={(event) => {
                  setOnlyDelivery(event.target.checked);
                  setSelectedId(null);
                }} className="h-4 w-4 appearance-auto accent-forest" />
                توصيل
              </label>
            </div>
          </div>
          {location && <p className="mb-0 mt-4 break-words text-sm leading-7 text-forest/95 [overflow-wrap:anywhere]" role="status"><span className="font-bold">المسافات مرتبة {referenceLabel}</span></p>}
          {onlyDelivery && <p className="mb-0 mt-2 text-xs leading-6 text-forest/85">يشمل العرض الصيدليات التي لم تُسجّل لديها معلومات التوصيل؛ يُرجى الاتصال للتأكد.</p>}
          {radius === null && <p className="mb-0 mt-2 text-xs leading-6 text-forest/85">«الكل» يعرض النتائج المتاحة ضمن الحد الأقصى لنطاق البحث: 10 كم حول النقطة المختارة.</p>}
        </section>

        <div className="mt-6 grid items-start gap-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <section id="nearby-pharmacy-map" aria-labelledby="nearby-pharmacy-map-heading" className={`nearby-pharmacies-map min-w-0 rounded-2xl border border-sage/60 bg-card p-3 sm:p-4 ${location === null ? "nearby-pharmacies-map--awaiting-location" : ""}`}>
            <style>{`
              .nearby-pharmacies-map--awaiting-location .leaflet-overlay-pane { display: none; }
              @media (prefers-reduced-motion: no-preference) {
                .nearby-pharmacies-map:not(.nearby-pharmacies-map--awaiting-location) .leaflet-map-pane { transition: transform 500ms ease-out; }
              }
            `}</style>
            <h2 id="nearby-pharmacy-map-heading" className="mb-3 mt-0 px-1 text-base font-bold text-pine">خريطة الصيدليات</h2>
            <PharmacyMap center={location ?? ASWAN_MAP_CENTER} radius={location ? radius : null} pharmacies={location ? pharmacies : []} selectedId={safeSelectedId} onSelect={setSelectedId} referenceLabel={referenceLabel} onMapClick={(point) => {
              chooseLocation({ lat: point.lat, lon: point.lng, label: "النقطة المحددة", kind: "custom" });
            }} />
            <p className="mb-0 mt-3 px-1 text-xs leading-6 text-forest/85">اضغط على مكان فارغ بالخريطة لتحديد نقطة البحث. اختر صيدلية من القائمة أو علامتها لعرض تفاصيلها.</p>
          </section>

          <section aria-labelledby="nearby-pharmacy-results-heading" aria-busy={pending} className="min-w-0">
            <h2 id="nearby-pharmacy-results-heading" className="mb-3 mt-0 text-lg font-bold">الصيدليات القريبة ({count(pharmacies.length)})</h2>
            <div aria-live="polite">
              {location === null && (
                <div className="rounded-2xl border-2 border-forest/70 bg-card p-5 shadow-sm sm:p-6" role="status">
                  <h3 className="m-0 text-base font-bold text-pine">حدّد موقعك لعرض الصيدليات القريبة</h3>
                  <p className="mb-0 mt-2 text-sm leading-7 text-forest/90">يمكنك تحديد موقعك الحالي عبر GPS، أو الضغط مباشرةً على الخريطة لاختيار نقطة البحث.</p>
                  <button type="button" onClick={locate} disabled={locating} aria-busy={locating} className="mt-4 inline-flex items-center gap-2 rounded-xl bg-pine px-5 py-3 text-sm font-bold text-base transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60">
                    {locating ? <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Navigation className="h-4 w-4" aria-hidden="true" />}
                    {locating ? "جارٍ تحديد موقعك…" : "تحديد موقعي الحالي"}
                  </button>
                </div>
              )}
              {location !== null && pending && <p className="mb-3 mt-0 flex items-center gap-2 rounded-2xl border border-sage/60 bg-card p-5 text-sm leading-8" role="status"><RefreshCw className="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" /> جارٍ تحميل الصيدليات القريبة…</p>}
              {location !== null && resultsError && (
                <div className="mb-3 rounded-2xl border border-sage/60 bg-card p-5" role="alert">
                  <p className="m-0 text-sm leading-8">{resultsError}</p>
                  <button type="button" onClick={() => setRetry((value) => value + 1)} className="mt-3 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold">إعادة المحاولة</button>
                </div>
              )}
              {location !== null && !pending && !resultsError && pharmacies.length === 0 && (
                <div className="rounded-2xl border border-sage/60 bg-card p-5">
                  <p className="m-0 text-sm leading-8">لا توجد صيدليات ضمن النطاق والفلاتر الحالية. يمكنك توسيع النطاق أو إلغاء الفلاتر أو اختيار نقطة قريبة.</p>
                  {apiRadius < 10000 && (
                    <button type="button" onClick={() => setRadius(RADII.find((option) => option.value !== null && option.value > apiRadius)?.value ?? 10000)} className="mt-3 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold">توسيع نطاق البحث</button>
                  )}
                  {(only24Hours || onlyDelivery) && (
                    <button type="button" onClick={() => {
                      setOnly24Hours(false);
                      setOnlyDelivery(false);
                    }} className="me-2 mt-3 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold">إلغاء الفلاتر</button>
                  )}
                </div>
              )}
            </div>
            {currentResult && currentResult.total > currentResult.items.length && <p className="mb-3 mt-0 text-xs leading-6 text-forest/85">يُعرض أقرب {count(currentResult.items.length)} من أصل {count(currentResult.total)} صيدلية ضمن النطاق والفلاتر الحالية، بعد دمج المصادر وإزالة التكرار.</p>}
            <div className="space-y-3 lg:max-h-[36rem] lg:overflow-y-auto lg:pe-2" data-lenis-prevent>
              {pharmacies.map((pharmacy) => <PharmacyCard key={pharmacy.id} pharmacy={pharmacy} selected={safeSelectedId === pharmacy.id} onSelect={setSelectedId} referenceLabel={referenceLabel} />)}
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
