import assert from "node:assert/strict";
import test from "node:test";

import { getOutOfScopeReply } from "../src/lib/outOfScope.ts";

const reply = "أنا مساعد دوائي المتخصص في بيانات الأدوية والأسعار والمثائل المسجلة في مصر فقط، ومش بقدر أساعد في مواضيع عامة خارج النطاق ده. اكتب اسم الدواء أو المادة الفعالة اللي بتدور عليها.";

test("obvious chit-chat and non-medical words get the exact local reply", () => {
  for (const message of [
    "النت", "انترنت", "واي فاي", "الطقس", "الجو", "كورة", "ماتش", "برمجة", "كود", "نكتة", "اغنية", "فيلم",
    "ازيك", "عامل ايه", "صباح الخير", "مساء الخير", "السلام عليكم", "اهلا", "هاي",
    "hello", "hi", "weather", "code", "joke", "wifi", "internet",
    "أهلاً!", "إزيك؟", "HELLO!", "  tell me a joke  ",
  ]) assert.equal(getOutOfScopeReply(message), reply, message);
});

test("every requested medical term takes priority over a greeting", () => {
  for (const term of [
    "سعر", "بكام", "كام", "بديل", "بدائل", "مثيل", "مثائل", "دواء", "دوا", "علاج", "قرص", "اقراص", "شراب",
    "كبسول", "كريم", "مرهم", "حقن", "نقط", "مادة فعالة", "باركود", "روشتة", "صيدلية", "وجع", "ألم", "الم",
    "صداع", "كحة", "سخونية", "ضغط", "سكر", "نهجان", "mg", "ml",
  ]) assert.equal(getOutOfScopeReply(`hello ${term}`), null, term);
});

test("unknown medicines and ordinary drug queries are left to the backend", () => {
  for (const message of [
    "XyzNova 500", "XyzNova", "Panadol", "codeine", "HiNova 500", "which medicine",
    "سعر XyzNova 500", "بديل باراسيتامول 500", "عندي صداع", "الاعراض الجانبية", "تأكيد الإجابات",
    "hi, is this 500mg?", "hello 20ML", "hello I have chest pain", "السلام عليكم عندي حساسية",
    "السلام عليكم عندي ألم في الصدر", "ازيك سعر الدواء كام؟",
  ]) assert.equal(getOutOfScopeReply(message), null, message);
});

test("unmatched messages do not get classified as out of scope", () => {
  for (const message of ["", "؟", "1234567890123", "نعم", "لا", "مش متأكد", "unknown product name"])
    assert.equal(getOutOfScopeReply(message), null, message);
  assert.equal(getOutOfScopeReply("help me code HTML"), reply);
});
