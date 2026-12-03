import type { LucideIcon } from "lucide-react-native";
import {
  Baby,
  Bone,
  Brain,
  Dna,
  Droplet,
  Eye,
  Feather,
  Flower2,
  HeartHandshake,
  HeartPulse,
  LayoutGrid,
  Pill,
  ShieldPlus,
  Sparkles,
  Sun,
  Thermometer,
  Wind,
} from "lucide-react-native";

export interface CategoryVisual {
  icon: LucideIcon;
  shortLabel: string;
  color: string;
  lightBg: string;
  darkBg: string;
  darkColor: string;
}

const DEFAULT_VISUAL: CategoryVisual = {
  icon: LayoutGrid,
  shortLabel: "تصنيف طبي",
  color: "#2F4D3C",
  lightBg: "#EAF1E9",
  darkBg: "#1F3529",
  darkColor: "#8CA893",
};

export const CATEGORY_VISUALS: Record<string, CategoryVisual> = {
  "pain-fever": {
    icon: Thermometer,
    shortLabel: "المسكنات والحرارة",
    color: "#C93B3B",
    lightBg: "#FDECEC",
    darkBg: "#3D1F20",
    darkColor: "#F28B82",
  },
  "cold-flu-cough": {
    icon: Wind,
    shortLabel: "البرد والكحة",
    color: "#1B6CA8",
    lightBg: "#E6F3FC",
    darkBg: "#1A3042",
    darkColor: "#7CC4F8",
  },
  antibiotics: {
    icon: ShieldPlus,
    shortLabel: "المضادات الحيوية",
    color: "#1F7A4C",
    lightBg: "#E5F5EC",
    darkBg: "#1B3829",
    darkColor: "#7BD8A6",
  },
  "digestive-stomach": {
    icon: Pill,
    shortLabel: "المعدة والقولون",
    color: "#C46A14",
    lightBg: "#FFF1E3",
    darkBg: "#3D2915",
    darkColor: "#F5B46E",
  },
  "allergy-sinus": {
    icon: Flower2,
    shortLabel: "الحساسية والجيوب",
    color: "#7C3AED",
    lightBg: "#F2ECFE",
    darkBg: "#2E1F47",
    darkColor: "#C4A7FB",
  },
  "vitamins-supplements": {
    icon: Sun,
    shortLabel: "الفيتامينات",
    color: "#B7791F",
    lightBg: "#FEF7E0",
    darkBg: "#3B2F16",
    darkColor: "#F7D070",
  },
  "heart-blood-pressure": {
    icon: HeartPulse,
    shortLabel: "القلب والضغط",
    color: "#BE123C",
    lightBg: "#FDE8EE",
    darkBg: "#3F1A25",
    darkColor: "#FB7185",
  },
  "diabetes-endocrine": {
    icon: Droplet,
    shortLabel: "السكري والغدد",
    color: "#0F766E",
    lightBg: "#E6F7F5",
    darkBg: "#163835",
    darkColor: "#5EEAD4",
  },
  "bones-joints-muscles": {
    icon: Bone,
    shortLabel: "العظام والمفاصل",
    color: "#475569",
    lightBg: "#EEF2F6",
    darkBg: "#24303D",
    darkColor: "#B0C4D8",
  },
  "neurology-psychiatry": {
    icon: Brain,
    shortLabel: "المخ والأعصاب",
    color: "#4F46E5",
    lightBg: "#ECECFE",
    darkBg: "#22214A",
    darkColor: "#A5B4FC",
  },
  "dermatology-skin": {
    icon: Sparkles,
    shortLabel: "الجلدية والبشرة",
    color: "#DB2777",
    lightBg: "#FDEAF3",
    darkBg: "#3D1B2E",
    darkColor: "#F472B6",
  },
  "hair-care": {
    icon: Feather,
    shortLabel: "العناية بالشعر",
    color: "#9A5B13",
    lightBg: "#FAF0E4",
    darkBg: "#382716",
    darkColor: "#E6B074",
  },
  "eye-ear-nasal": {
    icon: Eye,
    shortLabel: "العيون والأذن",
    color: "#2563EB",
    lightBg: "#E8F0FE",
    darkBg: "#1A2B4C",
    darkColor: "#93C5FD",
  },
  "pediatrics-infant": {
    icon: Baby,
    shortLabel: "الأطفال والرضع",
    color: "#0284C7",
    lightBg: "#E5F6FD",
    darkBg: "#163242",
    darkColor: "#7DD3FC",
  },
  "womens-health": {
    icon: HeartHandshake,
    shortLabel: "صحة المرأة",
    color: "#C026D3",
    lightBg: "#FAE8FF",
    darkBg: "#391B40",
    darkColor: "#E879F9",
  },
  "oncology-specialty": {
    icon: Dna,
    shortLabel: "التخصصات الدقيقة",
    color: "#2F4D3C",
    lightBg: "#E8F2EC",
    darkBg: "#1D3628",
    darkColor: "#86EFAC",
  },
};

export function getCategoryVisual(slug: string): CategoryVisual {
  return CATEGORY_VISUALS[slug] ?? DEFAULT_VISUAL;
}
