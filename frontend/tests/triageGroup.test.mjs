import assert from "node:assert/strict";
import test from "node:test";

import { groupedRedFlagAnswers } from "../src/lib/triageGroup.ts";

const ids = ["rf_one", "rf_two", "rf_three"];

test("an explicit none-of-these confirmation records every displayed flag as no", () => {
  assert.deepEqual(groupedRedFlagAnswers(ids, [], "none"), {
    rf_one: "no", rf_two: "no", rf_three: "no",
  });
});

test("a selected flag is not fabricated for other flags", () => {
  assert.deepEqual(groupedRedFlagAnswers(ids, ["rf_two"], "selected"), {
    rf_one: "no", rf_two: "yes", rf_three: "no",
  });
});

test("uncertain answers never become a negative screening result", () => {
  assert.deepEqual(groupedRedFlagAnswers(ids, [], "unknown"), {
    rf_one: "unknown", rf_two: "unknown", rf_three: "unknown",
  });
});

test("uncertainty about other flags preserves a known positive flag", () => {
  assert.deepEqual(groupedRedFlagAnswers(ids, ["rf_two"], "unknown"), {
    rf_one: "unknown", rf_two: "yes", rf_three: "unknown",
  });
});

test("no confirmation, an empty selection, and contradictory confirmations are rejected", () => {
  assert.equal(groupedRedFlagAnswers(ids, [], undefined), null);
  assert.equal(groupedRedFlagAnswers(ids, [], "selected"), null);
  assert.equal(groupedRedFlagAnswers(ids, ["rf_one"], "none"), null);
});

test("missing, duplicate, empty and unrelated question identifiers are rejected", () => {
  assert.equal(groupedRedFlagAnswers([], [], "none"), null);
  assert.equal(groupedRedFlagAnswers(["rf_one"], [], "none"), null);
  assert.equal(groupedRedFlagAnswers(["rf_one", "rf_one"], [], "none"), null);
  assert.equal(groupedRedFlagAnswers(["rf_one", ""], [], "none"), null);
  assert.equal(groupedRedFlagAnswers(ids, ["outside"], "selected"), null);
  assert.equal(groupedRedFlagAnswers(ids, ["rf_one", "rf_one"], "selected"), null);
});

test("building an answer patch does not mutate the question or selection arrays", () => {
  const questions = [...ids];
  const selected = ["rf_two"];
  groupedRedFlagAnswers(questions, selected, "selected");
  assert.deepEqual(questions, ids);
  assert.deepEqual(selected, ["rf_two"]);
});
