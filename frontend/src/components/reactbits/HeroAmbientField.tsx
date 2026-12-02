import type { ReactNode } from "react";
import "./HeroAmbientField.css";

type MedicineKind = "capsule" | "round" | "oval" | "dropper" | "syrup" | "blister" | "cross" | "mortar";
type MedicinePlacement = {
  kind: MedicineKind;
  position: string;
  tier: "outer" | "center";
  visibleFrom: "mobile" | "tablet" | "desktop";
};

const illustrations: Record<MedicineKind, ReactNode> = {
  capsule: (
    <>
      <path d="M32 20H19a12 12 0 0 0 0 24h13Z" fill="var(--color-pine)" stroke="none" />
      <path d="M32 20h13a12 12 0 0 1 0 24H32Z" fill="var(--color-forest)" stroke="none" />
      <rect x="7" y="20" width="50" height="24" rx="12" />
      <path d="M32 20v24M14 30a6 6 0 0 1 6-5" />
    </>
  ),
  round: (
    <>
      <circle cx="32" cy="32" r="24" fill="var(--color-forest)" />
      <rect x="30" y="14" width="4" height="36" rx="2" fill="var(--color-pine)" stroke="none" />
      <path d="M32 12v40M17 21a18 18 0 0 1 9-6" />
    </>
  ),
  oval: (
    <>
      <rect x="6" y="18" width="52" height="28" rx="14" fill="var(--color-forest)" />
      <rect x="30" y="22" width="4" height="20" rx="2" fill="var(--color-pine)" stroke="none" />
      <path d="M32 21v22M12 30a8 8 0 0 1 8-6" />
    </>
  ),
  dropper: (
    <>
      <path d="M26 15v-5a6 6 0 0 1 12 0v5" fill="var(--color-forest)" />
      <rect x="23" y="15" width="18" height="8" rx="2" />
      <path d="M25 23v6l-7 7v18a4 4 0 0 0 4 4h20a4 4 0 0 0 4-4V36l-7-7v-6" />
      <rect x="22" y="38" width="20" height="15" rx="2" fill="var(--color-forest)" />
      <path d="M32 42v7M28.5 45.5h7" />
    </>
  ),
  syrup: (
    <>
      <rect x="23" y="6" width="18" height="9" rx="2" fill="var(--color-pine)" />
      <path d="M26 15v9l-9 9v21a4 4 0 0 0 4 4h22a4 4 0 0 0 4-4V33l-9-9v-9M29 10h6" />
      <rect x="22" y="35" width="20" height="16" rx="2" fill="var(--color-forest)" />
      <path d="M27 41h10M27 46h7" />
    </>
  ),
  blister: (
    <>
      <rect x="12" y="5" width="40" height="54" rx="6" fill="var(--color-forest)" />
      <path d="M32 10v44" strokeDasharray="2 4" />
      {[16, 32, 48].map((cy) => (
        <g key={cy} fill="var(--color-forest)">
          <ellipse cx="22" cy={cy} rx="6" ry="7" />
          <ellipse cx="42" cy={cy} rx="6" ry="7" />
        </g>
      ))}
    </>
  ),
  cross: <path d="M24 10h16v14h14v16H40v14H24V40H10V24h14Z" fill="var(--color-forest)" />,
  mortar: (
    <>
      <path d="m37 24 11-15a4 4 0 0 1 6 5L42 29" fill="var(--color-pine)" />
      <path d="M10 29h44c-2 16-9 24-22 24S12 45 10 29Z" fill="var(--color-forest)" />
      <path d="M8 29h48M20 57h24M18 36c2 6 5 9 10 11" />
    </>
  ),
};

const field: ReadonlyArray<MedicinePlacement> = [
  { kind: "capsule", position: "capsule-top-left", tier: "outer", visibleFrom: "mobile" },
  { kind: "blister", position: "blister-top-center", tier: "outer", visibleFrom: "mobile" },
  { kind: "dropper", position: "dropper-top-right", tier: "outer", visibleFrom: "mobile" },
  { kind: "oval", position: "oval-bottom-left", tier: "outer", visibleFrom: "mobile" },
  { kind: "cross", position: "cross-bottom-center", tier: "outer", visibleFrom: "mobile" },
  { kind: "round", position: "round-bottom-right", tier: "outer", visibleFrom: "mobile" },
  { kind: "syrup", position: "syrup-top-inner", tier: "outer", visibleFrom: "tablet" },
  { kind: "mortar", position: "mortar-bottom-inner", tier: "outer", visibleFrom: "tablet" },
  { kind: "capsule", position: "capsule-left-upper", tier: "outer", visibleFrom: "tablet" },
  { kind: "blister", position: "blister-right-upper", tier: "outer", visibleFrom: "tablet" },
  { kind: "syrup", position: "syrup-left-middle", tier: "outer", visibleFrom: "desktop" },
  { kind: "oval", position: "oval-left-lower", tier: "outer", visibleFrom: "desktop" },
  { kind: "cross", position: "cross-right-middle", tier: "outer", visibleFrom: "desktop" },
  { kind: "capsule", position: "capsule-right-lower", tier: "outer", visibleFrom: "desktop" },
  { kind: "round", position: "round-top-inner", tier: "outer", visibleFrom: "desktop" },
  { kind: "dropper", position: "dropper-bottom-inner", tier: "outer", visibleFrom: "desktop" },
  { kind: "capsule", position: "capsule-center-high", tier: "center", visibleFrom: "mobile" },
  { kind: "round", position: "round-center-left", tier: "center", visibleFrom: "mobile" },
  { kind: "oval", position: "oval-center-right", tier: "center", visibleFrom: "mobile" },
  { kind: "cross", position: "cross-center-low", tier: "center", visibleFrom: "tablet" },
  { kind: "blister", position: "blister-center-headline", tier: "center", visibleFrom: "desktop" },
  { kind: "mortar", position: "mortar-center-copy", tier: "center", visibleFrom: "desktop" },
  { kind: "dropper", position: "dropper-center-inner", tier: "center", visibleFrom: "desktop" },
];

function MedicineShape({ kind, position, tier, visibleFrom }: MedicinePlacement) {
  const isCenter = tier === "center";

  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      fillOpacity={isCenter ? "0.06" : "0.10"}
      stroke={kind === "capsule" || kind === "mortar" ? "var(--color-pine)" : "var(--color-forest)"}
      strokeWidth={isCenter ? "1.75" : "2"}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      data-medicine-shape={kind}
      className={`hero-medicine hero-medicine--${tier} hero-medicine--from-${visibleFrom} hero-medicine--${position}`}
    >
      {illustrations[kind]}
    </svg>
  );
}

export function HeroAmbientField() {
  return (
    <div aria-hidden="true" className="hero-ambient-field pointer-events-none select-none absolute inset-0 z-0 overflow-hidden bg-base">
      <div className="hero-ambient-field__dots" />
      {field.map((shape) => <MedicineShape key={shape.position} {...shape} />)}
    </div>
  );
}
