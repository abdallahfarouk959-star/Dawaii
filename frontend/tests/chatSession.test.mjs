import assert from "node:assert/strict";
import test from "node:test";

import {
  chatRequest,
  chatSessionAfterResponse,
  emptyChatSession,
} from "../src/lib/chatSession.ts";

function response(overrides = {}) {
  return {
    intent: "SYMPTOM_GUIDE", answer: null, drug_ids: [], refused: false,
    refusal_reason: null, next_question: null, state: null, sources: [],
    disclaimer: { message_ar: "", message_en: "" }, ...overrides,
  };
}

test("four messages in one session retire finished triage before drug info and a new symptom", async () => {
  const completed = { symptom_id: "headache", answers: { adult: "yes", red_flag: "no" } };
  const pending = { symptom_id: "headache", answers: { adult: "yes" } };
  const replies = [
    response({ next_question: { id: "red_flag" }, state: pending }),
    response({ answer: "panadol advance", drug_ids: [101, 102], state: completed }),
    response({ intent: "DRUG_INFO", answer: "ibuprofen: reviewed side effects" }),
    response({ next_question: { id: "reflux_flag" }, state: { symptom_id: "reflux", answers: {} } }),
  ];
  const sent = [];
  let session = emptyChatSession();
  let state = null;
  async function send(message, suppliedState = state) {
    const payload = chatRequest(message, suppliedState, session, null);
    sent.push(payload);
    const reply = await Promise.resolve(replies.shift());
    ({ session, state } = chatSessionAfterResponse(reply, session));
    return reply;
  }

  await send("أنا عايز مسكن مصدع");
  assert.deepEqual(state, pending);
  const outcome = await send("قرأت القائمة ولا توجد أي من هذه العلامات", completed);
  assert.deepEqual(outcome.drug_ids, [101, 102]);
  assert.equal(state, null);
  assert.deepEqual(session.recommendedDrugIds, [101, 102]);
  // Even an old UI callback still holding terminal state cannot resend it.
  const info = await send("الأعراض الجانبية لـ ibuprofen", completed);
  assert.equal(info.intent, "DRUG_INFO");
  assert.match(info.answer, /ibuprofen/);
  await send("طب وعندي حموضة دلوقتي");

  assert.equal(sent.length, 4);
  assert.equal(sent[0].state, null);
  assert.deepEqual(sent[1].state, completed);
  for (const payload of sent.slice(2)) {
    assert.equal(payload.state, null);
    assert.deepEqual(payload.recommended_drug_ids, [101, 102]);
  }
  assert.deepEqual(state, { symptom_id: "reflux", answers: {} });
  assert.deepEqual(session.recommendedDrugIds, []);
});

test("ambiguous follow-ups keep only recommendation identities through clarification", () => {
  const completed = response({ drug_ids: [101, 102], state: { symptom_id: "headache", answers: { adult: "yes" } } });
  let { session, state } = chatSessionAfterResponse(completed, emptyChatSession());
  const first = chatRequest("طيب إيه هي الأعراض الجانبية بتاعته؟", state, session, null);
  assert.deepEqual(first, {
    message: "طيب إيه هي الأعراض الجانبية بتاعته؟", state: null, recommended_drug_ids: [101, 102],
  });
  ({ session, state } = chatSessionAfterResponse(response({ intent: "SEARCH", answer: "حدد الدواء" }), session));
  assert.deepEqual(chatRequest("panadol advance", state, session, null).recommended_drug_ids, [101, 102]);
});

test("a new chat resets recommendation context and copies the confirmed profile separately", () => {
  const profile = { adult_confirmed: "yes", allergies: "no", chronic_conditions: "no", regular_medicines: "no" };
  const session = emptyChatSession();
  const payload = chatRequest("عندي صداع", { symptom_id: "old", answers: {} }, session, profile);
  assert.equal(payload.state, null);
  assert.equal(payload.recommended_drug_ids, undefined);
  assert.deepEqual(payload.health_profile, profile);
  assert.notEqual(payload.health_profile, profile);
  assert.notEqual(emptyChatSession().recommendedDrugIds, session.recommendedDrugIds);
});

test("an explicit named drug becomes the pronoun context after clarification", () => {
  const named = response({ intent: "DRUG_INFO", answer: "ibuprofen", drug_ids: [77] });
  const { session, state } = chatSessionAfterResponse(named, emptyChatSession());
  assert.deepEqual(
    chatRequest("الأضرار الجانبية بتاعته", state, session, null).last_mentioned_drug_ids,
    [77],
  );
});
