import { Link } from "react-router-dom";
import { Navbar } from "../components/Navbar";

export default function NotFoundPage() {
  return (
    <div className="min-h-[70vh] bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-3xl px-6 py-16 text-center">
        <p className="font-english text-sm" dir="ltr">404</p>
        <h1 className="text-2xl font-bold">الصفحة غير موجودة</h1>
        <p className="text-sm leading-7">قد يكون الرابط غير صحيح أو تغيّر عنوان الصفحة. يمكنك العودة للرئيسية أو البحث عن دواء.</p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link to="/" className="inline-flex min-h-11 items-center rounded-xl bg-pine px-5 py-3 text-sm text-base">الصفحة الرئيسية</Link>
          <Link to="/search" className="inline-flex min-h-11 items-center rounded-xl border border-sage px-5 py-3 text-sm">بحث الأدوية</Link>
        </div>
      </main>
    </div>
  );
}
