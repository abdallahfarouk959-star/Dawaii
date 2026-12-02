import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Chrome, LockKeyhole, Mail, UserRound } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { usePatient } from "../context/PatientContext.tsx";

type AuthMode = "login" | "register";

export default function AuthPage() {
  const navigate = useNavigate();
  const { user, loading, isConfigured, configurationError, authError, signInWithGoogle, signInWithEmail, signUpWithEmail } = usePatient();
  const [mode, setMode] = useState<AuthMode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (user) navigate("/medications", { replace: true });
  }, [navigate, user]);

  const handleGoogle = async () => {
    setBusy(true);
    setMessage("");
    try {
      await signInWithGoogle();
    } catch {
      setMessage("تعذر تسجيل الدخول عبر Google. حاول مرة أخرى.");
      setBusy(false);
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      if (mode === "register") {
        await signUpWithEmail(email.trim(), password, fullName.trim());
        setMessage("تم إنشاء الحساب. تحقق من بريدك الإلكتروني لتأكيد التسجيل إذا طُلب منك ذلك.");
      } else {
        await signInWithEmail(email.trim(), password);
      }
    } catch {
      setMessage(mode === "register" ? "تعذر إنشاء الحساب. راجع البيانات وحاول مرة أخرى." : "تعذر تسجيل الدخول. تحقق من البريد الإلكتروني وكلمة المرور.");
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto flex max-w-6xl justify-center px-4 py-8 sm:px-8 sm:py-16">
        <section className="w-full max-w-lg rounded-3xl border border-sage/50 bg-card p-5 shadow-lg shadow-pine/5 sm:p-9" aria-labelledby="auth-title">
          <div className="text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-base text-forest">
              <UserRound className="h-7 w-7" aria-hidden="true" />
            </div>
            <p className="mt-4 text-sm font-semibold text-forest">دوائي — رعاية يومية أكثر انتظامًا</p>
            <h1 id="auth-title" className="mt-2 text-2xl font-bold text-pine sm:text-3xl">{mode === "login" ? "مرحبًا بعودتك" : "أنشئ حسابك"}</h1>
            <p className="mt-2 text-sm leading-7 text-forest/85">سجّل الدخول لحفظ ملفك الصحي ومواعيد أدويتك.</p>
          </div>

          {!isConfigured && (
            <div className="mt-6 rounded-2xl border border-sage/60 bg-base p-4 text-sm leading-7 text-forest" role="alert">
              {configurationError ?? "يلزم إعداد VITE_SUPABASE_URL وVITE_SUPABASE_ANON_KEY لتفعيل الحسابات."}
            </div>
          )}

          <button type="button" onClick={() => void handleGoogle()} disabled={!isConfigured || busy || loading} className="mt-7 flex min-h-[52px] w-full items-center justify-center gap-2 rounded-2xl bg-pine px-3 py-3 text-center text-xs font-bold leading-6 text-base shadow-sm transition-opacity hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50 sm:px-4 sm:text-sm">
            <Chrome className="h-5 w-5" aria-hidden="true" />
            المتابعة بحساب Google (مع تفعيل تنبيهات التقويم)
          </button>

          <div className="my-6 flex items-center gap-3 text-xs text-forest/70"><span className="h-px flex-1 bg-sage/50" /><span>أو عبر البريد الإلكتروني</span><span className="h-px flex-1 bg-sage/50" /></div>

          <div className="grid grid-cols-2 rounded-2xl border border-sage/50 bg-base p-1" role="tablist" aria-label="نوع الحساب">
            <button type="button" role="tab" aria-selected={mode === "login"} onClick={() => { setMode("login"); setMessage(""); }} className={`min-h-11 rounded-xl px-2 py-2.5 text-sm transition-colors ${mode === "login" ? "bg-pine font-bold text-base shadow-sm" : "font-semibold text-forest/80 hover:bg-card"}`}>تسجيل الدخول</button>
            <button type="button" role="tab" aria-selected={mode === "register"} onClick={() => { setMode("register"); setMessage(""); }} className={`min-h-11 rounded-xl px-2 py-2.5 text-sm transition-colors ${mode === "register" ? "bg-pine font-bold text-base shadow-sm" : "font-semibold text-forest/80 hover:bg-card"}`}>حساب جديد</button>
          </div>

          <form className="mt-5 space-y-4" onSubmit={(event) => void handleSubmit(event)}>
            {mode === "register" && (
              <label className="block text-sm font-semibold text-pine">الاسم الكامل
                <span className="mt-1.5 flex min-h-12 items-center gap-2 rounded-2xl border border-sage/40 bg-base/60 px-3 transition-colors focus-within:border-pine focus-within:ring-2 focus-within:ring-pine/25">
                  <UserRound className="h-4 w-4 shrink-0 text-forest/70" aria-hidden="true" />
                  <input autoComplete="name" required value={fullName} onChange={(event) => setFullName(event.target.value)} className="min-h-11 w-full min-w-0 border-0 bg-transparent py-2.5 text-sm outline-none focus:outline-none focus:ring-0" placeholder="الاسم كما تحب أن يظهر" />
                </span>
              </label>
            )}
            <label className="block text-sm font-semibold text-pine">البريد الإلكتروني
              <span className="mt-1.5 flex min-h-12 items-center gap-2 rounded-2xl border border-sage/40 bg-base/60 px-3 transition-colors focus-within:border-pine focus-within:ring-2 focus-within:ring-pine/25">
                <Mail className="h-4 w-4 shrink-0 text-forest/70" aria-hidden="true" />
                <input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} className="min-h-11 w-full min-w-0 border-0 bg-transparent py-2.5 text-sm outline-none focus:outline-none focus:ring-0" placeholder="name@example.com" dir="ltr" />
              </span>
            </label>
            <label className="block text-sm font-semibold text-pine">كلمة المرور
              <span className="mt-1.5 flex min-h-12 items-center gap-2 rounded-2xl border border-sage/40 bg-base/60 px-3 transition-colors focus-within:border-pine focus-within:ring-2 focus-within:ring-pine/25">
                <LockKeyhole className="h-4 w-4 shrink-0 text-forest/70" aria-hidden="true" />
                <input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={6} required value={password} onChange={(event) => setPassword(event.target.value)} className="min-h-11 w-full min-w-0 border-0 bg-transparent py-2.5 text-sm outline-none focus:outline-none focus:ring-0" placeholder="٦ أحرف على الأقل" dir="ltr" />
              </span>
            </label>
            {(message || authError) && <p className="rounded-xl border border-sage/50 bg-base px-3 py-2.5 text-sm leading-6 text-forest" role="status">{message || "تعذر إكمال الطلب. حاول مرة أخرى."}</p>}
            <button type="submit" disabled={!isConfigured || busy || loading} className="flex min-h-[52px] w-full items-center justify-center rounded-2xl bg-pine px-4 py-3.5 text-sm font-bold text-base shadow-sm transition-opacity hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50">
              {busy ? "جارٍ المعالجة…" : mode === "login" ? "دخول" : "إنشاء الحساب"}
            </button>
          </form>

          <p className="mt-6 text-center text-xs leading-6 text-forest/75">بمتابعتك، يمكنك حفظ أدويتك ومواعيدك في ملفك الشخصي. <Link to="/" className="font-semibold text-forest underline">العودة للرئيسية</Link></p>
        </section>
      </main>
    </div>
  );
}
