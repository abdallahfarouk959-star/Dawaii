import { isRxScannerEnabled } from "../utils/rxScanner.ts";

export function RxComingSoonBadge() {
  if (isRxScannerEnabled) return null;

  return (
    <span className="inline-flex shrink-0 items-center whitespace-nowrap rounded-md bg-pine/[0.12] px-1.5 py-0.5 text-[10px] font-bold leading-none text-pine [.dark_&]:bg-[rgb(52_211_153/0.15)] [.dark_&]:text-[#6ee7b7]">
      قريباً
    </span>
  );
}
