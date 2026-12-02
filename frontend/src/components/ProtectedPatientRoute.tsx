import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { usePatient } from "../context/PatientContext.tsx";

export function SupabaseConfigurationNotice() {
  const { configurationError } = usePatient();
  return (
    <main className="mx-auto flex min-h-[55vh] max-w-2xl items-center px-6 py-12" dir="rtl">
      <section className="w-full rounded-3xl border border-sage/50 bg-card p-6 sm:p-8" role="alert">
        <p className="text-xs font-bold text-forest">دوائي · الملف الصحي</p>
        <h1 className="mt-3 text-2xl font-bold text-pine">إعداد Supabase مطلوب</h1>
        <p className="mt-3 text-sm leading-7 text-forest/90">
          {configurationError ?? "تعذر تهيئة Supabase. تحقق من عنوان المشروع ومفتاح الواجهة."}
        </p>
      </section>
    </main>
  );
}

export function ProtectedPatientRoute({ children }: { children: ReactNode }) {
  const { isConfigured, loading, user } = usePatient();
  const location = useLocation();
  if (!isConfigured) return <SupabaseConfigurationNotice />;
  if (loading) {
    return <div className="flex min-h-[55vh] items-center justify-center bg-base text-sm text-forest" dir="rtl" role="status">جارٍ تحميل بياناتك…</div>;
  }
  if (!user) return <Navigate to="/auth" replace state={{ from: location.pathname }} />;
  return children;
}
