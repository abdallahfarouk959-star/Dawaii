import { Link } from "react-router-dom";
import {
  Camera,
  GitCompareArrows,
  MessageSquare,
  Search,
  ShieldAlert,
} from "lucide-react";
import { Navbar } from "../components/Navbar";

const features = [
  {
    icon: Search,
    title: "بحث الأدوية وتفاصيلها",
    description:
      "ابحث باسم الدواء العربي أو الإنجليزي أو بالمادة الفعالة للاطلاع على السعر الرسمي، الشركة المصنعة، الشكل الصيدلي، والتركيز.",
  },
  {
    icon: GitCompareArrows,
    title: "استكشاف البدائل والمثائل",
    description:
      "عرض الأدوية التي تشارك نفس المادة الفعالة والتركيز والشكل الصيدلي ونوع الإطلاق، مع توضيح الفروق دون ادعاء تكافؤ حيوي غير موثق.",
  },
  {
    icon: Camera,
    title: "مسح الروشتة",
    description:
      "ارفع صورة الروشتة لاستخراج أسماء الأدوية ومراجعة خياراتها المتاحة في السوق المصري بوضوح قبل زيارة الصيدلية.",
  },
  {
    icon: MessageSquare,
    title: "المساعد الذكي (اسأل دوائي)",
    description:
      "اسأل عن سعر دواء أو تفاصيله أو بدائله عبر محادثة فورية تراعي حدود السلامة الطبية وتوجّهك للمختص عند الحاجة.",
  },
];

const safetyBoundaries = [
  "دوائي منصة معلوماتية مرجعية لعرض بيانات الأدوية المسجلة، ولا يُعد بديلاً عن الرعاية الطبية.",
  "لا تقدم المنصة تشخيصاً طبياً، ولا تحدد جرعات شخصية، ولا توصي ببدء أو إيقاف أو تعديل أي خطة علاجية.",
  "يجب دائماً استشارة الطبيب المعالج أو الصيدلي المرخص قبل استخدام أي دواء أو التحول إلى بديل آخر.",
  "الأسعار المعروضة استرشادية وفق البيانات المتاحة، ويجب التحقق من السعر النهائي وتوافر الدواء في الصيدلية.",
];

export default function AboutPage() {
  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />

      <main>
        {/* Pillar 1: Platform Mission */}
        <section
          aria-labelledby="about-mission-heading"
          className="border-b border-sage/40 bg-base py-16 sm:py-20"
        >
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-3xl">
              <p
                className="font-english text-xs tracking-[0.16em] text-forest/80"
                dir="ltr"
              >
                ABOUT DAWAI
              </p>
              <h1
                id="about-mission-heading"
                className="mt-3 text-3xl font-bold leading-[1.35] text-pine sm:text-5xl"
              >
                عن دوائي
              </h1>
              <p className="mt-5 text-base leading-relaxed text-pine/85 sm:text-lg">
                رسالة{" "}
                <span className="font-bold text-pine">
                  دوائي (<span className="font-english" dir="ltr">Dawaii</span>)
                </span>{" "}
                هي تمكين المرضى والأسر في مصر من البحث عن الأدوية بسهولة، وفهم
                المواد الفعالة والأسعار الرسمية المعلنة، واستكشاف البدائل
                المحتملة، ومسح الروشتات بوضوح ومسؤولية دون تخمين أو معلومات
                مضللة.
              </p>
            </div>
          </div>
        </section>

        {/* Pillar 2: Core Platform Features */}
        <section
          aria-labelledby="about-features-heading"
          className="bg-base py-16"
        >
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-2xl">
              <p
                className="font-english text-xs tracking-[0.16em] text-forest/80"
                dir="ltr"
              >
                PLATFORM CAPABILITIES
              </p>
              <h2
                id="about-features-heading"
                className="mt-3 text-2xl font-bold text-pine sm:text-3xl"
              >
                مميزات المنصة
              </h2>
              <p className="mt-3 text-sm leading-7 text-forest/85">
                أدوات واضحة مصممة لمساعدتك على قراءة بيانات الدواء ومقارنة
                الخيارات المتاحة بشفافية.
              </p>
            </div>

            <div className="mt-9 grid grid-cols-1 gap-5 sm:grid-cols-2">
              {features.map(({ icon: Icon, title, description }) => (
                <article
                  key={title}
                  className="rounded-xl border border-sage/60 bg-card p-6 transition-colors hover:border-forest"
                >
                  <div className="flex items-start gap-4">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-sage/60 bg-base text-pine">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-pine">{title}</h3>
                      <p className="mt-2 text-sm leading-7 text-pine/85">
                        {description}
                      </p>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* Pillar 3: Medical Disclaimer & Safety Boundary */}
        <section
          aria-labelledby="about-disclaimer-heading"
          className="bg-base pb-16 pt-4"
        >
          <div className="mx-auto max-w-6xl px-6">
            <div className="rounded-2xl border-2 border-pine bg-card p-6 sm:p-8">
              <div className="flex items-start gap-4">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-pine text-base">
                  <ShieldAlert className="h-6 w-6" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <p
                    className="font-english text-xs tracking-[0.16em] text-forest"
                    dir="ltr"
                  >
                    MEDICAL DISCLAIMER
                  </p>
                  <h2
                    id="about-disclaimer-heading"
                    className="mt-2 text-2xl font-bold text-pine"
                  >
                    إخلاء المسؤولية الطبي وحدود السلامة
                  </h2>
                  <p className="mt-3 text-sm font-medium leading-7 text-pine">
                    تلتزم منصة دوائي بتقديم معلومات دوائية مرجعية فقط، ولا تقدم
                    بأي حال استشارة طبية أو تشخيصاً أو وصفة علاجية.
                  </p>

                  <ul className="mt-4 space-y-2.5 text-sm leading-7 text-pine/90">
                    {safetyBoundaries.map((item) => (
                      <li key={item} className="flex items-start gap-2.5">
                        <span
                          aria-hidden="true"
                          className="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-pine"
                        />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-sage/50 bg-base">
        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 px-6 py-12 md:grid-cols-12">
          <div className="md:col-span-5">
            <Link to="/" className="inline-flex items-center gap-2 text-pine">
              <span className="text-xl font-bold">دوائي</span>
              <span className="font-english text-xs text-forest/80" dir="ltr">
                Dawai
              </span>
            </Link>
            <p className="mt-4 max-w-sm text-sm leading-7 text-forest/85">
              مساعدة المريض المصري في معرفة السعر الرسمي والمثيل المطابق الآمن
              بوضوح وشفافية.
            </p>
          </div>

          <div className="md:col-span-3">
            <h2 className="text-sm font-bold text-pine">روابط سريعة</h2>
            <nav
              aria-label="روابط التذييل"
              className="mt-3 flex flex-col items-start gap-2"
            >
              <Link
                to="/"
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                الرئيسية
              </Link>
              <Link
                to="/search"
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                بحث الأدوية
              </Link>
              <Link
                to="/categories"
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                تصنيفات الأدوية
              </Link>
              <Link
                to="/scan-rx"
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                مسح الروشتة
              </Link>
              <Link
                to="/#how-it-works"
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                كيف يعمل دوائي
              </Link>
              <Link
                to="/about"
                className="text-sm text-forest/85 transition-colors hover:text-forest"
              >
                عن دوائي
              </Link>
            </nav>
          </div>

          <div className="md:col-span-4">
            <div className="rounded-xl border border-sage/60 bg-card p-4">
              <div className="flex items-start gap-3">
                <ShieldAlert
                  className="mt-0.5 h-5 w-5 shrink-0 text-forest/90"
                  aria-hidden="true"
                />
                <div>
                  <h2 className="text-sm font-bold text-pine">تنبيه طبي</h2>
                  <p className="mt-2 text-sm leading-7 text-forest/90">
                    هذه المعلومات استرشادية فقط راجع الصيدلي أو الطبيب قبل
                    تغيير أي دواء وتأكد من السعر في الصيدلية.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-sage/50">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5 text-xs text-forest/80">
            <p>© 2026 دوائي (Dawai) · جميع الحقوق محفوظة</p>
            <button
              type="button"
              onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
              className="rounded-lg border border-sage/50 px-3 py-2 text-forest/90 transition-colors hover:border-forest hover:text-forest"
            >
              العودة للأعلى ↑
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
