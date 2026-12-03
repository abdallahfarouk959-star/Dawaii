const OUT_OF_SCOPE_REPLY = "أنا مساعد دوائي المتخصص في بيانات الأدوية والأسعار والمثائل المسجلة في مصر فقط، ومش بقدر أساعد في مواضيع عامة خارج النطاق ده. اكتب اسم الدواء أو المادة الفعالة اللي بتدور عليها.";

function normalize(message: string): string {
  return message.normalize("NFKC").toLowerCase()
    .replace(/[\u064b-\u065f\u0670\u0640]/gu, "")
    .replace(/[أإآٱ]/gu, "ا")
    .replace(/\s+/gu, " ").trim();
}

const NON_MEDICAL_WORDS = [
  "النت", "انترنت", "واي فاي", "الطقس", "الجو", "كورة", "ماتش", "برمجة", "كود", "نكتة", "اغنية", "فيلم",
  "ازيك", "عامل ايه", "صباح الخير", "مساء الخير", "السلام عليكم", "اهلا", "هاي",
  "hello", "hi", "weather", "code", "joke", "wifi", "internet",
];
const MEDICAL_TERMS = [
  "سعر", "بكام", "كام", "بديل", "بدائل", "مثيل", "مثائل", "دواء", "دوا", "علاج", "قرص", "اقراص", "شراب",
  "كبسول", "كريم", "مرهم", "حقن", "نقط", "مادة فعالة", "باركود", "روشتة", "صيدلية", "وجع", "الم", "صداع",
  "كحة", "سخونية", "ضغط", "سكر", "نهجان",
  // Keep greetings mixed with other obvious symptoms on the medical API path.
  "حساسية", "حامل", "رضاعة", "برضع", "صدر", "تنفس", "نزيف", "دوخة", "قيء", "اسهال", "امساك", "مغص",
  "حموضة", "طفل", "خفقان", "حرارة", "ادوية",
];
// Word boundaries keep "hi" and "code" from matching medicine names such as
// HiNova and codeine. Arabic medical substrings also cover common word prefixes.
const nonMedicalPattern = new RegExp(
  `(?:^|[^\\p{L}\\p{N}_])(?:${NON_MEDICAL_WORDS.join("|")})(?=$|[^\\p{L}\\p{N}_])`, "u",
);
const medicalUnitPattern = /(?:^|[^\p{L}_])(?:mg|ml)(?=$|[^\p{L}_])/u;
const englishMedicalPattern = /\b(?:medicine|medication|drug|price|dose|headache|pain|cough|fever|allerg(?:y|ies)|diabetes|pharmacy|prescription|ingredient|tablet|capsule|cream|ointment|injection|drops)\b/u;

export function getOutOfScopeReply(message: string): string | null {
  const normalized = normalize(message);
  if (MEDICAL_TERMS.some((term) => normalized.includes(term)) ||
      medicalUnitPattern.test(normalized) || englishMedicalPattern.test(normalized)) return null;
  return nonMedicalPattern.test(normalized) ? OUT_OF_SCOPE_REPLY : null;
}
