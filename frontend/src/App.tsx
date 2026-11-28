import { useEffect, useState } from "react";
import { api, ApiError } from "./lib/api";
import type { SearchItem } from "./types/api";

// Placeholder shell: proves the contract end to end. The real UI is built next.
export default function App() {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<SearchItem[]>([]);
  const [didYouMean, setDidYouMean] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (q.trim().length < 2) {
      setItems([]);
      setDidYouMean(null);
      return;
    }
    const ctrl = new AbortController();
    const t = setTimeout(() => {
      api
        .search(q, ctrl.signal)
        .then((r) => {
          setItems(r.items);
          setDidYouMean(r.did_you_mean);
          setError(null);
        })
        .catch((e) => {
          if ((e as Error).name !== "AbortError") setError(e instanceof ApiError ? e.message : "حصل خطأ");
        });
    }, 250);
    return () => {
      clearTimeout(t);
      ctrl.abort();
    };
  }, [q]);

  return (
    <main className="mx-auto max-w-2xl p-4">
      <h1 className="mb-4 text-2xl font-bold">دواء</h1>
      <input
        className="w-full rounded border p-3"
        placeholder="اكتب اسم الدوا بالعربي أو الإنجليزي"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        aria-label="بحث عن دواء"
      />
      {didYouMean && <p className="mt-2 text-sm">تقصد: {didYouMean}؟</p>}
      {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
      <ul className="mt-4 space-y-2">
        {items.map((d) => (
          <li key={d.id} className="rounded border p-3">
            <div className="font-medium">{d.name_en}</div>
            <div className="text-sm">
              {d.price_egp === null ? "السعر غير متاح" : `${d.price_egp} جنيه`}
              {d.price_stale && d.price_egp !== null ? " (سعر قديم)" : ""}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-8 text-xs">المعلومات للإرشاد فقط. استشر الصيدلي أو الدكتور، وتأكد من السعر في الصيدلية.</p>
    </main>
  );
}
