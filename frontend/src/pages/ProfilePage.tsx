import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { HeartPulse, Plus, ShieldAlert, UserRound, X } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { usePatient } from "../context/PatientContext.tsx";
import { COMMON_ALLERGY_PRESETS } from "../utils/patientSafety.ts";

const QUICK_CONDITIONS = ["الضغط المرتفع", "السكري", "حساسية الصدر", "قصور الكلى", "أمراض القلب", "قرحة المعدة"];
const fieldWrapperClass = "mt-1.5 rounded-2xl border border-sage/40 bg-base/60 transition-colors focus-within:border-pine focus-within:ring-2 focus-within:ring-pine/25";
const fieldClass = "min-h-[44px] w-full min-w-0 border-0 bg-transparent px-3 py-2.5 text-sm text-pine outline-none focus:outline-none focus:ring-0";

export default function ProfilePage() {
  const navigate = useNavigate();
  const { user, profile, loading, isConfigured, configurationError, saveProfile, signOut } = usePatient();
  const [fullName, setFullName] = useState("");
  const [age, setAge] = useState("");
  const [gender, setGender] = useState("");
  const [pregnant, setPregnant] = useState(false);
  const [conditions, setConditions] = useState<string[]>([]);
  const [customCondition, setCustomCondition] = useState("");
  const [allergiesList, setAllergiesList] = useState<string[]>([]);
  const [customAllergy, setCustomAllergy] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!loading && isConfigured && !user) navigate("/auth", { replace: true });
  }, [isConfigured, loading, navigate, user]);

  useEffect(() => {
    if (!profile) return;
    setFullName(profile.full_name ?? "");
    setAge(profile.age === null ? "" : String(profile.age));
    setGender(profile.gender ?? "");
    setPregnant(profile.is_pregnant_or_lactating);
    setConditions(profile.chronic_conditions ?? []);
    setAllergiesList(profile.allergies ?? []);
  }, [profile]);

  const toggleAllergy = (label: string) => {
    setAllergiesList((current) =>
      current.includes(label) ? current.filter((item) => item !== label) : [...current, label],
    );
  };

  const addCustomAllergy = () => {
    const value = customAllergy.trim();
    if (value && !allergiesList.includes(value)) {
      setAllergiesList((current) => [...current, value]);
    }
    setCustomAllergy("");
  };

  const toggleCondition = (condition: string) => {
    setConditions((current) => current.includes(condition) ? current.filter((item) => item !== condition) : [...current, condition]);
  };

  const addCustomCondition = () => {
    const value = customCondition.trim();
    if (value && !conditions.includes(value)) setConditions((current) => [...current, value]);
    setCustomCondition("");
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const parsedAge = age.trim() ? Number(age) : null;
      await saveProfile({
        full_name: fullName.trim(),
        age: parsedAge !== null && Number.isFinite(parsedAge) ? parsedAge : null,
        gender: gender || null,
        is_pregnant_or_lactating: pregnant,
        chronic_conditions: conditions,
        allergies: allergiesList,
      });
      setMessage("تم حفظ بيانات الملف الصحي.");
    } catch {
      setMessage("تعذر حفظ البيانات. حاول مرة أخرى.");
    } finally {
      setBusy(false);
    }
  };

  if (loading && isConfigured) {
    return <div className="min-h-screen bg-base" dir="rtl"><Navbar /><main className="mx-auto max-w-3xl px-5 py-16 text-center text-forest" role="status">جارٍ تحميل الملف الشخصي…</main></div>;
  }

  if (isConfigured && !user) return <div className="min-h-screen bg-base" dir="rtl"><Navbar /></div>;

  return (
    <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-4xl px-5 py-8 sm:px-8 sm:py-12">
        {!isConfigured && (
          <div className="mb-6 rounded-2xl border border-sage/60 bg-card p-5 text-sm leading-7 text-forest" role="alert">
            {configurationError ?? "يلزم إعداد VITE_SUPABASE_URL وVITE_SUPABASE_ANON_KEY لتفعيل الملف الشخصي."}
          </div>
        )}
        <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="flex items-center gap-2 text-sm font-semibold text-forest"><HeartPulse className="h-4 w-4" aria-hidden="true" />ملفك الصحي</p>
            <h1 className="mt-2 text-2xl font-bold text-pine sm:text-3xl">بيانات تساعدك على متابعة أدويتك</h1>
            <p className="mt-2 text-sm leading-7 text-forest/85">أضف معلوماتك الصحية لتظهر تنبيهات أوضح عند مراجعة الأدوية.</p>
          </div>
          {user && <button type="button" onClick={() => void signOut().then(() => navigate("/auth", { replace: true }))} className="min-h-11 rounded-xl border border-sage/50 px-4 py-2 text-sm text-forest transition-colors hover:bg-card">تسجيل الخروج</button>}
        </div>

        <form onSubmit={(event) => void handleSubmit(event)} className="space-y-6 rounded-3xl border border-sage/50 bg-card p-5 sm:p-8">
          <section aria-labelledby="personal-heading">
            <h2 id="personal-heading" className="flex items-center gap-2 text-lg font-bold text-pine"><UserRound className="h-5 w-5 text-forest" aria-hidden="true" />المعلومات الأساسية</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <label className="block text-sm font-semibold text-pine sm:col-span-2">الاسم الكامل
                <span className={`block ${fieldWrapperClass}`}><input value={fullName} onChange={(event) => setFullName(event.target.value)} required className={fieldClass} placeholder="اكتب اسمك" /></span>
              </label>
              <label className="block text-sm font-semibold text-pine">العمر
                <span className={`block ${fieldWrapperClass}`}><input type="number" min="1" max="120" inputMode="numeric" value={age} onChange={(event) => setAge(event.target.value)} className={fieldClass} placeholder="العمر بالسنوات" /></span>
              </label>
              <label className="block text-sm font-semibold text-pine">النوع
                <span className={`block ${fieldWrapperClass}`}><select value={gender} onChange={(event) => setGender(event.target.value)} className={fieldClass}>
                  <option value="">اختر النوع</option><option value="female">أنثى</option><option value="male">ذكر</option><option value="other">أفضل عدم التحديد</option>
                </select></span>
              </label>
            </div>
            <label className="mt-4 flex cursor-pointer items-start gap-3 rounded-xl border border-sage/50 bg-base p-4 text-sm leading-6 text-pine">
              <input type="checkbox" checked={pregnant} onChange={(event) => setPregnant(event.target.checked)} className="mt-1 h-4 w-4 accent-[var(--color-forest)]" />
              <span><span className="font-semibold">حمل أو رضاعة</span><span className="block text-xs text-forest/80">نستخدم هذه المعلومة لإظهار تنبيهات السلامة المناسبة.</span></span>
            </label>
          </section>

          <section aria-labelledby="conditions-heading" className="border-t border-sage/40 pt-6">
            <h2 id="conditions-heading" className="text-lg font-bold text-pine">الأمراض المزمنة</h2>
            <p className="mt-1 text-sm text-forest/80">اختر ما ينطبق عليك، ويمكنك إضافة حالة أخرى.</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {QUICK_CONDITIONS.map((condition) => {
                const active = conditions.includes(condition);
                return <button key={condition} type="button" aria-pressed={active} onClick={() => toggleCondition(condition)} className={`min-h-11 rounded-full border px-3.5 py-2 text-sm transition-colors ${active ? "border-forest bg-pine text-base" : "border-sage/50 bg-base text-forest hover:border-forest"}`}>{condition}</button>;
              })}
            </div>
            {conditions.filter((condition) => !QUICK_CONDITIONS.includes(condition)).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {conditions.filter((condition) => !QUICK_CONDITIONS.includes(condition)).map((condition) => <button type="button" key={condition} onClick={() => toggleCondition(condition)} className="inline-flex min-h-11 items-center gap-1 rounded-full border border-forest bg-pine px-3 py-1.5 text-sm text-base" aria-label={`إزالة ${condition}`}>{condition}<X className="h-3.5 w-3.5" aria-hidden="true" /></button>)}
              </div>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              <span className={`min-w-0 flex-1 ${fieldWrapperClass}`}><input value={customCondition} onChange={(event) => setCustomCondition(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addCustomCondition(); } }} className={fieldClass} placeholder="إضافة حالة صحية أخرى" /></span>
              <button type="button" onClick={addCustomCondition} className="inline-flex min-h-11 shrink-0 items-center gap-1 rounded-xl border border-sage/50 px-3 text-sm text-forest hover:bg-base"><Plus className="h-4 w-4" aria-hidden="true" />إضافة</button>
            </div>
          </section>

          <section aria-labelledby="allergies-heading" className="border-t border-sage/40 pt-6">
            <h2 id="allergies-heading" className="flex items-center gap-2 text-lg font-bold text-pine">
              <ShieldAlert className="h-5 w-5 text-red-600" aria-hidden="true" />
              الحساسية الدوائية
            </h2>
            <p className="mt-1 text-sm text-forest/80">
              اختر العائلات الدوائية التي تسبب لك حساسية؛ سيُنبّهك «اسأل دوائي» والبحث والروشتة تلقائياً عند أي تعارض.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {COMMON_ALLERGY_PRESETS.map((preset) => {
                const active = allergiesList.includes(preset.labelAr);
                return (
                  <button
                    key={preset.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => toggleAllergy(preset.labelAr)}
                    className={`min-h-11 rounded-full border px-3.5 py-2 text-right text-sm transition-colors ${
                      active
                        ? "border-red-600 bg-red-600 text-white"
                        : "border-sage/50 bg-base text-forest hover:border-red-500"
                    }`}
                  >
                    <span className="font-semibold">{preset.labelAr}</span>
                    <span className={`mr-1.5 text-xs ${active ? "text-white/85" : "text-forest/70"}`}>
                      ({preset.examplesAr})
                    </span>
                  </button>
                );
              })}
            </div>
            {allergiesList.filter((item) => !COMMON_ALLERGY_PRESETS.some((p) => p.labelAr === item)).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {allergiesList
                  .filter((item) => !COMMON_ALLERGY_PRESETS.some((p) => p.labelAr === item))
                  .map((item) => (
                    <button
                      type="button"
                      key={item}
                      onClick={() => toggleAllergy(item)}
                      className="inline-flex min-h-11 items-center gap-1 rounded-full border border-red-600 bg-red-600 px-3 py-1.5 text-sm text-white"
                      aria-label={`إزالة ${item}`}
                    >
                      {item}
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  ))}
              </div>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              <span className={`min-w-0 flex-1 ${fieldWrapperClass}`}>
                <input
                  value={customAllergy}
                  onChange={(event) => setCustomAllergy(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      addCustomAllergy();
                    }
                  }}
                  className={fieldClass}
                  placeholder="إضافة دواء أو مادة أخرى (مثال: أوجمنتين، فولتارين)"
                />
              </span>
              <button
                type="button"
                onClick={addCustomAllergy}
                className="inline-flex min-h-11 shrink-0 items-center gap-1 rounded-xl border border-sage/50 px-3 text-sm text-forest hover:bg-base"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                إضافة
              </button>
            </div>
          </section>

          {message && <p className="rounded-xl border border-sage/50 bg-base px-4 py-3 text-sm text-forest" role="status">{message}</p>}
          <div className="flex flex-wrap gap-3 border-t border-sage/40 pt-5">
            <button type="submit" disabled={!user || busy} className="min-h-12 rounded-xl bg-pine px-6 py-3 text-sm font-bold text-base hover:opacity-90 disabled:opacity-50">{busy ? "جارٍ الحفظ…" : "حفظ الملف الصحي"}</button>
            <Link to="/medications" className="inline-flex min-h-12 items-center rounded-xl border border-sage/50 px-5 py-3 text-sm font-semibold text-forest hover:bg-base">الانتقال إلى أدويتي</Link>
          </div>
        </form>
      </main>
    </div>
  );
}
