export type ScreeningGroupMode = "none" | "selected" | "unknown";

export function groupedRedFlagAnswers(
  questionIds: string[],
  selectedYes: string[],
  mode: ScreeningGroupMode,
): Record<string, "yes" | "no" | "unknown"> | null {
  if (
    questionIds.length < 2 ||
    new Set(questionIds).size !== questionIds.length ||
    questionIds.some((id) => !id) ||
    new Set(selectedYes).size !== selectedYes.length ||
    selectedYes.some((id) => !questionIds.includes(id)) ||
    !["none", "selected", "unknown"].includes(mode) ||
    (mode === "none" && selectedYes.length > 0) ||
    (mode === "selected" && selectedYes.length === 0)
  ) return null;

  // A selected sign remains positive even if the person is unsure of others.
  // Unchecked signs become negative only after an explicit confirmation.
  return Object.fromEntries(questionIds.map((id) => [
    id,
    selectedYes.includes(id) ? "yes" : mode === "unknown" ? "unknown" : "no",
  ]));
}
