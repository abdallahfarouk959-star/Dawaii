import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  CalendarPlus,
  HeartHandshake,
  Info,
  Pill,
  Phone,
  RotateCcw,
  Send,
  Sparkles,
  WifiOff,
} from "lucide-react";
import { DrugCard } from "./DrugCard.tsx";
import { ScreeningQuestionGroup } from "./ScreeningQuestionGroup.tsx";
import { MAX_CHAT_MESSAGE_LENGTH, useChat } from "../context/ChatContext.tsx";
import type { HealthProfile } from "../types/api.ts";
import { DawaiiLogo } from "./DawaiiLogo.tsx";
import { TranslatedMedicalText } from "./TranslatedMedicalText.tsx";

const EXAMPLE_PROMPTS = [
  "سعر اوجمنتين 1 جم كام؟",
  "عايز بديل ارخص لبنادول اكسترا",
  "هل في تداخل بين ماريفان وبروفين؟",
  "عندي برد ورشح",
];

const PROFILE_QUESTIONS: { field: keyof HealthProfile; label: string }[] = [
  { field: "adult_confirmed", label: "هل عمرك ثمانية عشر عامًا أو أكثر؟" },
  { field: "allergies", label: "هل لديك حساسية معروفة من دواء أو مكوّن؟" },
  { field: "chronic_conditions", label: "هل لديك أمراض مزمنة؟" },
  { field: "regular_medicines", label: "هل تتناول أدوية بصورة مستمرة؟" },
];

interface ChatPanelProps {
  compact?: boolean;
  onNavigate?: () => void;
}

export function ChatPanel({ compact = false, onNavigate }: ChatPanelProps) {
  const navigate = useNavigate();
  const reducedMotion = useReducedMotion();
  const {
    messages,
    chatState,
    input,
    setInput,
    loading,
    error,
    demoMode,
    submitMessage,
    handleOptionSelect,
    handleScreeningGroup,
    handleNewChat,
    healthProfileDraft,
    confirmedHealthProfile,
    hasSavedHealthProfile,
    healthProfileNotice,
    setHealthProfileField,
    confirmHealthProfile,
    clearHealthProfile,
    activeQuestionMessageId,
    accountContext,
  } = useChat();

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const [saveProfileForLater, setSaveProfileForLater] = useState(false);

  useEffect(() => {
    if (messages.length === 0) setSaveProfileForLater(false);
  }, [messages.length]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      behavior: reducedMotion ? "auto" : "smooth",
    });
  }, [messages, loading, reducedMotion]);

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitMessage(input, chatState);
  };

  const navigateToDrug = (productId: number) => {
    onNavigate?.();
    navigate(`/drugs/${productId}`);
  };

  const trimmedLen = input.trim().length;
  const canSend =
    trimmedLen >= 1 && trimmedLen <= MAX_CHAT_MESSAGE_LENGTH && !loading;

  return (
    <div className="flex h-full min-h-0 min-w-0 flex-col" dir="rtl">
      {demoMode && (
        <div className="mb-3 flex items-center gap-2 rounded-lg border border-forest/40 bg-card px-3 py-2 text-xs font-medium text-pine">
          <WifiOff className="h-3.5 w-3.5 shrink-0 text-forest" aria-hidden="true" />
          <span>المساعد المباشر غير متاح — إرشادات محلية محدودة وليست استشارة طبية.</span>
        </div>
      )}

      <div
        role="log"
        aria-label="رسائل المحادثة"
        aria-live="polite"
        aria-busy={loading}
        data-lenis-prevent
        className={`min-w-0 flex-1 space-y-4 overflow-y-auto [overflow-wrap:anywhere] ${
          compact ? "px-1 py-2" : "py-2"
        }`}
      >
        {accountContext?.authenticated && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-forest/30 bg-card px-4 py-2.5 text-xs text-pine">
            <span className="font-semibold">
              حماية الحساب مفعّلة
              {accountContext.user_name ? ` (${accountContext.user_name})` : ""}
              {accountContext.allergies?.length ? ` • ${accountContext.allergies.length} حساسية` : ""}
              {accountContext.medications?.filter((m) => m.is_active !== false).length
                ? ` • ${accountContext.medications.filter((m) => m.is_active !== false).length} دواء نشط`
                : ""}
            </span>
            <button
              type="button"
              onClick={() => {
                onNavigate?.();
                navigate("/profile");
              }}
              className="font-bold text-forest underline underline-offset-2"
            >
              تعديل الملف
            </button>
          </div>
        )}
        {(!accountContext?.authenticated && (messages.length === 0 || hasSavedHealthProfile || confirmedHealthProfile || healthProfileNotice)) && (
          <section aria-label="الملف الصحي الاختياري" className="rounded-2xl border border-sage bg-card p-4 text-pine">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold">ملف صحي اختياري</h3>
              {confirmedHealthProfile && (
                <span className="text-xs">مؤكد لهذه المحادثة</span>
              )}
            </div>
            {messages.length === 0 ? (
              <>
                <p className="mt-2 text-xs leading-6">
                  {hasSavedHealthProfile
                    ? "يوجد ملف محفوظ على هذا المتصفح. راجع الإجابات وأكدها قبل استخدامه في هذه المحادثة، أو امسحه."
                    : "يمكنك تأكيد إجابات مختصرة لهذه المحادثة، أو إرسال سؤالك دون ملف صحي."}
                  {" "}عند التأكيد تُرسل الإجابات لخادم دوائي مع رسائلك، ولا تُرسل إلى مزوّد صياغة الردود.
                  لا تُحفظ الرسائل أو إجابات الفرز في المتصفح.
                  {" "}هذا الملف للشخص الذي يسأل عن نفسه فقط؛ لو السؤال لشخص آخر ابدأ دون استخدام الملف.
                </p>
                <fieldset disabled={loading} className="mt-3 space-y-3">
                  <legend className="sr-only">الإجابات الصحية الاختيارية</legend>
                  {PROFILE_QUESTIONS.map(({ field, label }) => (
                    <label key={field} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span>{label}</span>
                      <select
                        value={healthProfileDraft[field]}
                        onChange={(event) =>
                          setHealthProfileField(field, event.target.value as HealthProfile[typeof field])
                        }
                        className="rounded-lg border border-sage bg-base px-3 py-2 text-pine"
                      >
                        <option value="unknown">غير معروف / أفضل عدم الإجابة</option>
                        <option value="yes">نعم</option>
                        <option value="no">لا</option>
                      </select>
                    </label>
                  ))}
                  <label className="flex items-start gap-2 text-xs leading-6">
                    <input
                      type="checkbox"
                      checked={saveProfileForLater}
                      onChange={(event) => setSaveProfileForLater(event.target.checked)}
                      className="mt-1.5"
                    />
                    <span>
                      أوافق على حفظ هذه الإجابات على هذا المتصفح لمدة ثلاثين يومًا. سأعيد تأكيدها في كل محادثة،
                      ويمكنني مسحها. لا تختَر الحفظ على جهاز مشترك.
                    </span>
                  </label>
                  <button
                    type="button"
                    onClick={() => confirmHealthProfile(saveProfileForLater)}
                    className="rounded-lg bg-pine px-3 py-2 text-xs font-bold text-base disabled:opacity-50"
                  >
                    تأكيد الملف لهذه المحادثة
                  </button>
                </fieldset>
              </>
            ) : (
              <p className="mt-2 text-xs leading-6">
                {confirmedHealthProfile
                  ? "تُرسل الإجابات المؤكدة مع الرسائل لهذه المحادثة فقط. لتعديلها ابدأ محادثة جديدة."
                  : "الملف المحفوظ غير مستخدم في هذه المحادثة؛ يلزم تأكيده عند بدء محادثة جديدة."}
              </p>
            )}
            {(hasSavedHealthProfile || confirmedHealthProfile) && (
              <button
                type="button"
                onClick={() => {
                  setSaveProfileForLater(false);
                  clearHealthProfile();
                }}
                className="mt-3 text-xs font-bold underline underline-offset-2 disabled:opacity-50"
              >
                مسح الملف المحفوظ وإيقاف استخدامه
              </button>
            )}
            {healthProfileNotice && (
              <p role="status" aria-live="polite" className="mt-2 text-xs leading-6">
                {healthProfileNotice}
              </p>
            )}
          </section>
        )}
        {messages.length === 0 && !loading && (
          <div className="rounded-2xl border border-sage bg-card p-5 sm:p-6">
            <div className="flex items-center gap-2.5 text-pine">
              <DawaiiLogo variant="mark" className="h-9 w-9 shrink-0" />
              <h2 className="text-base font-bold text-pine">ابدأ محادثة جديدة</h2>
            </div>
            <p className="mt-2 text-sm leading-7 text-pine/85">
              اكتب سؤالك بالأسفل (من ١ إلى ٥٠٠ حرف) أو جرّب أحد الأمثلة التالية:
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {EXAMPLE_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => submitMessage(prompt, chatState)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-forest/60 bg-base px-3.5 py-2 text-xs font-bold text-pine transition-colors hover:bg-pine hover:text-base"
                >
                  <Sparkles className="h-3 w-3" aria-hidden="true" />
                  <span>{prompt}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => {
          if (msg.role === "user") {
            return (
              <motion.div
                key={msg.id}
                initial={reducedMotion ? false : { opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: reducedMotion ? 0 : 0.2 }}
                className="flex justify-start"
              >
                <div className="max-w-[85%] rounded-2xl bg-pine px-4 py-3 text-sm leading-7 text-base sm:max-w-[78%]">
                  <p className="whitespace-pre-line" dir="auto">{msg.text}</p>
                </div>
              </motion.div>
            );
          }

          const res = msg.response;
          if (!res) return null;
          const preserveTerms = (msg.drugs ?? []).flatMap((drug) => [drug.name_en, ...drug.active_ingredients]);

          const isEmergency =
            res.intent === "EMERGENCY" ||
            res.refusal_reason === "EMERGENCY" ||
            res.refusal_reason === "RED_FLAG";

          const isCrisis =
            res.intent === "CRISIS" || res.refusal_reason === "CRISIS";

          const isRefusal =
            res.intent === "REFUSE" ||
            (res.refused &&
              !isEmergency &&
              !isCrisis &&
              res.intent !== "SYMPTOM_GUIDE");

          const questionAnswered =
            msg.answeredQuestionId === res.next_question?.id || msg.id !== activeQuestionMessageId;

          return (
            <motion.div
              key={msg.id}
              initial={reducedMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.25 }}
              className="space-y-3"
            >
              {isEmergency && (
                <div
                  role="alert"
                  className="rounded-2xl border-2 border-[var(--error-border)] bg-[var(--error-base)] p-4 sm:p-5 text-[var(--error-text)]"
                >
                  <div className="flex items-start gap-3">
                    <AlertTriangle
                      className="mt-0.5 h-5 w-5 shrink-0 text-[var(--error-border)]"
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-bold text-[var(--error-heading)]">
                        تنبيه طارئ
                      </p>
                      {res.answer !== null && (
                        <p className="mt-2 whitespace-pre-line text-sm font-medium leading-7 text-[var(--error-text)]">
                          <TranslatedMedicalText text={res.answer} preserveTerms={preserveTerms} />
                        </p>
                      )}
                      <a
                        href="tel:123"
                        className="mt-4 inline-flex items-center gap-2 rounded-lg bg-[var(--error-border)] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[var(--error-heading)]"
                      >
                        <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>اتصال بالإسعاف (123)</span>
                      </a>
                    </div>
                  </div>
                </div>
              )}

              {isCrisis && (
                <div
                  role="alert"
                  className="rounded-2xl border-2 border-forest bg-card p-4 sm:p-5 text-pine"
                >
                  <div className="flex items-start gap-3">
                    <HeartHandshake
                      className="mt-0.5 h-5 w-5 shrink-0 text-pine"
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-bold text-pine">
                        نحن هنا لدعمك
                      </p>
                      {res.answer !== null && (
                        <p className="mt-2 whitespace-pre-line text-sm leading-7 text-pine">
                          <TranslatedMedicalText text={res.answer} preserveTerms={preserveTerms} />
                        </p>
                      )}
                      <a
                        href="tel:16328"
                        className="mt-4 inline-flex items-center gap-2 rounded-lg bg-pine px-4 py-2 text-xs font-bold text-base transition-opacity hover:opacity-90"
                      >
                        <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>اتصال بخط الدعم (16328)</span>
                      </a>
                    </div>
                  </div>
                </div>
              )}

              {isRefusal && (
                <div
                  role="status"
                  className="rounded-2xl border border-forest/50 bg-card p-4 sm:p-5 text-pine"
                >
                  <div className="flex items-start gap-3">
                    <Info
                      className="mt-0.5 h-5 w-5 shrink-0 text-pine"
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      {res.answer !== null && (
                        <p className="whitespace-pre-line text-sm leading-7 text-pine">
                          <TranslatedMedicalText text={res.answer} preserveTerms={preserveTerms} />
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {!isEmergency && !isCrisis && !isRefusal && (
                <div className="rounded-2xl border border-sage bg-card p-4 sm:p-5">
                  {(res.question_group?.length ?? 0) > 1 ? (
                    <ScreeningQuestionGroup
                      questions={res.question_group ?? []}
                      disabled={questionAnswered || loading}
                      onConfirm={(selectedYes, mode) => handleScreeningGroup(msg.id, selectedYes, mode)}
                    />
                  ) : res.next_question !== null ? (
                    <div>
                      <p className="text-sm font-bold leading-7 text-pine">
                        {res.next_question.text_ar}
                      </p>
                      <div className="mt-4 flex flex-wrap gap-2">
                        {res.next_question.options.map((opt) => (
                          <button
                            key={opt.value}
                            type="button"
                            disabled={questionAnswered || loading}
                            onClick={() =>
                              handleOptionSelect(
                                msg.id,
                                res.next_question!.id,
                                opt.value,
                                opt.label_ar,
                                res.state,
                              )
                            }
                            className="rounded-lg border border-forest/60 bg-base px-4 py-2 text-xs font-bold text-pine transition-colors hover:bg-pine hover:text-base disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {opt.label_ar}
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div>
                      {res.intent === "SEARCH" &&
                        res.drug_ids.length === 0 &&
                        !res.answer && (
                          <p className="text-sm leading-7 text-pine">ملقيتش</p>
                        )}

                      {res.answer !== null && (
                        <p className="whitespace-pre-line text-sm leading-7 text-pine">
                          <TranslatedMedicalText text={res.answer} preserveTerms={preserveTerms} />
                        </p>
                      )}

                      {res.intent === "ALTERNATIVES" &&
                        res.drug_ids.length > 0 && (
                          <button
                            type="button"
                            onClick={() =>
                              navigateToDrug(res.drug_ids[0]!)
                            }
                            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-pine px-4 py-2 text-xs font-bold text-base transition-opacity hover:opacity-90"
                          >
                            شوف كل البدائل
                          </button>
                        )}
                    </div>
                  )}
                </div>
              )}

              {msg.drugs && msg.drugs.length > 0 && (
                <div className="space-y-3">
                  {res.intent === "SEARCH" && (
                    <p className="text-xs font-bold text-pine">
                      تقصد ...؟
                    </p>
                  )}
                  {msg.drugs.map((drug) => (
                    <DrugCard
                      key={drug.id}
                      product={drug}
                      onClick={() => navigateToDrug(drug.id)}
                    />
                  ))}
                </div>
              )}

              {res.suggested_actions?.length ? (
                <div className="flex flex-wrap gap-2" aria-label="إجراءات مقترحة في الحساب">
                  {res.suggested_actions.map((action) => {
                    const params = new URLSearchParams({
                      chatAction: action.type,
                      drugId: String(action.drug_id),
                      drugName: action.drug_name,
                      ingredients: action.active_ingredients.join(", "),
                    });
                    const isReminder = action.type === "create_reminder";
                    return (
                      <button
                        key={`${action.type}-${action.drug_id}`}
                        type="button"
                        onClick={() => {
                          onNavigate?.();
                          navigate(`/medications?${params.toString()}`);
                        }}
                        className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-forest/50 bg-base px-3 py-2 text-xs font-bold text-pine hover:bg-pine hover:text-base"
                      >
                        {isReminder ? <CalendarPlus className="h-4 w-4" aria-hidden="true" /> : <Pill className="h-4 w-4" aria-hidden="true" />}
                        <span>{isReminder ? "إعداد تذكير" : "إضافة إلى أدويتي"}</span>
                      </button>
                    );
                  })}
                </div>
              ) : null}

              {res.sources?.length > 0 && (
                <div className="rounded-lg border border-sage px-3 py-2 text-xs leading-6 text-pine">
                  <p className="font-bold">مصادر المعلومات</p>
                  <ul className="list-inside list-disc">
                    {res.sources.map((source, index) => (
                      <li key={source.name + source.reviewed_at + index}>
                        {source.name} — المراجع: {source.reviewed_by}؛ تاريخ المراجعة: {source.reviewed_at}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Disclaimer */}
              {res.disclaimer?.message_ar && (
                <p className="px-1 text-xs font-medium leading-6 text-pine/80">
                  {res.disclaimer.message_ar}
                </p>
              )}
            </motion.div>
          );
        })}

        {loading && (
          <div className="flex items-center gap-3 rounded-2xl border border-sage bg-card p-4 text-pine">
            <motion.div
              animate={reducedMotion ? {} : { rotate: 360 }}
              transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
              className="h-4 w-4 rounded-full border-2 border-sage border-t-pine"
            />
            <span className="text-sm font-medium">جارٍ كتابة الرد…</span>
          </div>
        )}

        {error !== null && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-[var(--error-border)] bg-[var(--error-base)] p-4"
          >
            <p className="text-sm font-medium text-[var(--error-text)]">{error}</p>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={handleFormSubmit}
        className="mt-3 shrink-0 border-t border-sage bg-base pt-3"
      >
        <div className="flex items-end gap-2 rounded-2xl border border-forest/50 bg-card p-2 focus-within:border-pine">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                if (canSend) {
                  submitMessage(input, chatState);
                }
              }
            }}
            rows={1}
            maxLength={MAX_CHAT_MESSAGE_LENGTH}
            placeholder="اكتب سؤالك هنا (مثال: سعر كونكور 5)..."
            aria-label="رسالتك إلى دوائي"
            disabled={loading}
            dir="auto"
            className="max-h-28 min-h-[2.5rem] min-w-0 flex-1 resize-none bg-transparent px-2 py-2 text-sm text-pine placeholder:text-pine/60 focus:outline-none disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={!canSend}
            aria-label="إرسال"
            className="inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-xl bg-pine px-4 text-xs font-bold text-base transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            <span>إرسال</span>
          </button>
        </div>
        <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 px-1 text-xs text-pine/80">
          <div className="flex flex-wrap items-center gap-3">
            <span>اضغط مفتاح الإدخال للإرسال</span>
            {compact && messages.length > 0 && (
              <button
                type="button"
                onClick={handleNewChat}
                className="inline-flex items-center gap-1 font-bold text-pine underline-offset-2 hover:underline"
              >
                <RotateCcw className="h-3 w-3" aria-hidden="true" />
                <span>محادثة جديدة</span>
              </button>
            )}
          </div>
          <span className="font-english font-medium tabular-nums" dir="ltr">
            {input.length} / {MAX_CHAT_MESSAGE_LENGTH}
          </span>
        </div>
      </form>
    </div>
  );
}
