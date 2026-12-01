import {
  Camera,
  GitCompareArrows,
  MessageSquare,
  Search,
  ShieldAlert,
} from "lucide-react";
import { Navbar } from "../components/Navbar";
import { DawaiiLogo } from "../components/DawaiiLogo.tsx";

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
        <section
          aria-labelledby="about-mission-heading"
          className="border-b border-sage/40 bg-base py-16 sm:py-20"
        >
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-3xl">
              <div className="flex items-center gap-3">
                <DawaiiLogo variant="mark" className="h-14 w-14 shrink-0" />
                <h1
                  id="about-mission-heading"
                  className="mt-0 text-3xl font-bold leading-[1.35] text-pine sm:text-5xl"
                >
                  عن دوائي
                </h1>
              </div>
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

        <section
          aria-labelledby="about-features-heading"
          className="bg-base py-16"
        >
          <div className="mx-auto max-w-6xl px-6">
            <div className="max-w-2xl">
              <h2
                id="about-features-heading"
                className="mt-0 text-2xl font-bold text-pine sm:text-3xl"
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
                  <h2
                    id="about-disclaimer-heading"
                    className="mt-0 text-2xl font-bold text-pine"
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
        <section id="privacy" aria-labelledby="privacy-heading" className="scroll-mt-24 bg-base pb-16">
          <div className="mx-auto max-w-6xl px-6">
            <h2 id="privacy-heading" className="text-2xl font-bold">خصوصية صور الروشتات</h2>
            <p className="max-w-3xl text-sm leading-7">
              تُرسل الصورة عبر اتصال مشفّر وتُعالج مؤقتًا لاستخراج أسماء الأدوية ومطابقتها بالكتالوج فقط. لا يخزّن دوائي صور الروشتات أو نصوصها في قاعدة البيانات ولا يبيعها. أخفِ الاسم ورقم الهاتف وأي بيانات شخصية قبل الرفع، ولا تشارك معلومات صحية خاصة في البلاغات العامة.
            </p>
            <p className="max-w-3xl text-sm leading-7">يمكنك استخدام البحث بالاسم أو الباركود دون رفع أي صورة. المنصة لا تتطلب إنشاء حساب أو بيانات دفع.</p>
          </div>
        </section>
        <section id="contact" aria-labelledby="contact-heading" className="scroll-mt-24 bg-base pb-16">
          <div className="mx-auto max-w-6xl px-6">
            <h2 id="contact-heading" className="text-2xl font-bold">الفريق والتواصل</h2>
            <p className="max-w-3xl text-sm leading-7">دوائي مشروع يطوره فريق <bdi dir="ltr">Dawaii / AO Nexus</bdi>. للإبلاغ عن رابط معطل أو مشكلة تقنية أو بيانات دواء تحتاج المراجعة، تواصل عبر صفحة المشروع.</p>
            <a href="https://github.com/abdallahfarouk959-star/Dawaii/issues" target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center rounded-xl border border-sage px-4 py-3 text-sm underline">التواصل مع الفريق والإبلاغ عن مشكلة</a>
            <p className="max-w-3xl text-sm leading-7">قناة التواصل للملاحظات التقنية وليست للطوارئ أو الاستشارات الطبية الشخصية؛ راجع الطبيب أو الصيدلي المختص.</p>
          </div>
        </section>
      </main>


    </div>
  );
}
