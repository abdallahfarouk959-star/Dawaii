import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { Check, Clock, Copy, Info, MapPin, Navigation, Phone, RefreshCw, Search } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { PharmacyMap } from "../components/PharmacyMap.tsx";
import { ApiTransportError, getNearbyPharmacies, searchPharmacyAreas } from "../services/dawaiApi.ts";
import type { NearbyPharmaciesResponse, Pharmacy, PharmacyArea } from "../types/api.ts";

type SearchLocation = { lat: number; lon: number; label: string };
type LookupResult = { key: string; data: NearbyPharmaciesResponse };
type LookupError = { key: string; message: string };

const CITIES = [
  { id: "aswan", name: "أسوان", lat: 24.0889, lon: 32.8998 },
  { id: "cairo", name: "القاهرة", lat: 30.0444, lon: 31.2357 },
  { id: "giza", name: "الجيزة", lat: 30.0131, lon: 31.2089 },
  { id: "alexandria", name: "الإسكندرية", lat: 31.2001, lon: 29.9187 },
  { id: "mansoura", name: "المنصورة", lat: 31.0409, lon: 31.3785 },
  { id: "tanta", name: "طنطا", lat: 30.7865, lon: 31.0004 },
  { id: "asyut", name: "أسيوط", lat: 27.1809, lon: 31.1837 },
];
const RADII = [{ value: 1000, label: "1 كم" }, { value: 3000, label: "3 كم" }, { value: 5000, label: "5 كم" }];
const count = (value: number) => value.toLocaleString("ar-EG");

function distanceLabel(meters: number): string {
  return meters < 1000
    ? `${count(Math.round(meters))} م`
    : `${(meters / 1000).toLocaleString("ar-EG", { maximumFractionDigits: 1 })} كم`;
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

function PharmacyCard({ pharmacy, selected, onSelect }: {
  pharmacy: Pharmacy;
  selected: boolean;
  onSelect: (id: string) => void;
}) {
  const callHref = phoneHref(pharmacy.phone);
  return (
    <article className={`min-w-0 rounded-2xl border bg-card p-5 transition-colors ${selected ? "border-forest outline outline-1 outline-forest" : "border-sage/60"}`}>
      <h3 className="m-0 text-base font-bold text-pine">
        <button
          type="button"
          onClick={() => onSelect(pharmacy.id)}
          aria-pressed={selected}
          aria-controls="nearby-pharmacy-map"
          className="flex w-full min-w-0 items-start justify-between gap-3 rounded-lg bg-transparent p-0 text-start"
        >
          <span className="min-w-0 break-words [overflow-wrap:anywhere]">{pharmacy.name}</span>
          <span className="shrink-0 text-sm font-medium text-forest">{distanceLabel(pharmacy.distance_m)}</span>
        </button>
      </h3>
      {pharmacy.name_en && pharmacy.name_en !== pharmacy.name && (
        <p className="mb-0 mt-1 break-words font-english text-xs leading-6 text-forest/85 [overflow-wrap:anywhere]" dir="ltr">{pharmacy.name_en}</p>
      )}
      {pharmacy.is_24_7 && (
        <span className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-forest/35 bg-base px-2.5 py-1 text-xs font-bold text-pine">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" /> مفتوح 24 ساعة
        </span>
      )}
      <p className="mb-0 mt-3 flex items-start gap-2 text-sm leading-7 text-forest/90">
        <MapPin className="mt-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span className="min-w-0 break-words [overflow-wrap:anywhere]">{pharmacy.address || "العنوان التفصيلي غير مسجل في الخريطة"}</span>
      </p>
      {pharmacy.opening_hours && (
        <p className="mb-0 mt-2 break-words text-xs leading-6 text-forest/85 [overflow-wrap:anywhere]">
          مواعيد العمل المسجلة: <bdi>{pharmacy.opening_hours}</bdi>
        </p>
      )}
      {pharmacy.phone && !callHref && (
        <p className="mb-0 mt-2 break-words text-xs leading-6 text-forest/85 [overflow-wrap:anywhere]">الهاتف المسجل: <bdi>{pharmacy.phone}</bdi></p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        {callHref && (
          <a href={callHref} aria-label={`الاتصال بـ ${pharmacy.name}`} className="inline-flex items-center gap-2 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold text-pine no-underline transition-colors hover:border-forest">
            <Phone className="h-4 w-4" aria-hidden="true" /> اتصال
          </a>
        )}
        <a href={`https://www.google.com/maps/dir/?api=1&destination=${pharmacy.lat},${pharmacy.lon}`} target="_blank" rel="noopener noreferrer" aria-label={`الاتجاهات إلى ${pharmacy.name}`} className="inline-flex items-center gap-2 rounded-xl bg-pine px-4 py-2.5 text-sm font-bold text-base no-underline transition-opacity hover:opacity-90">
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
  const [cityId, setCityId] = useState("");
  const [radius, setRadius] = useState(3000);
  const [only24Hours, setOnly24Hours] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [result, setResult] = useState<LookupResult | null>(null);
  const [error, setError] = useState<LookupError | null>(null);
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);
  const [areaQuery, setAreaQuery] = useState("");
  const [areas, setAreas] = useState<PharmacyArea[]>([]);
  const [selectedAreaId, setSelectedAreaId] = useState<string | null>(null);
  const [areaLoading, setAreaLoading] = useState(false);
  const [areaError, setAreaError] = useState<string | null>(null);
  const [areaSearched, setAreaSearched] = useState(false);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");
  const mounted = useRef(false);
  const gpsRequest = useRef(0);
  const areaRequest = useRef<AbortController | null>(null);
  const queryKey = location ? `${location.lat}:${location.lon}:${radius}` : "";
  const currentResult = result?.key === queryKey ? result.data : null;
  const currentError = error?.key === queryKey ? error.message : null;
  const pending = location !== null && (loading || (currentResult === null && currentError === null));
  const pharmacies = useMemo(() => {
    const items = currentResult?.items ?? [];
    return only24Hours ? items.filter((pharmacy) => pharmacy.is_24_7) : items;
  }, [currentResult, only24Hours]);
  const safeSelectedId = pharmacies.some((pharmacy) => pharmacy.id === selectedId) ? selectedId : null;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      gpsRequest.current += 1;
      areaRequest.current?.abort();
    };
  }, []);

  useEffect(() => setCopyStatus("idle"), [drugName]);

  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    setError(null);
    setSelectedId(null);
    setLoading(location !== null);
    if (location === null) return () => controller.abort();
    const key = `${location.lat}:${location.lon}:${radius}`;
    void getNearbyPharmacies(location.lat, location.lon, radius, 60, controller.signal).then((data) => {
      if (!controller.signal.aborted) setResult({ key, data });
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setError({ key, message: friendlyError(cause, "تعذر تحميل الصيدليات القريبة. يُرجى المحاولة مرة أخرى.") });
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [location, radius, retry]);

  const chooseLocation = (next: SearchLocation, nextAreaId: string | null = null) => {
    gpsRequest.current += 1;
    setLocating(false);
    setLocationError(null);
    setSelectedAreaId(nextAreaId);
    setLocation(next);
  };

  const locate = () => {
    if (!navigator.geolocation) {
      setLocationError("خدمة تحديد الموقع غير متاحة في هذا المتصفح. اختر المدينة أو ابحث عن منطقتك بالأسفل.");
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
        setCityId("");
        chooseLocation({ lat: position.coords.latitude, lon: position.coords.longitude, label: "موقعي الحالي" });
      }, (cause) => {
        const messages: Record<number, string> = {
          1: "لم يُسمح بالوصول إلى موقعك. يمكنك اختيار المدينة أو البحث عن منطقتك يدوياً.",
          2: "تعذر تحديد موقعك حالياً. اختر المدينة أو ابحث عن منطقتك يدوياً.",
          3: "استغرق تحديد الموقع وقتاً طويلاً. حاول مرة أخرى أو اختر موقع البحث يدوياً.",
        };
        failed(messages[cause.code] ?? "تعذر استخدام موقعك. يمكنك اختيار موقع البحث يدوياً.");
      }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 120000 });
    } catch {
      failed("تعذر الوصول إلى خدمة الموقع. اختر المدينة أو ابحث عن منطقتك يدوياً.");
    }
  };

  const searchArea = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const query = areaQuery.trim();
    if (areaRequest.current !== null) return;
    if (query.length < 2) {
      setAreaError("اكتب حرفين على الأقل للبحث عن منطقة داخل مصر.");
      return;
    }
    const controller = new AbortController();
    areaRequest.current = controller;
    setAreaLoading(true);
    setAreaError(null);
    setAreaSearched(false);
    setAreas([]);
    try {
      const matches = await searchPharmacyAreas(query, controller.signal);
      if (!controller.signal.aborted && mounted.current) {
        setAreas(matches);
        setAreaSearched(true);
      }
    } catch (cause) {
      if (!controller.signal.aborted && mounted.current) setAreaError(friendlyError(cause, "تعذر البحث عن المنطقة. اختر مدينة من القائمة أو حاول مرة أخرى."));
    } finally {
      if (areaRequest.current === controller) areaRequest.current = null;
      if (!controller.signal.aborted && mounted.current) setAreaLoading(false);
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
        <p className="mb-0 mt-3 max-w-3xl text-sm leading-7 text-forest/90">حدّد موقعك أو اختر منطقة داخل مصر لاستعراض الصيدليات المسجّلة حولك والتواصل معها.</p>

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
          <p className="m-0 text-sm leading-8 text-pine">يتم عرض الصيدليات القريبة من خرائط OpenStreetMap — يُرجى الاتصال بالصيدلية للتأكد من توفر الدواء قبل التوجه إليها</p>
        </div>

        <section aria-labelledby="pharmacy-location-controls" className="mt-6 rounded-2xl border border-sage/60 bg-card p-5 sm:p-6">
          <h2 id="pharmacy-location-controls" className="m-0 text-lg font-bold">اختر موقع البحث</h2>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button type="button" onClick={locate} disabled={locating} aria-busy={locating} className="inline-flex items-center gap-2 rounded-xl bg-pine px-5 py-3 text-sm font-bold text-base transition-opacity hover:opacity-90 disabled:cursor-wait disabled:opacity-60">
              {locating ? <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Navigation className="h-4 w-4" aria-hidden="true" />}
              {locating ? "جارٍ تحديد موقعك…" : "تحديد موقعي الحالي"}
            </button>
            <span className="text-xs text-forest/85">أو حدّد المدينة أو المنطقة يدوياً</span>
          </div>
          {locationError && <p className="mb-0 mt-3 text-sm leading-7 text-pine" role="alert">{locationError}</p>}

          <div className="mt-5 grid min-w-0 gap-4 md:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
            <label className="block min-w-0 text-sm font-bold">
              المدينة
              <select value={cityId} onChange={(event) => {
                const city = CITIES.find((item) => item.id === event.target.value);
                if (!city) return;
                setCityId(city.id);
                chooseLocation({ lat: city.lat, lon: city.lon, label: `وسط مدينة ${city.name}` });
              }} className="mt-2 block w-full min-w-0 rounded-xl border border-sage/70 bg-base px-3 py-3 font-normal text-pine">
                <option value="" disabled>اختر مدينة</option>
                {CITIES.map((city) => <option key={city.id} value={city.id}>{city.name}</option>)}
              </select>
              <span className="mt-2 block text-xs font-normal leading-6 text-forest/85">يبدأ البحث من وسط المدينة. ابحث باسم حيّك لنتائج أقرب.</span>
            </label>
            <form onSubmit={(event) => void searchArea(event)} className="min-w-0">
              <label htmlFor="pharmacy-area-search" className="block text-sm font-bold">ابحث عن مدينة أو حيّ داخل مصر</label>
              <div className="mt-2 flex min-w-0 gap-2">
                <input id="pharmacy-area-search" value={areaQuery} onChange={(event) => setAreaQuery(event.target.value)} maxLength={120} disabled={areaLoading} placeholder="مثال: مدينة نصر، القاهرة" className="min-w-0 flex-1 rounded-xl border border-sage/70 bg-base px-3 py-3 text-sm text-pine disabled:opacity-60" />
                <button type="submit" disabled={areaLoading || areaQuery.trim().length < 2} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl border border-forest/50 bg-base px-4 py-3 text-sm font-bold text-pine disabled:cursor-default disabled:opacity-50">
                  {areaLoading ? <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Search className="h-4 w-4" aria-hidden="true" />}
                  بحث
                </button>
              </div>
              <p className="mb-0 mt-2 text-xs leading-6 text-forest/85">يبدأ البحث عند الضغط على زر «بحث» فقط. اكتب اسم مدينة أو حيّ، دون كتابة عنوان شخصي.</p>
            </form>
          </div>

          {areaLoading && <p className="mb-0 mt-3 text-sm text-forest" role="status">جارٍ البحث عن المنطقة…</p>}
          {areaError && <p className="mb-0 mt-3 text-sm leading-7" role="alert">{areaError}</p>}
          {areaSearched && areas.length === 0 && <p className="mb-0 mt-3 text-sm leading-7" role="status">لم نعثر على منطقة بهذا الاسم داخل مصر. جرّب إضافة اسم المدينة أو اخترها من القائمة.</p>}
          {areas.length > 0 && (
            <ul className="mb-0 mt-4 list-none space-y-2 p-0" aria-label="نتائج البحث عن المناطق">
              {areas.map((area) => (
                <li key={area.id}>
                  <button type="button" onClick={() => {
                    setCityId("");
                    chooseLocation({ lat: area.lat, lon: area.lon, label: area.display_name }, area.id);
                  }} aria-pressed={selectedAreaId === area.id} className={`flex w-full min-w-0 items-start gap-2 rounded-xl border px-3 py-3 text-start text-sm leading-7 ${selectedAreaId === area.id ? "border-forest bg-base font-bold" : "border-sage/60 bg-base/60 hover:border-forest"}`}>
                    <MapPin className="mt-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="min-w-0 break-words [overflow-wrap:anywhere]">{area.display_name}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-5 flex flex-wrap items-end justify-between gap-5 border-t border-sage/60 pt-5">
            <fieldset className="m-0 min-w-0 border-0 p-0">
              <legend className="mb-2 text-sm font-bold">نطاق البحث</legend>
              <div className="flex flex-wrap gap-2">
                {RADII.map((option) => (
                  <button key={option.value} type="button" aria-pressed={radius === option.value} onClick={() => setRadius(option.value)} className={`rounded-full border px-4 py-2 text-sm font-bold transition-colors ${radius === option.value ? "border-pine bg-pine text-base" : "border-sage/70 bg-base text-pine hover:border-forest"}`}>{option.label}</button>
                ))}
              </div>
            </fieldset>
            <label className="inline-flex min-h-10 cursor-pointer items-center gap-2 text-sm">
              <input type="checkbox" checked={only24Hours} onChange={(event) => {
                setOnly24Hours(event.target.checked);
                setSelectedId(null);
              }} className="h-4 w-4 appearance-auto accent-forest" />
              مفتوح 24 ساعة فقط
            </label>
          </div>
          {location && <p className="mb-0 mt-4 break-words text-sm leading-7 text-forest/95 [overflow-wrap:anywhere]"><span className="font-bold">موقع البحث:</span> {location.label}</p>}
          <p className="mb-0 mt-3 text-xs leading-6 text-forest/85">تُستخدم إحداثيات موقع البحث عند طلبك لجلب الصيدليات عبر خدمات خرائط OpenStreetMap. مواعيد العمل مسجّلة في الخريطة وقد تحتاج إلى تأكيد بالاتصال.</p>
        </section>

        <div className="mt-6 grid items-start gap-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <section id="nearby-pharmacy-map" aria-labelledby="nearby-pharmacy-map-heading" className="min-w-0 rounded-2xl border border-sage/60 bg-card p-3 sm:p-4">
            <h2 id="nearby-pharmacy-map-heading" className="mb-3 mt-0 px-1 text-base font-bold text-pine">خريطة الصيدليات</h2>
            <PharmacyMap center={location} radius={radius} pharmacies={pharmacies} selectedId={safeSelectedId} onSelect={setSelectedId} />
            <p className="mb-0 mt-3 px-1 text-xs leading-6 text-forest/85">اختر اسم صيدلية من القائمة أو علامتها على الخريطة لعرض موقعها.</p>
          </section>

          <section aria-labelledby="nearby-pharmacy-results-heading" aria-busy={pending} className="min-w-0">
            <h2 id="nearby-pharmacy-results-heading" className="mb-3 mt-0 text-lg font-bold">الصيدليات القريبة {currentResult && !pending ? `(${count(pharmacies.length)})` : ""}</h2>
            <div aria-live="polite">
              {location === null && <p className="m-0 rounded-2xl border border-sage/60 bg-card p-5 text-sm leading-8">حدّد موقعك الحالي، أو اختر مدينة أو منطقة لبدء البحث عن الصيدليات المحيطة بها.</p>}
              {pending && <p className="m-0 flex items-center gap-2 rounded-2xl border border-sage/60 bg-card p-5 text-sm leading-8" role="status"><RefreshCw className="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" /> جارٍ تحميل الصيدليات القريبة، قد يستغرق ذلك بضع لحظات…</p>}
              {currentError && !pending && (
                <div className="rounded-2xl border border-sage/60 bg-card p-5" role="alert">
                  <p className="m-0 text-sm leading-8">{currentError}</p>
                  <button type="button" onClick={() => setRetry((value) => value + 1)} className="mt-3 rounded-xl border border-forest/50 bg-base px-4 py-2.5 text-sm font-bold">إعادة المحاولة</button>
                </div>
              )}
              {currentResult && !pending && pharmacies.length === 0 && (
                <p className="m-0 rounded-2xl border border-sage/60 bg-card p-5 text-sm leading-8">
                  {only24Hours && currentResult.items.length > 0 ? "لا توجد صيدليات مسجّلة للعمل 24 ساعة ضمن هذه النتائج. يمكنك إلغاء الفلتر أو توسيع نطاق البحث." : "لم نعثر على صيدليات مسجّلة في هذا النطاق. جرّب توسيع نطاق البحث أو اختيار منطقة قريبة."}
                </p>
              )}
            </div>
            {currentResult && !pending && (
              <>
                {currentResult.total > currentResult.items.length && <p className="mb-3 mt-0 text-xs leading-6 text-forest/85">تم تحميل أقرب {count(currentResult.items.length)} صيدلية من أصل {count(currentResult.total)} في النطاق. فلتر 24 ساعة يطبَّق على الصيدليات المحمّلة فقط.</p>}
                <div className="space-y-3 lg:max-h-[36rem] lg:overflow-y-auto lg:pe-2" data-lenis-prevent>
                  {pharmacies.map((pharmacy) => <PharmacyCard key={pharmacy.id} pharmacy={pharmacy} selected={safeSelectedId === pharmacy.id} onSelect={setSelectedId} />)}
                </div>
              </>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
