const OUT_OF_SCOPE_REPLY = "Ø£Ù†Ø§ Ù…Ø³Ø§Ø¹Ø¯ Ø¯ÙˆØ§Ø¦ÙŠ Ø§Ù„Ù…ØªØ®ØµØµ ÙÙŠ Ø¨ÙŠØ§Ù†Ø§Øª Ø§Ù„Ø£Ø¯ÙˆÙŠØ© ÙˆØ§Ù„Ø£Ø³Ø¹Ø§Ø± ÙˆØ§Ù„Ù…Ø«Ø§Ø¦Ù„ Ø§Ù„Ù…Ø³Ø¬Ù„Ø© ÙÙŠ Ù…ØµØ± ÙÙ‚Ø·ØŒ ÙˆÙ…Ø´ Ø¨Ù‚Ø¯Ø± Ø£Ø³Ø§Ø¹Ø¯ ÙÙŠ Ù…ÙˆØ§Ø¶ÙŠØ¹ Ø¹Ø§Ù…Ø© Ø®Ø§Ø±Ø¬ Ø§Ù„Ù†Ø·Ø§Ù‚ Ø¯Ù‡. Ø§ÙƒØªØ¨ Ø§Ø³Ù… Ø§Ù„Ø¯ÙˆØ§Ø¡ Ø£Ùˆ Ø§Ù„Ù…Ø§Ø¯Ø© Ø§Ù„ÙØ¹Ø§Ù„Ø© Ø§Ù„Ù„ÙŠ Ø¨ØªØ¯ÙˆØ± Ø¹Ù„ÙŠÙ‡Ø§.";

function normalize(message: string): string {
  return message.normalize("NFKC").toLowerCase()
    .replace(/[\u064b-\u065f\u0670\u0640]/gu, "")
    .replace(/[Ø£Ø¥Ø¢Ù±]/gu, "Ø§")
    .replace(/\s+/gu, " ").trim();
}

const NON_MEDICAL_WORDS = [
  "Ø§Ù„Ù†Øª", "Ø§Ù†ØªØ±Ù†Øª", "ÙˆØ§ÙŠ ÙØ§ÙŠ", "Ø§Ù„Ø·Ù‚Ø³", "Ø§Ù„Ø¬Ùˆ", "ÙƒÙˆØ±Ø©", "Ù…Ø§ØªØ´", "Ø¨Ø±Ù…Ø¬Ø©", "ÙƒÙˆØ¯", "Ù†ÙƒØªØ©", "Ø§ØºÙ†ÙŠØ©", "ÙÙŠÙ„Ù…",
  "Ø§Ø²ÙŠÙƒ", "Ø¹Ø§Ù…Ù„ Ø§ÙŠÙ‡", "ØµØ¨Ø§Ø­ Ø§Ù„Ø®ÙŠØ±", "Ù…Ø³Ø§Ø¡ Ø§Ù„Ø®ÙŠØ±", "Ø§Ù„Ø³Ù„Ø§Ù… Ø¹Ù„ÙŠÙƒÙ…", "Ø§Ù‡Ù„Ø§", "Ù‡Ø§ÙŠ",
  "hello", "hi", "weather", "code", "joke", "wifi", "internet",
];
const MEDICAL_TERMS = [
  "Ø³Ø¹Ø±", "Ø¨ÙƒØ§Ù…", "ÙƒØ§Ù…", "Ø¨Ø¯ÙŠÙ„", "Ø¨Ø¯Ø§Ø¦Ù„", "Ù…Ø«ÙŠÙ„", "Ù…Ø«Ø§Ø¦Ù„", "Ø¯ÙˆØ§Ø¡", "Ø¯ÙˆØ§", "Ø¹Ù„Ø§Ø¬", "Ù‚Ø±Øµ", "Ø§Ù‚Ø±Ø§Øµ", "Ø´Ø±Ø§Ø¨",
  "ÙƒØ¨Ø³ÙˆÙ„", "ÙƒØ±ÙŠÙ…", "Ù…Ø±Ù‡Ù…", "Ø­Ù‚Ù†", "Ù†Ù‚Ø·", "Ù…Ø§Ø¯Ø© ÙØ¹Ø§Ù„Ø©", "Ø¨Ø§Ø±ÙƒÙˆØ¯", "Ø±ÙˆØ´ØªØ©", "ØµÙŠØ¯Ù„ÙŠØ©", "ÙˆØ¬Ø¹", "Ø§Ù„Ù…", "ØµØ¯Ø§Ø¹",
  "ÙƒØ­Ø©", "Ø³Ø®ÙˆÙ†ÙŠØ©", "Ø¶ØºØ·", "Ø³ÙƒØ±", "Ù†Ù‡Ø¬Ø§Ù†",
  // Keep greetings mixed with other obvious symptoms on the medical API path.
  "Ø­Ø³Ø§Ø³ÙŠØ©", "Ø­Ø§Ù…Ù„", "Ø±Ø¶Ø§Ø¹Ø©", "Ø¨Ø±Ø¶Ø¹", "ØµØ¯Ø±", "ØªÙ†ÙØ³", "Ù†Ø²ÙŠÙ", "Ø¯ÙˆØ®Ø©", "Ù‚ÙŠØ¡", "Ø§Ø³Ù‡Ø§Ù„", "Ø§Ù…Ø³Ø§Ùƒ", "Ù…ØºØµ",
  "Ø­Ù…ÙˆØ¶Ø©", "Ø·ÙÙ„", "Ø®ÙÙ‚Ø§Ù†", "Ø­Ø±Ø§Ø±Ø©", "Ø§Ø¯ÙˆÙŠØ©",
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

