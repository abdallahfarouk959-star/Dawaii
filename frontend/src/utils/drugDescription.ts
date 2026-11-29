/** Clean source formatting without changing the medical content. */
export function usageBullets(usage: string | null): string[] {
  return (usage ?? "")
    .split("|")
    .map((part) => part
      .replace(/[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]/g, "")
      .replace(/^\s*(?:(?:[•●▪◦‣*–—-]+|[0-9٠-٩۰-۹]+(?:\s+[0-9٠-٩۰-۹]+)*\s*(?:[-)ـ:]|\.(?![0-9٠-٩۰-۹])))\s*)+/, "")
      .trim())
    .filter(Boolean);
}
