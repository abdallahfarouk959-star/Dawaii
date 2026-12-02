const CACHE_KEY = "dawaii-ar-medical-translations-v1";
const MAX_CACHE_ENTRIES = 160;
const MAX_CACHE_LENGTH = 280_000;
const MAX_CHUNK_LENGTH = 1_600;
const REQUEST_TIMEOUT_MS = 8_000;
const inFlightTranslations = new Map<string, Promise<string>>();

interface TranslationCacheEntry {
  source: string;
  translation: string;
  usedAt: number;
}

type TranslationCache = Record<string, TranslationCacheEntry>;

const SECTION_HEADINGS: Array<[RegExp, string]> = [
  [/indications?\s*(?:and|&)\s*(?:clinical\s*)?uses?|clinical\s*uses?|therapeutic\s*uses?/i, "دواعي الاستعمال والاستخدامات السريرية"],
  [/contraindications?|contra\s*indications?/i, "موانع الاستعمال"],
  [/dosage\s*(?:and|&)\s*administration|administration\s*(?:and|&)\s*dosage|directions\s*for\s*use/i, "الجرعة وطريقة الاستخدام"],
  [/side\s*effects?|adverse\s*(?:effects?|reactions?)|undesirable\s*effects?/i, "الآثار الجانبية المحتملة"],
  [/warnings?\s*(?:and|&)\s*precautions?|precautions?/i, "التحذيرات والاحتياطات"],
  [/drug\s*interactions?|interactions?/i, "التفاعلات الدوائية"],
  [/pregnancy\s*(?:and|&)\s*lactation|pregnancy\s*(?:and|&)\s*breastfeeding|lactation/i, "الحمل والرضاعة"],
  [/mechanism\s*of\s*action|pharmacology|clinical\s*pharmacology/i, "آلية العمل والخصائص الدوائية"],
  [/overdos(?:e|age)|toxic(?:ity|ology)/i, "الجرعة الزائدة"],
  [/storage|how\s*supplied|storage\s*conditions?/i, "طريقة الحفظ والتخزين"],
  [/indications?|uses?|clinical\s*information/i, "دواعي الاستعمال والاستخدامات السريرية"],
  [/composition|ingredients?|active\s*ingredients?/i, "المكونات والمواد الفعالة"],
  [/description|overview/i, "وصف الدواء"],
];

const OFFLINE_PHRASES: Array<[RegExp, string]> = [
  [/is indicated for|is indicated in|indicated for/gi, "يُستعمل لعلاج"],
  [/is used to treat|used to treat|treatment of/gi, "يُستخدم لعلاج"],
  [/is used for|used for|use in the treatment of/gi, "يُستخدم في علاج"],
  [/do not use|should not be used|must not be used/gi, "يُمنع استخدامه"],
  [/should be used with caution|use with caution/gi, "يُستخدم بحذر"],
  [/consult (?:a )?(?:doctor|physician|pharmacist)/gi, "استشر الطبيب أو الصيدلي"],
  [/take with food|with food/gi, "يُؤخذ مع الطعام"],
  [/once daily|once a day/gi, "مرة واحدة يوميًا"],
  [/twice daily|twice a day/gi, "مرتين يوميًا"],
  [/three times daily|three times a day/gi, "ثلاث مرات يوميًا"],
  [/by mouth|orally/gi, "عن طريق الفم"],
  [/as directed/gi, "وفقًا للتوجيهات الطبية"],
  [/do not exceed/gi, "لا تتجاوز"],
  [/may experience|may develop/gi, "قد يعاني من"],
  [/can cause|may cause/gi, "قد يسبب"],
  [/is associated with/gi, "يرتبط بـ"],
  [/in patients with/gi, "لدى المرضى المصابين بـ"],
  [/relief of/gi, "تخفيف"],
  [/high blood pressure|hypertension/gi, "ارتفاع ضغط الدم"],
  [/blood pressure/gi, "ضغط الدم"],
  [/diabetes mellitus|diabetes/gi, "داء السكري"],
  [/blood sugar/gi, "سكر الدم"],
  [/high cholesterol|cholesterol/gi, "ارتفاع الكوليسترول"],
  [/heartburn|acid reflux/gi, "حرقة المعدة وارتجاع الحمض"],
  [/indigestion/gi, "عسر الهضم"],
  [/stomach ulcer|gastric ulcer/gi, "قرحة المعدة"],
  [/abdominal pain|stomach pain/gi, "ألم البطن"],
  [/muscle pain/gi, "ألم العضلات"],
  [/joint pain/gi, "ألم المفاصل"],
  [/back pain/gi, "ألم الظهر"],
  [/respiratory infection/gi, "عدوى الجهاز التنفسي"],
  [/bacterial infection/gi, "عدوى بكتيرية"],
  [/viral infection/gi, "عدوى فيروسية"],
  [/fungal infection/gi, "عدوى فطرية"],
  [/infection/gi, "العدوى"],
  [/migraine/gi, "الصداع النصفي"],
  [/arthritis/gi, "التهاب المفاصل"],
  [/asthma/gi, "الربو"],
  [/heart failure/gi, "قصور القلب"],
  [/kidney disease|renal disease/gi, "مرض الكلى"],
  [/liver disease|hepatic disease/gi, "مرض الكبد"],
  [/kidney function/gi, "وظائف الكلى"],
  [/liver function/gi, "وظائف الكبد"],
  [/seizures?|convulsions?/gi, "نوبات تشنجية"],
  [/epilepsy/gi, "الصرع"],
  [/anxiety/gi, "القلق"],
  [/depression/gi, "الاكتئاب"],
  [/hemorrhoids/gi, "البواسير"],
  [/proctitis/gi, "التهاب المستقيم"],
  [/anal fissures|fissures/gi, "الشروخ الشرجية"],
  [/fistulas/gi, "النواسير"],
  [/rectal lesions/gi, "آفات المستقيم"],
  [/inflammation/gi, "الالتهاب"],
  [/analgesic/gi, "مسكن للألم"],
  [/antipyretic/gi, "خافض للحرارة"],
  [/antibiotic/gi, "مضاد حيوي"],
  [/antihistamine/gi, "مضاد للهيستامين"],
  [/anti-inflammatory/gi, "مضاد للالتهاب"],
  [/blood thinner|anticoagulant/gi, "مضاد للتخثر"],
  [/blood clot/gi, "جلطة دموية"],
  [/dehydration/gi, "الجفاف"],
  [/appetite/gi, "الشهية"],
  [/weight gain/gi, "زيادة الوزن"],
  [/weight loss/gi, "نقصان الوزن"],
  [/blurred vision/gi, "تشوش الرؤية"],
  [/chest pain/gi, "ألم الصدر"],
  [/difficulty breathing/gi, "صعوبة التنفس"],
  [/urinary tract infection/gi, "عدوى المسالك البولية"],
  [/headache/gi, "الصداع"],
  [/nausea/gi, "الغثيان"],
  [/vomiting/gi, "القيء"],
  [/diarrhea/gi, "الإسهال"],
  [/constipation/gi, "الإمساك"],
  [/dizziness/gi, "الدوخة"],
  [/drowsiness/gi, "النعاس"],
  [/rash/gi, "الطفح الجلدي"],
  [/allergic reaction/gi, "تفاعل تحسسي"],
  [/shortness of breath/gi, "ضيق التنفس"],
  [/swelling/gi, "التورم"],
  [/pregnancy/gi, "الحمل"],
  [/breastfeeding|lactation/gi, "الرضاعة الطبيعية"],
  [/side effects?|adverse reactions?/gi, "الآثار الجانبية"],
  [/contraindications?/gi, "موانع الاستعمال"],
  [/warnings?|precautions?/gi, "التحذيرات والاحتياطات"],
  [/drug interactions?/gi, "التفاعلات الدوائية"],
  [/dosage|dose/gi, "الجرعة"],
  [/administration/gi, "طريقة الاستخدام"],
  [/storage/gi, "التخزين"],
  [/mechanism of action/gi, "آلية العمل"],
  [/pharmacology/gi, "الخصائص الدوائية"],
  [/overdose/gi, "الجرعة الزائدة"],
  [/indications?|clinical uses?/gi, "دواعي الاستعمال والاستخدامات السريرية"],
  [/adults/gi, "البالغون"],
  [/children/gi, "الأطفال"],
  [/patient/gi, "المريض"],
  [/medicine|medication|drug/gi, "الدواء"],
  [/may cause/gi, "قد يسبب"],
  [/common/gi, "شائع"],
  [/rare/gi, "نادر"],
  [/severe/gi, "شديد"],
  [/mild/gi, "خفيف"],
];

const TERMINOLOGY: Array<[RegExp, string]> = [
  [/\bhemorrhoids\b/gi, "البواسير"],
  [/\bproctitis\b/gi, "التهاب المستقيم"],
  [/\b(?:anal )?fissures\b/gi, "الشروخ الشرجية"],
  [/\bfistulas\b/gi, "النواسير"],
  [/\brectal lesions\b/gi, "آفات المستقيم"],
  [/\binflammation\b/gi, "الالتهاب"],
  [/\bhypertension\b/gi, "ارتفاع ضغط الدم"],
  [/\bdiabetes mellitus\b/gi, "داء السكري"],
  [/\banalgesic\b/gi, "مسكن للألم"],
  [/\bantipyretic\b/gi, "خافض للحرارة"],
];

function normalizeText(text: string): string {
  return text.replace(/[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]/g, "").replace(/\s+/g, " ").trim();
}

function hashText(text: string): string {
  let first = 0x811c9dc5;
  let second = 0x9e3779b9;
  for (let index = 0; index < text.length; index += 1) {
    const code = text.charCodeAt(index);
    first = Math.imul(first ^ code, 0x01000193);
    second = Math.imul(second ^ code, 0x85ebca6b);
  }
  return (first >>> 0).toString(36) + (second >>> 0).toString(36);
}

function storageAvailable(): boolean {
  try {
    return typeof window !== "undefined" && typeof window.localStorage !== "undefined";
  } catch {
    return false;
  }
}

function readCache(): TranslationCache {
  if (!storageAvailable()) return {};
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(CACHE_KEY) ?? "{}");
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed as TranslationCache : {};
  } catch {
    return {};
  }
}

function writeCache(cache: TranslationCache): void {
  if (!storageAvailable()) return;
  try {
    let entries = Object.entries(cache).sort((left, right) => right[1].usedAt - left[1].usedAt).slice(0, MAX_CACHE_ENTRIES);
    let serialized = JSON.stringify(Object.fromEntries(entries));
    while (serialized.length > MAX_CACHE_LENGTH && entries.length > 1) {
      entries = entries.slice(0, -1);
      serialized = JSON.stringify(Object.fromEntries(entries));
    }
    window.localStorage.setItem(CACHE_KEY, serialized);
  } catch {
    return;
  }
}

function cacheIdentity(source: string, preserveTerms: string[]): { key: string; normalized: string } {
  const normalized = normalizeText(source);
  const terms = [...new Set(preserveTerms.map(normalizeText).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const identity = normalized + "\u0000" + terms.join("\u0000");
  return { key: hashText(identity), normalized: identity };
}

export function containsPredominantlyEnglish(text: string): boolean {
  if (!/[A-Za-z]{3,}/.test(text)) return false;
  if (/^[A-Z0-9_\s.-]+$/.test(text.trim())) return false;
  const englishLetters = (text.match(/[A-Za-z]/g) ?? []).length;
  const arabicLetters = (text.match(/[\u0600-\u06ff]/g) ?? []).length;
  const totalLetters = englishLetters + arabicLetters;
  return totalLetters > 0 && arabicLetters / totalLetters < 0.35;
}

function normalizeHeadings(text: string): string {
  let output = text;
  for (const [pattern, arabic] of SECTION_HEADINGS) {
    const source = pattern.source.replace(/^\^|\$$/g, "");
    const headingPattern = new RegExp("(^|[\\n\\r|;])([\\t ]*)(" + source + ")(?=[\\t ]*(?::|[-–—]|$))", "gim");
    output = output.replace(headingPattern, (_match, prefix: string, whitespace: string) => prefix + whitespace + arabic);
  }
  return output;
}

function splitIntoChunks(text: string): string[] {
  const chunks: string[] = [];
  let remaining = text;
  while (remaining.length > MAX_CHUNK_LENGTH) {
    let splitAt = remaining.lastIndexOf(" ", MAX_CHUNK_LENGTH);
    splitAt = Math.max(splitAt, remaining.lastIndexOf("\n", MAX_CHUNK_LENGTH));
    if (splitAt < MAX_CHUNK_LENGTH * 0.55) splitAt = MAX_CHUNK_LENGTH;
    chunks.push(remaining.slice(0, splitAt));
    remaining = remaining.slice(splitAt).trimStart();
  }
  if (remaining) chunks.push(remaining);
  return chunks;
}

function protectTerms(text: string, terms: string[]): { text: string; restore: (value: string) => string } {
  const uniqueTerms = [...new Set(terms.map((term) => term.trim()).filter((term) => term.length > 1))]
    .sort((left, right) => right.length - left.length);
  const replacements: Array<[string, string]> = [];
  let protectedText = text;
  uniqueTerms.forEach((term, index) => {
    const token = "ZXQZXQ" + index + "ZXQZXQ";
    const escaped = term.replace(/[-/\\^$*+?.()|[\]{}]/g, "\\$&");
    const matcher = new RegExp(escaped, "gi");
    if (matcher.test(protectedText)) {
      matcher.lastIndex = 0;
      protectedText = protectedText.replace(matcher, token);
      replacements.push([token, term]);
    }
  });
  return {
    text: protectedText,
    restore(value) {
      return replacements.reduce((result, [token, term]) => result.replace(new RegExp(token, "gi"), term), value);
    },
  };
}

function applyTerminology(text: string): string {
  return TERMINOLOGY.reduce((value, [pattern, replacement]) => value.replace(pattern, replacement), text);
}

function offlineTranslation(text: string): string {
  const headed = normalizeHeadings(text);
  const translated = OFFLINE_PHRASES.reduce((value, [pattern, replacement]) => value.replace(pattern, replacement), headed);
  return translated.split(/(?<=\n)/).map((line) => {
    if (!containsPredominantlyEnglish(line)) return line;
    if (!line.trim()) return line;
    const protectedTerms = line.match(/ZXQZXQ\d+ZXQZXQ/g)?.join(" ") ?? "";
    return "تعذرت ترجمة بعض التفاصيل الطبية. راجع الطبيب أو الصيدلي للحصول على شرح دقيق. " + protectedTerms + "\n";
  }).join("").trim();
}

function extractGoogleTranslation(value: unknown): string | null {
  if (!Array.isArray(value) || !Array.isArray(value[0])) return null;
  const translated = value[0]
    .filter((segment): segment is unknown[] => Array.isArray(segment))
    .map((segment) => typeof segment[0] === "string" ? segment[0] : "")
    .join("");
  return translated.trim() || null;
}

function decodeTranslationEntities(text: string): string {
  return text
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, "\"")
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">");
}

async function fetchWithTimeout(url: string, parentSignal?: AbortSignal): Promise<Response> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const abortParent = () => controller.abort();
  parentSignal?.addEventListener("abort", abortParent, { once: true });
  try {
    return await fetch(url, { signal: controller.signal });
  } finally {
    window.clearTimeout(timeoutId);
    parentSignal?.removeEventListener("abort", abortParent);
  }
}

async function translateWithGoogle(text: string, signal?: AbortSignal): Promise<string | null> {
  const params = new URLSearchParams({ client: "gtx", sl: "en", tl: "ar", dt: "t", q: text });
  const response = await fetchWithTimeout("https://translate.googleapis.com/translate_a/single?" + params, signal);
  if (!response.ok) return null;
  return extractGoogleTranslation(await response.json());
}

async function translateWithMyMemory(text: string, signal?: AbortSignal): Promise<string | null> {
  const params = new URLSearchParams({ q: text, langpair: "en|ar" });
  const response = await fetchWithTimeout("https://api.mymemory.translated.net/get?" + params, signal);
  if (!response.ok) return null;
  const payload: unknown = await response.json();
  if (!payload || typeof payload !== "object") return null;
  const translated = (payload as { responseData?: { translatedText?: unknown } }).responseData?.translatedText;
  return typeof translated === "string" && translated.trim() ? decodeTranslationEntities(translated) : null;
}

async function translateChunk(text: string, signal?: AbortSignal): Promise<string | null> {
  try {
    const translation = await translateWithGoogle(text, signal);
    if (translation) return translation;
  } catch {
    signal?.throwIfAborted();
  }
  try {
    return await translateWithMyMemory(text, signal);
  } catch {
    signal?.throwIfAborted();
    return null;
  }
}

function waitWithAbort(promise: Promise<string>, signal?: AbortSignal): Promise<string> {
  if (!signal) return promise;
  if (signal.aborted) return Promise.reject(new DOMException("Translation canceled", "AbortError"));
  return new Promise((resolve, reject) => {
    const cleanup = () => signal.removeEventListener("abort", abort);
    const abort = () => {
      cleanup();
      reject(new DOMException("Translation canceled", "AbortError"));
    };
    signal.addEventListener("abort", abort, { once: true });
    promise.then(
      (value) => {
        cleanup();
        resolve(value);
      },
      (error: unknown) => {
        cleanup();
        reject(error);
      },
    );
  });
}

export function getCachedMedicalTranslation(text: string, preserveTerms: string[] = []): string | null {
  if (!text.trim() || !containsPredominantlyEnglish(text)) return text;
  const identity = cacheIdentity(text, preserveTerms);
  const cache = readCache();
  const entry = cache[identity.key];
  if (!entry || entry.source !== identity.normalized) return null;
  entry.usedAt = Date.now();
  writeCache(cache);
  return entry.translation;
}

export async function translateMedicalText(
  text: string,
  options: { signal?: AbortSignal; preserveTerms?: string[] } = {},
): Promise<string> {
  const source = text.trim();
  if (!source || !containsPredominantlyEnglish(source)) return source;
  const preserveTerms = options.preserveTerms ?? [];
  const identity = cacheIdentity(source, preserveTerms);
  const cache = readCache();
  const cached = cache[identity.key];
  if (cached && cached.source === identity.normalized) {
    cached.usedAt = Date.now();
    writeCache(cache);
    return waitWithAbort(Promise.resolve(cached.translation), options.signal);
  }
  const existing = inFlightTranslations.get(identity.key);
  if (existing) return waitWithAbort(existing, options.signal);
  const task = (async () => {
    const protectedContent = protectTerms(normalizeHeadings(source), preserveTerms);
    const chunks = splitIntoChunks(protectedContent.text);
    const translatedChunks: string[] = [];
    let succeeded = true;
    for (const chunk of chunks) {
      const translated = await translateChunk(chunk);
      if (!translated) {
        succeeded = false;
        break;
      }
      translatedChunks.push(translated);
    }
    let result = succeeded ? translatedChunks.join("") : offlineTranslation(protectedContent.text);
    result = protectedContent.restore(applyTerminology(result)).replace(/ZXQZXQ\d+ZXQZXQ/g, "");
    if (containsPredominantlyEnglish(result)) {
      result = protectedContent.restore(applyTerminology(offlineTranslation(result)));
    }
    result = result.trim() || "تعذرت ترجمة المعلومات الطبية. راجع الطبيب أو الصيدلي للحصول على شرح دقيق.";
    if (!result.includes("تعذرت ترجمة بعض التفاصيل الطبية")) {
      const nextCache = readCache();
      nextCache[identity.key] = { source: identity.normalized, translation: result, usedAt: Date.now() };
      writeCache(nextCache);
    }
    return result;
  })();
  inFlightTranslations.set(identity.key, task);
  try {
    return await waitWithAbort(task, options.signal);
  } finally {
    if (inFlightTranslations.get(identity.key) === task) inFlightTranslations.delete(identity.key);
  }
}
