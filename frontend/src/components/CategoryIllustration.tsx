import { useId, useState } from "react";

const CATEGORY_ICONS = {
  "pain-fever": "pain",
  "cold-flu-cough": "respiratory",
  antibiotics: "infection",
  "digestive-stomach": "digestive",
  "allergy-sinus": "allergy",
  "vitamins-supplements": "supplements",
  "heart-blood-pressure": "heart",
  "diabetes-endocrine": "diabetes",
  "bones-joints-muscles": "bones",
  "neurology-psychiatry": "neurology",
  "dermatology-skin": "skin",
  "hair-care": "hair",
  "eye-ear-nasal": "senses",
  "pediatrics-infant": "children",
  "womens-health": "womens-health",
  "oncology-specialty": "specialty",
} as const;

type IllustrationKind = typeof CATEGORY_ICONS[keyof typeof CATEGORY_ICONS];

interface CategoryIllustrationProps {
  slug: string;
  iconKey?: string;
  imageUrl?: string | null;
  imageSrcSet?: string;
  imageSizes?: string;
  className?: string;
}

interface Paints {
  mint: string;
  deep: string;
  pearl: string;
  warm: string;
  halo: string;
  shadow: string;
}

const color = {
  pine: "#1B4332",
  forest: "#2D6A4F",
  mint: "#52B788",
  sage: "#B7E4C7",
  coral: "#E07A5F",
  sand: "#D4A373",
};

const rasterFiles = import.meta.glob<string>(
  "../assets/categories/*.{avif,webp,png,jpg,jpeg}",
  { eager: true, query: "?url", import: "default" },
);

const rasterImages: Record<string, string> = Object.fromEntries(
  Object.entries(rasterFiles).map(([path, url]) => [
    path.slice(path.lastIndexOf("/") + 1).replace(/\.[^.]+$/, ""),
    url,
  ]),
);

function Artwork({ kind, paint }: { kind: IllustrationKind; paint: Paints }) {
  switch (kind) {
    case "pain":
      return (
        <>
          <path d="M11 59c11-14 19 13 31 0s20-13 34-3M14 69c12-12 20 10 32 0" fill="none" stroke={color.mint} strokeWidth="4" opacity=".35" />
          <g transform="rotate(24 40 44)">
            <path d="M31 17a9 9 0 0 1 18 0v35a16 16 0 1 1-18 0Z" fill={paint.pearl} stroke={color.forest} strokeWidth="2" />
            <path d="M40 23v39" stroke={color.coral} strokeWidth="5" />
            <circle cx="40" cy="65" r="9" fill={paint.warm} />
            <path d="M34 17v30M35 61a6 6 0 0 0-1 6" fill="none" stroke="#fff" strokeWidth="2.5" opacity=".8" />
            <path d="M45 25h4m-4 8h4m-4 8h4" stroke={color.forest} strokeWidth="1.5" />
          </g>
          <g transform="rotate(-35 68 64)">
            <rect x="56" y="44" width="23" height="40" rx="11.5" fill={paint.deep} />
            <path d="M56 64V55.5a11.5 11.5 0 0 1 23 0V64Z" fill={paint.mint} />
            <path d="M61 56v6" stroke="#fff" strokeWidth="3" opacity=".65" />
            <path d="M57 64h21" stroke={color.sage} strokeWidth="1.5" />
          </g>
          <circle cx="74" cy="22" r="4" fill={color.sand} opacity=".7" />
        </>
      );
    case "respiratory":
      return (
        <>
          <path d="M44 19v22c-9-17-20-17-26-3-5 10-7 25-2 32 5 6 19 4 28-3ZM52 19v22c9-17 20-17 26-3 5 10 7 25 2 32-5 6-19 4-28-3Z" fill={paint.mint} />
          <path d="M44 20v26L28 58m24-38v26l16 12" fill="none" stroke={color.forest} strokeWidth="4" />
          <path d="m33 39 4 13-11 4m37-17-4 13 11 4" fill="none" stroke="#fff" strokeWidth="2" opacity=".65" />
          <path d="M10 26h15c6 0 7-9 1-9M8 32h12" fill="none" stroke={color.mint} strokeWidth="2.5" opacity=".7" />
          <path d="m70 52 16 6v12c0 9-7 14-16 18-9-4-16-9-16-18V58Z" fill={paint.deep} stroke={color.sage} strokeWidth="1.5" />
          <path d="m63 69 5 5 10-12" fill="none" stroke={color.sage} strokeWidth="3" />
          <path d="m73 56 9 4v9" fill="none" stroke="#fff" strokeWidth="1.5" opacity=".35" />
        </>
      );
    case "infection":
      return (
        <>
          <path d="m47 10 30 11v24c0 19-12 31-30 40-18-9-30-21-30-40V21Z" fill={paint.deep} />
          <path d="m47 17 23 9v19c0 15-9 25-23 33-14-8-23-18-23-33V26Z" fill="none" stroke={color.sage} strokeWidth="1.5" opacity=".55" />
          <path d="m47 10 30 11v24c0 19-12 31-30 40Z" fill={color.pine} opacity=".2" />
          <path d="M41 28h12v10h10v12H53v10H41V50H31V38h10Z" fill={paint.pearl} />
          <g transform="rotate(40 65 65)">
            <rect x="54" y="43" width="23" height="43" rx="11.5" fill={paint.warm} stroke="#fff" strokeWidth="1.5" />
            <path d="M54 65V54.5a11.5 11.5 0 0 1 23 0V65Z" fill={paint.pearl} />
            <path d="M59 54v7" stroke="#fff" strokeWidth="3" opacity=".8" />
            <path d="M55 65h21" stroke={color.forest} strokeWidth="1" opacity=".45" />
          </g>
          <circle cx="14" cy="62" r="3" fill={color.mint} opacity=".55" />
        </>
      );
    case "digestive":
      return (
        <>
          <path d="M37 12h14v21c5-9 17-11 25-3 11 12 5 34-9 42-12 7-25 0-31-8-4-6-10-5-12 0v11H12V64c0-12 9-19 19-16 7 2 9 10 15 10 8 0 9-9 3-15-8-7-12-13-12-21Z" fill={paint.mint} stroke={color.forest} strokeWidth="2" />
          <path d="M56 33c13-5 20 7 15 19M31 54c8 1 10 13 21 12" fill="none" stroke="#fff" strokeWidth="3" opacity=".6" />
          <path d="M43 16h3v11" stroke={color.sage} strokeWidth="3" />
          <path d="M57 79c-4-18 4-27 26-28 2 20-6 32-26 28Z" fill={paint.deep} />
          <path d="m53 85 24-27m-16 18 12-1m-6-6 1-9" fill="none" stroke={color.sage} strokeWidth="1.8" />
          <path d="M18 29c-4 3-4 6 0 9m6-14c-4 4-4 7 0 11" fill="none" stroke={color.sand} strokeWidth="2" opacity=".7" />
        </>
      );
    case "allergy":
      return (
        <>
          <path d="M35 49c1 18 1 23-9 33" fill="none" stroke={color.forest} strokeWidth="3" />
          <path d="M32 70C15 71 12 62 14 54c14 0 22 5 18 16Z" fill={paint.mint} />
          <g fill={paint.pearl} stroke={color.mint} strokeWidth="1.2">
            <ellipse cx="36" cy="24" rx="9" ry="14" />
            <ellipse cx="36" cy="24" rx="9" ry="14" transform="rotate(60 36 38)" />
            <ellipse cx="36" cy="24" rx="9" ry="14" transform="rotate(120 36 38)" />
            <ellipse cx="36" cy="24" rx="9" ry="14" transform="rotate(180 36 38)" />
            <ellipse cx="36" cy="24" rx="9" ry="14" transform="rotate(240 36 38)" />
            <ellipse cx="36" cy="24" rx="9" ry="14" transform="rotate(300 36 38)" />
          </g>
          <circle cx="36" cy="38" r="9" fill={paint.warm} />
          <circle cx="33" cy="35" r="2" fill="#fff" opacity=".6" />
          <path d="M68 38c-5 9-18 21-18 31a18 18 0 0 0 36 0c0-10-13-22-18-31Z" fill={paint.deep} />
          <path d="M67 51c-4 6-10 12-10 18 0 5 3 8 7 9" fill="none" stroke={color.sage} strokeWidth="3" opacity=".8" />
          <g fill={color.sand} opacity=".8"><circle cx="69" cy="17" r="2.5" /><circle cx="80" cy="28" r="2" /><circle cx="59" cy="25" r="1.8" /></g>
        </>
      );
    case "supplements":
      return (
        <>
          <g stroke={color.sand} strokeWidth="3" opacity=".8">
            <path d="M36 10V5m0 52v-5M15 31h-5m52 0h-5M21 16l-4-4m38 38-4-4M21 46l-4 4m38-38-4 4" />
          </g>
          <circle cx="36" cy="31" r="17" fill={paint.warm} opacity=".85" />
          <circle cx="39" cy="55" r="26" fill={paint.deep} />
          <ellipse cx="39" cy="51" rx="26" ry="23" fill={paint.pearl} stroke={color.mint} strokeWidth="1.5" />
          <path d="m24 60 29-17" stroke={color.forest} strokeWidth="3" opacity=".6" />
          <path d="M24 46a17 17 0 0 1 20-10" fill="none" stroke="#fff" strokeWidth="3" opacity=".9" />
          <path d="M55 77c-7-18 2-35 28-38 4 26-9 42-28 38Z" fill={paint.mint} stroke={color.forest} strokeWidth="1.5" />
          <path d="m51 84 25-37m-16 24 13-2m-9-5-2-11" fill="none" stroke={color.forest} strokeWidth="2" />
        </>
      );
    case "heart":
      return (
        <>
          <path d="M43 32V17c0-7 8-8 13-6l5 3-5 10-4-2v12M31 37l-8-13 10-7 10 16" fill={paint.warm} stroke={color.forest} strokeWidth="1.5" />
          <path d="M57 35c4-12 14-12 20-7l-4 10c-4-2-7-1-8 4" fill={paint.mint} stroke={color.forest} strokeWidth="1.5" />
          <path d="M46 31c-12-10-27-3-29 11-3 20 13 36 35 43 22-16 31-33 20-47-7-9-17-11-26-7Z" fill={paint.deep} />
          <path d="M46 31c-2 17 14 25 6 54 22-16 31-33 20-47-7-9-17-11-26-7Z" fill={color.mint} opacity=".55" />
          <path d="M27 40c-4 5-3 14 1 20M48 37c1 8 7 11 9 19" fill="none" stroke={color.sage} strokeWidth="3" opacity=".65" />
          <path d="M8 56h23l6-10 9 22 8-18 6 6h27" fill="none" stroke={color.pine} strokeWidth="6" opacity=".2" />
          <path d="M8 54h23l6-10 9 22 8-18 6 6h27" fill="none" stroke="#fff" strokeWidth="3" />
        </>
      );
    case "diabetes":
      return (
        <>
          <path d="M12 48a36 36 0 0 1 72 0" fill="none" stroke={color.sage} strokeWidth="7" />
          <path d="M12 48a36 36 0 0 1 42-35" fill="none" stroke={color.mint} strokeWidth="7" />
          <path d="m18 35 5 2m9-18 3 5m27-5-3 5m19 11-5 2M48 10v6" stroke={color.forest} strokeWidth="2" />
          <path d="M48 26c-6 10-24 29-24 41a24 24 0 0 0 48 0c0-12-18-31-24-41Z" fill={paint.deep} />
          <path d="M48 26c-6 10-24 29-24 41a24 24 0 0 0 24 24Z" fill={color.mint} opacity=".35" />
          <path d="M40 45c-5 7-10 15-10 21 0 6 3 10 7 12" fill="none" stroke={color.sage} strokeWidth="3" opacity=".8" />
          <circle cx="58" cy="65" r="12" fill={paint.pearl} />
          <path d="M52 65h12m-6-6v12" stroke={color.forest} strokeWidth="2.5" />
          <circle cx="80" cy="47" r="4" fill={paint.warm} />
        </>
      );
    case "bones":
      return (
        <>
          <circle cx="48" cy="49" r="31" fill="none" stroke={color.mint} strokeWidth="2" opacity=".3" />
          <path d="M14 47a34 34 0 0 1 19-29m49 33a34 34 0 0 1-19 29" fill="none" stroke={color.mint} strokeWidth="4" opacity=".45" />
          <path d="M31 11c-7-2-13 6-8 12l10 13 5 10c3 5 10 5 14 1s4-10-1-13L40 28l-1-10c0-5-4-8-8-7Z" fill={paint.pearl} stroke={color.forest} strokeWidth="2" />
          <path d="M65 86c7 2 13-6 8-12L63 61l-5-10c-3-5-10-5-14-1s-4 10 1 13l11 6 1 10c0 5 4 8 8 7Z" fill={paint.mint} stroke={color.forest} strokeWidth="2" />
          <path d="m29 19 12 18m13 22 12 18" stroke="#fff" strokeWidth="3" opacity=".8" />
          <ellipse cx="48" cy="49" rx="16" ry="9" transform="rotate(-40 48 49)" fill={paint.deep} stroke={color.sage} strokeWidth="2" />
          <path d="m40 53 13-11" stroke={color.sage} strokeWidth="2" />
          <circle cx="77" cy="22" r="4" fill={color.sand} opacity=".7" />
        </>
      );
    case "neurology":
      return (
        <>
          <path d="M45 19c-9-7-20 0-20 8-11-1-17 10-13 19-8 10-3 22 8 25 3 12 18 14 25 4Z" fill={paint.mint} stroke={color.forest} strokeWidth="1.8" />
          <path d="M51 19c9-7 20 0 20 8 11-1 17 10 13 19 8 10 3 22-8 25-3 12-18 14-25 4Z" fill={paint.deep} />
          <g fill="none" strokeWidth="2.3">
            <path d="M25 27c0 9 9 9 10 15m-23 4c10-5 15 0 15 8m-7 17c1-9 9-10 14-7m11-13c-10-4-12 4-11 8M39 23c-6 2-7 7-4 11" stroke={color.forest} opacity=".6" />
            <path d="M71 27c0 9-9 9-10 15m23 4c-10-5-15 0-15 8m7 17c-1-9-9-10-14-7M51 51c10-4 12 4 11 8M57 23c6 2 7 7 4 11" stroke={color.sage} opacity=".7" />
          </g>
          <path d="m27 50 12-9 18 14 15-12M39 41l-6 27m24-13 8 20" fill="none" stroke="#fff" strokeWidth="1.5" opacity=".6" />
          <g fill={paint.pearl}><circle cx="27" cy="50" r="3" /><circle cx="39" cy="41" r="4" /><circle cx="72" cy="43" r="3" /><circle cx="33" cy="68" r="3" /></g>
          <circle cx="57" cy="55" r="4.5" fill={paint.warm} />
        </>
      );
    case "skin":
      return (
        <>
          <path d="M12 53c12-10 20 9 36 0s24 8 36 0v23c-12 10-23-8-36 0s-24-9-36 0Z" fill={paint.deep} />
          <path d="M12 44c12-10 20 9 36 0s24 8 36 0v13c-12 10-23-8-36 0s-24-9-36 0Z" fill={paint.mint} stroke={color.forest} strokeWidth="1.3" />
          <path d="M12 38c12-10 20 9 36 0s24 8 36 0v9c-12 10-23-8-36 0s-24-9-36 0Z" fill={paint.pearl} stroke={color.mint} strokeWidth="1.3" />
          <path d="M48 8c-4 7-15 18-15 26a15 15 0 0 0 30 0c0-8-11-19-15-26Z" fill={paint.mint} stroke={color.forest} strokeWidth="1.5" />
          <path d="M44 21c-4 5-7 9-7 13 0 3 2 6 4 7" fill="none" stroke="#fff" strokeWidth="2.5" opacity=".8" />
          <path d="M20 65c9-6 15 7 24 1s16 6 25 0" fill="none" stroke={color.sage} strokeWidth="1.8" opacity=".65" />
          <g fill={color.sand}><circle cx="23" cy="54" r="2" /><circle cx="37" cy="58" r="2" /><circle cx="57" cy="53" r="2" /><circle cx="73" cy="57" r="2" /></g>
          <path d="M76 17v10m-5-5h10" stroke={color.sand} strokeWidth="2" />
        </>
      );
    case "hair":
      return (
        <>
          <path d="M13 65c17-7 30 6 45 0s18-4 25 0v14H13Z" fill={paint.mint} opacity=".6" />
          <path d="M13 65c17-7 30 6 45 0s18-4 25 0" fill="none" stroke={color.forest} strokeWidth="2" />
          <path d="M42 82c-8-10-11-19-3-30 6-9 8-15 5-25-3-9 0-15 8-20-5 11 2 18 3 28 2 13-7 18-9 28-2 8 5 12 0 19Z" fill={paint.deep} />
          <path d="M42 74c-3-9-2-15 3-23 7-12 4-18 3-24" fill="none" stroke={color.sage} strokeWidth="2" opacity=".7" />
          <ellipse cx="44" cy="78" rx="6" ry="8" fill={paint.warm} />
          <path d="M27 57c-3-10-7-19-3-31 1-5 5-11 9-14-4 11-2 17 0 23" fill="none" stroke={color.forest} strokeWidth="3" />
          <path d="M69 23c-3 6-12 14-12 21a12 12 0 0 0 24 0c0-7-9-15-12-21Z" fill={paint.pearl} stroke={color.mint} strokeWidth="1.5" />
          <path d="M64 49c-3-9 1-14 11-16 2 11-2 16-11 16Z" fill={paint.mint} />
          <path d="m63 52 9-15" stroke={color.forest} strokeWidth="1.5" />
        </>
      );
    case "senses":
      return (
        <>
          <path d="M8 47c11-17 25-25 40-25s29 8 40 25C77 64 63 72 48 72S19 64 8 47Z" fill={paint.pearl} stroke={color.forest} strokeWidth="2" />
          <path d="M8 47c11-17 25-25 40-25s29 8 40 25" fill="none" stroke={color.pine} strokeWidth="3" />
          <circle cx="48" cy="47" r="20" fill={paint.mint} />
          <circle cx="48" cy="47" r="14" fill={paint.deep} />
          <path d="m48 28 1 5m12 0-3 4m9 8-5 1m-2 14-4-3m-9 9v-5m-13-3 4-3m-9-10 5 1m4-13 3 4" stroke={color.sage} strokeWidth="1.5" opacity=".8" />
          <circle cx="48" cy="47" r="8" fill={color.pine} />
          <circle cx="42" cy="40" r="4" fill="#fff" opacity=".9" />
          <circle cx="54" cy="52" r="2" fill="#fff" opacity=".5" />
          <path d="M25 14c14-7 32-7 46 0M31 81c10 4 24 4 34 0" fill="none" stroke={color.mint} strokeWidth="2.5" opacity=".6" />
          <path d="M17 7c-6 7-6 12 0 19" fill="none" stroke={color.sand} strokeWidth="2" opacity=".8" />
        </>
      );
    case "children":
      return (
        <>
          <g transform="rotate(-12 43 50)">
            <path d="M36 18v-5a7 7 0 0 1 14 0v5l5 6H31Z" fill={paint.warm} stroke={color.sand} strokeWidth="1.2" />
            <rect x="28" y="23" width="30" height="10" rx="4" fill={paint.deep} />
            <path d="M31 33h24l6 12v30a9 9 0 0 1-9 9H34a9 9 0 0 1-9-9V45Z" fill={paint.pearl} stroke={color.forest} strokeWidth="1.8" />
            <path d="M29 56c10-5 18 5 28 0v18a6 6 0 0 1-6 6H35a6 6 0 0 1-6-6Z" fill={paint.mint} />
            <path d="M33 41v10m1-24h18" stroke="#fff" strokeWidth="2.5" opacity=".7" />
            <path d="M48 44h8m-6 8h6m-8 8h8m-6 8h6" stroke={color.forest} strokeWidth="1.5" opacity=".7" />
          </g>
          <path d="m73 38 5 11 12 2-9 9 2 12-10-6-11 6 2-12-9-9 12-2Z" fill={paint.warm} stroke="#fff" strokeWidth="1.5" />
          <path d="m70 49 3-5 3 7 7 1" fill="none" stroke="#fff" strokeWidth="1.5" opacity=".6" />
          <circle cx="76" cy="21" r="4" fill={color.mint} opacity=".5" />
        </>
      );
    case "womens-health":
      return (
        <>
          <circle cx="48" cy="42" r="29" fill="none" stroke={color.sand} strokeWidth="1.5" opacity=".55" />
          <path d="M48 69C25 70 12 52 14 34c20 1 35 12 34 35Z" fill={paint.deep} />
          <path d="M48 69c23 1 36-17 34-35-20 1-35 12-34 35Z" fill={paint.deep} />
          <path d="M48 69C26 62 21 43 29 25c18 8 26 24 19 44Z" fill={paint.mint} stroke={color.forest} strokeWidth="1" />
          <path d="M48 69c22-7 27-26 19-44-18 8-26 24-19 44Z" fill={paint.mint} stroke={color.forest} strokeWidth="1" />
          <path d="M48 66C31 51 33 32 48 14c15 18 17 37 0 52Z" fill={paint.pearl} stroke={color.mint} strokeWidth="1.5" />
          <path d="M48 27v30M23 44l17 17m33-17L56 61" fill="none" stroke={color.sage} strokeWidth="1.8" opacity=".8" />
          <path d="M21 74c8 10 17 13 27 9 10 4 19 1 27-9M31 76c7 5 12 4 17 2 5 2 10 3 17-2" fill="none" stroke={color.forest} strokeWidth="3" />
          <circle cx="48" cy="63" r="4" fill={paint.warm} />
        </>
      );
    case "specialty":
      return (
        <>
          <path d="m48 9 30 12v26c0 17-13 30-30 39-17-9-30-22-30-39V21Z" fill={paint.pearl} stroke={color.mint} strokeWidth="1.5" />
          <path d="m48 15 24 10v22c0 13-10 25-24 33" fill="none" stroke={color.forest} strokeWidth="1.2" opacity=".3" />
          <g strokeWidth="2.3">
            <path d="M33 20h30M36 29h24M42 38h12M37 49h22M33 59h30M37 69h22M43 77h10" stroke={color.mint} />
            <path d="M33 20c0 15 30 25 30 39 0 9-12 17-19 21" fill="none" stroke={color.forest} strokeWidth="5" />
            <path d="M63 20c0 15-30 25-30 39 0 9 12 17 19 21" fill="none" stroke={color.mint} strokeWidth="5" />
          </g>
          <path d="M35 22c1 6 6 12 12 17M35 59c0 4 3 8 6 11" fill="none" stroke="#fff" strokeWidth="1.5" opacity=".7" />
          <circle cx="74" cy="64" r="16" fill={paint.deep} stroke={color.sage} strokeWidth="1.5" />
          <circle cx="74" cy="64" r="8" fill="none" stroke={color.sage} strokeWidth="1.5" />
          <path d="M74 53v5m0 12v5M63 64h5m12 0h5" stroke={color.sage} strokeWidth="1.5" />
          <circle cx="74" cy="64" r="3" fill={paint.warm} />
        </>
      );
  }
}

export function CategoryIllustration({
  slug,
  iconKey,
  imageUrl,
  imageSrcSet,
  imageSizes = "56px",
  className = "",
}: CategoryIllustrationProps) {
  const id = `category-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const [failedImage, setFailedImage] = useState<string | null>(null);
  const bundledImage = rasterImages[slug] ?? rasterImages[`${slug}@2x`] ?? rasterImages[`${slug}@3x`];
  const image = imageUrl?.trim() || bundledImage;
  const bundledSrcSet = [1, 2, 3].flatMap((density) => {
    const source = rasterImages[density === 1 ? slug : `${slug}@${density}x`];
    return source ? [`${source} ${density}x`] : [];
  }).join(", ") || undefined;
  const knownIcon = Object.values(CATEGORY_ICONS).find((value) => value === iconKey);
  const kind = CATEGORY_ICONS[slug as keyof typeof CATEGORY_ICONS] ?? knownIcon ?? "specialty";
  const paint: Paints = {
    mint: `url(#${id}-mint)`,
    deep: `url(#${id}-deep)`,
    pearl: `url(#${id}-pearl)`,
    warm: `url(#${id}-warm)`,
    halo: `url(#${id}-halo)`,
    shadow: `url(#${id}-shadow)`,
  };

  if (image && failedImage !== image) {
    return (
      <img
        src={image}
        srcSet={imageSrcSet ?? (imageUrl?.trim() ? undefined : bundledSrcSet)}
        sizes={imageSizes}
        width="56"
        height="56"
        alt=""
        aria-hidden="true"
        loading="lazy"
        decoding="async"
        onError={() => setFailedImage(image)}
        onLoad={() => setFailedImage(null)}
        className={`h-14 w-14 shrink-0 object-contain ${className}`}
      />
    );
  }

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 96 96"
      width="56"
      height="56"
      fill="none"
      aria-hidden="true"
      focusable="false"
      className={`h-14 w-14 shrink-0 ${className}`}
    >
      <defs>
        <linearGradient id={`${id}-mint`} x1="18" y1="12" x2="77" y2="84" gradientUnits="userSpaceOnUse">
          <stop stopColor={color.sage} />
          <stop offset=".5" stopColor={color.mint} />
          <stop offset="1" stopColor={color.forest} />
        </linearGradient>
        <linearGradient id={`${id}-deep`} x1="20" y1="18" x2="76" y2="82" gradientUnits="userSpaceOnUse">
          <stop stopColor={color.forest} />
          <stop offset="1" stopColor={color.pine} />
        </linearGradient>
        <linearGradient id={`${id}-pearl`} x1="26" y1="18" x2="65" y2="78" gradientUnits="userSpaceOnUse">
          <stop stopColor="#fff" />
          <stop offset=".55" stopColor="#EAF6EE" />
          <stop offset="1" stopColor={color.sage} />
        </linearGradient>
        <linearGradient id={`${id}-warm`} x1="30" y1="22" x2="70" y2="78" gradientUnits="userSpaceOnUse">
          <stop stopColor={color.sand} />
          <stop offset="1" stopColor={color.coral} />
        </linearGradient>
        <radialGradient id={`${id}-halo`}>
          <stop stopColor={color.sage} stopOpacity=".6" />
          <stop offset="1" stopColor={color.sage} stopOpacity="0" />
        </radialGradient>
        <radialGradient id={`${id}-shadow`}>
          <stop stopColor={color.pine} stopOpacity=".17" />
          <stop offset="1" stopColor={color.pine} stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="48" cy="44" r="43" fill={paint.halo} />
      <ellipse cx="48" cy="85" rx="32" ry="6" fill={paint.shadow} />
      <g strokeLinecap="round" strokeLinejoin="round">
        <Artwork kind={kind} paint={paint} />
      </g>
    </svg>
  );
}
