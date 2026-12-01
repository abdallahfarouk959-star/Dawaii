import React from "react";

type DawaiiLogoProps = {
  variant?: "lockup" | "mark";
  className?: string;
  decorative?: boolean;
};

export function DawaiiLogo({ variant = "lockup", className, decorative = false }: DawaiiLogoProps) {
  const titleId = React.useId();
  const tailMaskId = React.useId().replaceAll(":", "");
  const isMark = variant === "mark";
  const ink = "var(--logo-ink, #2F4D3C)";
  const sage = "var(--logo-sage, #8CA893)";
  const eye = "var(--logo-eye, var(--color-base, #f6f7f6))";

  return (
    <svg
      className={["dawaii-logo", className].filter(Boolean).join(" ")}
      viewBox={isMark ? "900 190 380 500" : "120 140 1160 600"}
      role={decorative ? undefined : "img"}
      aria-labelledby={decorative ? undefined : titleId}
      aria-hidden={decorative ? true : undefined}
      xmlns="http://www.w3.org/2000/svg"
      focusable="false"
    >
      {!decorative && <title id={titleId}>شعار دوائي</title>}
      <defs>
        <linearGradient id={`${tailMaskId}-fade`} gradientUnits="userSpaceOnUse" x1="1064" y1="0" x2="1124" y2="0">
          <stop offset="0" stopColor="black" />
          <stop offset="1" stopColor="white" />
        </linearGradient>
        <mask id={tailMaskId} maskUnits="userSpaceOnUse" x="900" y="190" width="380" height="500">
          <rect x="900" y="190" width="380" height="500" fill="white" />
          <rect x="900" y="575" width="224" height="65" fill={`url(#${tailMaskId}-fade)`} />
        </mask>
      </defs>
      <path d="M1078 402H1106V612H1078Z" fill={ink} />
      <g fill="none" stroke={sage} strokeLinecap="round" strokeLinejoin="round">
        <path d="M1064 612C1082 611 1106 607 1124 597C1128 592 1132 588 1136 585C1126 593 1119 600 1112 607C1094 611 1077 612 1064 612Z" fill={sage} stroke="none" />
        <path d="M1064 612C1082 611 1106 607 1124 597C1148 583 1138 562 1110 554C1074 544 1036 536 1029 506C1022 474 1052 448 1102 432C1152 416 1195 393 1207 360C1214 342 1214 330 1209 302C1203 265 1168 232 1118 229C1082 227 1048 239 1024 261" strokeWidth="30" mask={`url(#${tailMaskId})`} />
        <path d="M1024 261C1032 251 1043 243 1056 240C1065 238 1074 241 1080 247C1077 253 1070 260 1062 265C1050 274 1037 276 1022 272C1021 268 1021 264 1024 261Z" fill={sage} stroke="none" />
      </g>
      <path d="M962 298H1220C1214 358 1165 400 1106 402H1078C1018 400 968 358 962 298Z" fill={ink} />
      <path d="M1015 645C1040 622 1068 614 1092 614C1122 614 1150 624 1167 645Z" fill={ink} />
      {!isMark && (
        <text x="720" y="520" textAnchor="middle" direction="rtl" unicodeBidi="bidi-override" fill={ink} fontFamily="Cairo, sans-serif" fontSize="190" fontWeight="900">
          دوائي
        </text>
      )}
      <circle cx="1048" cy="248" r="5.5" fill={eye} />
      <path d="M1022 272L1005 275M1005 275L999 270M1005 275L1009 282" fill="none" stroke={ink} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default DawaiiLogo;
